"""Pytest configuration and fixtures"""
import pytest
import shutil
from pathlib import Path


@pytest.fixture
def temp_data_dir(tmp_path):
    """Temporary data directory for tests"""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    yield data_dir
    shutil.rmtree(data_dir, ignore_errors=True)


@pytest.fixture
def mock_config():
    """Mock configuration for tests"""
    return {
        "sources": {
            "github": {"languages": ["python"], "since": ["daily"]},
            "hackernews": {"endpoints": ["topstories"], "min_score": 100, "max_items": 5},
            "rss": {"feeds": [{"url": "https://news.ycombinator.com/rss", "name": "HN"}]},
        },
        "settings": {
            "github_token": "",
            "transcript_api_key": "",
            "max_concurrent_collectors": 5,
            "max_concurrent_requests": 50,
            "http_timeout": 30,
            "data_dir": "./data",
            "content_threshold": 2000,
            "dedup_days": 30,
            "log_level": "INFO",
        }
    }
