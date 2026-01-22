"""Platform collectors"""
from .base import BaseCollector
from .github import GitHubCollector
from .hackernews import HackerNewsCollector
from .rss import RSSCollector
from .arxiv import ArxivCollector
from .twitter import TwitterCollector
from .youtube import YouTubeCollector
from .reddit import RedditCollector
from .producthunt import ProductHuntCollector

__all__ = [
    "BaseCollector",
    "GitHubCollector",
    "HackerNewsCollector", 
    "RSSCollector",
    "ArxivCollector",
    "TwitterCollector",
    "YouTubeCollector",
    "RedditCollector",
    "ProductHuntCollector",
]

COLLECTORS = {
    "github": GitHubCollector,
    "hackernews": HackerNewsCollector,
    "rss": RSSCollector,
    "arxiv": ArxivCollector,
    "twitter": TwitterCollector,
    "youtube": YouTubeCollector,
    "reddit": RedditCollector,
    "producthunt": ProductHuntCollector,
}
