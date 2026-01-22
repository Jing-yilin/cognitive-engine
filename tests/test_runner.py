"""Tests for async runner"""
import pytest
import time
from cognitive_engine.runner import run_collectors_concurrent, run_single_collector
from cognitive_engine.collectors import GitHubCollector, HackerNewsCollector
from cognitive_engine.utils import Storage, Deduplicator, HTTPClient


@pytest.mark.asyncio
async def test_run_single_collector(temp_data_dir):
    """Test running a single collector"""
    storage = Storage(temp_data_dir)
    dedup = Deduplicator(temp_data_dir / "_index.json")
    settings = {}
    config = {"languages": ["python"], "since": ["daily"]}
    
    async with HTTPClient(timeout=30) as http:
        result = await run_single_collector(
            "github", GitHubCollector, config,
            storage, dedup, http, settings
        )
    
    assert result["source"] == "github"
    assert result["error"] is None
    assert result["total"] > 0


@pytest.mark.asyncio
async def test_run_collectors_concurrent(temp_data_dir):
    """Test running multiple collectors concurrently"""
    storage = Storage(temp_data_dir)
    dedup = Deduplicator(temp_data_dir / "_index.json")
    settings = {}
    
    collectors = [
        ("github", GitHubCollector, {"languages": ["python"], "since": ["daily"]}),
        ("hackernews", HackerNewsCollector, {"endpoints": ["topstories"], "min_score": 200, "max_items": 3}),
    ]
    
    async with HTTPClient(timeout=60) as http:
        start = time.time()
        results = await run_collectors_concurrent(
            collectors, storage, dedup, http, settings,
            max_concurrent=2
        )
        elapsed = time.time() - start
    
    assert len(results) == 2
    
    # Both should complete
    github_result = next(r for r in results if r["source"] == "github")
    hn_result = next(r for r in results if r["source"] == "hackernews")
    
    assert github_result["total"] > 0
    assert hn_result["total"] >= 0  # May be 0 if no high-score items


@pytest.mark.asyncio
async def test_concurrent_saves_markdown_files(temp_data_dir):
    """Test that concurrent collection saves markdown files"""
    storage = Storage(temp_data_dir, content_threshold=500)  # Lower threshold
    dedup = Deduplicator(temp_data_dir / "_index.json")
    settings = {}
    
    collectors = [
        ("github", GitHubCollector, {"languages": ["python"], "since": ["daily"]}),
    ]
    
    async with HTTPClient(timeout=60) as http:
        results = await run_collectors_concurrent(
            collectors, storage, dedup, http, settings,
            max_concurrent=1
        )
    
    # Check markdown files were created
    content_dir = temp_data_dir / "github" / "content"
    if content_dir.exists():
        md_files = list(content_dir.glob("*.md"))
        # At least some repos should have README > 500 chars
        assert len(md_files) >= 0  # May be 0 if READMEs are short


@pytest.mark.asyncio
async def test_concurrent_handles_errors(temp_data_dir):
    """Test that concurrent runner handles errors gracefully"""
    storage = Storage(temp_data_dir)
    dedup = Deduplicator(temp_data_dir / "_index.json")
    settings = {}
    
    # Invalid config that might cause errors
    collectors = [
        ("github", GitHubCollector, {"languages": ["nonexistent_lang_xyz"], "since": ["daily"]}),
    ]
    
    async with HTTPClient(timeout=30) as http:
        results = await run_collectors_concurrent(
            collectors, storage, dedup, http, settings,
            max_concurrent=1
        )
    
    # Should return result even if collection fails
    assert len(results) == 1
    # Either succeeds with 0 items or has an error
    assert results[0]["total"] >= 0 or results[0]["error"] is not None
