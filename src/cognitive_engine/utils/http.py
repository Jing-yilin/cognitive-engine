"""Shared async HTTP client"""
import aiohttp
from typing import Any


class HTTPClient:
    """Async HTTP client with connection pooling"""
    
    def __init__(self, timeout: int = 30, max_connections: int = 100):
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.connector = aiohttp.TCPConnector(limit=max_connections)
        self._session: aiohttp.ClientSession | None = None
    
    async def __aenter__(self) -> "HTTPClient":
        self._session = aiohttp.ClientSession(
            timeout=self.timeout,
            connector=self.connector,
            headers={"User-Agent": "CognitiveEngine/0.1.0"}
        )
        return self
    
    async def __aexit__(self, *args) -> None:
        if self._session:
            await self._session.close()
    
    @property
    def session(self) -> aiohttp.ClientSession:
        if self._session is None:
            raise RuntimeError("HTTPClient not initialized. Use 'async with HTTPClient()' context.")
        return self._session
    
    async def get(self, url: str, **kwargs) -> str:
        """GET request returning text"""
        async with self.session.get(url, **kwargs) as resp:
            resp.raise_for_status()
            return await resp.text()
    
    async def get_json(self, url: str, **kwargs) -> dict[str, Any]:
        """GET request returning JSON"""
        async with self.session.get(url, **kwargs) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)
    
    async def get_bytes(self, url: str, **kwargs) -> bytes:
        """GET request returning bytes"""
        async with self.session.get(url, **kwargs) as resp:
            resp.raise_for_status()
            return await resp.read()
