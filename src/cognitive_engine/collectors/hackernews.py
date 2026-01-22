"""Hacker News collector"""
import asyncio
from datetime import datetime, timezone, timedelta
from .base import BaseCollector

HN_API = "https://hacker-news.firebaseio.com/v0"
HN_ALGOLIA_API = "https://hn.algolia.com/api/v1"


class HackerNewsCollector(BaseCollector):
    name = "hackernews"
    
    async def collect(self) -> list[dict]:
        min_score = self.config.get("min_score", 100)
        max_items = self.config.get("max_items", 50)
        
        # If date range specified, use Algolia search API for historical data
        if self.date_from or self.date_to:
            return await self._collect_historical(min_score, max_items)
        
        # Otherwise use standard Firebase API for latest
        return await self._collect_latest(min_score, max_items)
    
    async def _collect_latest(self, min_score: int, max_items: int) -> list[dict]:
        """Collect latest stories from Firebase API"""
        endpoints = self.config.get("endpoints", ["topstories", "beststories"])
        
        seen_ids = set()
        results = []
        
        for endpoint in endpoints:
            stories = await self._get_stories(endpoint, max_items)
            for story in stories:
                if story["id"] in seen_ids:
                    continue
                seen_ids.add(story["id"])
                if story.get("score", 0) >= min_score:
                    comments = await self._get_top_comments(story.get("kids", []))
                    if comments:
                        story["top_comments"] = comments
                        story["has_comments"] = True
                    else:
                        story["has_comments"] = False
                    results.append(story)
        
        return [self.normalize(r) for r in results]
    
    async def _collect_historical(self, min_score: int, max_items: int) -> list[dict]:
        """Collect historical stories using Algolia API"""
        results = []
        
        # Convert date range to timestamps
        date_from = self.date_from or (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        date_to = self.date_to or datetime.now().strftime("%Y-%m-%d")
        
        ts_from = int(datetime.strptime(date_from, "%Y-%m-%d").timestamp())
        ts_to = int(datetime.strptime(date_to, "%Y-%m-%d").timestamp()) + 86400  # Include full day
        
        try:
            # Search stories in date range with minimum points
            url = f"{HN_ALGOLIA_API}/search?tags=story&numericFilters=created_at_i>={ts_from},created_at_i<={ts_to},points>={min_score}&hitsPerPage={max_items}"
            data = await self.http.get_json(url)
            
            for hit in data.get("hits", []):
                story = {
                    "id": str(hit.get("objectID", "")),
                    "type": "story",
                    "title": hit.get("title", ""),
                    "content": hit.get("story_text", "") or "",
                    "url": hit.get("url", f"https://news.ycombinator.com/item?id={hit.get('objectID')}"),
                    "author": hit.get("author", ""),
                    "author_url": f"https://news.ycombinator.com/user?id={hit.get('author', '')}",
                    "score": hit.get("points", 0),
                    "score_type": "points",
                    "tags": ["hackernews"],
                    "created_at": datetime.fromtimestamp(hit.get("created_at_i", 0), tz=timezone.utc).isoformat(),
                    "kids": [],  # Algolia doesn't return kids
                    "raw": {
                        "descendants": hit.get("num_comments", 0),
                        "hn_url": f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
                    },
                }
                results.append(story)
            
            print(f"[hackernews] Found {len(results)} stories from {date_from} to {date_to}")
        except Exception as e:
            print(f"[hackernews] Error searching historical: {e}")
        
        return [self.normalize(r) for r in results]
    
    def normalize(self, item: dict) -> dict:
        base = super().normalize(item)
        
        parts = []
        if item.get("content"):
            parts.append(item["content"])
        
        if item.get("top_comments"):
            parts.append("\n---\n## Top Comments\n")
            for i, comment in enumerate(item["top_comments"], 1):
                parts.append(f"\n### {i}. {comment.get('author', 'unknown')}\n")
                parts.append(comment.get("text", ""))
        
        if parts:
            base["content"] = "\n".join(parts)
            base["has_content"] = True
        
        return base
    
    async def _get_stories(self, endpoint: str, limit: int = 50) -> list[dict]:
        """Get stories from HN API"""
        try:
            url = f"{HN_API}/{endpoint}.json"
            story_ids = await self.http.get_json(url)
            story_ids = story_ids[:limit]
            
            # Concurrently fetch story details
            tasks = [self._get_item(sid) for sid in story_ids]
            items = await asyncio.gather(*tasks, return_exceptions=True)
            
            return [i for i in items if isinstance(i, dict) and i.get("type") == "story"]
        except Exception as e:
            print(f"[hackernews] Error getting {endpoint}: {e}")
            return []
    
    async def _get_item(self, item_id: int) -> dict | None:
        """Get a single item from HN API"""
        try:
            url = f"{HN_API}/item/{item_id}.json"
            item = await self.http.get_json(url)
            
            if not item:
                return None
            
            return {
                "id": str(item.get("id", "")),
                "type": "story",
                "title": item.get("title", ""),
                "content": item.get("text", ""),
                "url": item.get("url", f"https://news.ycombinator.com/item?id={item.get('id')}"),
                "author": item.get("by", ""),
                "author_url": f"https://news.ycombinator.com/user?id={item.get('by', '')}",
                "score": item.get("score", 0),
                "score_type": "points",
                "tags": ["hackernews"],
                "created_at": self._timestamp_to_iso(item.get("time", 0)),
                "kids": item.get("kids", []),
                "raw": {
                    "descendants": item.get("descendants", 0),
                    "hn_url": f"https://news.ycombinator.com/item?id={item.get('id')}"
                },
            }
        except:
            return None
    
    async def _get_top_comments(self, kids: list[int], limit: int = 5) -> list[dict]:
        """Fetch top N comments"""
        if not kids:
            return []
        
        comments = []
        for kid_id in kids[:limit]:
            try:
                url = f"{HN_API}/item/{kid_id}.json"
                item = await self.http.get_json(url)
                
                if item and item.get("type") == "comment" and not item.get("deleted"):
                    comments.append({
                        "author": item.get("by", ""),
                        "text": item.get("text", ""),
                        "time": self._timestamp_to_iso(item.get("time", 0))
                    })
            except:
                continue
        
        return comments
    
    def _timestamp_to_iso(self, ts: int) -> str:
        """Convert Unix timestamp to ISO format"""
        if not ts:
            return ""
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
