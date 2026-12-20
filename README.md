# Cognitive Engine

High-performance multi-platform information collector for building a personal knowledge base.

## Features

- **Multi-platform support**: Twitter, YouTube, Reddit, GitHub, HackerNews, ProductHunt, arXiv, RSS, Podcasts
- **Async/concurrent collection**: Fast parallel fetching with aiohttp
- **Smart content extraction**: Full transcripts, READMEs, comments, thread content
- **Dual storage**: JSON index + Markdown files for long content
- **Deduplication**: 30-day rolling window to avoid duplicates

## Installation

```bash
# Clone and enter directory
cd cognitive-engine

# Install with uv
uv sync

# For development
uv sync --dev
```

## Configuration

```bash
# Copy and edit environment variables
cp .env.example .env

# Edit config/sources.yaml to customize information sources
```

### Required API Keys

| Service | Environment Variable | Required |
|---------|---------------------|----------|
| GitHub | `GITHUB_TOKEN` | Optional (higher rate limits) |
| TranscriptAPI | `TRANSCRIPTAPI_KEY` | Optional (YouTube transcripts) |
| Twitter | `BLIPBIRD_API_KEY` | Optional paid timeline reads. One first page per account, billed before date filtering and deduplication, with a minimum per successful request. |
| Twitter (legacy) | `TWITTER_API_KEY` | Only used if the new key is absent. TwitterAPI.io has shut down. Leave both keys empty to skip Twitter. |
| ProductHunt | `PRODUCTHUNT_API_KEY` | Optional |

## Usage

```bash
# Check configuration
uv run cognitive-engine --check

# Run all collectors
uv run cognitive-engine

# Run specific collectors
uv run cognitive-engine --only github hackernews rss

# Adjust concurrency
uv run cognitive-engine --concurrent 10
```

## Data Storage

```
data/
├── github/
│   ├── 2026-01-22.json      # Daily index
│   └── content/
│       └── repo_name.md     # Full README content
├── hackernews/
│   ├── 2026-01-22.json
│   └── content/
│       └── 12345678.md      # Story + comments
└── _index.json              # Deduplication index
```

## Development

```bash
# Run tests
uv run pytest

# Run with coverage
uv run pytest --cov=cognitive_engine

# Lint
uv run ruff check src/
```

## Architecture

```
src/cognitive_engine/
├── cli.py           # CLI entry point
├── config.py        # Configuration loader
├── runner.py        # Async concurrent scheduler
├── collectors/      # Platform-specific collectors
│   ├── base.py      # Async base class
│   ├── github.py
│   ├── hackernews.py
│   └── ...
└── utils/
    ├── http.py      # Shared aiohttp session
    ├── storage.py   # JSON + Markdown storage
    └── dedup.py     # Deduplication
```

## License

MIT
