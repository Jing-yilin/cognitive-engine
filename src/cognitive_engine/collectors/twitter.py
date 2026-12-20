"""Collect the latest posts from configured X accounts."""
import os
from datetime import datetime

from .base import BaseCollector

TWITTER_API = "https://api.twitterapi.io/twitter"


class TwitterCollector(BaseCollector):
    name = "twitter"

    def __init__(self, config: dict, http, settings: dict | None = None):
        super().__init__(config, http, settings)
        key = (self.settings.get("blipbird_api_key") or os.getenv("BLIPBIRD_API_KEY", "")).strip()
        self.base_url = "https://api.blipbird.com/twitter" if key else TWITTER_API
        self.api_key = key or self.settings.get("twitter_api_key") or os.getenv("TWITTER_API_KEY", "")

    async def collect(self) -> list[dict]:
        if not self.api_key:
            print("[twitter] No timeline key configured, skipping")
            return []

        results = []
        seen_ids = set()

        for account in self.config.get("accounts", []):
            username = account.get("username", "")
            if not username:
                continue
            tweets = await self._get_user_tweets(username)
            for t in tweets:
                if t["id"] not in seen_ids:
                    seen_ids.add(t["id"])
                    results.append(t)

        results = self.filter_by_date_range(results)
        return [self.normalize(r) for r in results]

    async def _get_user_tweets(self, username: str) -> list[dict]:
        """Read one timeline page per account, excluding the separate pinned post."""
        try:
            url = f"{self.base_url}/user/last_tweets"
            params = {"userName": username, "cursor": ""}
            headers = {"X-API-Key": self.api_key}

            data = await self.http.get_json(
                url, params=params, headers=headers, allow_redirects=False
            )
            if data.get("status") == "error":
                print(f"[twitter] Timeline unavailable for @{username}")
                return []
            tweets = (data.get("data") or {}).get("tweets", []) or data.get("tweets", [])

            results = []
            for t in tweets:
                parsed = self._parse_tweet(t, username)
                if parsed:
                    results.append(parsed)

            return results
        except Exception as e:
            print(f"[twitter] Error getting tweets for @{username}: {e}")
            return []

    def _parse_tweet(self, tweet: dict, source: str) -> dict | None:
        """Parse a timeline post"""
        try:
            tweet_id = tweet.get("id", "")
            if not tweet_id:
                return None

            author = tweet.get("author") or {}
            screen_name = author.get("userName", source)

            created_at = tweet.get("createdAt", "")
            # Convert "Thu Dec 18 12:12:03 +0000 2025" to ISO
            if created_at:
                try:
                    dt = datetime.strptime(created_at, "%a %b %d %H:%M:%S %z %Y")
                    created_at = dt.isoformat()
                except (TypeError, ValueError):
                    pass

            return {
                "id": tweet_id,
                "type": "tweet",
                "title": tweet.get("text", "")[:200],
                "content": tweet.get("text", ""),
                "url": f"https://twitter.com/{screen_name}/status/{tweet_id}",
                "author": screen_name,
                "author_url": f"https://twitter.com/{screen_name}",
                "score": tweet.get("likeCount", 0),
                "score_type": "likes",
                "tags": [source],
                "created_at": created_at,
                "raw": {
                    "source": source,
                    "retweets": tweet.get("retweetCount", 0),
                    "replies": tweet.get("replyCount", 0),
                    "views": tweet.get("viewCount", 0),
                    "quotes": tweet.get("quoteCount", 0),
                },
            }
        except Exception:
            return None
