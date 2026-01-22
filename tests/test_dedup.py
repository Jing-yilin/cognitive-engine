"""Tests for deduplication utilities"""
import pytest
from cognitive_engine.utils.dedup import Deduplicator


def test_filter_new_marks_seen(temp_data_dir):
    """Test filter_new marks items as seen"""
    dedup = Deduplicator(temp_data_dir / "_index.json")
    
    items = [{"id": "item1"}, {"id": "item2"}]
    new_items = dedup.filter_new(items)
    
    assert len(new_items) == 2
    assert dedup.is_seen("item1")
    assert dedup.is_seen("item2")


def test_filter_new_excludes_seen(temp_data_dir):
    """Test filter_new excludes previously seen items"""
    dedup = Deduplicator(temp_data_dir / "_index.json")
    
    items1 = [{"id": "item1"}, {"id": "item2"}]
    items2 = [{"id": "item1"}, {"id": "item3"}]
    
    new1 = dedup.filter_new(items1)
    new2 = dedup.filter_new(items2)
    
    assert len(new1) == 2
    assert len(new2) == 1
    assert new2[0]["id"] == "item3"


def test_save_and_load_persistence(temp_data_dir):
    """Test that dedup state persists"""
    index_path = temp_data_dir / "_index.json"
    
    dedup1 = Deduplicator(index_path)
    dedup1.filter_new([{"id": "item1"}])
    dedup1.save()
    
    dedup2 = Deduplicator(index_path)
    assert dedup2.is_seen("item1")


def test_stats(temp_data_dir):
    """Test stats reporting"""
    dedup = Deduplicator(temp_data_dir / "_index.json", retention_days=30)
    
    dedup.filter_new([{"id": "item1"}, {"id": "item2"}])
    stats = dedup.stats()
    
    assert stats["total_tracked"] == 2
    assert stats["retention_days"] == 30


def test_clear(temp_data_dir):
    """Test clearing all entries"""
    dedup = Deduplicator(temp_data_dir / "_index.json")
    
    dedup.filter_new([{"id": "item1"}])
    assert dedup.is_seen("item1")
    
    dedup.clear()
    assert not dedup.is_seen("item1")
    assert dedup.stats()["total_tracked"] == 0
