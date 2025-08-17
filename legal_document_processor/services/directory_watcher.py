"""
Directory watcher service for monitoring file system events.

This module provides functionality to monitor a directory for new files
that match specific patterns (files starting with "SCAN-").
"""

import os
import re
import logging
from typing import Callable, Optional
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent

from ..models.data_models import FileEvent
from ..utils.logger import get_logger


class ScanFileHandler(FileSystemEventHandler):
    """File system event handler that filters for SCAN- prefixed files."""
    
    def __init__(self, callback: Callable[[str], None]):
        """
        Initialize the file handler.
        
        Args:
            callback: Function to call when a matching file is detected
        """
        super().__init__()
        self.callback = callback
        self.logger = get_logger(__name__)
        # Case-sensitive pattern matching for "SCAN-" prefix
        self.scan_pattern = re.compile(r'^SCAN-.*')
    
    def on_created(self, event):
        """
        Handle file creation events.
        
        Args:
            event: FileSystemEvent containing file information
        """
        if isinstance(event, FileCreatedEvent) and not event.is_directory:
            file_path = event.src_path
            filename = os.path.basename(file_path)
            
            # Check if filename matches SCAN- pattern (case-sensitive)
            if self.scan_pattern.match(filename):
                self.logger.info(f"Detected SCAN file: {filename}")
                try:
                    self.callback(file_path)
                except Exception as e:
                    self.logger.error(f"Error processing file {file_path}: {str(e)}")
            else:
                self.logger.debug(f"Ignoring file (doesn't match SCAN- pattern): {filename}")


class DirectoryWatcher:
    """
    Directory watcher that monitors for new files matching specific patterns.
    
    This class uses the watchdog library to monitor a directory for new files
    that start with "SCAN-" and triggers processing callbacks for matching files.
    """
    
    def __init__(self, callback: Callable[[str], None]):
        """
        Initialize the directory watcher.
        
        Args:
            callback: Function to call when a matching file is detected
        """
        self.callback = callback
        self.logger = get_logger(__name__)
        self.observer: Optional[Observer] = None
        self.watch_directory: Optional[str] = None
        self.is_watching = False
    
    def start_watching(self, directory_path: str) -> None:
        """
        Start monitoring the specified directory for new files.
        
        Args:
            directory_path: Path to the directory to monitor
            
        Raises:
            ValueError: If directory path is invalid
            OSError: If directory cannot be accessed
        """
        # Validate directory path
        if not directory_path:
            raise ValueError("Directory path cannot be empty")
        
        directory_path = os.path.abspath(directory_path)
        
        if not os.path.exists(directory_path):
            raise OSError(f"Directory does not exist: {directory_path}")
        
        if not os.path.isdir(directory_path):
            raise OSError(f"Path is not a directory: {directory_path}")
        
        if not os.access(directory_path, os.R_OK):
            raise OSError(f"Directory is not readable: {directory_path}")
        
        # Stop any existing watcher
        if self.is_watching:
            self.stop_watching()
        
        self.watch_directory = directory_path
        self.observer = Observer()
        
        # Create event handler with callback
        event_handler = ScanFileHandler(self.callback)
        
        # Schedule the observer
        self.observer.schedule(event_handler, directory_path, recursive=False)
        
        # Start monitoring
        self.observer.start()
        self.is_watching = True
        
        self.logger.info(f"Started watching directory: {directory_path}")
    
    def stop_watching(self) -> None:
        """
        Stop monitoring the directory and cleanup resources.
        """
        if self.observer and self.is_watching:
            self.observer.stop()
            self.observer.join(timeout=5.0)  # Wait up to 5 seconds for cleanup
            
            self.logger.info(f"Stopped watching directory: {self.watch_directory}")
            
            self.observer = None
            self.is_watching = False
            self.watch_directory = None
    
    def is_active(self) -> bool:
        """
        Check if the watcher is currently active.
        
        Returns:
            bool: True if actively watching, False otherwise
        """
        return self.is_watching and self.observer is not None and self.observer.is_alive()
    
    def get_watch_directory(self) -> Optional[str]:
        """
        Get the currently watched directory path.
        
        Returns:
            Optional[str]: Directory path if watching, None otherwise
        """
        return self.watch_directory if self.is_watching else None