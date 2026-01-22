"""Reddit collector - uses ScrapeCreators API"""
import os
import asyncio
from datetime import datetime, timedelta
from .base import BaseCollector

SCRAPECREATORS_API = "https://api.scrapecreators.com"


class RedditCollector(BaseCollector):
    name = "reddit"
    
    def __init__(self, config: dict, http, settings: dict | None = None):
        super().__init__(config, http, settings)
        self.api_key = (settings or {}).get("scrapecreators_api_key", "") or os.environ.get("SCRAPECREATORS_API_KEY", "")
    
    async def collect(self) -> list[dict]:
        if not self.api_key:
            print("[reddit] No ScrapeCreators API key configured, skipping")
            return []
        
        results = []
        
        # Determine time filter based on date range
        time_filter = self._get_time_filter()
        subreddits = self.config.get("subreddits", [])
        
        for subreddit in subreddits:
            name = subreddit.get("name", "")
            min_score = subreddit.get("min_score", 50)
            if not name:
                continue
            
            posts = await self._get_subreddit_posts(name, min_score, time_filter=time_filter)
            
            # Filter by exact date range if specified
            posts = self.filter_by_date_range(posts)
            results.extend(posts)
        
        return [self.normalize(r) for r in results]
    
    def _get_time_filter(self) -> str:
        """Determine Reddit time filter based on date range"""
        if not self.date_from:
            return "day"  # Default: hot posts
        
        days_ago = (datetime.now() - datetime.strptime(self.date_from, "%Y-%m-%d")).days
        
        if days_ago <= 1:
            return "day"
        elif days_ago <= 7:
            return "week"
        elif days_ago <= 30:
            return "month"
        elif days_ago <= 365:
            return "year"
        else:
            return "all"
    
    def normalize(self, item: dict) -> dict:
        base = super().normalize(item)
        
        parts = []
        if item.get("selftext"):
            parts.append(item["selftext"])
        
        if item.get("top_comments"):
            parts.append("\n---\n## Top Comments\n")
            for i, comment in enumerate(item["top_comments"], 1):
                parts.append(f"\n### {i}. u/{comment.get('author', 'unknown')} (+{comment.get('score', 0)})\n")
                parts.append(comment.get("body", ""))
        
        if parts:
            base["content"] = "\n".join(parts)
            base["has_content"] = True
        
        return base
    
    async def _get_subreddit_posts(self, subreddit: str, min_score: int = 50, limit: int = 25, time_filter: str = "day") -> list[dict]:
        """Get posts from a subreddit using ScrapeCreators API"""
        try:
            # Use 'top' for historical, 'hot' for current
            sort = "hot" if time_filter == "day" else "top"
            url = f"{SCRAPECREATORS_API}/v1/reddit/subreddit?subreddit={subreddit}&sort={sort}"
            if sort == "top":
                url += f"&timeframe={time_filter}"
            headers = {"x-api-key": self.api_key}
            data = await self.http.get_json(url, headers=headers)
            
            posts = []
            # ScrapeCreators returns posts in 'posts' array directly
            children = data.get("posts", [])
            
            for post in children:
                # ScrapeCreators returns post data directly (not nested in 'data')
                score = post.get("score", 0)
                
                if score < min_score:
                    continue
                
                post_id = post.get("id", "")
                permalink = post.get("permalink", "")
                
                # Convert Unix timestamp to ISO date
                created_utc = post.get("created_utc", 0)
                created_at = ""
                if created_utc:
                    created_at = datetime.fromtimestamp(created_utc).isoformat()
                
                post_data = {
                    "id": post_id,
                    "type": "post",
                    "title": post.get("title", ""),
                    "content": "",
                    "selftext": post.get("selftext", ""),
                    "url": f"https://reddit.com{permalink}" if permalink else "",
                    "author": post.get("author", ""),
                    "author_url": f"https://reddit.com/u/{post.get('author', '')}",
                    "score": score,
                    "score_type": "upvotes",
                    "tags": [subreddit],
                    "created_at": created_at,
                    "raw": {
                        "subreddit": subreddit,
                        "num_comments": post.get("num_comments", 0),
                    },
                }
                
                # Fetch top comments using EnsembleData API
                if post_id:
                    comments = await self._get_post_comments(post_id)
                    if comments:
                        post_data["top_comments"] = comments
                
                posts.append(post_data)
            
            return posts
        except Exception as e:
            print(f"[reddit] Error getting posts from r/{subreddit}: {e}")
            return []
    
    async def _get_post_comments(self, post_id: str, limit: int = 5) -> list[dict]:
        """Fetch top comments for a post using ScrapeCreators API"""
        try:
            url = f"{SCRAPECREATORS_API}/v1/reddit/post/comments?postId={post_id}"
            headers = {"x-api-key": self.api_key}
            data = await self.http.get_json(url, headers=headers)
            
            comments = []
            # ScrapeCreators returns comments directly
            comment_list = data.get("comments", [])
            for comment in comment_list[:limit]:
                comments.append({
                    "author": comment.get("author", ""),
                    "body": comment.get("body", ""),
                    "score": comment.get("score", 0)
                })
            
            return comments
        except:
            return []
