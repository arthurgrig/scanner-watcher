"""
Tests for the directory watcher service.

This module tests the DirectoryWatcher class and ScanFileHandler
for proper file filtering and event handling.
"""

import os
import tempfile
import time
import threading
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import pytest

from legal_document_processor.services.directory_watcher import DirectoryWatcher, ScanFileHandler
from legal_document_processor.models.data_models import FileEvent


class TestScanFileHandler:
    """Test cases for the ScanFileHandler class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.callback_mock = Mock()
        self.handler = ScanFileHandler(self.callback_mock)
    
    def test_init(self):
        """Test ScanFileHandler initialization."""
        assert self.handler.callback == self.callback_mock
        assert self.handler.scan_pattern.pattern == r'^SCAN-.*'
        assert hasattr(self.handler, 'logger')
    
    def test_scan_pattern_matching(self):
        """Test the SCAN- pattern matching logic."""
        # Test valid SCAN- patterns
        valid_patterns = [
            "SCAN-document.pdf",
            "SCAN-123.pdf",
            "SCAN-test_file.pdf",
            "SCAN-",
            "SCAN-file.txt"
        ]
        
        for pattern in valid_patterns:
            assert self.handler.scan_pattern.match(pattern), f"Should match: {pattern}"
        
        # Test invalid patterns
        invalid_patterns = [
            "scan-document.pdf",  # lowercase
            "Scan-document.pdf",  # mixed case
            "SCAN_document.pdf",  # underscore instead of dash
            "document-SCAN.pdf",  # SCAN not at start
            "PRESCAN-document.pdf",  # prefix before SCAN
            "document.pdf",  # no SCAN at all
            ""  # empty string
        ]
        
        for pattern in invalid_patterns:
            assert not self.handler.scan_pattern.match(pattern), f"Should not match: {pattern}"
    
    def test_on_created_with_matching_file(self):
        """Test on_created method with a file that matches SCAN- pattern."""
        from watchdog.events import FileCreatedEvent
        
        # Create real FileCreatedEvent
        event = FileCreatedEvent("/test/path/SCAN-document.pdf")
        
        self.handler.on_created(event)
        
        # Verify callback was called
        self.callback_mock.assert_called_once_with("/test/path/SCAN-document.pdf")
    
    def test_on_created_with_non_matching_file(self):
        """Test on_created method with a file that doesn't match SCAN- pattern."""
        from watchdog.events import FileCreatedEvent
        
        # Create real FileCreatedEvent
        event = FileCreatedEvent("/test/path/regular-document.pdf")
        
        self.handler.on_created(event)
        
        # Verify callback was NOT called
        self.callback_mock.assert_not_called()
    
    def test_on_created_with_directory(self):
        """Test on_created method with a directory event."""
        from watchdog.events import DirCreatedEvent
        
        # Create directory event (not file event)
        event = DirCreatedEvent("/test/path/SCAN-directory")
        
        self.handler.on_created(event)
        
        # Verify callback was NOT called for directory
        self.callback_mock.assert_not_called()
    
    def test_on_created_with_non_file_created_event(self):
        """Test on_created method with non-FileCreatedEvent."""
        from watchdog.events import FileModifiedEvent
        
        # Create a different type of event (not FileCreatedEvent)
        event = FileModifiedEvent("/test/path/SCAN-document.pdf")
        
        self.handler.on_created(event)
        
        # Verify callback was NOT called
        self.callback_mock.assert_not_called()
    
    def test_on_created_callback_exception_handling(self):
        """Test that exceptions in callback are handled gracefully."""
        from watchdog.events import FileCreatedEvent
        
        # Set up callback to raise exception
        self.callback_mock.side_effect = Exception("Test exception")
        
        # Create real FileCreatedEvent
        event = FileCreatedEvent("/test/path/SCAN-document.pdf")
        
        # This should not raise an exception
        self.handler.on_created(event)
        
        # Verify callback was called despite exception
        self.callback_mock.assert_called_once_with("/test/path/SCAN-document.pdf")


