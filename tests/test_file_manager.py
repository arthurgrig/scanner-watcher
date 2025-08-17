"""
Unit tests for the FileManager class.

Tests filename generation, sanitization, unique filename handling,
and file renaming operations.
"""

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

from legal_document_processor.config.config import DocumentType
from legal_document_processor.utils.file_manager import FileManager


class TestFileManager(unittest.TestCase):
    """Test cases for the FileManager class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.file_manager = FileManager()
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        """Clean up test fixtures."""
        # Clean up any remaining files in temp directory
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_generate_filename_basic(self):
        """Test basic filename generation."""
        with patch('legal_document_processor.utils.file_manager.datetime') as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = "2024-01-15"
            
            filename = self.file_manager._generate_filename(
                DocumentType.MEDICAL_REPORT, 
                "John Smith"
            )
            
            expected = "__MEDICAL_REPORT__john_smith_2024-01-15.pdf"
            self.assertEqual(filename, expected)
    
    def test_generate_filename_with_special_characters(self):
        """Test filename generation with special characters in client name."""
        with patch('legal_document_processor.utils.file_manager.datetime') as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = "2024-01-15"
            
            filename = self.file_manager._generate_filename(
                DocumentType.INJURY_REPORT, 
                "Mary O'Connor-Smith & Associates"
            )
            
            expected = "__INJURY_REPORT__mary_oconnor-smith_associates_2024-01-15.pdf"
            self.assertEqual(filename, expected)
    
    def test_generate_filename_empty_client_name(self):
        """Test filename generation with empty client name."""
        with patch('legal_document_processor.utils.file_manager.datetime') as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = "2024-01-15"
            
            filename = self.file_manager._generate_filename(
                DocumentType.CLAIM_FORM, 
                ""
            )
            
            expected = "__CLAIM_FORM__john_doe_2024-01-15.pdf"
            self.assertEqual(filename, expected)
    
    def test_generate_filename_whitespace_client_name(self):
        """Test filename generation with whitespace-only client name."""
        with patch('legal_document_processor.utils.file_manager.datetime') as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = "2024-01-15"
            
            filename = self.file_manager._generate_filename(
                DocumentType.DEPOSITION, 
                "   \t\n   "
            )
            
            expected = "__DEPOSITION__john_doe_2024-01-15.pdf"
            self.assertEqual(filename, expected)
    
    def test_sanitize_filename_basic(self):
        """Test basic filename sanitization."""
        result = self.file_manager._sanitize_filename("John Smith")
        self.assertEqual(result, "john_smith")
    
    def test_sanitize_filename_special_characters(self):
        """Test sanitization with various special characters."""
        test_cases = [
            ("Mary O'Connor", "mary_oconnor"),
            ("Smith & Associates", "smith_associates"),
            ("John-Paul Smith", "john-paul_smith"),
            ("Client #123", "client_123"),
            ("Test@Company.com", "testcompanycom"),
            ("Multiple   Spaces", "multiple_spaces"),
            ("___Leading___Trailing___", "leading_trailing"),
        ]
        
        for input_name, expected in test_cases:
            with self.subTest(input_name=input_name):
                result = self.file_manager._sanitize_filename(input_name)
                self.assertEqual(result, expected)
    
    def test_sanitize_filename_long_name(self):
        """Test sanitization with very long names."""
        long_name = "a" * 100
        result = self.file_manager._sanitize_filename(long_name)
        self.assertEqual(len(result), 50)
        self.assertEqual(result, "a" * 50)
    
    def test_sanitize_filename_empty_and_whitespace(self):
        """Test sanitization with empty and whitespace-only strings."""
        test_cases = ["", "   ", "\t\n", None]
        
        for input_name in test_cases:
            with self.subTest(input_name=repr(input_name)):
                if input_name is None:
                    continue  # Skip None case as it would cause TypeError
                result = self.file_manager._sanitize_filename(input_name)
                self.assertEqual(result, "")
    
    def test_ensure_unique_filename_no_conflict(self):
        """Test unique filename generation when no conflict exists."""
        test_file = os.path.join(self.temp_dir, "test.pdf")
        
        result = self.file_manager._ensure_unique_filename(test_file)
        self.assertEqual(result, test_file)
    
    def test_ensure_unique_filename_with_conflict(self):
        """Test unique filename generation when conflicts exist."""
        # Create the original file
        test_file = os.path.join(self.temp_dir, "test.pdf")
        Path(test_file).touch()
        
        # Create first conflict
        conflict_file = os.path.join(self.temp_dir, "test_001.pdf")
        Path(conflict_file).touch()
        
        result = self.file_manager._ensure_unique_filename(test_file)
        expected = os.path.join(self.temp_dir, "test_002.pdf")
        self.assertEqual(result, expected)
    
    def test_ensure_unique_filename_multiple_conflicts(self):
        """Test unique filename generation with multiple conflicts."""
        base_file = os.path.join(self.temp_dir, "document.pdf")
        
        # Create multiple conflicting files
        for i in range(5):
            if i == 0:
                conflict_file = base_file
            else:
                conflict_file = os.path.join(self.temp_dir, f"document_{i:03d}.pdf")
            Path(conflict_file).touch()
        
        result = self.file_manager._ensure_unique_filename(base_file)
        expected = os.path.join(self.temp_dir, "document_005.pdf")
        self.assertEqual(result, expected)
    
    def test_rename_file_success(self):
        """Test successful file renaming."""
        # Create a test file
        original_file = os.path.join(self.temp_dir, "SCAN-test.pdf")
        Path(original_file).touch()
        
        with patch('legal_document_processor.utils.file_manager.datetime') as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = "2024-01-15"
            
            success, new_path, error = self.file_manager.rename_file(
                original_file,
                DocumentType.MEDICAL_REPORT,
                "John Smith"
            )
        
        self.assertTrue(success)
        self.assertIsNone(error)
        self.assertIsNotNone(new_path)
        
        expected_filename = "__MEDICAL_REPORT__john_smith_2024-01-15.pdf"
        self.assertTrue(new_path.endswith(expected_filename))
        self.assertTrue(os.path.exists(new_path))
        self.assertFalse(os.path.exists(original_file))
    
    def test_rename_file_nonexistent_original(self):
        """Test renaming when original file doesn't exist."""
        nonexistent_file = os.path.join(self.temp_dir, "nonexistent.pdf")
        
        success, new_path, error = self.file_manager.rename_file(
            nonexistent_file,
            DocumentType.MEDICAL_REPORT,
            "John Smith"
        )
        
        self.assertFalse(success)
        self.assertIsNone(new_path)
        self.assertIsNotNone(error)
        self.assertIn("does not exist", error)
    
    def test_rename_file_invalid_document_type(self):
        """Test renaming with invalid document type."""
        # Create a test file
        original_file = os.path.join(self.temp_dir, "test.pdf")
        Path(original_file).touch()
        
        success, new_path, error = self.file_manager.rename_file(
            original_file,
            "INVALID_TYPE",  # Not a DocumentType enum
            "John Smith"
        )
        
        self.assertFalse(success)
        self.assertIsNone(new_path)
        self.assertIsNotNone(error)
        self.assertIn("Invalid document type", error)
    
    def test_rename_file_with_duplicate_handling(self):
        """Test renaming when target filename already exists."""
        # Create original file
        original_file = os.path.join(self.temp_dir, "SCAN-test.pdf")
        Path(original_file).touch()
        
        # Create conflicting target file
        with patch('legal_document_processor.utils.file_manager.datetime') as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = "2024-01-15"
            
            conflict_file = os.path.join(self.temp_dir, "__MEDICAL_REPORT__john_smith_2024-01-15.pdf")
            Path(conflict_file).touch()
            
            success, new_path, error = self.file_manager.rename_file(
                original_file,
                DocumentType.MEDICAL_REPORT,
                "John Smith"
            )
        
        self.assertTrue(success)
        self.assertIsNone(error)
        self.assertIsNotNone(new_path)
        
        expected_filename = "__MEDICAL_REPORT__john_smith_2024-01-15_001.pdf"
        self.assertTrue(new_path.endswith(expected_filename))
        self.assertTrue(os.path.exists(new_path))
        self.assertFalse(os.path.exists(original_file))
    
    @patch('legal_document_processor.utils.file_manager.shutil.move')
    def test_rename_file_permission_error(self, mock_move):
        """Test renaming when permission error occurs."""
        # Create a test file
        original_file = os.path.join(self.temp_dir, "test.pdf")
        Path(original_file).touch()
        
        # Mock permission error
        mock_move.side_effect = PermissionError("Permission denied")
        
        success, new_path, error = self.file_manager.rename_file(
            original_file,
            DocumentType.MEDICAL_REPORT,
            "John Smith"
        )
        
        self.assertFalse(success)
        self.assertIsNone(new_path)
        self.assertIsNotNone(error)
        self.assertIn("Permission denied", error)
    
    @patch('legal_document_processor.utils.file_manager.shutil.move')
    def test_rename_file_os_error(self, mock_move):
        """Test renaming when OS error occurs."""
        # Create a test file
        original_file = os.path.join(self.temp_dir, "test.pdf")
        Path(original_file).touch()
        
        # Mock OS error
        mock_move.side_effect = OSError("Disk full")
        
        success, new_path, error = self.file_manager.rename_file(
            original_file,
            DocumentType.MEDICAL_REPORT,
            "John Smith"
        )
        
        self.assertFalse(success)
        self.assertIsNone(new_path)
        self.assertIsNotNone(error)
        self.assertIn("OS error", error)
    
    def test_all_document_types(self):
        """Test filename generation with all document types."""
        with patch('legal_document_processor.utils.file_manager.datetime') as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = "2024-01-15"
            
            for doc_type in DocumentType:
                with self.subTest(doc_type=doc_type):
                    filename = self.file_manager._generate_filename(doc_type, "test_client")
                    expected = f"__{doc_type.value}__test_client_2024-01-15.pdf"
                    self.assertEqual(filename, expected)


if __name__ == '__main__':
    unittest.main()