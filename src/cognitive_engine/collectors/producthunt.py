"""ProductHunt collector - uses ProductHunt GraphQL API
Collects daily leaderboard snapshot - each day's JSON contains that day's top products
"""
import os
import asyncio
from datetime import datetime, timezone, timedelta
from .base import BaseCollector

PH_API_URL = "https://api.producthunt.com/v2/api/graphql"


class ProductHuntCollector(BaseCollector):
    name = "producthunt"
    
    def __init__(self, config: dict, http, settings: dict | None = None):
        super().__init__(config, http, settings)
        self.api_key = (settings or {}).get("producthunt_api_key", "") or os.environ.get("PRODUCTHUNT_API_KEY", "")
    
    async def collect(self) -> list[dict]:
        if not self.api_key:
            print("[producthunt] No API key configured, skipping")
            return []
        
        min_votes = self.config.get("min_votes", 100)
        resolve_websites = self.config.get("resolve_websites", False)
        
        # Get current leaderboard (no date filter - we want today's ranking)
        posts = await self._get_posts(min_votes)
        
        # Optionally resolve redirect URLs to get real websites
        if resolve_websites and posts:
            await self._resolve_websites(posts)
        
        # Set created_at to today for storage grouping (daily snapshot)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        normalized = []
        for p in posts:
            item = self.normalize(p)
            item["raw"]["original_created_at"] = item["created_at"]
            item["created_at"] = today  # Override for daily snapshot storage
            normalized.append(item)
        
        return normalized
    
    async def _resolve_websites(self, posts: list[dict]):
        """Resolve ProductHunt redirect URLs to get real website URLs"""
        async def resolve_one(post: dict):
            redirect_url = post.get("raw", {}).get("website", "")
            if not redirect_url or "producthunt.com/r/" not in redirect_url:
                return
            try:
                resp = await self.http.session.head(redirect_url, allow_redirects=True, timeout=10)
                if resp.url and str(resp.url) != redirect_url:
                    post["website"] = str(resp.url)
            except:
                pass
        
        # Resolve in parallel with limit
        semaphore = asyncio.Semaphore(10)
        async def limited_resolve(post):
            async with semaphore:
                await resolve_one(post)
        
        await asyncio.gather(*[limited_resolve(p) for p in posts])
    
    def normalize(self, item: dict) -> dict:
        base = super().normalize(item)
        
        parts = []
        if item.get("description"):
            parts.append(f"## Description\n\n{item['description']}")
        
        if item.get("tagline"):
            parts.insert(0, f"*{item['tagline']}*\n")
        
        if parts:
            base["content"] = "\n".join(parts)
        
        # Add resolved website if available
        if item.get("website"):
            base["raw"]["real_website"] = item["website"]
        
        return base
    
    async def _get_posts(self, min_votes: int = 100) -> list[dict]:
        """Get current leaderboard posts with pagination"""
        all_posts = []
        cursor = None
        max_pages = 10
        
        for _ in range(max_pages):
            posts, next_cursor, has_next = await self._fetch_page(min_votes, cursor)
            all_posts.extend(posts)
            
            if not has_next or not next_cursor:
                break
            cursor = next_cursor
        
        return all_posts
    
    async def _fetch_page(self, min_votes: int, cursor: str | None = None) -> tuple[list[dict], str | None, bool]:
        """Fetch a single page of posts from current leaderboard"""
        # Build arguments - no date filter, get current ranking
        args = ["first: 50"]
        if cursor:
            args.append(f'after: "{cursor}"')
        
        args_str = ", ".join(args)
        
        query = f"""
        query {{
            posts({args_str}) {{
                pageInfo {{
                    hasNextPage
                    endCursor
                }}
                edges {{
                    node {{
                        id
                        name
                        tagline
                        description
                        url
                        website
                        votesCount
                        commentsCount
                        createdAt
                        makers {{
                            name
                            username
                        }}
                        topics(first: 5) {{
                            edges {{
                                node {{
                                    name
                                }}
                            }}
                        }}
                    }}
                }}
            }}
        }}
        """
        
        try:
            resp = await self.http.session.post(
                PH_API_URL,
                json={"query": query},
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
            data = await resp.json()
            
            posts_data = data.get("data", {}).get("posts", {})
            page_info = posts_data.get("pageInfo", {})
            edges = posts_data.get("edges", [])
            
            posts = []
            for edge in edges:
                node = edge.get("node", {})
                votes = node.get("votesCount", 0)
                
                if votes < min_votes:
                    continue
                
                makers = node.get("makers", [])
                maker_names = ", ".join([m.get("name", "") for m in makers[:3]])
                
                topics = node.get("topics", {}).get("edges", [])
                topic_names = [t.get("node", {}).get("name", "") for t in topics]
                
                posts.append({
                    "id": node.get("id", ""),
                    "type": "product",
                    "title": node.get("name", ""),
                    "tagline": node.get("tagline", ""),
                    "description": node.get("description", ""),
                    "content": node.get("tagline", ""),
                    "url": node.get("url", ""),
                    "author": maker_names,
                    "author_url": "",
                    "score": votes,
                    "score_type": "votes",
                    "tags": topic_names[:5],
                    "created_at": node.get("createdAt", ""),
                    "raw": {
                        "website": node.get("website", ""),
                        "comments": node.get("commentsCount", 0),
                    },
                })
            
            return posts, page_info.get("endCursor"), page_info.get("hasNextPage", False)
        except Exception as e:
            print(f"[producthunt] Error getting posts: {e}")
            return [], None, False
