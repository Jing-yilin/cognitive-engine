"""Twitter collector - uses EnsembleData API"""
import os
from .base import BaseCollector

ENSEMBLEDATA_API = "https://ensembledata.com/apis"


class TwitterCollector(BaseCollector):
    name = "twitter"
    
    def __init__(self, config: dict, http, settings: dict | None = None):
        super().__init__(config, http, settings)
        # Use same API key as Reddit (EnsembleData)
        self.api_key = (settings or {}).get("reddit_api_key", "") or os.environ.get("REDDIT_API_KEY", "")
    
    async def collect(self) -> list[dict]:
        if not self.api_key:
            print("[twitter] No EnsembleData API key configured, skipping")
            return []
        
        results = []
        seen_ids = set()
        
        # Collect from accounts
        for account in self.config.get("accounts", []):
            username = account.get("username", "")
            if not username:
                continue
            tweets = await self._get_user_tweets(username)
            for t in tweets:
                if t["id"] not in seen_ids:
                    seen_ids.add(t["id"])
                    results.append(t)
        
        # Apply date range filter
        results = self.filter_by_date_range(results)
        
        return [self.normalize(r) for r in results]
    
    async def _get_user_tweets(self, username: str) -> list[dict]:
        """Get tweets from a user using EnsembleData API"""
        try:
            # First get user ID
            user_url = f"{ENSEMBLEDATA_API}/twitter/user/info?name={username}&token={self.api_key}"
            user_data = await self.http.get_json(user_url)
            
            user_info = user_data.get("data", {})
            user_id = user_info.get("rest_id", "")
            if not user_id:
                print(f"[twitter] Could not find user ID for @{username}")
                return []
            
            # Then get tweets
            tweets_url = f"{ENSEMBLEDATA_API}/twitter/user/tweets?id={user_id}&token={self.api_key}"
            tweets_data = await self.http.get_json(tweets_url)
            
            tweets = tweets_data.get("data", [])
            results = []
            for t in tweets:
                parsed = self._parse_tweet(t, username)
                if parsed:
                    results.append(parsed)
            
            return results
        except Exception as e:
            print(f"[twitter] Error getting tweets for @{username}: {e}")
            return []
    
    def _parse_tweet(self, tweet_entry: dict, source: str) -> dict | None:
        """Parse tweet from EnsembleData API response"""
        try:
            content = tweet_entry.get("content", {})
            item = content.get("itemContent", {})
            result = item.get("tweet_results", {}).get("result", {})
            
            # Skip if no result (e.g., promoted tweets)
            if not result or result.get("__typename") == "TweetWithVisibilityResults":
                result = result.get("tweet", result)
            if not result:
                return None
            
            legacy = result.get("legacy", {})
            core = result.get("core", {})
            user_results = core.get("user_results", {}).get("result", {})
            user_legacy = user_results.get("legacy", {})
            
            tweet_id = legacy.get("id_str", "")
            if not tweet_id:
                return None
            
            screen_name = user_legacy.get("screen_name", source)
            
            return {
                "id": tweet_id,
                "type": "tweet",
                "title": legacy.get("full_text", "")[:200],
                "content": legacy.get("full_text", ""),
                "url": f"https://twitter.com/{screen_name}/status/{tweet_id}",
                "author": screen_name,
                "author_url": f"https://twitter.com/{screen_name}",
                "score": legacy.get("favorite_count", 0),
                "score_type": "likes",
                "tags": [source],
                "created_at": legacy.get("created_at", ""),
                "raw": {
                    "source": source,
                    "retweets": legacy.get("retweet_count", 0),
                    "replies": legacy.get("reply_count", 0),
                    "views": result.get("views", {}).get("count", "0"),
                },
            }
        except Exception:
            return None
