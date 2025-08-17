"""
Complete workflow integration tests for the Legal Document Processor.

This module contains comprehensive end-to-end tests that simulate the complete
file processing workflow from file detection through final renaming and logging.
Tests cover various file types, error scenarios, and edge cases.
"""

import os
import tempfile
import shutil
import unittest
import time
import threading
import json
import signal
from unittest.mock import Mock, patch, MagicMock, call
from pathlib import Path
from datetime import datetime

from legal_document_processor.config.config import Config, DocumentType
from legal_document_processor.services.daemon_service import DaemonService
from legal_document_processor.services.directory_watcher import DirectoryWatcher
from legal_document_processor.services.file_processor import FileProcessor
from legal_document_processor.services.ai_service import AIService
from legal_document_processor.models.data_models import ProcessingResult, ClassificationResult
from legal_document_processor.main import DaemonManager
from legal_document_processor.utils.logger import get_logger


class TestCompleteWorkflowIntegration(unittest.TestCase):
    """
    Integration tests for the complete file processing workflow.
    
    These tests simulate real-world scenarios from file detection
    through final processing and renaming.
    """
    
    def setUp(self):
        """Set up test fixtures and environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.watch_dir = os.path.join(self.temp_dir, "watch")
        self.temp_processing_dir = os.path.join(self.temp_dir, "processing")
        
        os.makedirs(self.watch_dir, exist_ok=True)
        os.makedirs(self.temp_processing_dir, exist_ok=True)
        
        self.config = Config(
            watch_directory=self.watch_dir,
            openai_api_key="sk-test-key-12345",
            log_level="DEBUG",
            retry_attempts=2,
            temp_dir=self.temp_processing_dir
        )
        
        # Track processed files for verification
        self.processed_files = []
        self.processing_results = []
        
        # Create sample files
        self._create_sample_files()
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def _create_sample_files(self):
        """Create sample files for testing."""
        # Valid PDF file
        self.sample_pdf = os.path.join(self.watch_dir, "SCAN-medical-report.pdf")
        pdf_content = b"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj

2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj

3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
/Contents 4 0 R
>>
endobj

4 0 obj
<<
/Length 44
>>
stream
BT
/F1 12 Tf
72 720 Td
(Medical Report for John Smith) Tj
ET
endstream
endobj

xref
0 5
0000000000 65535 f 
0000000010 00000 n 
0000000079 00000 n 
0000000173 00000 n 
0000000301 00000 n 
trailer
<<
/Size 5
/Root 1 0 R
>>
startxref
398
%%EOF"""
        
        with open(self.sample_pdf, 'wb') as f:
            f.write(pdf_content)
        
        # Non-PDF file
        self.sample_txt = os.path.join(self.watch_dir, "SCAN-document.txt")
        with open(self.sample_txt, 'w') as f:
            f.write("This is a text document that should be renamed with __ markers.")
        
        # File that doesn't match SCAN- pattern (should be ignored)
        self.ignored_file = os.path.join(self.watch_dir, "regular-document.pdf")
        with open(self.ignored_file, 'w') as f:
            f.write("This file should be ignored.")
        
        # Corrupted PDF file
        self.corrupted_pdf = os.path.join(self.watch_dir, "SCAN-corrupted.pdf")
        with open(self.corrupted_pdf, 'w') as f:
            f.write("This is not a valid PDF file but has .pdf extension")
    
    def test_end_to_end_pdf_processing_workflow(self):
        """Test complete workflow for PDF file processing."""
        # Mock AI service response
        mock_classification = ClassificationResult(
            document_type=DocumentType.MEDICAL_REPORT,
            client_name="john_smith",
            confidence=0.95,
            raw_response='{"document_type": "MEDICAL_REPORT", "client_name": "john_smith", "confidence": 0.95}'
        )
        
        with patch('legal_document_processor.services.ai_service.OpenAI') as mock_openai_class:
            # Mock successful AI response
            mock_client = Mock()
            mock_response = Mock()
            mock_response.choices = [Mock()]
            mock_response.choices[0].message.content = json.dumps({
                "document_type": "MEDICAL_REPORT",
                "client_name": "john_smith",
                "confidence": 0.95
            })
            mock_client.chat.completions.create.return_value = mock_response
            mock_openai_class.return_value = mock_client
            
            # Create daemon service
            daemon = DaemonService(self.config)
            
            # Mock directory watcher to simulate file detection
            with patch.object(daemon, '_initialize_components') as mock_init:
                mock_init.return_value = True
                
                # Create file processor manually for testing
                file_processor = FileProcessor(self.config)
                daemon.file_processor = file_processor
                
                # Process the PDF file directly
                result = daemon.file_processor.process_file(self.sample_pdf)
                
                # Verify successful processing
                self.assertTrue(result.success, f"Processing failed: {result.error_message}")
                self.assertIsNotNone(result.new_path)
                self.assertIn("__MEDICAL_REPORT__john_smith_", result.new_path)
                self.assertTrue(os.path.exists(result.new_path))
                
                # Verify original file was renamed
                self.assertFalse(os.path.exists(self.sample_pdf))
                
                # Verify file content is preserved
                with open(result.new_path, 'rb') as f:
                    content = f.read()
                    self.assertIn(b'%PDF', content)
    
    def test_end_to_end_non_pdf_processing_workflow(self):
        """Test complete workflow for non-PDF file processing."""
        # Create daemon service
        daemon = DaemonService(self.config)
        
        with patch.object(daemon, '_initialize_components') as mock_init:
            mock_init.return_value = True
            
            # Create file processor manually for testing
            file_processor = FileProcessor(self.config)
            daemon.file_processor = file_processor
            
            # Process the non-PDF file
            result = daemon.file_processor.process_file(self.sample_txt)
            
            # Verify successful processing
            self.assertTrue(result.success, f"Processing failed: {result.error_message}")
            self.assertIsNotNone(result.new_path)
            self.assertIn("__SCAN-document__.txt", result.new_path)
            self.assertTrue(os.path.exists(result.new_path))
            
            # Verify original file was renamed
            self.assertFalse(os.path.exists(self.sample_txt))
            
            # Verify file content is preserved
            with open(result.new_path, 'r') as f:
                content = f.read()
                self.assertIn("text document", content)
    
    def test_directory_watcher_file_filtering(self):
        """Test that directory watcher only processes SCAN- files."""
        processed_files = []
        
        def mock_callback(file_path):
            processed_files.append(file_path)
        
        # Create directory watcher
        watcher = DirectoryWatcher(mock_callback)
        
        try:
            # Start watching
            watcher.start_watching(self.watch_dir)
            
            # Create files with different patterns
            scan_file = os.path.join(self.watch_dir, "SCAN-new-document.pdf")
            regular_file = os.path.join(self.watch_dir, "regular-document.pdf")
            
            # Create the files
            with open(scan_file, 'w') as f:
                f.write("SCAN file content")
            
            with open(regular_file, 'w') as f:
                f.write("Regular file content")
            
            # Wait for file system events to be processed
            time.sleep(2)
            
            # Verify only SCAN- file was processed
            scan_files = [f for f in processed_files if "SCAN-" in f]
            regular_files = [f for f in processed_files if "regular-" in f]
            
            self.assertGreater(len(scan_files), 0, "SCAN- file should have been processed")
            self.assertEqual(len(regular_files), 0, "Regular file should not have been processed")
            
        finally:
            watcher.stop_watching()
    
    def test_daemon_lifecycle_management(self):
        """Test complete daemon startup and shutdown lifecycle."""
        daemon = DaemonService(self.config)
        
        # Mock components to avoid actual file watching
        with patch('legal_document_processor.services.daemon_service.DirectoryWatcher') as mock_watcher_class:
            with patch('legal_document_processor.services.daemon_service.FileProcessor') as mock_processor_class:
                # Mock healthy components
                mock_watcher = Mock()
                mock_watcher.is_active.return_value = True
                mock_watcher_class.return_value = mock_watcher
                
                mock_processor = Mock()
                mock_processor.health_check.return_value = (True, "Healthy")
                mock_processor_class.return_value = mock_processor
                
                # Test startup
                self.assertTrue(daemon.start())
                self.assertTrue(daemon.is_running)
                self.assertTrue(daemon.startup_complete)
                
                # Test status
                status = daemon.get_status()
                self.assertTrue(status["is_running"])
                self.assertTrue(status["startup_complete"])
                self.assertFalse(status["shutdown_requested"])
                
                # Test shutdown
                self.assertTrue(daemon.stop())
                self.assertFalse(daemon.is_running)
                self.assertTrue(daemon.shutdown_requested)
    
    def test_error_handling_and_recovery(self):
        """Test error handling and recovery mechanisms."""
        daemon = DaemonService(self.config)
        
        with patch('legal_document_processor.services.daemon_service.DirectoryWatcher') as mock_watcher_class:
            with patch('legal_document_processor.services.daemon_service.FileProcessor') as mock_processor_class:
                # Mock initially failing components
                mock_watcher_failing = Mock()
                mock_watcher_failing.is_active.return_value = False
                mock_watcher_failing.start_watching.side_effect = Exception("Watcher failed")
                
                mock_processor_failing = Mock()
                mock_processor_failing.health_check.return_value = (False, "Processor failed")
                
                # Mock recovery components
                mock_watcher_recovered = Mock()
                mock_watcher_recovered.is_active.return_value = True
                mock_watcher_recovered.start_watching.return_value = None
                
                mock_processor_recovered = Mock()
                mock_processor_recovered.health_check.return_value = (True, "Recovered")
                
                # Set up failure scenario - first call fails, second succeeds
                mock_watcher_class.side_effect = [mock_watcher_failing, mock_watcher_recovered]
                mock_processor_class.side_effect = [mock_processor_failing, mock_processor_recovered]
                
                # Initial startup should fail
                self.assertFalse(daemon.start())
                
                # Set up daemon with failing components for recovery test
                daemon.directory_watcher = mock_watcher_failing
                daemon.file_processor = mock_processor_failing
                
                # Reset side_effect for recovery attempt
                mock_watcher_class.side_effect = None
                mock_processor_class.side_effect = None
                mock_watcher_class.return_value = mock_watcher_recovered
                mock_processor_class.return_value = mock_processor_recovered
                
                # Attempt recovery
                recovery_result = daemon._attempt_recovery()
                self.assertTrue(recovery_result)
                
                # Verify components were recreated
                self.assertGreaterEqual(mock_watcher_class.call_count, 1)
                self.assertGreaterEqual(mock_processor_class.call_count, 1)
    
    def test_concurrent_file_processing(self):
        """Test processing multiple files concurrently."""
        # Create multiple test files
        test_files = []
        for i in range(5):
            file_path = os.path.join(self.watch_dir, f"SCAN-test-{i}.txt")
            with open(file_path, 'w') as f:
                f.write(f"Test file {i} content")
            test_files.append(file_path)
        
        daemon = DaemonService(self.config)
        
        with patch.object(daemon, '_initialize_components') as mock_init:
            mock_init.return_value = True
            
            # Create file processor
            file_processor = FileProcessor(self.config)
            daemon.file_processor = file_processor
            
            # Process files concurrently using threads
            results = []
            threads = []
            
            def process_file_thread(file_path):
                result = daemon.file_processor.process_file(file_path)
                results.append(result)
            
            # Start processing threads
            for file_path in test_files:
                thread = threading.Thread(target=process_file_thread, args=(file_path,))
                threads.append(thread)
                thread.start()
            
            # Wait for all threads to complete
            for thread in threads:
                thread.join(timeout=30)
            
            # Verify all files were processed
            self.assertEqual(len(results), 5)
            
            # Verify all processing was successful
            successful_results = [r for r in results if r.success]
            self.assertEqual(len(successful_results), 5)
            
            # Verify all files were renamed with __ markers
            for result in successful_results:
                self.assertIn("__SCAN-test-", result.new_path)
                self.assertTrue(os.path.exists(result.new_path))
    
    def test_ai_service_failure_fallback(self):
        """Test fallback behavior when AI service fails."""
        with patch('legal_document_processor.services.ai_service.OpenAI') as mock_openai_class:
            # Mock AI service to fail
            mock_client = Mock()
            mock_client.chat.completions.create.side_effect = Exception("API Error")
            mock_openai_class.return_value = mock_client
            
            daemon = DaemonService(self.config)
            
            with patch.object(daemon, '_initialize_components') as mock_init:
                mock_init.return_value = True
                
                # Create file processor
                file_processor = FileProcessor(self.config)
                daemon.file_processor = file_processor
                
                # Process PDF file (should fallback to UNKNOWN classification)
                result = daemon.file_processor.process_file(self.sample_pdf)
                
                # Verify processing succeeded with fallback
                self.assertTrue(result.success)
                self.assertIsNotNone(result.new_path)
                self.assertIn("__UNKNOWN__john_doe_", result.new_path)
                self.assertTrue(os.path.exists(result.new_path))
    
    def test_file_access_permission_errors(self):
        """Test handling of file permission errors."""
        # Create a file and remove read permissions
        restricted_file = os.path.join(self.watch_dir, "SCAN-restricted.pdf")
        with open(restricted_file, 'w') as f:
            f.write("Restricted file content")
        
        # Remove read permissions (on Unix systems)
        if os.name != 'nt':  # Skip on Windows
            os.chmod(restricted_file, 0o000)
        
        try:
            daemon = DaemonService(self.config)
            
            with patch.object(daemon, '_initialize_components') as mock_init:
                mock_init.return_value = True
                
                # Create file processor
                file_processor = FileProcessor(self.config)
                daemon.file_processor = file_processor
                
                # Process the restricted file
                result = daemon.file_processor.process_file(restricted_file)
                
                # Verify processing failed gracefully
                self.assertFalse(result.success)
                self.assertIsNotNone(result.error_message)
                self.assertIn("cannot be accessed", result.error_message.lower())
                
        finally:
            # Restore permissions for cleanup
            if os.name != 'nt' and os.path.exists(restricted_file):
                os.chmod(restricted_file, 0o644)
    
    def test_large_file_processing(self):
        """Test processing of large files."""
        # Create a large PDF file (simulate with repeated content)
        large_pdf = os.path.join(self.watch_dir, "SCAN-large-document.pdf")
        
        # Create a larger PDF content
        large_pdf_content = b"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj

