"""Configuration loader"""
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv


def load_config(config_dir: Path | None = None) -> dict:
    """Load configuration from .env and yaml files"""
    load_dotenv()

    if config_dir is None:
        config_dir = Path(__file__).parent.parent.parent / "config"

    # Load sources configuration
    sources_path = config_dir / "sources.yaml"
    if sources_path.exists():
        with open(sources_path, "r") as f:
            sources = yaml.safe_load(f) or {}
    else:
        sources = {}

    # Build settings from environment
    settings = {
        "github_token": os.getenv("GITHUB_TOKEN", ""),
        "transcript_api_key": os.getenv("TRANSCRIPTAPI_KEY", ""),
        "blipbird_api_key": os.getenv("BLIPBIRD_API_KEY", ""),
        "twitter_api_key": os.getenv("TWITTER_API_KEY", ""),
        "producthunt_api_key": os.getenv("PRODUCTHUNT_API_KEY", ""),
        "youtube_api_key": os.getenv("YOUTUBE_API_KEY", ""),
        "reddit_api_key": os.getenv("REDDIT_API_KEY", ""),
        "max_concurrent_collectors": int(os.getenv("MAX_CONCURRENT_COLLECTORS", "5")),
        "max_concurrent_requests": int(os.getenv("MAX_CONCURRENT_REQUESTS", "50")),
        "http_timeout": int(os.getenv("HTTP_TIMEOUT", "30")),
        "data_dir": os.getenv("DATA_DIR", "./data"),
        "content_threshold": int(os.getenv("CONTENT_THRESHOLD", "2000")),
        "dedup_days": int(os.getenv("DEDUP_DAYS", "30")),
        "log_level": os.getenv("LOG_LEVEL", "INFO"),
    }

    return {"sources": sources, "settings": settings}


def get_data_dir(settings: dict) -> Path:
    """Get data directory path"""
    return Path(settings.get("data_dir", "./data"))
