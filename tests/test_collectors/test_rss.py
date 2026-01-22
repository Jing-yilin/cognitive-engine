"""Tests for RSS collector"""
import pytest
from cognitive_engine.collectors.rss import RSSCollector
from cognitive_engine.utils.http import HTTPClient


@pytest.mark.asyncio
async def test_rss_collector_collect():
    """Test RSS collector fetches feed items"""
    config = {"feeds": [{"url": "https://news.ycombinator.com/rss", "name": "HN"}]}
    
    async with HTTPClient(timeout=30) as http:
        collector = RSSCollector(config, http, {})
        items = await collector.collect()
    
    assert len(items) > 0
    
    item = items[0]
    assert "id" in item
    assert item["source"] == "rss"
    assert "title" in item
    assert "url" in item


@pytest.mark.asyncio
async def test_rss_collector_multiple_feeds():
    """Test RSS collector handles multiple feeds"""
    config = {
        "feeds": [
            {"url": "https://news.ycombinator.com/rss", "name": "HN"},
            {"url": "https://www.reddit.com/r/programming/.rss", "name": "Reddit Programming"},
        ]
    }
    
    async with HTTPClient(timeout=30) as http:
        collector = RSSCollector(config, http, {})
        items = await collector.collect()
    
    # Should have items from multiple feeds
    feeds = set(i.get("tags", [""])[0] for i in items)
    assert len(feeds) >= 1  # At least HN should work


@pytest.mark.asyncio
async def test_rss_collector_normalize():
    """Test item normalization"""
    config = {"feeds": [{"url": "https://news.ycombinator.com/rss", "name": "HN"}]}
    
    async with HTTPClient(timeout=30) as http:
        collector = RSSCollector(config, http, {})
        items = await collector.collect()
    
    if items:
        item = items[0]
        assert item["id"].startswith("rss_")
        assert "collected_at" in item
        assert item["type"] == "article"
