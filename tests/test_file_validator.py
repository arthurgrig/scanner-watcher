"""
Tests for file validation utilities.
"""

import os
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch, mock_open

from legal_document_processor.utils.file_validator import (
    is_pdf_file,
    get_file_type_info,
    is_file_corrupted,
    validate_file_access,
    FileValidationError,
    _check_pdf_magic_bytes,
    _is_pdf_corrupted
)


class TestPDFValidation:
    """Test PDF file validation functionality."""
    
    def test_is_pdf_file_with_valid_pdf(self, tmp_path):
        """Test PDF validation with a valid PDF file."""
        # Create a mock PDF file with proper header
        pdf_file = tmp_path / "test.pdf"
        pdf_content = b'%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\nxref\n0 1\n0000000000 65535 f \ntrailer\n<<\n/Size 1\n/Root 1 0 R\n>>\nstartxref\n9\n%%EOF'
        pdf_file.write_bytes(pdf_content)
        
        with patch('magic.from_file') as mock_magic:
            mock_magic.side_effect = ['application/pdf', 'PDF document, version 1.4']
            
            result = is_pdf_file(str(pdf_file))
            assert result is True
    
    def test_is_pdf_file_with_wrong_extension(self, tmp_path):
        """Test PDF validation with wrong file extension."""
        # Create a file with PDF content but wrong extension
        txt_file = tmp_path / "test.txt"
        pdf_content = b'%PDF-1.4\nsome content\n%%EOF'
        txt_file.write_bytes(pdf_content)
        
        with patch('magic.from_file') as mock_magic:
            mock_magic.side_effect = ['application/pdf', 'PDF document']
            
            result = is_pdf_file(str(txt_file))
            assert result is False  # Should fail due to wrong extension
    
    def test_is_pdf_file_with_wrong_magic_bytes(self, tmp_path):
        """Test PDF validation with correct extension but wrong magic bytes."""
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_text("This is not a PDF file")
        
        with patch('magic.from_file') as mock_magic:
            mock_magic.side_effect = ['text/plain', 'ASCII text']
            
            result = is_pdf_file(str(pdf_file))
            assert result is False
    
    def test_is_pdf_file_nonexistent_file(self):
        """Test PDF validation with non-existent file."""
        with pytest.raises(FileValidationError, match="File does not exist"):
            is_pdf_file("/nonexistent/file.pdf")
    
    def test_is_pdf_file_directory(self, tmp_path):
        """Test PDF validation with a directory instead of file."""
        directory = tmp_path / "test_dir"
        directory.mkdir()
        
        with pytest.raises(FileValidationError, match="Path is not a file"):
            is_pdf_file(str(directory))
    
    def test_check_pdf_magic_bytes_valid_pdf(self, tmp_path):
        """Test magic bytes checking with valid PDF."""
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b'%PDF-1.4\ncontent')
        
        with patch('magic.from_file') as mock_magic:
            mock_magic.side_effect = ['application/pdf', 'PDF document']
            
            result = _check_pdf_magic_bytes(str(pdf_file))
            assert result is True
    
    def test_check_pdf_magic_bytes_invalid_file(self, tmp_path):
        """Test magic bytes checking with non-PDF file."""
        txt_file = tmp_path / "test.txt"
        txt_file.write_text("Not a PDF")
        
        with patch('magic.from_file') as mock_magic:
            mock_magic.side_effect = ['text/plain', 'ASCII text']
            
            result = _check_pdf_magic_bytes(str(txt_file))
            assert result is False
    
    def test_check_pdf_magic_bytes_with_exception(self, tmp_path):
        """Test magic bytes checking when magic library raises exception."""
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b'%PDF-1.4')
        
        with patch('magic.from_file', side_effect=Exception("Magic error")):
            result = _check_pdf_magic_bytes(str(pdf_file))
            assert result is False


class TestFileTypeInfo:
    """Test file type information functionality."""
    
    def test_get_file_type_info_pdf(self, tmp_path):
        """Test getting file type info for PDF."""
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b'%PDF-1.4\ncontent')
        
        with patch('magic.from_file') as mock_magic:
            mock_magic.side_effect = ['application/pdf', 'PDF document, version 1.4']
            
            mime_type, description = get_file_type_info(str(pdf_file))
            assert mime_type == 'application/pdf'
            assert description == 'PDF document, version 1.4'
    
    def test_get_file_type_info_text(self, tmp_path):
        """Test getting file type info for text file."""
        txt_file = tmp_path / "test.txt"
        txt_file.write_text("Hello world")
        
        with patch('magic.from_file') as mock_magic:
            mock_magic.side_effect = ['text/plain', 'ASCII text']
            
            mime_type, description = get_file_type_info(str(txt_file))
            assert mime_type == 'text/plain'
            assert description == 'ASCII text'
    
    def test_get_file_type_info_nonexistent_file(self):
        """Test getting file type info for non-existent file."""
        with pytest.raises(FileValidationError, match="File does not exist"):
            get_file_type_info("/nonexistent/file.txt")
    
    def test_get_file_type_info_with_exception(self, tmp_path):
        """Test getting file type info when magic raises exception."""
        txt_file = tmp_path / "test.txt"
        txt_file.write_text("content")
        
        with patch('magic.from_file', side_effect=Exception("Magic error")):
            with pytest.raises(FileValidationError, match="Error getting file type info"):
                get_file_type_info(str(txt_file))


