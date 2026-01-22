"""Command line interface"""
import asyncio
import argparse
from datetime import datetime, timedelta
from pathlib import Path

from .config import load_config, get_data_dir
from .collectors import COLLECTORS
from .utils import Storage, Deduplicator, HTTPClient
from .runner import run_collectors_concurrent


async def run(
    only: list[str] | None = None,
    check: bool = False,
    concurrent: int = 5,
    date_from: str | None = None,
    date_to: str | None = None,
):
    """Main async entry point"""
    date_info = ""
    if date_from or date_to:
        date_info = f" (range: {date_from or '*'} to {date_to or '*'})"
    print(f"[cognitive-engine] Starting at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{date_info}")
    
    config = load_config()
    sources = config["sources"]
    settings = config["settings"]
    
    data_dir = get_data_dir(settings)
    storage = Storage(data_dir, content_threshold=settings["content_threshold"])
    dedup = Deduplicator(data_dir / "_index.json", settings["dedup_days"])
    
    if check:
        print("\n=== Configuration Check ===")
        for name in COLLECTORS:
            if name in sources:
                source_config = sources[name]
                if isinstance(source_config, dict):
                    if source_config.get("enabled", True) is False:
                        print(f"[{name}] DISABLED")
                    else:
                        items_count = 0
                        for key in ["accounts", "channels", "subreddits", "feeds", "categories", "endpoints"]:
                            if key in source_config:
                                items_count = len(source_config[key])
                                break
                        print(f"[{name}] OK ({items_count} sources configured)")
                else:
                    print(f"[{name}] OK")
            else:
                print(f"[{name}] NOT CONFIGURED")
        
        print("\n=== Storage Stats ===")
        stats = storage.get_stats()
        for source, info in stats.items():
            print(f"[{source}] {info['files']} files, {info['items']} items")
        
        print("\n=== Dedup Stats ===")
        dedup_stats = dedup.stats()
        print(f"Tracking {dedup_stats['total_tracked']} items, retention: {dedup_stats['retention_days']} days")
        
        return
    
    # Determine which collectors to run
    collectors_to_run = []
    for name, collector_class in COLLECTORS.items():
        if only and name not in only:
            continue
        if name not in sources:
            continue
        source_config = sources[name]
        if isinstance(source_config, dict) and source_config.get("enabled", True) is False:
            continue
        collectors_to_run.append((name, collector_class, source_config))
    
    if not collectors_to_run:
        print("[cognitive-engine] No collectors to run")
        return
    
    print(f"[cognitive-engine] Running {len(collectors_to_run)} collectors: {[c[0] for c in collectors_to_run]}")
    print(f"[cognitive-engine] Max concurrent: {concurrent}")
    
    # Run collectors with shared HTTP client
    async with HTTPClient(
        timeout=settings["http_timeout"],
        max_connections=settings["max_concurrent_requests"]
    ) as http:
        results = await run_collectors_concurrent(
            collectors_to_run,
            storage,
            dedup,
            http,
            settings,
            max_concurrent=concurrent,
            date_from=date_from,
            date_to=date_to
        )
    
    # Save dedup index
    dedup.save()
    
    # Print summary
    print("\n=== Summary ===")
    total_items = sum(r["total"] for r in results)
    total_new = sum(r["new"] for r in results)
    total_md = sum(r["md_files"] for r in results)
    errors = [r for r in results if r["error"]]
    
    print(f"Total collected: {total_items} items")
    print(f"New items: {total_new}")
    print(f"Markdown files: {total_md}")
    if errors:
        print(f"Errors: {len(errors)}")
        for e in errors:
            print(f"  - {e['source']}: {e['error']}")
    
    print(f"\n[cognitive-engine] Done at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


def main():
    """CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Cognitive Engine - Multi-platform Information Collector",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  cognitive-engine --check                   Check configuration
  cognitive-engine --only github             Run only GitHub collector
  cognitive-engine --concurrent 10           Run with 10 concurrent collectors
  cognitive-engine --date 2026-01-20         Collect for a specific date
  cognitive-engine --from 2025-10-22         Collect from date to now
  cognitive-engine --from 2025-10-22 --to 2026-01-22  Collect date range
        """
    )
    parser.add_argument(
        "--only", "-o",
        nargs="+",
        choices=list(COLLECTORS.keys()),
        help="Only run specific collectors"
    )
    parser.add_argument(
        "--check", "-c",
        action="store_true",
        help="Check configuration and stats"
    )
    parser.add_argument(
        "--concurrent", "-n",
        type=int,
        default=5,
        help="Max concurrent collectors (default: 5)"
    )
    parser.add_argument(
        "--date", "-d",
        type=str,
        help="Collect for a specific date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--from",
        dest="date_from",
        type=str,
        help="Start date for historical collection (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--to",
        dest="date_to",
        type=str,
        help="End date for historical collection (YYYY-MM-DD)"
    )
    
    args = parser.parse_args()
    
    # Handle --date shortcut (single day)
    date_from = args.date_from
    date_to = args.date_to
    if args.date:
        date_from = args.date
        date_to = args.date
    
    asyncio.run(run(
        only=args.only,
        check=args.check,
        concurrent=args.concurrent,
        date_from=date_from,
        date_to=date_to
    ))


if __name__ == "__main__":
    main()
