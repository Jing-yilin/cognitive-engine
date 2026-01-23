"""Tests for ProductHunt collector"""
import pytest
import os
from unittest.mock import AsyncMock, MagicMock, patch
from cognitive_engine.collectors.producthunt import ProductHuntCollector
from cognitive_engine.utils.http import HTTPClient


# Sample GraphQL response
SAMPLE_RESPONSE = {
    "data": {
        "posts": {
            "pageInfo": {
                "hasNextPage": False,
                "endCursor": "cursor123"
            },
            "edges": [
                {
                    "node": {
                        "id": "123456",
                        "name": "Test Product",
                        "tagline": "A great product for testing",
                        "description": "This is a detailed description of the test product.",
                        "url": "https://www.producthunt.com/posts/test-product",
                        "website": "https://www.producthunt.com/r/ABC123",
                        "votesCount": 150,
                        "commentsCount": 25,
                        "createdAt": "2026-01-22T08:00:00Z",
                        "makers": [
                            {"name": "John Doe", "username": "johndoe"},
                            {"name": "Jane Smith", "username": "janesmith"}
                        ],
                        "topics": {
                            "edges": [
                                {"node": {"name": "Developer Tools"}},
                                {"node": {"name": "Productivity"}}
                            ]
                        }
                    }
                },
                {
                    "node": {
                        "id": "789012",
                        "name": "Another Product",
                        "tagline": "Another tagline",
                        "description": "Another description",
                        "url": "https://www.producthunt.com/posts/another-product",
                        "website": "https://www.producthunt.com/r/DEF456",
                        "votesCount": 50,
                        "commentsCount": 10,
                        "createdAt": "2026-01-22T10:00:00Z",
                        "makers": [],
                        "topics": {"edges": []}
                    }
                }
            ]
        }
    }
}


@pytest.fixture
def mock_http():
    """Create a mock HTTP client"""
    http = MagicMock()
    http.session = MagicMock()
    return http


@pytest.mark.asyncio
async def test_producthunt_collector_no_api_key(mock_http):
    """Test collector returns empty when no API key"""
    config = {"min_votes": 10}
    
    with patch.dict(os.environ, {}, clear=True):
        collector = ProductHuntCollector(config, mock_http, {})
        collector.api_key = ""
        items = await collector.collect()
    
    assert items == []


@pytest.mark.asyncio
async def test_producthunt_collector_collect(mock_http):
    """Test ProductHunt collector parses response correctly"""
    config = {"min_votes": 10}
    
    mock_response = AsyncMock()
    mock_response.json = AsyncMock(return_value=SAMPLE_RESPONSE)
    mock_http.session.post = AsyncMock(return_value=mock_response)
    
    collector = ProductHuntCollector(config, mock_http, {"producthunt_api_key": "test_key"})
    items = await collector.collect()
    
    assert len(items) == 2
    
    item = items[0]
    assert item["id"] == "producthunt_123456"
    assert item["source"] == "producthunt"
    assert item["title"] == "Test Product"
    assert item["score"] == 150
    assert item["score_type"] == "votes"
    assert "John Doe" in item["author"]
    assert "Developer Tools" in item["tags"]
    assert "*A great product for testing*" in item["content"]


@pytest.mark.asyncio
async def test_producthunt_min_votes_filter(mock_http):
    """Test min_votes filtering"""
    config = {"min_votes": 100}
    
    mock_response = AsyncMock()
    mock_response.json = AsyncMock(return_value=SAMPLE_RESPONSE)
    mock_http.session.post = AsyncMock(return_value=mock_response)
    
    collector = ProductHuntCollector(config, mock_http, {"producthunt_api_key": "test_key"})
    items = await collector.collect()
    
    # Only the first product has 150 votes (>= 100)
    assert len(items) == 1
    assert items[0]["title"] == "Test Product"


@pytest.mark.asyncio
async def test_producthunt_date_range_query(mock_http):
    """Test date range is included in GraphQL query"""
    config = {"min_votes": 0}
    
    mock_response = AsyncMock()
    mock_response.json = AsyncMock(return_value=SAMPLE_RESPONSE)
    mock_http.session.post = AsyncMock(return_value=mock_response)
    
    collector = ProductHuntCollector(config, mock_http, {"producthunt_api_key": "test_key"})
    collector.set_date_range("2026-01-20", "2026-01-22")
    
    await collector.collect()
    
    # Verify the query included date parameters
    call_args = mock_http.session.post.call_args
    query = call_args.kwargs["json"]["query"]
    assert 'postedAfter: "2026-01-20T00:00:00Z"' in query
    assert 'postedBefore: "2026-01-22T23:59:59Z"' in query