class TestFileCorruption:
    """Test file corruption detection."""
    
    def test_is_file_corrupted_normal_file(self, tmp_path):
        """Test corruption check with normal file."""
        normal_file = tmp_path / "normal.txt"
        normal_file.write_text("This is a normal file with content")
        
        result = is_file_corrupted(str(normal_file))
        assert result is False
    
    def test_is_file_corrupted_empty_file(self, tmp_path):
        """Test corruption check with empty file."""
        empty_file = tmp_path / "empty.txt"
        empty_file.touch()  # Creates empty file
        
        result = is_file_corrupted(str(empty_file))
        assert result is True
    
    def test_is_file_corrupted_nonexistent_file(self):
        """Test corruption check with non-existent file."""
        result = is_file_corrupted("/nonexistent/file.txt")
        assert result is True
    
    def test_is_file_corrupted_directory(self, tmp_path):
        """Test corruption check with directory."""
        directory = tmp_path / "test_dir"
        directory.mkdir()
        
        result = is_file_corrupted(str(directory))
        assert result is True
    
    def test_is_file_corrupted_unreadable_file(self, tmp_path):
        """Test corruption check with unreadable file."""
        unreadable_file = tmp_path / "unreadable.txt"
        unreadable_file.write_text("content")
        
        with patch('builtins.open', side_effect=IOError("Permission denied")):
            result = is_file_corrupted(str(unreadable_file))
            assert result is True
    
    def test_is_pdf_corrupted_valid_pdf(self, tmp_path):
        """Test PDF corruption check with valid PDF."""
        pdf_file = tmp_path / "valid.pdf"
        pdf_content = b'%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\nxref\n0 1\n0000000000 65535 f \ntrailer\n<<\n/Size 1\n/Root 1 0 R\n>>\nstartxref\n9\n%%EOF'
        pdf_file.write_bytes(pdf_content)
        
        result = _is_pdf_corrupted(str(pdf_file))
        assert result is False
    
    def test_is_pdf_corrupted_missing_header(self, tmp_path):
        """Test PDF corruption check with missing header."""
        pdf_file = tmp_path / "no_header.pdf"
        pdf_file.write_bytes(b'Not a PDF header\ncontent\n%%EOF')
        
        result = _is_pdf_corrupted(str(pdf_file))
        assert result is True
    
    def test_is_pdf_corrupted_missing_eof(self, tmp_path):
        """Test PDF corruption check with missing EOF marker."""
        pdf_file = tmp_path / "no_eof.pdf"
        pdf_file.write_bytes(b'%PDF-1.4\ncontent without EOF')
        
        result = _is_pdf_corrupted(str(pdf_file))
        assert result is True
    
    def test_is_pdf_corrupted_with_exception(self, tmp_path):
        """Test PDF corruption check when file reading raises exception."""
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b'%PDF-1.4')
        
        with patch('builtins.open', side_effect=Exception("Read error")):
            result = _is_pdf_corrupted(str(pdf_file))
            assert result is True


class TestFileAccess:
    """Test file access validation."""
    
    def test_validate_file_access_normal_file(self, tmp_path):
        """Test file access validation with normal file."""
        normal_file = tmp_path / "normal.txt"
        normal_file.write_text("content")
        
        result = validate_file_access(str(normal_file))
        assert result is True
    
    def test_validate_file_access_nonexistent_file(self):
        """Test file access validation with non-existent file."""
        result = validate_file_access("/nonexistent/file.txt")
        assert result is False
    
    def test_validate_file_access_directory(self, tmp_path):
        """Test file access validation with directory."""
        directory = tmp_path / "test_dir"
        directory.mkdir()
        
        result = validate_file_access(str(directory))
        assert result is False
    
    def test_validate_file_access_unreadable_file(self, tmp_path):
        """Test file access validation with unreadable file."""
        unreadable_file = tmp_path / "unreadable.txt"
        unreadable_file.write_text("content")
        
        with patch('os.access', return_value=False):
            result = validate_file_access(str(unreadable_file))
            assert result is False
    
    def test_validate_file_access_with_exception(self, tmp_path):
        """Test file access validation when Path operations raise exception."""
        normal_file = tmp_path / "normal.txt"
        normal_file.write_text("content")
        
        with patch('pathlib.Path.exists', side_effect=Exception("Path error")):
            result = validate_file_access(str(normal_file))
            assert result is False


class TestIntegrationScenarios:
    """Test integration scenarios with various file types."""
    
    def test_various_file_extensions(self, tmp_path):
        """Test validation with various file extensions."""
        # Test files with different extensions
        files_to_test = [
            ("document.pdf", b'%PDF-1.4\ncontent\n%%EOF', 'application/pdf', True),
            ("image.jpg", b'\xff\xd8\xff\xe0', 'image/jpeg', False),
            ("text.txt", b'Plain text content', 'text/plain', False),
            ("data.bin", b'\x00\x01\x02\x03', 'application/octet-stream', False),
        ]
        
        for filename, content, mime_type, expected_pdf in files_to_test:
            test_file = tmp_path / filename
            test_file.write_bytes(content)
            
            with patch('magic.from_file') as mock_magic:
                mock_magic.side_effect = [mime_type, f'Mock description for {mime_type}']
                
                result = is_pdf_file(str(test_file))
                assert result == expected_pdf, f"Failed for {filename}"
    
    def test_edge_case_filenames(self, tmp_path):
        """Test validation with edge case filenames."""
        edge_cases = [
            "file with spaces.pdf",
            "file-with-dashes.pdf",
            "file_with_underscores.pdf",
            "file.with.dots.pdf",
            "UPPERCASE.PDF",
            "MixedCase.Pdf",
        ]
        
        for filename in edge_cases:
            test_file = tmp_path / filename
            test_file.write_bytes(b'%PDF-1.4\ncontent\n%%EOF')
            
            with patch('magic.from_file') as mock_magic:
                mock_magic.side_effect = ['application/pdf', 'PDF document']
                
                result = is_pdf_file(str(test_file))
                assert result is True, f"Failed for filename: {filename}"