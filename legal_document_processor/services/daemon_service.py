"""
Daemon service for the Legal Document Processor.

This module provides the main daemon service that manages all components,
handles lifecycle management, signal handling, and resource cleanup.
"""

import os
import signal
import sys
import threading
import time
from typing import Optional, Dict, Any
from pathlib import Path

from ..config.config import Config
from ..services.directory_watcher import DirectoryWatcher
from ..services.file_processor import FileProcessor
from ..models.data_models import ProcessingResult
from ..utils.logger import get_logger
from ..utils.error_handler import (
    get_error_handler, ErrorCategory, ErrorSeverity,
    with_error_handling, handle_critical_error
)


class DaemonService:
    """
    Main daemon service that orchestrates all components.
    
    This class manages the lifecycle of the legal document processor daemon,
    including startup, shutdown, signal handling, and error recovery.
    """
    
    def __init__(self, config: Config):
        """
        Initialize the daemon service with configuration.
        
        Args:
            config: Configuration object containing all settings.
        """
        self.config = config
        self.logger = get_logger(__name__)
        
        # Component instances
        self.directory_watcher: Optional[DirectoryWatcher] = None
        self.file_processor: Optional[FileProcessor] = None
        
        # Daemon state
        self.is_running = False
        self.shutdown_requested = False
        self.startup_complete = False
        
        # Threading
        self.main_thread: Optional[threading.Thread] = None
        self.shutdown_lock = threading.Lock()
        
        # Statistics
        self.start_time: Optional[float] = None
        self.processed_files_count = 0
        self.error_count = 0
        
        # Error handling
        self.error_handler = get_error_handler()
        self.consecutive_failures = 0
        self.max_consecutive_failures = 10
        self.last_health_check = 0
        self.health_check_interval = 30  # seconds
        
        # Register recovery callbacks
        self._register_recovery_callbacks()
        
        self.logger.info("DaemonService initialized")
    
    def start(self) -> bool:
        """
        Start the daemon service and all components.
        
        Returns:
            bool: True if startup was successful, False otherwise.
        """
        try:
            self.logger.info("Starting Legal Document Processor daemon...")
            
            # Register signal handlers
            self._register_signal_handlers()
            
            # Initialize components
            if not self._initialize_components():
                self.logger.error("Failed to initialize components")
                return False
            
            # Start directory watcher
            if not self._start_directory_watcher():
                self.logger.error("Failed to start directory watcher")
                return False
            
            # Mark as running
            self.is_running = True
            self.startup_complete = True
            self.start_time = time.time()
            
            self.logger.info(f"Daemon started successfully. Watching directory: {self.config.watch_directory}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start daemon: {str(e)}")
            self._cleanup_resources()
            return False
    
    def stop(self) -> bool:
        """
        Stop the daemon service gracefully.
        
        Returns:
            bool: True if shutdown was successful, False otherwise.
        """
        with self.shutdown_lock:
            if self.shutdown_requested:
                self.logger.debug("Shutdown already in progress")
                return True
            
            self.shutdown_requested = True
        
        try:
            self.logger.info("Stopping Legal Document Processor daemon...")
            
            # Stop directory watcher
            self._stop_directory_watcher()
            
            # Cleanup resources
            self._cleanup_resources()
            
            # Mark as stopped
            self.is_running = False
            
            # Log final statistics
            self._log_final_statistics()
            
            self.logger.info("Daemon stopped successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Error during daemon shutdown: {str(e)}")
            return False
    
    def run(self) -> None:
        """
        Run the daemon in the current thread.
        
        This method starts the daemon and keeps it running until
        a shutdown is requested or an unrecoverable error occurs.
        """
        if not self.start():
            self.logger.error("Failed to start daemon")
            sys.exit(1)
        
        try:
            # Main daemon loop with enhanced monitoring
            while self.is_running and not self.shutdown_requested:
                time.sleep(1.0)  # Check every second
                
                # Perform periodic health checks
                current_time = time.time()
                if current_time - self.last_health_check > self.health_check_interval:
                    self.last_health_check = current_time
                    
                    if not self._perform_health_checks():
                        self.logger.warning("Health check failed, attempting recovery...")
                        if not self._attempt_recovery():
                            self.logger.error("Recovery failed, will retry on next health check")
                            # Don't shut down immediately, give it another chance
                    else:
                        # Reset consecutive failures on successful health check
                        if self.consecutive_failures > 0:
                            self.logger.info("Health check passed, resetting failure counter")
                            self.consecutive_failures = 0
            
        except KeyboardInterrupt:
            self.logger.info("Received keyboard interrupt")
        except Exception as e:
            self.logger.error(f"Unexpected error in daemon main loop: {str(e)}")
        finally:
            self.stop()
    
    def run_detached(self) -> bool:
        """
        Run the daemon in a separate thread.
        
        Returns:
            bool: True if daemon thread was started successfully, False otherwise.
        """
        if self.main_thread and self.main_thread.is_alive():
            self.logger.warning("Daemon is already running in detached mode")
            return False
        
        try:
            self.main_thread = threading.Thread(target=self.run, daemon=False)
            self.main_thread.start()
            
            # Wait for startup to complete
            timeout = 30.0  # 30 second timeout
            start_wait = time.time()
            
            while not self.startup_complete and (time.time() - start_wait) < timeout:
                time.sleep(0.1)
            
            if not self.startup_complete:
                self.logger.error("Daemon startup timed out")
                return False
            
            self.logger.info("Daemon started in detached mode")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start daemon in detached mode: {str(e)}")
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get the current status of the daemon and its components.
        
        Returns:
            Dict[str, Any]: Status information dictionary.
        """
        uptime = time.time() - self.start_time if self.start_time else 0
        
        return {
            "is_running": self.is_running,
            "startup_complete": self.startup_complete,
            "shutdown_requested": self.shutdown_requested,
            "uptime_seconds": uptime,
            "processed_files_count": self.processed_files_count,
            "error_count": self.error_count,
            "watch_directory": self.config.watch_directory,
            "directory_watcher_active": (
                self.directory_watcher.is_active() 
                if self.directory_watcher else False
            ),
            "file_processor_healthy": self._check_file_processor_health(),
            "components_initialized": self._check_components_initialized()
        }
    
    def _initialize_components(self) -> bool:
        """
        Initialize all daemon components.
        
        Returns:
            bool: True if all components were initialized successfully.
        """
        try:
            self.logger.debug("Initializing file processor...")
            self.file_processor = FileProcessor(self.config)
            
            # Perform health check on file processor
            is_healthy, health_message = self.file_processor.health_check()
            if not is_healthy:
                self.logger.error(f"File processor health check failed: {health_message}")
                return False
            
            self.logger.debug("Initializing directory watcher...")
            self.directory_watcher = DirectoryWatcher(self._file_processing_callback)
            
            self.logger.info("All components initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize components: {str(e)}")
            return False
    
    def _start_directory_watcher(self) -> bool:
        """
        Start the directory watcher component.
        
        Returns:
            bool: True if directory watcher started successfully.
        """
        try:
            if not self.directory_watcher:
                self.logger.error("Directory watcher not initialized")
                return False
            
            self.directory_watcher.start_watching(self.config.watch_directory)
            
            # Verify watcher is active
            if not self.directory_watcher.is_active():
                self.logger.error("Directory watcher failed to start")
                return False
            
            self.logger.info("Directory watcher started successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start directory watcher: {str(e)}")
            return False
    
    def _stop_directory_watcher(self) -> None:
        """Stop the directory watcher component."""
        try:
            if self.directory_watcher and self.directory_watcher.is_active():
                self.directory_watcher.stop_watching()
                self.logger.debug("Directory watcher stopped")
        except Exception as e:
            self.logger.error(f"Error stopping directory watcher: {str(e)}")
    
    def _file_processing_callback(self, file_path: str) -> None:
        """
        Callback function for processing detected files with comprehensive error handling.
        
        Args:
            file_path: Path to the file to process.
        """
        try:
            self.logger.info(f"Processing file: {file_path}")
            
            if not self.file_processor:
                self.logger.error("File processor not available")
                self.error_count += 1
                self.consecutive_failures += 1
                self._check_consecutive_failures()
                return
            
            # Process the file with timeout protection
            result = self._process_file_with_timeout(file_path)
            
            if result.success:
                self.processed_files_count += 1
                self.consecutive_failures = 0  # Reset failure counter on success
                self.logger.info(f"Successfully processed file: {file_path} -> {result.new_path}")
            else:
                self.error_count += 1
                self.consecutive_failures += 1
                self.logger.error(f"Failed to process file {file_path}: {result.error_message}")
                self._check_consecutive_failures()
            
        except Exception as e:
            self.error_count += 1
            self.consecutive_failures += 1
            
            # Handle critical error
            context_data = {"file_path": file_path, "consecutive_failures": self.consecutive_failures}
            handle_critical_error("DaemonService", "file_processing_callback", e, context_data)
            
            self._check_consecutive_failures()
    
    def _process_file_with_timeout(self, file_path: str, timeout: int = 300) -> ProcessingResult:
        """
        Process a file with timeout protection to prevent hanging.
        
        Args:
            file_path: Path to the file to process
            timeout: Timeout in seconds (default: 5 minutes)
            
        Returns:
            ProcessingResult: Processing result
        """
        import threading
        import queue
        
        result_queue = queue.Queue()
        
        def process_worker():
            try:
                result = self.file_processor.process_file(file_path)
                result_queue.put(result)
            except Exception as e:
                error_result = ProcessingResult(
                    success=False,
                    original_path=file_path,
                    new_path=None,
                    error_message=f"Processing thread error: {str(e)}",
                    processing_time=0.0
                )
                result_queue.put(error_result)
        
        # Start processing in a separate thread
        worker_thread = threading.Thread(target=process_worker)
        worker_thread.daemon = True
        worker_thread.start()
        
        # Wait for result with timeout
        try:
            result = result_queue.get(timeout=timeout)
            return result
        except queue.Empty:
            self.logger.error(f"File processing timed out after {timeout} seconds: {file_path}")
            return ProcessingResult(
                success=False,
                original_path=file_path,
                new_path=None,
                error_message=f"Processing timed out after {timeout} seconds",
                processing_time=timeout
            )
    
    def _check_consecutive_failures(self):
        """Check if consecutive failures exceed threshold and trigger recovery."""
        if self.consecutive_failures >= self.max_consecutive_failures:
            self.logger.critical(f"Too many consecutive failures ({self.consecutive_failures}), attempting recovery")
            
            # Attempt recovery
            if self._attempt_recovery():
                self.consecutive_failures = 0
                self.logger.info("Recovery successful, resetting failure counter")
            else:
                self.logger.critical("Recovery failed, daemon may need manual intervention")
                # Consider shutting down if recovery fails repeatedly
                if self.consecutive_failures >= self.max_consecutive_failures * 2:
                    self.logger.critical("Critical failure threshold exceeded, shutting down daemon")
                    self.stop()
    
    def _register_signal_handlers(self) -> None:
        """Register signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            signal_name = signal.Signals(signum).name
            self.logger.info(f"Received signal {signal_name} ({signum})")
            self.stop()
        
        try:
            # Register handlers for SIGTERM and SIGINT
            signal.signal(signal.SIGTERM, signal_handler)
            signal.signal(signal.SIGINT, signal_handler)
            self.logger.debug("Signal handlers registered")
        except ValueError as e:
            # Signal handlers can only be registered in the main thread
            self.logger.warning(f"Could not register signal handlers: {str(e)}")
            # This is not a fatal error for daemon operation
    
    def _perform_health_checks(self) -> bool:
        """
        Perform health checks on all components.
        
        Returns:
            bool: True if all components are healthy.
        """
        try:
            # Check directory watcher
            if not self.directory_watcher or not self.directory_watcher.is_active():
                self.logger.warning("Directory watcher is not active")
                return False
            
            # Check file processor
            if not self._check_file_processor_health():
                self.logger.warning("File processor health check failed")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error during health checks: {str(e)}")
            return False
    
    def _check_file_processor_health(self) -> bool:
        """
        Check the health of the file processor.
        
        Returns:
            bool: True if file processor is healthy.
        """
        try:
            if not self.file_processor:
                return False
            
            is_healthy, _ = self.file_processor.health_check()
            return is_healthy
            
        except Exception as e:
            self.logger.error(f"Error checking file processor health: {str(e)}")
            return False
    
    def _check_components_initialized(self) -> bool:
        """
        Check if all components are properly initialized.
        
        Returns:
            bool: True if all components are initialized.
        """
        return (
            self.directory_watcher is not None and
            self.file_processor is not None
        )
    
    def _attempt_recovery(self) -> bool:
        """
        Attempt to recover from component failures.
        
        Returns:
            bool: True if recovery was successful.
        """
        try:
            self.logger.info("Attempting component recovery...")
            
            # Try to restart directory watcher if it's not active
            if not self.directory_watcher or not self.directory_watcher.is_active():
                self.logger.info("Restarting directory watcher...")
                
                # Stop existing watcher
                if self.directory_watcher and self.directory_watcher.is_active():
                    self.directory_watcher.stop_watching()
                
                # Create new watcher
                self.directory_watcher = DirectoryWatcher(self._file_processing_callback)
                
                # Start watching
                try:
                    self.directory_watcher.start_watching(self.config.watch_directory)
                    
                    # Verify watcher is active
                    if not self.directory_watcher.is_active():
                        self.logger.error("Directory watcher failed to start after restart")
                        return False
                    
                    self.logger.info("Directory watcher restarted successfully")
                except Exception as e:
                    self.logger.error(f"Failed to restart directory watcher: {str(e)}")
                    return False
            
            # Reinitialize file processor if needed
            if not self._check_file_processor_health():
                self.logger.info("Reinitializing file processor...")
                try:
                    self.file_processor = FileProcessor(self.config)
                    
                    is_healthy, health_message = self.file_processor.health_check()
                    if not is_healthy:
                        self.logger.error(f"File processor reinitialization failed: {health_message}")
                        return False
                    
                    self.logger.info("File processor reinitialized successfully")
                except Exception as e:
                    self.logger.error(f"Failed to reinitialize file processor: {str(e)}")
                    return False
            
            self.logger.info("Component recovery successful")
            return True
            
        except Exception as e:
            self.logger.error(f"Recovery attempt failed: {str(e)}")
            return False
    
    def _cleanup_resources(self) -> None:
        """Clean up all resources and components."""
        try:
            self.logger.debug("Cleaning up resources...")
            
            # Stop directory watcher
            if self.directory_watcher:
                if self.directory_watcher.is_active():
                    self.directory_watcher.stop_watching()
                self.directory_watcher = None
            
            # Clean up file processor resources
            if self.file_processor:
                # File processor doesn't have explicit cleanup, but we can null the reference
                self.file_processor = None
            
            self.logger.debug("Resource cleanup completed")
            
        except Exception as e:
            self.logger.error(f"Error during resource cleanup: {str(e)}")
    
    def _log_final_statistics(self) -> None:
        """Log final daemon statistics."""
        try:
            uptime = time.time() - self.start_time if self.start_time else 0
            
            self.logger.info(f"Daemon final statistics:")
            self.logger.info(f"  Uptime: {uptime:.2f} seconds")
            self.logger.info(f"  Files processed: {self.processed_files_count}")
            self.logger.info(f"  Errors encountered: {self.error_count}")
            
            if self.processed_files_count > 0:
                avg_time = uptime / self.processed_files_count
                self.logger.info(f"  Average time per file: {avg_time:.2f} seconds")
            
        except Exception as e:
            self.logger.error(f"Error logging final statistics: {str(e)}")
    
    def _register_recovery_callbacks(self):
        """Register recovery callbacks for different error categories."""
        # File system error recovery
        def file_system_recovery(error_context):
            self.logger.info("Attempting file system error recovery")
            # Check disk space, permissions, etc.
            try:
                import shutil
                disk_usage = shutil.disk_usage(self.config.watch_directory)
                free_gb = disk_usage.free / (1024**3)
                if free_gb < 1.0:  # Less than 1GB free
                    self.logger.warning(f"Low disk space: {free_gb:.2f}GB free")
            except Exception as e:
                self.logger.error(f"Disk space check failed: {str(e)}")
        
        # Network/external service error recovery
        def network_recovery(error_context):
            self.logger.info("Attempting network error recovery")
            # Could implement network connectivity checks, DNS resolution, etc.
            pass
        
        # Resource error recovery
        def resource_recovery(error_context):
            self.logger.info("Attempting resource error recovery")
            # Clean up temporary files, check memory usage, etc.
            try:
                import gc
                gc.collect()  # Force garbage collection
                self.logger.debug("Performed garbage collection")
            except Exception as e:
                self.logger.error(f"Garbage collection failed: {str(e)}")
        
        # Register callbacks
        self.error_handler.register_recovery_callback(ErrorCategory.FILE_SYSTEM, file_system_recovery)
        self.error_handler.register_recovery_callback(ErrorCategory.NETWORK, network_recovery)
        self.error_handler.register_recovery_callback(ErrorCategory.EXTERNAL_SERVICE, network_recovery)
        self.error_handler.register_recovery_callback(ErrorCategory.RESOURCE, resource_recovery)