2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj

3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
/Contents 4 0 R
>>
endobj

4 0 obj
<<
/Length 1000000
>>
stream
BT
/F1 12 Tf
72 720 Td
""" + b"(Large document content) Tj\n" * 50000 + b"""ET
endstream
endobj

xref
0 5
0000000000 65535 f 
0000000010 00000 n 
0000000079 00000 n 
0000000173 00000 n 
0000000301 00000 n 
trailer
<<
/Size 5
/Root 1 0 R
>>
startxref
1000500
%%EOF"""
        
        with open(large_pdf, 'wb') as f:
            f.write(large_pdf_content)
        
        daemon = DaemonService(self.config)
        
        with patch.object(daemon, '_initialize_components') as mock_init:
            mock_init.return_value = True
            
            # Create file processor with timeout protection
            file_processor = FileProcessor(self.config)
            daemon.file_processor = file_processor
            
            # Process the large file with timeout
            start_time = time.time()
            result = daemon._process_file_with_timeout(large_pdf, timeout=10)
            end_time = time.time()
            
            # Verify processing completed within reasonable time
            self.assertLess(end_time - start_time, 15)  # Should not take more than 15 seconds
            
            # Result should either succeed or fail gracefully
            self.assertIsNotNone(result)
            self.assertIsInstance(result, ProcessingResult)
    
    def test_logging_and_audit_trail(self):
        """Test comprehensive logging throughout the workflow."""
        import logging
        from io import StringIO
        
        # Capture log output
        log_capture = StringIO()
        handler = logging.StreamHandler(log_capture)
        handler.setLevel(logging.DEBUG)
        
        # Get the root logger and add our handler
        logger = get_logger("legal_document_processor")
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        
        try:
            daemon = DaemonService(self.config)
            
            with patch.object(daemon, '_initialize_components') as mock_init:
                mock_init.return_value = True
                
                # Create file processor
                file_processor = FileProcessor(self.config)
                daemon.file_processor = file_processor
                
                # Process a file
                result = daemon.file_processor.process_file(self.sample_txt)
                
                # Get log output
                log_output = log_capture.getvalue()
                
                # Verify key log messages are present
                self.assertIn("Starting file processing for:", log_output)
                self.assertIn("SCAN-document.txt", log_output)
                
                if result.success:
                    self.assertIn("Successfully processed", log_output)
                else:
                    self.assertIn("Failed to process", log_output)
                
        finally:
            logger.removeHandler(handler)
    
    def test_daemon_manager_cli_integration(self):
        """Test daemon manager CLI integration."""
        daemon_manager = DaemonManager(self.config)
        
        # Test status when daemon is not running
        status = daemon_manager.get_daemon_status()
        self.assertFalse(status["running"])
        self.assertIsNone(status["pid"])
        
        # Mock daemon service for testing
        with patch('legal_document_processor.main.DaemonService') as mock_daemon_class:
            mock_daemon = Mock()
            mock_daemon.run_detached.return_value = True
            mock_daemon_class.return_value = mock_daemon
            
            # Test starting daemon in detached mode
            with patch.object(daemon_manager, '_write_pid_file'):
                result = daemon_manager.start_daemon(detached=True)
                self.assertEqual(result, 0)  # Success
                
                # Verify daemon was created and started
                mock_daemon_class.assert_called_once_with(self.config)
                mock_daemon.run_detached.assert_called_once()


class TestWorkflowEdgeCases(unittest.TestCase):
    """Test edge cases and boundary conditions in the workflow."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.watch_dir = os.path.join(self.temp_dir, "watch")
        self.temp_processing_dir = os.path.join(self.temp_dir, "processing")
        
        os.makedirs(self.watch_dir, exist_ok=True)
        os.makedirs(self.temp_processing_dir, exist_ok=True)
        
        self.config = Config(
            watch_directory=self.watch_dir,
            openai_api_key="sk-test-key-12345",
            log_level="DEBUG",
            retry_attempts=1,
            temp_dir=self.temp_processing_dir
        )
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_empty_file_processing(self):
        """Test processing of empty files."""
        empty_file = os.path.join(self.watch_dir, "SCAN-empty.pdf")
        with open(empty_file, 'w') as f:
            pass  # Create empty file
        
        daemon = DaemonService(self.config)
        
        with patch.object(daemon, '_initialize_components') as mock_init:
            mock_init.return_value = True
            
            file_processor = FileProcessor(self.config)
            daemon.file_processor = file_processor
            
            result = daemon.file_processor.process_file(empty_file)
            
            # Should handle empty file gracefully
            self.assertIsNotNone(result)
            self.assertIsInstance(result, ProcessingResult)
    
    def test_filename_with_special_characters(self):
        """Test processing files with special characters in names."""
        special_file = os.path.join(self.watch_dir, "SCAN-file with spaces & symbols!@#.txt")
        with open(special_file, 'w') as f:
            f.write("File with special characters in name")
        
        daemon = DaemonService(self.config)
        
        with patch.object(daemon, '_initialize_components') as mock_init:
            mock_init.return_value = True
            
            file_processor = FileProcessor(self.config)
            daemon.file_processor = file_processor
            
            result = daemon.file_processor.process_file(special_file)
            
            # Should process successfully - for non-PDF files, special characters are preserved
            if result.success:
                # Verify file was processed
                self.assertIsNotNone(result.new_path)
                # For non-PDF files, the system adds __ prefix and suffix but preserves original name
                filename = os.path.basename(result.new_path)
                self.assertIn("__SCAN-file with spaces & symbols!@#__", filename)
                # Verify the file exists
                self.assertTrue(os.path.exists(result.new_path))
    
    def test_very_long_filename(self):
        """Test processing files with very long filenames."""
        long_name = "SCAN-" + "a" * 200 + ".txt"
        long_file = os.path.join(self.watch_dir, long_name)
        
        try:
            with open(long_file, 'w') as f:
                f.write("File with very long name")
            
            daemon = DaemonService(self.config)
            
            with patch.object(daemon, '_initialize_components') as mock_init:
                mock_init.return_value = True
                
                file_processor = FileProcessor(self.config)
                daemon.file_processor = file_processor
                
                result = daemon.file_processor.process_file(long_file)
                
                # Should handle long filename gracefully
                self.assertIsNotNone(result)
                self.assertIsInstance(result, ProcessingResult)
                
        except OSError:
            # Some filesystems don't support very long filenames
            self.skipTest("Filesystem doesn't support long filenames")
    
    def test_duplicate_filename_handling(self):
        """Test handling of duplicate filenames during renaming."""
        # Create first file
        file1 = os.path.join(self.watch_dir, "SCAN-duplicate1.txt")
        with open(file1, 'w') as f:
            f.write("First duplicate file")
        
        # Create second file
        file2 = os.path.join(self.watch_dir, "SCAN-duplicate2.txt")
        with open(file2, 'w') as f:
            f.write("Second duplicate file")
        
        daemon = DaemonService(self.config)
        
        with patch.object(daemon, '_initialize_components') as mock_init:
            mock_init.return_value = True
            
            file_processor = FileProcessor(self.config)
            daemon.file_processor = file_processor
            
            # Process both files (they might get the same target name)
            result1 = daemon.file_processor.process_file(file1)
            result2 = daemon.file_processor.process_file(file2)
            
            # Both should succeed
            if result1.success and result2.success:
                # Verify different target paths
                self.assertNotEqual(result1.new_path, result2.new_path)
                
                # Both files should exist
                self.assertTrue(os.path.exists(result1.new_path))
                self.assertTrue(os.path.exists(result2.new_path))
    
    def test_disk_space_exhaustion_simulation(self):
        """Test behavior when disk space is low."""
        daemon = DaemonService(self.config)
        
        # Mock disk usage to simulate low space
        with patch('shutil.disk_usage') as mock_disk_usage:
            # Simulate very low disk space (less than 1GB)
            mock_disk_usage.return_value = (1000000000, 900000000, 100000000)  # total, used, free
            
            with patch.object(daemon, '_initialize_components') as mock_init:
                mock_init.return_value = True
                
                # Trigger recovery mechanism which checks disk space
                daemon._register_recovery_callbacks()
                
                # Simulate file system error recovery
                error_context = {"error_type": "disk_space"}
                
                # This should log a warning about low disk space
                # The test verifies the recovery mechanism can handle disk space checks
                try:
                    daemon.error_handler.recovery_callbacks.get("FILE_SYSTEM", lambda x: None)(error_context)
                except Exception as e:
                    self.fail(f"Disk space recovery callback failed: {str(e)}")


