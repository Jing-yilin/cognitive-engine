"""Deduplication utilities"""
import json
from pathlib import Path
from datetime import datetime, timedelta


class Deduplicator:
    """Track seen items to avoid duplicates"""
    
    def __init__(self, index_path: str | Path, retention_days: int = 30):
        self.index_path = Path(index_path)
        self.retention_days = retention_days
        self.index = self._load_index()
    
    def _load_index(self) -> dict[str, str]:
        """Load index from file"""
        if self.index_path.exists():
            try:
                with open(self.index_path, "r") as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_index(self) -> None:
        """Save index to file"""
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.index_path, "w") as f:
            json.dump(self.index, f, ensure_ascii=False, indent=2)
    
    def is_seen(self, item_id: str) -> bool:
        """Check if item has been seen before"""
        return item_id in self.index
    
    def mark_seen(self, item_id: str) -> None:
        """Mark item as seen"""
        self.index[item_id] = datetime.now().strftime("%Y-%m-%d")
    
    def filter_new(self, items: list[dict]) -> list[dict]:
        """Filter out already seen items"""
        new_items = []
        for item in items:
            item_id = item.get("id", "")
            if item_id and not self.is_seen(item_id):
                new_items.append(item)
                self.mark_seen(item_id)
        return new_items
    
    def cleanup_old(self) -> int:
        """Remove entries older than retention_days"""
        cutoff = datetime.now() - timedelta(days=self.retention_days)
        cutoff_str = cutoff.strftime("%Y-%m-%d")
        
        to_remove = [k for k, v in self.index.items() if v < cutoff_str]
        for item_id in to_remove:
            del self.index[item_id]
        
        return len(to_remove)
    
    def save(self) -> None:
        """Save index and cleanup old entries"""
        self.cleanup_old()
        self._save_index()
    
    def stats(self) -> dict:
        """Get dedup stats"""
        return {
            "total_tracked": len(self.index),
            "retention_days": self.retention_days
        }
    
    def clear(self) -> None:
        """Clear all entries"""
        self.index = {}
        self._save_index()
