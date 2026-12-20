from unittest.mock import AsyncMock

import pytest

from cognitive_engine.collectors.twitter import TwitterCollector
from cognitive_engine.config import load_config


@pytest.mark.asyncio
async def test_first_page_per_account_preserves_date_range_and_dedup(monkeypatch, tmp_path):
    monkeypatch.setattr("cognitive_engine.config.load_dotenv", lambda: None)
    monkeypatch.setenv("BLIPBIRD_API_KEY", "new")
    monkeypatch.setenv("TWITTER_API_KEY", "legacy")
    settings = load_config(tmp_path)["settings"]
    post = {"id": "42", "text": "paper", "createdAt": "Thu Dec 18 12:12:03 +0000 2025"}
    http = AsyncMock()
    http.get_json.return_value = {
        "status": "success",
        "data": {
            "pin_tweet": dict(post, id="pin"),
            "tweets": [post, dict(post, id="old", createdAt="2025-01-01T00:00:00Z")],
        },
        "has_next_page": True,
        "next_cursor": "unused",
    }
    config = {"accounts": [{"username": "lab"}, {"username": "group"}]}
    collector = TwitterCollector(config, http, settings)
    collector.set_date_range("2025-12-01", "2025-12-31")
    assert [p["id"] for p in await collector.collect()] == ["twitter_42"]
    assert http.get_json.await_count == 2
    for call, handle in zip(http.get_json.await_args_list, ("lab", "group")):
        assert call.args == ("https://api.blipbird.com/twitter/user/last_tweets",)
        assert call.kwargs["headers"] == {"X-API-Key": "new"}
        assert call.kwargs["params"]["userName"] == handle
        assert call.kwargs["allow_redirects"] is False


@pytest.mark.asyncio
async def test_missing_and_legacy_credentials(monkeypatch):
    monkeypatch.delenv("TWITTER_API_KEY", raising=False)
    monkeypatch.delenv("BLIPBIRD_API_KEY", raising=False)
    http = AsyncMock()
    config = {"accounts": [{"username": "lab"}]}
    assert await TwitterCollector(config, http).collect() == []
    http.get_json.assert_not_awaited()
    http.get_json.return_value = {"tweets": [{"id": "7", "text": "paper"}]}
    collector = TwitterCollector(config, http, {"twitter_api_key": "legacy"})
    assert (await collector.collect())[0]["id"] == "twitter_7"
    call = http.get_json.await_args
    assert call.args[0].startswith("https://api.twitterapi.io/")
    assert call.kwargs["headers"] == {"X-API-Key": "legacy"}


@pytest.mark.asyncio
async def test_failed_account_does_not_switch_keys_or_stop_next_account():
    http = AsyncMock()
    http.get_json.side_effect = [
        {"status": "error", "data": {"tweets": [{"id": "bad"}]}},
        {"data": {"tweets": [{"id": "good", "author": None, "text": "paper"}]}},
    ]
    config = {"accounts": [{"username": "x"}, {"username": "y"}]}
    settings = {"twitter_api_key": "legacy", "blipbird_api_key": "new"}
    posts = await TwitterCollector(config, http, settings).collect()
    assert [p["id"] for p in posts] == ["twitter_good"]
    assert http.get_json.await_count == 2
    assert all(c.kwargs["headers"]["X-API-Key"] == "new" for c in http.get_json.await_args_list)