@pytest.mark.asyncio
async def test_producthunt_pagination():
    """Test pagination fetches multiple pages"""
    config = {"min_votes": 0}
    
    page1_response = {
        "data": {
            "posts": {
                "pageInfo": {"hasNextPage": True, "endCursor": "cursor1"},
                "edges": [{"node": {
                    "id": "1", "name": "Product 1", "tagline": "", "description": "",
                    "url": "", "website": "", "votesCount": 10, "commentsCount": 0,
                    "createdAt": "2026-01-22T08:00:00Z", "makers": [], "topics": {"edges": []}
                }}]
            }
        }
    }
    
    page2_response = {
        "data": {
            "posts": {
                "pageInfo": {"hasNextPage": False, "endCursor": None},
                "edges": [{"node": {
                    "id": "2", "name": "Product 2", "tagline": "", "description": "",
                    "url": "", "website": "", "votesCount": 20, "commentsCount": 0,
                    "createdAt": "2026-01-22T09:00:00Z", "makers": [], "topics": {"edges": []}
                }}]
            }
        }
    }
    
    mock_http = MagicMock()
    mock_response1 = AsyncMock()
    mock_response1.json = AsyncMock(return_value=page1_response)
    mock_response2 = AsyncMock()
    mock_response2.json = AsyncMock(return_value=page2_response)
    
    mock_http.session.post = AsyncMock(side_effect=[mock_response1, mock_response2])
    
    collector = ProductHuntCollector(config, mock_http, {"producthunt_api_key": "test_key"})
    items = await collector.collect()
    
    assert len(items) == 2
    assert items[0]["title"] == "Product 1"
    assert items[1]["title"] == "Product 2"
    assert mock_http.session.post.call_count == 2


@pytest.mark.asyncio
async def test_producthunt_normalize():
    """Test normalization adds content correctly"""
    config = {}
    mock_http = MagicMock()
    
    collector = ProductHuntCollector(config, mock_http, {})
    
    item = {
        "id": "123",
        "type": "product",
        "title": "Test",
        "tagline": "Great tagline",
        "description": "Full description here",
        "content": "",
        "url": "https://example.com",
        "author": "Author",
        "score": 100,
        "created_at": "2026-01-22T08:00:00Z",
        "tags": ["AI"],
        "raw": {"website": "https://example.com", "comments": 5}
    }
    
    normalized = collector.normalize(item)
    
    assert "*Great tagline*" in normalized["content"]
    assert "## Description" in normalized["content"]
    assert "Full description here" in normalized["content"]


@pytest.mark.asyncio
async def test_producthunt_resolve_websites(mock_http):
    """Test website resolution adds real_website to raw"""
    config = {"min_votes": 0, "resolve_websites": True}
    
    mock_response = AsyncMock()
    mock_response.json = AsyncMock(return_value=SAMPLE_RESPONSE)
    mock_http.session.post = AsyncMock(return_value=mock_response)
    
    # Mock HEAD request for website resolution
    mock_head_response = AsyncMock()
    mock_head_response.url = "https://real-website.com"
    mock_http.session.head = AsyncMock(return_value=mock_head_response)
    
    collector = ProductHuntCollector(config, mock_http, {"producthunt_api_key": "test_key"})
    items = await collector.collect()
    
    # Verify HEAD was called for website resolution
    assert mock_http.session.head.called


@pytest.mark.asyncio
async def test_producthunt_error_handling(mock_http):
    """Test collector handles errors gracefully"""
    config = {"min_votes": 0}
    
    mock_http.session.post = AsyncMock(side_effect=Exception("Network error"))
    
    collector = ProductHuntCollector(config, mock_http, {"producthunt_api_key": "test_key"})
    items = await collector.collect()
    
    assert items == []


@pytest.mark.skipif(
    not os.environ.get("PRODUCTHUNT_API_KEY"),
    reason="PRODUCTHUNT_API_KEY not set"
)
@pytest.mark.asyncio
async def test_producthunt_integration():
    """Integration test with real API (requires API key)"""
    config = {"min_votes": 50}
    
    async with HTTPClient(timeout=30) as http:
        collector = ProductHuntCollector(config, http, {})
        items = await collector.collect()
    
    assert len(items) > 0
    
    item = items[0]
    assert item["source"] == "producthunt"
    assert "title" in item
    assert item["score"] >= 50
