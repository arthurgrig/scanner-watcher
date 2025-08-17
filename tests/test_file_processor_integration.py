"""
Integration tests for the FileProcessor class.

These tests verify the complete file processing workflow including
PDF validation, extraction, AI classification, and file renaming.
"""

import os
import tempfile
import shutil
import unittest
from unittest.mock import Mock, patch, MagicMock

from legal_document_processor.config.config import Config, DocumentType
from legal_document_processor.services.file_processor import FileProcessor
from legal_document_processor.models.data_models import ProcessingResult, ClassificationResult


class TestFileProcessorIntegration(unittest.TestCase):
    """Integration tests for the complete file processing workflow."""
    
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
        
        # Create sample PDF file
        self.sample_pdf_file = os.path.join(self.temp_dir, "SCAN-test-document.pdf")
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
>>
endobj

xref
0 4
0000000000 65535 f 
0000000010 00000 n 
0000000079 00000 n 
0000000173 00000 n 
trailer
<<
/Size 4
/Root 1 0 R
>>
startxref
301
%%EOF"""
        
        with open(self.sample_pdf_file, 'wb') as f:
            f.write(pdf_content)
        
        # Create sample non-PDF file
        self.sample_non_pdf_file = os.path.join(self.temp_dir, "SCAN-test-document.txt")
        with open(self.sample_non_pdf_file, 'w') as f:
            f.write("This is a test document.")
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir)
    
    def test_process_pdf_file_success(self):
        """Test successful processing of a PDF file."""
        # Mock the AI service to return a classification
        mock_classification = ClassificationResult(
            document_type=DocumentType.MEDICAL_REPORT,
            client_name="john_smith",
            confidence=0.95,
            raw_response='{"document_type": "MEDICAL_REPORT", "client_name": "john_smith"}'
        )
        
        with patch.object(self.file_processor.ai_service, 'classify_document', return_value=mock_classification):
            with patch('legal_document_processor.utils.file_validator.is_pdf_file', return_value=True):
                with patch.object(self.file_processor.pdf_processor, 'process_pdf') as mock_process_pdf:
                    # Mock successful PDF processing
                    temp_image = os.path.join(self.temp_dir, "temp_image.png")
                    with open(temp_image, 'w') as f:
                        f.write("fake image")
                    
                    mock_process_pdf.return_value = ProcessingResult(
                        success=True,
                        original_path=self.sample_pdf_file,
                        new_path=temp_image,
                        error_message=None,
                        processing_time=1.0
                    )
                    
                    # Process the file
                    result = self.file_processor.process_file(self.sample_pdf_file)
                    
                    # Verify the result
                    self.assertTrue(result.success)
                    self.assertEqual(result.original_path, self.sample_pdf_file)
                    self.assertIsNotNone(result.new_path)
                    self.assertIn("__MEDICAL_REPORT__john_smith_", result.new_path)
                    self.assertIsNone(result.error_message)
                    self.assertGreater(result.processing_time, 0)
    
    def test_process_pdf_file_extraction_failure(self):
        """Test PDF processing when extraction fails."""
        with patch('legal_document_processor.utils.file_validator.is_pdf_file', return_value=True):
            with patch.object(self.file_processor.pdf_processor, 'process_pdf') as mock_process_pdf:
                # Mock failed PDF processing
                mock_process_pdf.return_value = ProcessingResult(
                    success=False,
                    original_path=self.sample_pdf_file,
                    new_path=None,
                    error_message="PDF extraction failed",
                    processing_time=0.5
                )
                
                # Process the file
                result = self.file_processor.process_file(self.sample_pdf_file)
                
                # Verify the result
                self.assertFalse(result.success)
                self.assertEqual(result.original_path, self.sample_pdf_file)
                self.assertIsNone(result.new_path)
                self.assertIn("PDF extraction failed", result.error_message)
                self.assertGreater(result.processing_time, 0)
    
    def test_process_non_pdf_file_success(self):
        """Test successful processing of a non-PDF file."""
        with patch('legal_document_processor.utils.file_validator.is_pdf_file', return_value=False):
            with patch.object(self.file_processor.pdf_processor, 'handle_non_pdf') as mock_handle_non_pdf:
                # Mock successful non-PDF handling
                expected_new_path = os.path.join(self.temp_dir, "__SCAN-test-document__.txt")
                mock_handle_non_pdf.return_value = ProcessingResult(
                    success=True,
                    original_path=self.sample_non_pdf_file,
                    new_path=expected_new_path,
                    error_message=None,
                    processing_time=0.1
                )
                
                # Process the file
                result = self.file_processor.process_file(self.sample_non_pdf_file)
                
                # Verify the result
                self.assertTrue(result.success)
                self.assertEqual(result.original_path, self.sample_non_pdf_file)
                self.assertEqual(result.new_path, expected_new_path)
                self.assertIsNone(result.error_message)
                self.assertGreater(result.processing_time, 0)
    
    def test_process_file_access_validation_failure(self):
        """Test processing when file access validation fails."""
        non_existent_file = "/path/that/does/not/exist.pdf"
        
        # Process the non-existent file
        result = self.file_processor.process_file(non_existent_file)
        
        # Verify the result
        self.assertFalse(result.success)
        self.assertEqual(result.original_path, non_existent_file)
        self.assertIsNone(result.new_path)
        self.assertIn("File cannot be accessed or does not exist", result.error_message)
        self.assertGreater(result.processing_time, 0)
    
    def test_get_processing_stats(self):
        """Test getting processing statistics."""
        stats = self.file_processor.get_processing_stats()
        
        self.assertIsInstance(stats, dict)
        self.assertTrue(stats["pdf_processor_available"])
        self.assertTrue(stats["ai_service_available"])
        self.assertTrue(stats["file_manager_available"])
        self.assertIn("temp_directory", stats)
        self.assertIn("retry_attempts", stats)
    
    def test_health_check_success(self):
        """Test successful health check."""
        # Ensure temp directory exists
        os.makedirs(self.temp_dir, exist_ok=True)
        
        is_healthy, message = self.file_processor.health_check()
        
        self.assertTrue(is_healthy)
        self.assertIn("healthy", message.lower())


class TestFileProcessorEdgeCases(unittest.TestCase):
    """Test edge cases and error scenarios for FileProcessor."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config(
            watch_directory=self.temp_dir,
            openai_api_key="sk-test-key",
            log_level="DEBUG",
            retry_attempts=1,
            temp_dir=self.temp_dir
        )
        self.file_processor = FileProcessor(self.config)
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir)
    
    def test_process_empty_file_path(self):
        """Test processing with empty file path."""
        result = self.file_processor.process_file("")
        
        self.assertFalse(result.success)
        self.assertEqual(result.original_path, "")
        self.assertIsNone(result.new_path)
        self.assertIsNotNone(result.error_message)
    
    def test_process_very_large_file_path(self):
        """Test processing with very long file path."""
        # Create a very long file path
        long_path = "/tmp/" + "a" * 1000 + ".pdf"
        
        result = self.file_processor.process_file(long_path)
        
        self.assertFalse(result.success)
        self.assertEqual(result.original_path, long_path)
        self.assertIsNone(result.new_path)
        self.assertIn("File cannot be accessed or does not exist", result.error_message)


if __name__ == '__main__':
    unittest.main()