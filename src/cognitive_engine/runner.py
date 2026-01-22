"""Async concurrent runner for collectors"""
import asyncio
from datetime import datetime
from typing import Type

from .collectors.base import BaseCollector
from .utils.http import HTTPClient
from .utils.storage import Storage
from .utils.dedup import Deduplicator


async def run_single_collector(
    name: str,
    collector_class: Type[BaseCollector],
    config: dict,
    storage: Storage,
    dedup: Deduplicator,
    http: HTTPClient,
    settings: dict,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict:
    """Run a single collector"""
    date_info = ""
    if date_from or date_to:
        date_info = f" ({date_from or '*'} to {date_to or '*'})"
    print(f"[{name}] Starting collection{date_info}...")
    start = datetime.now()
    
    try:
        collector = collector_class(config, http, settings)
        
        # Set date range for historical collection
        if date_from or date_to:
            collector.set_date_range(date_from, date_to)
        
        items = await collector.collect()
        
        # Filter new items
        new_items = dedup.filter_new(items)
        
        # Process items: save long content to markdown files
        md_files_saved = 0
        for item in new_items:
            content = item.get("content", "")
            if content and storage.should_save_as_file(content):
                md_content = f"# {item.get('title', 'Untitled')}\n\n"
                md_content += f"- **Source**: {name}\n"
                md_content += f"- **URL**: {item.get('url', '')}\n"
                md_content += f"- **Author**: {item.get('author', '')}\n"
                md_content += f"- **Score**: {item.get('score', 0)} {item.get('score_type', '')}\n"
                md_content += f"- **Date**: {item.get('created_at', '')}\n\n"
                md_content += "---\n\n"
                md_content += content
                
                content_path = storage.save_content(name, item["id"], md_content)
                item["content_file"] = content_path
                item["content"] = content[:500] + "..." if len(content) > 500 else content
                md_files_saved += 1
        
        # Save to storage
        if new_items:
            storage.save(name, new_items)
        
        elapsed = (datetime.now() - start).total_seconds()
        print(f"[{name}] Collected {len(items)} items, {len(new_items)} new, {md_files_saved} md files ({elapsed:.1f}s)")
        
        return {
            "source": name,
            "total": len(items),
            "new": len(new_items),
            "md_files": md_files_saved,
            "elapsed": elapsed,
            "error": None
        }
    except Exception as e:
        elapsed = (datetime.now() - start).total_seconds()
        print(f"[{name}] Error: {e} ({elapsed:.1f}s)")
        return {
            "source": name,
            "total": 0,
            "new": 0,
            "md_files": 0,
            "elapsed": elapsed,
            "error": str(e)
        }


async def run_collectors_concurrent(
    collectors: list[tuple[str, Type[BaseCollector], dict]],
    storage: Storage,
    dedup: Deduplicator,
    http: HTTPClient,
    settings: dict,
    max_concurrent: int = 5,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Run multiple collectors concurrently"""
    semaphore = asyncio.Semaphore(max_concurrent)
    
    async def run_with_semaphore(name: str, collector_class: Type[BaseCollector], config: dict) -> dict:
        async with semaphore:
            return await run_single_collector(
                name, collector_class, config,
                storage, dedup, http, settings,
                date_from=date_from, date_to=date_to
            )
    
    tasks = [
        run_with_semaphore(name, cls, cfg)
        for name, cls, cfg in collectors
    ]
    
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Convert exceptions to error results
    processed = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            name = collectors[i][0]
            processed.append({
                "source": name,
                "total": 0,
                "new": 0,
                "md_files": 0,
                "elapsed": 0,
                "error": str(result)
            })
        else:
            processed.append(result)
    
    return processed
