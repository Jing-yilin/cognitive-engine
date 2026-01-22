"""Storage utilities for saving collected data"""
import json
import re
from pathlib import Path
from datetime import datetime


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
    
    def save(self, source: str, items: list[dict], date: str | None = None) -> Path:
        """Save items to JSON file"""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        source_dir = self.data_dir / source
        source_dir.mkdir(parents=True, exist_ok=True)
        
        filepath = source_dir / f"{date}.json"
        
        existing = []
        if filepath.exists():
            try:
                with open(filepath, "r") as f:
                    existing = json.load(f)
            except:
                existing = []
        
        existing_ids = {item["id"] for item in existing}
        new_items = [item for item in items if item["id"] not in existing_ids]
        all_items = existing + new_items
        
        with open(filepath, "w") as f:
            json.dump(all_items, f, ensure_ascii=False, indent=2)
        
        return filepath
    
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
