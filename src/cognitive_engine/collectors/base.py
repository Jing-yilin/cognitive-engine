"""Base collector class"""
from abc import ABC, abstractmethod
from datetime import datetime, timezone
import asyncio
from typing import Callable, Any

from ..utils.http import HTTPClient


class BaseCollector(ABC):
    """Base class for all collectors"""
    
    name: str = "base"
    
    def __init__(self, config: dict, http: HTTPClient, settings: dict | None = None):
        self.config = config
        self.http = http
        self.settings = settings or {}
    
    @abstractmethod
    async def collect(self) -> list[dict]:
        """Collect data from source. Must be implemented by subclasses."""
        raise NotImplementedError
    
    def normalize(self, item: dict) -> dict:
        """Normalize item to standard format"""
        now = datetime.now(timezone.utc).isoformat()
        return {
            "id": f"{self.name}_{item.get('id', '')}",
            "source": self.name,
            "type": item.get("type", "item"),
            "title": item.get("title", ""),
            "content": item.get("content", ""),
            "url": item.get("url", ""),
            "author": item.get("author", ""),
            "author_url": item.get("author_url", ""),
            "score": item.get("score", 0),
            "score_type": item.get("score_type", ""),
            "tags": item.get("tags", []),
            "created_at": item.get("created_at", ""),
            "collected_at": now,
            "raw": item.get("raw", {}),
        }
    
    async def fetch_many(
        self, 
        urls: list[str], 
        parser: Callable[[str], Any],
        max_concurrent: int = 10
    ) -> list[Any]:
        """Concurrently fetch multiple URLs"""
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def fetch_one(url: str) -> Any:
            async with semaphore:
                try:
                    text = await self.http.get(url)
                    return parser(text)
                except Exception as e:
                    return e
        
        tasks = [fetch_one(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return [r for r in results if not isinstance(r, Exception)]
    
    def filter_by_score(self, items: list[dict], min_score: int) -> list[dict]:
        """Filter items by minimum score"""
        return [i for i in items if i.get("score", 0) >= min_score]
