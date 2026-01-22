"""Hacker News collector"""
import asyncio
from datetime import datetime, timezone
from .base import BaseCollector

HN_API = "https://hacker-news.firebaseio.com/v0"


class HackerNewsCollector(BaseCollector):
    name = "hackernews"
    
    async def collect(self) -> list[dict]:
        endpoints = self.config.get("endpoints", ["topstories", "beststories"])
        min_score = self.config.get("min_score", 100)
        max_items = self.config.get("max_items", 50)
        
        seen_ids = set()
        results = []
        
        for endpoint in endpoints:
            stories = await self._get_stories(endpoint, max_items)
            for story in stories:
                if story["id"] in seen_ids:
                    continue
                seen_ids.add(story["id"])
                if story.get("score", 0) >= min_score:
                    # Fetch top comments
                    comments = await self._get_top_comments(story.get("kids", []))
                    if comments:
                        story["top_comments"] = comments
                        story["has_comments"] = True
                    else:
                        story["has_comments"] = False
                    results.append(story)
        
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
