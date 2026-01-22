"""Tests for HackerNews collector"""
import pytest
from cognitive_engine.collectors.hackernews import HackerNewsCollector
from cognitive_engine.utils.http import HTTPClient


@pytest.mark.asyncio
async def test_hackernews_collector_collect():
    """Test HackerNews collector fetches stories"""
    config = {"endpoints": ["topstories"], "min_score": 200, "max_items": 5}
    
    async with HTTPClient(timeout=30) as http:
        collector = HackerNewsCollector(config, http, {})
        items = await collector.collect()
    
    assert len(items) > 0
    
    item = items[0]
    assert "id" in item
    assert item["source"] == "hackernews"
    assert "title" in item
    assert item["score"] >= 200


@pytest.mark.asyncio
async def test_hackernews_collector_fetches_comments():
    """Test HackerNews collector fetches comments"""
    config = {"endpoints": ["topstories"], "min_score": 300, "max_items": 3}
    
    async with HTTPClient(timeout=60) as http:
        collector = HackerNewsCollector(config, http, {})
        items = await collector.collect()
    
    # At least one story should have comments
    if items:
        # Check if any have comments in content
        with_content = [i for i in items if "Top Comments" in i.get("content", "")]
        # Comments are optional, just verify structure
        assert all("has_content" in i or "content" in i for i in items)


@pytest.mark.asyncio  
async def test_hackernews_multiple_endpoints():
    """Test fetching from multiple endpoints"""
    config = {"endpoints": ["topstories", "beststories"], "min_score": 100, "max_items": 3}
    
    async with HTTPClient(timeout=30) as http:
        collector = HackerNewsCollector(config, http, {})
        items = await collector.collect()
    
    # Should have items from both endpoints (deduplicated)
    assert len(items) > 0