class TestDirectoryWatcher:
    """Test cases for the DirectoryWatcher class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.callback_mock = Mock()
        self.watcher = DirectoryWatcher(self.callback_mock)
    
    def test_init(self):
        """Test DirectoryWatcher initialization."""
        assert self.watcher.callback == self.callback_mock
        assert self.watcher.observer is None
        assert self.watcher.watch_directory is None
        assert not self.watcher.is_watching
        assert hasattr(self.watcher, 'logger')
    
    def test_start_watching_with_valid_directory(self):
        """Test starting to watch a valid directory."""
        with tempfile.TemporaryDirectory() as temp_dir:
            self.watcher.start_watching(temp_dir)
            
            assert self.watcher.is_watching
            assert self.watcher.watch_directory == os.path.abspath(temp_dir)
            assert self.watcher.observer is not None
            assert self.watcher.observer.is_alive()
            
            # Cleanup
            self.watcher.stop_watching()
    
    def test_start_watching_with_empty_path(self):
        """Test starting to watch with empty directory path."""
        with pytest.raises(ValueError, match="Directory path cannot be empty"):
            self.watcher.start_watching("")
    
    def test_start_watching_with_nonexistent_directory(self):
        """Test starting to watch a non-existent directory."""
        with pytest.raises(OSError, match="Directory does not exist"):
            self.watcher.start_watching("/nonexistent/directory")
    
    def test_start_watching_with_file_instead_of_directory(self):
        """Test starting to watch a file instead of directory."""
        with tempfile.NamedTemporaryFile() as temp_file:
            with pytest.raises(OSError, match="Path is not a directory"):
                self.watcher.start_watching(temp_file.name)
    
    @patch('os.access')
    def test_start_watching_with_unreadable_directory(self, mock_access):
        """Test starting to watch an unreadable directory."""
        mock_access.return_value = False
        
        with tempfile.TemporaryDirectory() as temp_dir:
            with pytest.raises(OSError, match="Directory is not readable"):
                self.watcher.start_watching(temp_dir)
    
    def test_stop_watching(self):
        """Test stopping the directory watcher."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Start watching
            self.watcher.start_watching(temp_dir)
            assert self.watcher.is_watching
            
            # Stop watching
            self.watcher.stop_watching()
            assert not self.watcher.is_watching
            assert self.watcher.observer is None
            assert self.watcher.watch_directory is None
    
    def test_stop_watching_when_not_watching(self):
        """Test stopping when not currently watching."""
        # Should not raise any exception
        self.watcher.stop_watching()
        assert not self.watcher.is_watching
    
    def test_is_active(self):
        """Test the is_active method."""
        # Initially not active
        assert not self.watcher.is_active()
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Start watching
            self.watcher.start_watching(temp_dir)
            assert self.watcher.is_active()
            
            # Stop watching
            self.watcher.stop_watching()
            assert not self.watcher.is_active()
    
    def test_get_watch_directory(self):
        """Test getting the watched directory path."""
        # Initially no directory
        assert self.watcher.get_watch_directory() is None
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Start watching
            self.watcher.start_watching(temp_dir)
            assert self.watcher.get_watch_directory() == os.path.abspath(temp_dir)
            
            # Stop watching
            self.watcher.stop_watching()
            assert self.watcher.get_watch_directory() is None
    
    def test_restart_watching_different_directory(self):
        """Test restarting watcher with a different directory."""
        with tempfile.TemporaryDirectory() as temp_dir1:
            with tempfile.TemporaryDirectory() as temp_dir2:
                # Start watching first directory
                self.watcher.start_watching(temp_dir1)
                assert self.watcher.get_watch_directory() == os.path.abspath(temp_dir1)
                
                # Start watching second directory (should stop first)
                self.watcher.start_watching(temp_dir2)
                assert self.watcher.get_watch_directory() == os.path.abspath(temp_dir2)
                assert self.watcher.is_watching
                
                # Cleanup
                self.watcher.stop_watching()


class TestDirectoryWatcherIntegration:
    """Integration tests for DirectoryWatcher with real file operations."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.callback_mock = Mock()
        self.watcher = DirectoryWatcher(self.callback_mock)
        self.temp_dir = None
    
    def teardown_method(self):
        """Clean up after tests."""
        if self.watcher.is_watching:
            self.watcher.stop_watching()
    
    def test_file_detection_integration(self):
        """Test actual file detection with real file system operations."""
        with tempfile.TemporaryDirectory() as temp_dir:
            self.watcher.start_watching(temp_dir)
            
            # Give the watcher a moment to start
            time.sleep(0.1)
            
            # Create a file that should be detected
            scan_file = os.path.join(temp_dir, "SCAN-test.pdf")
            with open(scan_file, 'w') as f:
                f.write("test content")
            
            # Wait for file system event to be processed
            time.sleep(0.2)
            
            # Verify callback was called (normalize paths for macOS)
            assert self.callback_mock.call_count == 1
            called_path = self.callback_mock.call_args[0][0]
            assert os.path.basename(called_path) == "SCAN-test.pdf"
            assert os.path.dirname(called_path).endswith(os.path.basename(temp_dir))
    
    def test_file_filtering_integration(self):
        """Test that non-SCAN files are properly filtered out."""
        with tempfile.TemporaryDirectory() as temp_dir:
            self.watcher.start_watching(temp_dir)
            
            # Give the watcher a moment to start
            time.sleep(0.1)
            
            # Create files that should NOT be detected
            ignored_files = [
                "regular-file.pdf",
                "scan-lowercase.pdf",
                "document.pdf"
            ]
            
            for filename in ignored_files:
                file_path = os.path.join(temp_dir, filename)
                with open(file_path, 'w') as f:
                    f.write("test content")
            
            # Create a file that SHOULD be detected
            scan_file = os.path.join(temp_dir, "SCAN-should-detect.pdf")
            with open(scan_file, 'w') as f:
                f.write("test content")
            
            # Wait for file system events to be processed
            time.sleep(0.3)
            
            # Verify only the SCAN file triggered the callback
            assert self.callback_mock.call_count == 1
            called_path = self.callback_mock.call_args[0][0]
            assert os.path.basename(called_path) == "SCAN-should-detect.pdf"
    
    def test_multiple_scan_files_detection(self):
        """Test detection of multiple SCAN files."""
        with tempfile.TemporaryDirectory() as temp_dir:
            self.watcher.start_watching(temp_dir)
            
            # Give the watcher a moment to start
            time.sleep(0.1)
            
            # Create multiple SCAN files
            scan_files = [
                "SCAN-file1.pdf",
                "SCAN-file2.pdf",
                "SCAN-document.txt"
            ]
            
            for filename in scan_files:
                file_path = os.path.join(temp_dir, filename)
                with open(file_path, 'w') as f:
                    f.write("test content")
                time.sleep(0.1)  # Small delay between file creations
            
            # Wait for all file system events to be processed
            time.sleep(0.3)
            
            # Verify all SCAN files triggered callbacks
            assert self.callback_mock.call_count == len(scan_files)
            
            # Verify the correct filenames were called (normalize paths)
            called_filenames = [os.path.basename(call[0][0]) for call in self.callback_mock.call_args_list]
            for expected_filename in scan_files:
                assert expected_filename in called_filenames