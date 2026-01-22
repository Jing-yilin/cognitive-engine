"""Tests for GitHub collector"""
import pytest
from cognitive_engine.collectors.github import GitHubCollector
from cognitive_engine.utils.http import HTTPClient


@pytest.mark.asyncio
async def test_github_collector_collect():
    """Test GitHub collector fetches trending repos"""
    config = {"languages": ["python"], "since": ["daily"]}
    
    async with HTTPClient(timeout=30) as http:
        collector = GitHubCollector(config, http, {})
        items = await collector.collect()
    
    assert len(items) > 0
    
    # Check item structure
    item = items[0]
    assert "id" in item
    assert item["source"] == "github"
    assert "title" in item
    assert "url" in item
    assert item["url"].startswith("https://github.com/")


@pytest.mark.asyncio
async def test_github_collector_fetches_readme():
    """Test GitHub collector fetches README content"""
    config = {"languages": ["python"], "since": ["daily"]}
    
    async with HTTPClient(timeout=30) as http:
        collector = GitHubCollector(config, http, {})
        items = await collector.collect()
    
    # At least some repos should have README
    with_readme = [i for i in items if i.get("has_readme")]
    assert len(with_readme) > 0
    
    # Check README content exists
    sample = with_readme[0]
    assert len(sample.get("content", "")) > 100


@pytest.mark.asyncio
async def test_github_collector_normalize():
    """Test item normalization"""
    config = {"languages": [""], "since": ["daily"]}
    
    async with HTTPClient(timeout=30) as http:
        collector = GitHubCollector(config, http, {})
        items = await collector.collect()
    
    if items:
        item = items[0]
        # Check normalized fields
        assert item["id"].startswith("github_")
        assert "collected_at" in item
        assert "score_type" in item