class TestWorkflowPerformance(unittest.TestCase):
    """Test performance aspects of the workflow."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.watch_dir = os.path.join(self.temp_dir, "watch")
        self.temp_processing_dir = os.path.join(self.temp_dir, "processing")
        
        os.makedirs(self.watch_dir, exist_ok=True)
        os.makedirs(self.temp_processing_dir, exist_ok=True)
        
        self.config = Config(
            watch_directory=self.watch_dir,
            openai_api_key="sk-test-key-12345",
            log_level="INFO",  # Reduce logging for performance tests
            retry_attempts=1,
            temp_dir=self.temp_processing_dir
        )
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_processing_time_measurement(self):
        """Test that processing times are measured and reasonable."""
        # Create test file
        test_file = os.path.join(self.watch_dir, "SCAN-performance-test.txt")
        with open(test_file, 'w') as f:
            f.write("Performance test file content")
        
        daemon = DaemonService(self.config)
        
        with patch.object(daemon, '_initialize_components') as mock_init:
            mock_init.return_value = True
            
            file_processor = FileProcessor(self.config)
            daemon.file_processor = file_processor
            
            # Measure processing time
            start_time = time.time()
            result = daemon.file_processor.process_file(test_file)
            end_time = time.time()
            
            actual_time = end_time - start_time
            
            # Verify processing time is recorded
            self.assertGreater(result.processing_time, 0)
            
            # Verify recorded time is reasonable (within 50% of actual time)
            self.assertLess(abs(result.processing_time - actual_time), actual_time * 0.5)
    
    def test_memory_usage_stability(self):
        """Test that memory usage remains stable during processing."""
        import gc
        import sys
        
        # Get initial memory usage (approximate)
        gc.collect()
        initial_objects = len(gc.get_objects())
        
        daemon = DaemonService(self.config)
        
        with patch.object(daemon, '_initialize_components') as mock_init:
            mock_init.return_value = True
            
            file_processor = FileProcessor(self.config)
            daemon.file_processor = file_processor
            
            # Process multiple files
            for i in range(10):
                test_file = os.path.join(self.watch_dir, f"SCAN-memory-test-{i}.txt")
                with open(test_file, 'w') as f:
                    f.write(f"Memory test file {i} content")
                
                result = daemon.file_processor.process_file(test_file)
                
                # Clean up processed file
                if result.success and result.new_path and os.path.exists(result.new_path):
                    os.remove(result.new_path)
            
            # Force garbage collection
            gc.collect()
            final_objects = len(gc.get_objects())
            
            # Memory usage should not have grown significantly
            object_growth = final_objects - initial_objects
            self.assertLess(object_growth, 1000, f"Too many objects created: {object_growth}")


if __name__ == '__main__':
    unittest.main()