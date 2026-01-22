"""Platform collectors"""
from .base import BaseCollector
from .github import GitHubCollector
from .hackernews import HackerNewsCollector
from .rss import RSSCollector
from .arxiv import ArxivCollector

__all__ = [
    "BaseCollector",
    "GitHubCollector",
    "HackerNewsCollector", 
    "RSSCollector",
    "ArxivCollector",
]

COLLECTORS = {
    "github": GitHubCollector,
    "hackernews": HackerNewsCollector,
    "rss": RSSCollector,
    "arxiv": ArxivCollector,
}
