"""Storage utilities for saving collected data"""
import json
import re
from pathlib import Path
from datetime import datetime
from collections import defaultdict


def parse_date(date_str: str) -> str | None:
    """Parse various date formats to YYYY-MM-DD"""
    if not date_str:
        return None
    
    # Already in correct format
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    
    # ISO format: 2026-01-21T12:00:00Z or 2026-01-21T12:00:00+00:00
    iso_match = re.match(r'^(\d{4}-\d{2}-\d{2})T', date_str)
    if iso_match:
        return iso_match.group(1)
    
    # Twitter format: "Thu Dec 18 12:12:03 +0000 2025"
    twitter_match = re.match(r'\w{3} (\w{3}) (\d{1,2}) [\d:]+ \+\d{4} (\d{4})', date_str)
    if twitter_match:
        month_str, day, year = twitter_match.groups()
        try:
            month_num = datetime.strptime(month_str, "%b").month
            return f"{year}-{month_num:02d}-{int(day):02d}"
        except:
            pass
    
    # RFC 2822 format: "Mon, 21 Jan 2026 12:00:00 GMT"
    rfc_match = re.match(r'\w{3}, (\d{1,2}) (\w{3}) (\d{4})', date_str)
    if rfc_match:
        day, month_str, year = rfc_match.groups()
        try:
            month_num = datetime.strptime(month_str, "%b").month
            return f"{year}-{month_num:02d}-{int(day):02d}"
        except:
            pass
    
    # Try common formats
    for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%d %b %Y", "%B %d, %Y"]:
        try:
            return datetime.strptime(date_str[:20], fmt).strftime("%Y-%m-%d")
        except:
            continue
    
    return None


class Storage:
    """JSON + Markdown storage for collected data"""
    
    def __init__(self, data_dir: str | Path, content_threshold: int = 2000):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.content_threshold = content_threshold
    
    def save_content(self, source: str, item_id: str, content: str, suffix: str = "") -> str:
        """Save long content to markdown file, return relative path"""
        content_dir = self.data_dir / source / "content"
        content_dir.mkdir(parents=True, exist_ok=True)
        
        safe_id = re.sub(r'[^\w\-]', '_', item_id)
        filename = f"{safe_id}{suffix}.md"
        filepath = content_dir / filename
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        
        return f"content/{filename}"
    
    def should_save_as_file(self, content: str) -> bool:
        """Check if content should be saved as separate file"""
        return len(content) >= self.content_threshold
    
    def save(self, source: str, items: list[dict], date: str | None = None) -> list[Path]:
        """Save items to JSON files, grouped by content publish date"""
        source_dir = self.data_dir / source
        source_dir.mkdir(parents=True, exist_ok=True)
        
        # Group items by their publish date
        items_by_date = defaultdict(list)
        fallback_date = date or datetime.now().strftime("%Y-%m-%d")
        
        for item in items:
            # Try to get date from created_at field
            item_date = parse_date(item.get("created_at", ""))
            if not item_date:
                item_date = fallback_date
            items_by_date[item_date].append(item)
        
        # Save each date's items to separate files
        saved_files = []
        for item_date, date_items in items_by_date.items():
            filepath = source_dir / f"{item_date}.json"
            
            existing = []
            if filepath.exists():
                try:
                    with open(filepath, "r") as f:
                        existing = json.load(f)
                except:
                    existing = []
            
            existing_ids = {item["id"] for item in existing}
            new_items = [item for item in date_items if item["id"] not in existing_ids]
            
            if new_items:
                all_items = existing + new_items
                with open(filepath, "w") as f:
                    json.dump(all_items, f, ensure_ascii=False, indent=2)
                saved_files.append(filepath)
        
        return saved_files
    
    def load(self, source: str, date: str | None = None) -> list[dict]:
        """Load items from JSON file"""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        filepath = self.data_dir / source / f"{date}.json"
        
        if not filepath.exists():
            return []
        
        try:
            with open(filepath, "r") as f:
                return json.load(f)
        except:
            return []
    
    def list_dates(self, source: str) -> list[str]:
        """List available dates for a source"""
        source_dir = self.data_dir / source
        if not source_dir.exists():
            return []
        
        return sorted([f.stem for f in source_dir.glob("*.json")], reverse=True)
    
    def get_stats(self) -> dict[str, dict]:
        """Get statistics about stored data"""
        stats = {}
        for source_dir in self.data_dir.iterdir():
            if source_dir.is_dir() and not source_dir.name.startswith("_"):
                files = list(source_dir.glob("*.json"))
                total_items = 0
                for f in files:
                    try:
                        with open(f, "r") as fp:
                            items = json.load(fp)
                            total_items += len(items)
                    except:
                        pass
                stats[source_dir.name] = {"files": len(files), "items": total_items}
        return stats
