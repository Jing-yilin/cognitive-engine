"""Tests for storage utilities"""
import pytest
from cognitive_engine.utils.storage import Storage


def test_should_save_as_file_threshold(temp_data_dir):
    """Test content threshold for file saving"""
    storage = Storage(temp_data_dir, content_threshold=2000)
    
    assert not storage.should_save_as_file("x" * 1000)
    assert not storage.should_save_as_file("x" * 1999)
    assert storage.should_save_as_file("x" * 2000)
    assert storage.should_save_as_file("x" * 5000)


def test_save_content_creates_file(temp_data_dir):
    """Test save_content creates markdown file"""
    storage = Storage(temp_data_dir)
    
    test_content = "# Test README\n\nThis is test content.\n" * 100
    path = storage.save_content("github", "test_repo_123", test_content)
    
    assert path == "content/test_repo_123.md"
    
    full_path = temp_data_dir / "github" / path
    assert full_path.exists()
    assert full_path.read_text() == test_content


def test_save_and_load_items(temp_data_dir):
    """Test saving and loading JSON items"""
    storage = Storage(temp_data_dir)
    
    items = [
        {"id": "item1", "title": "Test 1", "content": "Content 1"},
        {"id": "item2", "title": "Test 2", "content": "Content 2"},
    ]
    
    storage.save("test_source", items, date="2026-01-22")
    loaded = storage.load("test_source", date="2026-01-22")
    
    assert len(loaded) == 2
    assert loaded[0]["id"] == "item1"
    assert loaded[1]["title"] == "Test 2"


def test_save_deduplicates(temp_data_dir):
    """Test that save deduplicates by id"""
    storage = Storage(temp_data_dir)
    
    items1 = [{"id": "item1", "title": "Original"}]
    items2 = [{"id": "item1", "title": "Duplicate"}, {"id": "item2", "title": "New"}]
    
    storage.save("test_source", items1, date="2026-01-22")
    storage.save("test_source", items2, date="2026-01-22")
    
    loaded = storage.load("test_source", date="2026-01-22")
    
    assert len(loaded) == 2
    # Original should be kept, duplicate ignored
    assert loaded[0]["title"] == "Original"
    assert loaded[1]["id"] == "item2"


def test_get_stats(temp_data_dir):
    """Test getting storage statistics"""
    storage = Storage(temp_data_dir)
    
    storage.save("source1", [{"id": "1"}, {"id": "2"}])
    storage.save("source2", [{"id": "3"}])
    
    stats = storage.get_stats()
    
    assert "source1" in stats
    assert stats["source1"]["items"] == 2
    assert stats["source2"]["items"] == 1
