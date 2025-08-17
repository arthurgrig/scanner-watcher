"""
Tests for the daemon service module.

This module contains comprehensive tests for the DaemonService class,
including lifecycle management, signal handling, and error recovery.
"""

import os
import signal
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch, MagicMock, call
from pathlib import Path

from legal_document_processor.config.config import Config
from legal_document_processor.services.daemon_service import DaemonService
from legal_document_processor.models.data_models import ProcessingResult


class TestDaemonService(unittest.TestCase):
    """Test cases for the DaemonService class."""
    
    def setUp(self):
        """Set up test fixtures."""
        # Create temporary directory for testing
        self.temp_dir = tempfile.mkdtemp()
        
        # Create test configuration
        self.config = Config(
            watch_directory=self.temp_dir,
            openai_api_key="sk-test-key-12345",
            log_level="DEBUG",
            retry_attempts=2,
            temp_dir=os.path.join(self.temp_dir, "temp")
        )
        
        # Create daemon service instance
        self.daemon = DaemonService(self.config)
    
    def tearDown(self):
        """Clean up test fixtures."""
        # Stop daemon if running
        if self.daemon.is_running:
            self.daemon.stop()
        
        # Clean up temporary directory
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_daemon_initialization(self):
        """Test daemon service initialization."""
        # Test initial state
        self.assertFalse(self.daemon.is_running)
        self.assertFalse(self.daemon.shutdown_requested)
        self.assertFalse(self.daemon.startup_complete)
        self.assertIsNone(self.daemon.directory_watcher)
        self.assertIsNone(self.daemon.file_processor)
        self.assertEqual(self.daemon.processed_files_count, 0)
        self.assertEqual(self.daemon.error_count, 0)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_successful_startup(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test successful daemon startup."""
        # Mock file processor
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        # Mock directory watcher
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        result = self.daemon.start()
        
        # Verify startup success
        self.assertTrue(result)
        self.assertTrue(self.daemon.is_running)
        self.assertTrue(self.daemon.startup_complete)
        self.assertIsNotNone(self.daemon.start_time)
        
        # Verify components were initialized
        mock_file_processor_class.assert_called_once_with(self.config)
        mock_directory_watcher_class.assert_called_once()
        
        # Verify directory watcher was started
        mock_directory_watcher.start_watching.assert_called_once_with(self.config.watch_directory)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_startup_failure_file_processor_unhealthy(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test startup failure when file processor is unhealthy."""
        # Mock unhealthy file processor
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (False, "Temp directory not accessible")
        mock_file_processor_class.return_value = mock_file_processor
        
        # Start daemon
        result = self.daemon.start()
        
        # Verify startup failure
        self.assertFalse(result)
        self.assertFalse(self.daemon.is_running)
        self.assertFalse(self.daemon.startup_complete)
        
        # Verify directory watcher was not started
        mock_directory_watcher_class.assert_not_called()
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_startup_failure_directory_watcher(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test startup failure when directory watcher fails to start."""
        # Mock healthy file processor
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        # Mock directory watcher that fails to start
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = False
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        result = self.daemon.start()
        
        # Verify startup failure
        self.assertFalse(result)
        self.assertFalse(self.daemon.is_running)
        self.assertFalse(self.daemon.startup_complete)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_graceful_shutdown(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test graceful daemon shutdown."""
        # Setup mocks for successful startup
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        self.daemon.start()
        
        # Stop daemon
        result = self.daemon.stop()
        
        # Verify shutdown success
        self.assertTrue(result)
        self.assertFalse(self.daemon.is_running)
        self.assertTrue(self.daemon.shutdown_requested)
        
        # Verify directory watcher was stopped (may be called multiple times during cleanup)
        mock_directory_watcher.stop_watching.assert_called()
    
    def test_multiple_shutdown_calls(self):
        """Test that multiple shutdown calls are handled gracefully."""
        # First shutdown call
        result1 = self.daemon.stop()
        self.assertTrue(result1)
        self.assertTrue(self.daemon.shutdown_requested)
        
        # Second shutdown call should also succeed
        result2 = self.daemon.stop()
        self.assertTrue(result2)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_file_processing_callback_success(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test successful file processing callback."""
        # Mock successful file processing
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor.process_file.return_value = ProcessingResult(
            success=True,
            original_path="/test/file.pdf",
            new_path="/test/__MEDICAL_REPORT__john_doe_2024-01-01.pdf",
            error_message=None,
            processing_time=1.5
        )
        mock_file_processor_class.return_value = mock_file_processor
        
        # Setup directory watcher mock
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        self.daemon.start()
        
        # Simulate file processing callback
        test_file_path = "/test/SCAN-document.pdf"
        self.daemon._file_processing_callback(test_file_path)
        
        # Verify file was processed
        mock_file_processor.process_file.assert_called_once_with(test_file_path)
        self.assertEqual(self.daemon.processed_files_count, 1)
        self.assertEqual(self.daemon.error_count, 0)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_file_processing_callback_failure(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test file processing callback with processing failure."""
        # Mock failed file processing
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor.process_file.return_value = ProcessingResult(
            success=False,
            original_path="/test/file.pdf",
            new_path=None,
            error_message="PDF extraction failed",
            processing_time=0.5
        )
        mock_file_processor_class.return_value = mock_file_processor
        
        # Setup directory watcher mock
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        self.daemon.start()
        
        # Simulate file processing callback
        test_file_path = "/test/SCAN-document.pdf"
        self.daemon._file_processing_callback(test_file_path)
        
        # Verify error was counted
        self.assertEqual(self.daemon.processed_files_count, 0)
        self.assertEqual(self.daemon.error_count, 1)
    
    def test_file_processing_callback_no_processor(self):
        """Test file processing callback when file processor is not available."""
        # Simulate callback without initialized file processor
        test_file_path = "/test/SCAN-document.pdf"
        self.daemon._file_processing_callback(test_file_path)
        
        # Verify error was counted
        self.assertEqual(self.daemon.processed_files_count, 0)
        self.assertEqual(self.daemon.error_count, 1)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_file_processing_callback_exception(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test file processing callback with unexpected exception."""
        # Mock file processor that raises exception
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor.process_file.side_effect = Exception("Unexpected error")
        mock_file_processor_class.return_value = mock_file_processor
        
        # Setup directory watcher mock
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        self.daemon.start()
        
        # Simulate file processing callback
        test_file_path = "/test/SCAN-document.pdf"
        self.daemon._file_processing_callback(test_file_path)
        
        # Verify error was counted
        self.assertEqual(self.daemon.processed_files_count, 0)
        self.assertEqual(self.daemon.error_count, 1)
    
    @patch('legal_document_processor.services.daemon_service.signal.signal')
    def test_signal_handler_registration(self, mock_signal):
        """Test that signal handlers are registered correctly."""
        # Create daemon and register signal handlers
        daemon = DaemonService(self.config)
        daemon._register_signal_handlers()
        
        # Verify signal handlers were registered
        expected_calls = [
            call(signal.SIGTERM, unittest.mock.ANY),
            call(signal.SIGINT, unittest.mock.ANY)
        ]
        mock_signal.assert_has_calls(expected_calls, any_order=True)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_get_status(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test daemon status reporting."""
        # Setup mocks
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        self.daemon.start()
        
        # Set some test statistics
        self.daemon.processed_files_count = 5
        self.daemon.error_count = 1
        
        # Get status
        status = self.daemon.get_status()
        
        # Verify status information
        self.assertTrue(status["is_running"])
        self.assertTrue(status["startup_complete"])
        self.assertFalse(status["shutdown_requested"])
        self.assertGreater(status["uptime_seconds"], 0)
        self.assertEqual(status["processed_files_count"], 5)
        self.assertEqual(status["error_count"], 1)
        self.assertEqual(status["watch_directory"], self.config.watch_directory)
        self.assertTrue(status["directory_watcher_active"])
        self.assertTrue(status["file_processor_healthy"])
        self.assertTrue(status["components_initialized"])
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_health_checks_success(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test successful health checks."""
        # Setup healthy mocks
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        self.daemon.start()
        
        # Perform health checks
        result = self.daemon._perform_health_checks()
        
        # Verify health check passed
        self.assertTrue(result)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_health_checks_directory_watcher_inactive(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test health checks when directory watcher is inactive."""
        # Setup mocks with inactive directory watcher
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = False  # Inactive
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon (this will fail, but we'll set up the components manually for testing)
        self.daemon.file_processor = mock_file_processor
        self.daemon.directory_watcher = mock_directory_watcher
        
        # Perform health checks
        result = self.daemon._perform_health_checks()
        
        # Verify health check failed
        self.assertFalse(result)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_health_checks_file_processor_unhealthy(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test health checks when file processor is unhealthy."""
        # Setup mocks with unhealthy file processor
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (False, "Temp directory not accessible")
        mock_file_processor_class.return_value = mock_file_processor
        
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Set up components manually
        self.daemon.file_processor = mock_file_processor
        self.daemon.directory_watcher = mock_directory_watcher
        
        # Perform health checks
        result = self.daemon._perform_health_checks()
        
        # Verify health check failed
        self.assertFalse(result)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_recovery_directory_watcher_restart(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test recovery by restarting directory watcher."""
        # Setup mocks
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        # Create two directory watcher instances for restart scenario
        mock_directory_watcher_old = Mock()
        mock_directory_watcher_old.is_active.return_value = False
        
        mock_directory_watcher_new = Mock()
        mock_directory_watcher_new.is_active.return_value = True
        
        # Mock directory watcher class to return new watcher on second call
        mock_directory_watcher_class.return_value = mock_directory_watcher_new
        
        # Set up daemon with inactive watcher
        self.daemon.file_processor = mock_file_processor
        self.daemon.directory_watcher = mock_directory_watcher_old
        
        # Attempt recovery
        result = self.daemon._attempt_recovery()
        
        # Verify recovery succeeded
        self.assertTrue(result)
        
        # Verify new watcher was created and started
        mock_directory_watcher_class.assert_called()
        mock_directory_watcher_new.start_watching.assert_called_with(self.config.watch_directory)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_recovery_file_processor_reinit(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test recovery by reinitializing file processor."""
        # Setup mocks
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Create two file processor instances
        mock_file_processor_old = Mock()
        mock_file_processor_old.health_check.return_value = (False, "Unhealthy")
        
        mock_file_processor_new = Mock()
        mock_file_processor_new.health_check.return_value = (True, "Healthy")
        
        # Mock file processor class to return new processor on call
        mock_file_processor_class.return_value = mock_file_processor_new
        
        # Set up daemon with unhealthy processor
        self.daemon.file_processor = mock_file_processor_old
        self.daemon.directory_watcher = mock_directory_watcher
        
        # Attempt recovery
        result = self.daemon._attempt_recovery()
        
        # Verify recovery succeeded
        self.assertTrue(result)
        
        # Verify new file processor was created
        mock_file_processor_class.assert_called()
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_recovery_failure(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test recovery failure scenario."""
        # Setup mocks that will fail recovery
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (False, "Still unhealthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = False
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Set up daemon with failing components
        self.daemon.file_processor = mock_file_processor
        self.daemon.directory_watcher = mock_directory_watcher
        
        # Attempt recovery
        result = self.daemon._attempt_recovery()
        
        # Verify recovery failed
        self.assertFalse(result)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    @patch('legal_document_processor.services.daemon_service.signal.signal')
    def test_run_detached_success(self, mock_signal, mock_file_processor_class, mock_directory_watcher_class):
        """Test running daemon in detached mode successfully."""
        # Setup successful mocks
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Mock signal registration to avoid thread issues
        mock_signal.return_value = None
        
        # Run daemon in detached mode
        result = self.daemon.run_detached()
        
        # Verify detached mode started successfully
        self.assertTrue(result)
        self.assertTrue(self.daemon.startup_complete)
        self.assertIsNotNone(self.daemon.main_thread)
        self.assertTrue(self.daemon.main_thread.is_alive())
        
        # Stop daemon
        self.daemon.stop()
        
        # Wait for thread to finish
        self.daemon.main_thread.join(timeout=5.0)
    
    def test_run_detached_already_running(self):
        """Test running daemon in detached mode when already running."""
        # Create a mock thread that appears to be alive
        mock_thread = Mock()
        mock_thread.is_alive.return_value = True
        self.daemon.main_thread = mock_thread
        
        # Try to run detached again
        result = self.daemon.run_detached()
        
        # Verify it returns False (already running)
        self.assertFalse(result)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_cleanup_resources(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test resource cleanup."""
        # Setup mocks
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon to initialize components
        self.daemon.start()
        
        # Verify components are initialized
        self.assertIsNotNone(self.daemon.directory_watcher)
        self.assertIsNotNone(self.daemon.file_processor)
        
        # Cleanup resources
        self.daemon._cleanup_resources()
        
        # Verify components were cleaned up
        self.assertIsNone(self.daemon.directory_watcher)
        self.assertIsNone(self.daemon.file_processor)
        
        # Verify directory watcher was stopped
        mock_directory_watcher.stop_watching.assert_called()


if __name__ == '__main__':
    unittest.main()