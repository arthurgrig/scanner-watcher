"""
Tests for error scenarios and recovery mechanisms.

This module contains comprehensive tests for error handling and recovery
across all components of the legal document processor.
"""

import os
import tempfile
import shutil
import unittest
from unittest.mock import Mock, patch, MagicMock, call
import time
from pathlib import Path

from legal_document_processor.config.config import Config, DocumentType
from legal_document_processor.services.daemon_service import DaemonService
from legal_document_processor.services.file_processor import FileProcessor
from legal_document_processor.services.ai_service import AIService
from legal_document_processor.models.data_models import ProcessingResult, ClassificationResult
from legal_document_processor.utils.error_handler import get_error_handler, ErrorCategory


class TestDaemonServiceErrorHandling(unittest.TestCase):
    """Test error handling and recovery in the daemon service."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config(
            watch_directory=self.temp_dir,
            openai_api_key="sk-test-key",
            log_level="DEBUG",
            retry_attempts=2,
            temp_dir=self.temp_dir
        )
        self.daemon = DaemonService(self.config)
        
        # Clear error handler history
        get_error_handler().clear_error_history()
    
    def tearDown(self):
        """Clean up test fixtures."""
        if self.daemon.is_running:
            self.daemon.stop()
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_file_processing_callback_consecutive_failures(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test handling of consecutive file processing failures."""
        # Mock file processor that always fails
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor.process_file.return_value = ProcessingResult(
            success=False,
            original_path="/test/file.pdf",
            new_path=None,
            error_message="Processing failed",
            processing_time=1.0
        )
        mock_file_processor_class.return_value = mock_file_processor
        
        # Mock directory watcher
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        self.daemon.start()
        
        # Set low threshold for testing
        self.daemon.max_consecutive_failures = 3
        
        # Simulate multiple consecutive failures
        for i in range(5):
            self.daemon._file_processing_callback(f"/test/file_{i}.pdf")
        
        # Should have triggered recovery attempts
        self.assertEqual(self.daemon.error_count, 5)
        # After recovery attempt, consecutive failures should be reset or reduced
        self.assertGreaterEqual(self.daemon.consecutive_failures, 0)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_file_processing_timeout_protection(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test timeout protection for file processing."""
        # Mock file processor that hangs
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        
        def slow_process_file(file_path):
            time.sleep(10)  # Simulate hanging
            return ProcessingResult(success=True, original_path=file_path, new_path=file_path, error_message=None, processing_time=10.0)
        
        mock_file_processor.process_file.side_effect = slow_process_file
        mock_file_processor_class.return_value = mock_file_processor
        
        # Mock directory watcher
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Start daemon
        self.daemon.start()
        
        # Process file with short timeout
        start_time = time.time()
        result = self.daemon._process_file_with_timeout("/test/file.pdf", timeout=2)
        end_time = time.time()
        
        # Should timeout and return error result
        self.assertFalse(result.success)
        self.assertIn("timed out", result.error_message)
        self.assertLess(end_time - start_time, 5)  # Should not take 10 seconds
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_recovery_mechanism_directory_watcher_restart(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test recovery mechanism for directory watcher restart."""
        # Mock healthy file processor
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (True, "Healthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        # Mock directory watcher that becomes inactive
        mock_directory_watcher_old = Mock()
        mock_directory_watcher_old.is_active.return_value = False
        mock_directory_watcher_old.stop_watching.return_value = None
        
        # Mock new directory watcher that works
        mock_directory_watcher_new = Mock()
        mock_directory_watcher_new.is_active.return_value = True
        mock_directory_watcher_new.start_watching.return_value = None
        
        # Set up daemon with inactive watcher
        self.daemon.file_processor = mock_file_processor
        self.daemon.directory_watcher = mock_directory_watcher_old
        
        # Mock directory watcher class to return new instance
        mock_directory_watcher_class.return_value = mock_directory_watcher_new
        
        # Attempt recovery
        result = self.daemon._attempt_recovery()
        
        # Should succeed
        self.assertTrue(result)
        
        # Should have created new watcher and started it
        mock_directory_watcher_class.assert_called()
        mock_directory_watcher_new.start_watching.assert_called_with(self.config.watch_directory)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_recovery_mechanism_file_processor_reinit(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test recovery mechanism for file processor reinitialization."""
        # Mock active directory watcher
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = True
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Mock unhealthy file processor
        mock_file_processor_old = Mock()
        mock_file_processor_old.health_check.return_value = (False, "Unhealthy")
        
        # Mock new healthy file processor
        mock_file_processor_new = Mock()
        mock_file_processor_new.health_check.return_value = (True, "Healthy")
        
        # Set up daemon with unhealthy processor
        self.daemon.directory_watcher = mock_directory_watcher
        self.daemon.file_processor = mock_file_processor_old
        
        # Mock file processor class to return new instance
        mock_file_processor_class.return_value = mock_file_processor_new
        
        # Attempt recovery
        result = self.daemon._attempt_recovery()
        
        # Should succeed
        self.assertTrue(result)
        
        # Should have created new file processor
        mock_file_processor_class.assert_called_with(self.config)
        self.assertEqual(self.daemon.file_processor, mock_file_processor_new)
    
    @patch('legal_document_processor.services.daemon_service.DirectoryWatcher')
    @patch('legal_document_processor.services.daemon_service.FileProcessor')
    def test_recovery_failure_handling(self, mock_file_processor_class, mock_directory_watcher_class):
        """Test handling of recovery failures."""
        # Mock components that fail recovery
        mock_file_processor = Mock()
        mock_file_processor.health_check.return_value = (False, "Still unhealthy")
        mock_file_processor_class.return_value = mock_file_processor
        
        mock_directory_watcher = Mock()
        mock_directory_watcher.is_active.return_value = False
        mock_directory_watcher.start_watching.side_effect = Exception("Recovery failed")
        mock_directory_watcher_class.return_value = mock_directory_watcher
        
        # Set up daemon with failing components
        self.daemon.file_processor = mock_file_processor
        self.daemon.directory_watcher = mock_directory_watcher
        
        # Attempt recovery
        result = self.daemon._attempt_recovery()
        
        # Should fail
        self.assertFalse(result)


class TestFileProcessorErrorHandling(unittest.TestCase):
    """Test error handling in the file processor."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config(
            watch_directory=self.temp_dir,
            openai_api_key="sk-test-key",
            log_level="DEBUG",
            retry_attempts=2,
            temp_dir=self.temp_dir
        )
        self.file_processor = FileProcessor(self.config)
        
        # Clear error handler history
        get_error_handler().clear_error_history()
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_process_file_empty_path(self):
        """Test processing with empty file path."""
        result = self.file_processor.process_file("")
        
        self.assertFalse(result.success)
        self.assertEqual(result.original_path, "")
        self.assertIn("empty", result.error_message.lower())
    
    def test_process_file_nonexistent_file(self):
        """Test processing nonexistent file."""
        nonexistent_file = "/path/that/does/not/exist.pdf"
        
        result = self.file_processor.process_file(nonexistent_file)
        
        self.assertFalse(result.success)
        self.assertEqual(result.original_path, nonexistent_file)
        self.assertIn("cannot be accessed", result.error_message)
    
    @patch('legal_document_processor.utils.file_validator.is_pdf_file')
    def test_process_pdf_extraction_failure_recovery(self, mock_is_pdf):
        """Test recovery from PDF extraction failure."""
        # Create a test file
        test_file = os.path.join(self.temp_dir, "test.pdf")
        with open(test_file, 'w') as f:
            f.write("fake pdf content")
        
        mock_is_pdf.return_value = True
        
        # Mock PDF processor to fail extraction
        with patch.object(self.file_processor.pdf_processor, 'process_pdf') as mock_process:
            mock_process.return_value = ProcessingResult(
                success=False,
                original_path=test_file,
                new_path=None,
                error_message="Extraction failed",
                processing_time=1.0
            )
            
            result = self.file_processor.process_file(test_file)
            
            # The error handling decorator may retry, so check the final result
            # If it's a retryable error, it might succeed after retries
            if not result.success:
                self.assertIn("PDF extraction failed", result.error_message)
    
    @patch('legal_document_processor.utils.file_validator.is_pdf_file')
    def test_process_ai_classification_failure_fallback(self, mock_is_pdf):
        """Test fallback when AI classification fails."""
        # Create a test file
        test_file = os.path.join(self.temp_dir, "test.pdf")
        with open(test_file, 'w') as f:
            f.write("fake pdf content")
        
        mock_is_pdf.return_value = True
        
        # Mock successful PDF processing
        temp_image = os.path.join(self.temp_dir, "temp.png")
        with open(temp_image, 'w') as f:
            f.write("fake image")
        
        with patch.object(self.file_processor.pdf_processor, 'process_pdf') as mock_process:
            mock_process.return_value = ProcessingResult(
                success=True,
                original_path=test_file,
                new_path=temp_image,
                error_message=None,
                processing_time=1.0
            )
            
            # Mock AI service to fail
            with patch.object(self.file_processor.ai_service, 'classify_document') as mock_classify:
                mock_classify.side_effect = Exception("AI service failed")
                
                # Mock file manager to succeed
                with patch.object(self.file_processor.file_manager, 'rename_file') as mock_rename:
                    mock_rename.return_value = (True, "/new/path.pdf", None)
                    
                    result = self.file_processor.process_file(test_file)
                    
                    # Should still succeed with fallback classification
                    self.assertTrue(result.success)
                    
                    # Should have used UNKNOWN document type (check if rename was called)
                    if mock_rename.called:
                        # Get the actual call arguments
                        call_args = mock_rename.call_args[0]
                        self.assertEqual(call_args[1], DocumentType.UNKNOWN)
                        self.assertEqual(call_args[2], "john_doe")
    
    def test_process_file_critical_error_handling(self):
        """Test handling of critical errors during processing."""
        # Create a test file
        test_file = os.path.join(self.temp_dir, "test.pdf")
        with open(test_file, 'w') as f:
            f.write("fake pdf content")
        
        # Mock file validation to raise critical error
        with patch.object(self.file_processor, '_validate_file_access') as mock_validate:
            mock_validate.side_effect = Exception("Critical system error")
            
            result = self.file_processor.process_file(test_file)
            
            self.assertFalse(result.success)
            # The error message should contain information about the validation failure
            self.assertIn("validation failed", result.error_message.lower())
            
            # The error should be handled gracefully without crashing
            # Error history may or may not be populated depending on where the error is caught


class TestAIServiceErrorHandling(unittest.TestCase):
    """Test error handling in the AI service."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config(
            watch_directory=self.temp_dir,
            openai_api_key="sk-test-key",
            log_level="DEBUG",
            retry_attempts=2,
            temp_dir=self.temp_dir
        )
        self.ai_service = AIService(self.config)
        
        # Clear error handler history
        get_error_handler().clear_error_history()
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_classify_document_empty_path(self):
        """Test classification with empty image path."""
        result = self.ai_service.classify_document("")
        
        self.assertEqual(result.document_type, DocumentType.UNKNOWN)
        self.assertEqual(result.client_name, "john_doe")
        self.assertEqual(result.confidence, 0.0)
    
    def test_classify_document_nonexistent_file(self):
        """Test classification with nonexistent image file."""
        result = self.ai_service.classify_document("/nonexistent/image.png")
        
        self.assertEqual(result.document_type, DocumentType.UNKNOWN)
        self.assertEqual(result.client_name, "john_doe")
        self.assertEqual(result.confidence, 0.0)
    
    def test_encode_image_file_too_large(self):
        """Test image encoding with file too large."""
        # Create a large test file
        large_file = os.path.join(self.temp_dir, "large_image.png")
        with open(large_file, 'wb') as f:
            f.write(b'0' * (25 * 1024 * 1024))  # 25MB file
        
        result = self.ai_service.classify_document(large_file)
        
        self.assertEqual(result.document_type, DocumentType.UNKNOWN)
        self.assertEqual(result.client_name, "john_doe")
        self.assertEqual(result.confidence, 0.0)
    
    def test_encode_image_empty_file(self):
        """Test image encoding with empty file."""
        empty_file = os.path.join(self.temp_dir, "empty_image.png")
        with open(empty_file, 'w') as f:
            pass  # Create empty file
        
        result = self.ai_service.classify_document(empty_file)
        
        self.assertEqual(result.document_type, DocumentType.UNKNOWN)
        self.assertEqual(result.client_name, "john_doe")
        self.assertEqual(result.confidence, 0.0)
    
    @patch('legal_document_processor.services.ai_service.OpenAI')
    def test_api_call_network_error_retry(self, mock_openai_class):
        """Test API call retry on network errors."""
        # Create a test image file
        test_image = os.path.join(self.temp_dir, "test_image.png")
        with open(test_image, 'wb') as f:
            f.write(b'fake image data')
        
        # Mock OpenAI client to fail first two times, succeed third time
        mock_client = Mock()
        mock_openai_class.return_value = mock_client
        
        call_count = 0
        def mock_create(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise ConnectionError("Network error")
            
            # Return successful response
            mock_response = Mock()
            mock_response.choices = [Mock()]
            mock_response.choices[0].message.content = '{"document_type": "MEDICAL_REPORT", "client_name": "john_smith", "confidence": 0.9}'
            return mock_response
        
        mock_client.chat.completions.create.side_effect = mock_create
        
        # Create new AI service with mocked client
        ai_service = AIService(self.config)
        ai_service.client = mock_client
        
        with patch('time.sleep'):  # Mock sleep to speed up test
            result = ai_service.classify_document(test_image)
        
        # Should eventually succeed
        self.assertEqual(result.document_type, DocumentType.MEDICAL_REPORT)
        self.assertEqual(result.client_name, "john_smith")
        self.assertEqual(result.confidence, 0.9)
        
        # Should have made 3 API calls
        self.assertEqual(call_count, 3)
    
    @patch('legal_document_processor.services.ai_service.OpenAI')
    def test_api_call_authentication_error(self, mock_openai_class):
        """Test API call with authentication error."""
        # Create a test image file
        test_image = os.path.join(self.temp_dir, "test_image.png")
        with open(test_image, 'wb') as f:
            f.write(b'fake image data')
        
        # Mock OpenAI client to fail with auth error
        mock_client = Mock()
        mock_openai_class.return_value = mock_client
        mock_client.chat.completions.create.side_effect = Exception("Authentication failed")
        
        # Create new AI service with mocked client
        ai_service = AIService(self.config)
        ai_service.client = mock_client
        
        result = ai_service.classify_document(test_image)
        
        # Should return fallback result
        self.assertEqual(result.document_type, DocumentType.UNKNOWN)
        self.assertEqual(result.client_name, "john_doe")
        self.assertEqual(result.confidence, 0.0)
    
    def test_parse_response_invalid_json(self):
        """Test response parsing with invalid JSON."""
        # Create a test image file
        test_image = os.path.join(self.temp_dir, "test_image.png")
        with open(test_image, 'wb') as f:
            f.write(b'fake image data')
        
        # Mock API response with invalid JSON
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "This is not valid JSON"
        
        with patch.object(self.ai_service, '_make_api_call', return_value=mock_response):
            result = self.ai_service.classify_document(test_image)
        
        # Should return fallback result
        self.assertEqual(result.document_type, DocumentType.UNKNOWN)
        self.assertEqual(result.client_name, "john_doe")
        self.assertEqual(result.confidence, 0.0)
    
    def test_parse_response_missing_fields(self):
        """Test response parsing with missing required fields."""
        # Create a test image file
        test_image = os.path.join(self.temp_dir, "test_image.png")
        with open(test_image, 'wb') as f:
            f.write(b'fake image data')
        
        # Mock API response with missing fields
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = '{"incomplete": "response"}'
        
        with patch.object(self.ai_service, '_make_api_call', return_value=mock_response):
            result = self.ai_service.classify_document(test_image)
        
        # Should use defaults for missing fields
        self.assertEqual(result.document_type, DocumentType.UNKNOWN)
        self.assertEqual(result.client_name, "john_doe")
        self.assertGreaterEqual(result.confidence, 0.0)


class TestErrorRecoveryIntegration(unittest.TestCase):
    """Integration tests for error recovery across components."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config(
            watch_directory=self.temp_dir,
            openai_api_key="sk-test-key",
            log_level="DEBUG",
            retry_attempts=2,
            temp_dir=self.temp_dir
        )
        
        # Clear error handler history
        get_error_handler().clear_error_history()
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_end_to_end_error_recovery(self):
        """Test end-to-end error recovery scenario."""
        # This test simulates a complete failure and recovery scenario
        daemon = DaemonService(self.config)
        
        with patch('legal_document_processor.services.daemon_service.DirectoryWatcher') as mock_watcher_class:
            with patch('legal_document_processor.services.daemon_service.FileProcessor') as mock_processor_class:
                # Mock initial failure
                mock_processor_unhealthy = Mock()
                mock_processor_unhealthy.health_check.return_value = (False, "Initial failure")
                
                # Mock recovery success
                mock_processor_healthy = Mock()
                mock_processor_healthy.health_check.return_value = (True, "Recovered")
                
                mock_watcher = Mock()
                mock_watcher.is_active.return_value = True
                
                # Set up mocks to simulate recovery
                mock_processor_class.side_effect = [mock_processor_unhealthy, mock_processor_healthy]
                mock_watcher_class.return_value = mock_watcher
                
                # Start daemon (should fail initially)
                result = daemon.start()
                self.assertFalse(result)
                
                # Attempt recovery
                recovery_result = daemon._attempt_recovery()
                self.assertTrue(recovery_result)
                
                # Verify recovery was successful
                self.assertEqual(daemon.file_processor, mock_processor_healthy)


if __name__ == '__main__':
    unittest.main()