"""ProductHunt collector - uses ProductHunt GraphQL API"""
import os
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
        
        # Get today's posts
        posts = await self._get_posts(min_votes)
        
        # Apply date range filter
        posts = self.filter_by_date_range(posts)
        
        return [self.normalize(p) for p in posts]
    
    def normalize(self, item: dict) -> dict:
        base = super().normalize(item)
        
        parts = []
        if item.get("description"):
            parts.append(f"## Description\n\n{item['description']}")
        
        if item.get("tagline"):
            parts.insert(0, f"*{item['tagline']}*\n")
        
        if parts:
            base["content"] = "\n".join(parts)
        
        return base
    
    async def _get_posts(self, min_votes: int = 100) -> list[dict]:
        """Get today's featured posts"""
        query = """
        query {
            posts(first: 30) {
                edges {
                    node {
                        id
                        name
                        tagline
                        description
                        url
                        website
                        votesCount
                        commentsCount
                        createdAt
                        makers {
                            name
                            username
                        }
                        topics(first: 5) {
                            edges {
                                node {
                                    name
                                }
                            }
                        }
                    }
                }
            }
        }
        """
        
        try:
            import json
            resp = await self.http.session.post(
                PH_API_URL,
                json={"query": query},
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
            data = await resp.json()
            
            posts = []
            edges = data.get("data", {}).get("posts", {}).get("edges", [])
            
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
            
            return posts
        except Exception as e:
            print(f"[producthunt] Error getting posts: {e}")
            return []
