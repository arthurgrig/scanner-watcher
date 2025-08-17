"""
Unit tests for the PDF processor service.

This module contains comprehensive tests for PDF validation, first page extraction,
temporary file management, and error handling scenarios.
"""

import os
import tempfile
import pytest
from unittest.mock import Mock, patch, mock_open, MagicMock
from pathlib import Path

from legal_document_processor.services.pdf_processor import PDFProcessor, PDFProcessorError
from legal_document_processor.models.data_models import ProcessingResult


class TestPDFProcessor:
    """Test cases for the PDFProcessor class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.temp_dir = tempfile.mkdtemp()
        self.processor = PDFProcessor(temp_dir=self.temp_dir)
    
    def teardown_method(self):
        """Clean up after each test method."""
        # Clean up temp directory
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_init_with_temp_dir(self):
        """Test PDFProcessor initialization with custom temp directory."""
        custom_temp = tempfile.mkdtemp()
        processor = PDFProcessor(temp_dir=custom_temp)
        
        assert processor.temp_dir == custom_temp
        assert os.path.exists(custom_temp)
        
        # Clean up
        import shutil
        shutil.rmtree(custom_temp)
    
    def test_init_without_temp_dir(self):
        """Test PDFProcessor initialization without temp directory."""
        processor = PDFProcessor()
        
        assert processor.temp_dir == tempfile.gettempdir()
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', False)
    @patch('legal_document_processor.services.pdf_processor.PYPDF2_AVAILABLE', False)
    def test_init_no_pdf_libraries(self):
        """Test initialization fails when no PDF libraries are available."""
        with pytest.raises(PDFProcessorError, match="No PDF processing library available"):
            PDFProcessor()
    
    def test_validate_pdf_extension_check(self):
        """Test PDF validation rejects files without .pdf extension."""
        result = self.processor.validate_pdf("test.txt")
        assert result is False
    
    def test_validate_pdf_file_not_exists(self):
        """Test PDF validation rejects non-existent files."""
        result = self.processor.validate_pdf("nonexistent.pdf")
        assert result is False
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.fitz')
    def test_validate_pdf_with_pymupdf_success(self, mock_fitz):
        """Test successful PDF validation using PyMuPDF."""
        # Create a temporary PDF file
        temp_pdf = os.path.join(self.temp_dir, "test.pdf")
        with open(temp_pdf, 'w') as f:
            f.write("dummy content")
        
        # Mock PyMuPDF
        mock_doc = Mock()
        mock_doc.__len__ = Mock(return_value=1)
        mock_fitz.open.return_value = mock_doc
        
        result = self.processor.validate_pdf(temp_pdf)
        
        assert result is True
        mock_fitz.open.assert_called_once_with(temp_pdf)
        mock_doc.close.assert_called_once()
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.fitz')
    def test_validate_pdf_with_pymupdf_no_pages(self, mock_fitz):
        """Test PDF validation fails for PDFs with no pages using PyMuPDF."""
        temp_pdf = os.path.join(self.temp_dir, "test.pdf")
        with open(temp_pdf, 'w') as f:
            f.write("dummy content")
        
        mock_doc = Mock()
        mock_doc.__len__ = Mock(return_value=0)
        mock_fitz.open.return_value = mock_doc
        
        result = self.processor.validate_pdf(temp_pdf)
        
        assert result is False
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', False)
    @patch('legal_document_processor.services.pdf_processor.PYPDF2_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.PyPDF2')
    def test_validate_pdf_with_pypdf2_success(self, mock_pypdf2):
        """Test successful PDF validation using PyPDF2."""
        temp_pdf = os.path.join(self.temp_dir, "test.pdf")
        with open(temp_pdf, 'w') as f:
            f.write("dummy content")
        
        mock_reader = Mock()
        mock_reader.pages = [Mock()]  # One page
        mock_pypdf2.PdfReader.return_value = mock_reader
        
        with patch('builtins.open', mock_open()):
            result = self.processor.validate_pdf(temp_pdf)
        
        assert result is True
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', False)
    @patch('legal_document_processor.services.pdf_processor.PYPDF2_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.PyPDF2')
    def test_validate_pdf_with_pypdf2_no_pages(self, mock_pypdf2):
        """Test PDF validation fails for PDFs with no pages using PyPDF2."""
        temp_pdf = os.path.join(self.temp_dir, "test.pdf")
        with open(temp_pdf, 'w') as f:
            f.write("dummy content")
        
        mock_reader = Mock()
        mock_reader.pages = []  # No pages
        mock_pypdf2.PdfReader.return_value = mock_reader
        
        with patch('builtins.open', mock_open()):
            result = self.processor.validate_pdf(temp_pdf)
        
        assert result is False
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.fitz')
    def test_validate_pdf_with_pymupdf_exception(self, mock_fitz):
        """Test PDF validation handles PyMuPDF exceptions."""
        temp_pdf = os.path.join(self.temp_dir, "test.pdf")
        with open(temp_pdf, 'w') as f:
            f.write("dummy content")
        
        mock_fitz.open.side_effect = Exception("PDF corrupted")
        
        result = self.processor.validate_pdf(temp_pdf)
        
        assert result is False
    
    def test_process_pdf_invalid_file(self):
        """Test process_pdf with invalid PDF file."""
        result = self.processor.process_pdf("invalid.txt")
        
        assert result.success is False
        assert result.error_message == "File is not a valid PDF"
        assert result.original_path == "invalid.txt"
        assert result.new_path is None
        assert result.processing_time >= 0
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.fitz')
    @patch('tempfile.mkstemp')
    def test_process_pdf_success(self, mock_mkstemp, mock_fitz):
        """Test successful PDF processing."""
        # Create a temporary PDF file
        temp_pdf = os.path.join(self.temp_dir, "test.pdf")
        with open(temp_pdf, 'w') as f:
            f.write("dummy content")
        
        # Mock validation success
        mock_doc = Mock()
        mock_doc.__len__ = Mock(return_value=1)
        mock_page = Mock()
        mock_doc.__getitem__ = Mock(return_value=mock_page)
        mock_fitz.open.return_value = mock_doc
        
        # Mock pixmap and save
        mock_pix = Mock()
        mock_page.get_pixmap.return_value = mock_pix
        
        # Mock temporary file creation
        temp_image_path = os.path.join(self.temp_dir, "extracted.png")
        mock_mkstemp.return_value = (1, temp_image_path)
        
        with patch('os.close'):
            result = self.processor.process_pdf(temp_pdf)
        
        assert result.success is True
        assert result.original_path == temp_pdf
        assert result.new_path == temp_image_path
        assert result.error_message is None
        assert result.processing_time >= 0
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.fitz')
    def test_extract_first_page_no_pages(self, mock_fitz):
        """Test first page extraction fails for PDF with no pages."""
        mock_doc = Mock()
        mock_doc.__len__ = Mock(return_value=0)
        mock_fitz.open.return_value = mock_doc
        
        with pytest.raises(PDFProcessorError, match="PDF has no pages"):
            self.processor.extract_first_page("test.pdf")
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', False)
    @patch('legal_document_processor.services.pdf_processor.PYPDF2_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.PyPDF2')
    @patch('tempfile.mkstemp')
    def test_extract_first_page_with_pypdf2(self, mock_mkstemp, mock_pypdf2):
        """Test first page extraction using PyPDF2."""
        mock_reader = Mock()
        mock_page = Mock()
        mock_reader.pages = [mock_page]
        mock_pypdf2.PdfReader.return_value = mock_reader
        
        mock_writer = Mock()
        mock_pypdf2.PdfWriter.return_value = mock_writer
        
        temp_pdf_path = os.path.join(self.temp_dir, "extracted.pdf")
        mock_mkstemp.return_value = (1, temp_pdf_path)
        
        with patch('builtins.open', mock_open()):
            with patch('os.fdopen', mock_open()):
                result = self.processor.extract_first_page("test.pdf")
        
        assert result == temp_pdf_path
        mock_writer.add_page.assert_called_once_with(mock_page)
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', False)
    @patch('legal_document_processor.services.pdf_processor.PYPDF2_AVAILABLE', False)
    def test_extract_first_page_no_libraries(self):
        """Test first page extraction fails when no libraries are available."""
        with pytest.raises(PDFProcessorError, match="No PDF library available"):
            self.processor.extract_first_page("test.pdf")
    
    def test_cleanup_temp_file_success(self):
        """Test successful temporary file cleanup."""
        # Create a temporary file
        temp_file = os.path.join(self.temp_dir, "temp.png")
        with open(temp_file, 'w') as f:
            f.write("temp content")
        
        result = self.processor.cleanup_temp_file(temp_file)
        
        assert result is True
        assert not os.path.exists(temp_file)
    
    def test_cleanup_temp_file_not_exists(self):
        """Test cleanup of non-existent temporary file."""
        non_existent = os.path.join(self.temp_dir, "nonexistent.png")
        
        result = self.processor.cleanup_temp_file(non_existent)
        
        assert result is False
    
    def test_cleanup_temp_file_permission_error(self):
        """Test cleanup handles permission errors."""
        temp_file = os.path.join(self.temp_dir, "temp.png")
        with open(temp_file, 'w') as f:
            f.write("temp content")
        
        with patch('os.remove', side_effect=PermissionError("Permission denied")):
            result = self.processor.cleanup_temp_file(temp_file)
        
        assert result is False
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.fitz')
    def test_get_pdf_info_with_pymupdf(self, mock_fitz):
        """Test getting PDF info using PyMuPDF."""
        mock_doc = Mock()
        mock_doc.__len__ = Mock(return_value=5)
        mock_doc.metadata = {
            'title': 'Test Document',
            'author': 'Test Author',
            'subject': 'Test Subject',
            'creator': 'Test Creator',
            'producer': 'Test Producer',
            'creationDate': '2023-01-01',
            'modDate': '2023-01-02'
        }
        mock_doc.needs_pass = False
        mock_fitz.open.return_value = mock_doc
        
        info = self.processor.get_pdf_info("test.pdf")
        
        assert info is not None
        assert info['page_count'] == 5
        assert info['title'] == 'Test Document'
        assert info['author'] == 'Test Author'
        assert info['encrypted'] is False
    
    @patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', False)
    @patch('legal_document_processor.services.pdf_processor.PYPDF2_AVAILABLE', True)
    @patch('legal_document_processor.services.pdf_processor.PyPDF2')
    def test_get_pdf_info_with_pypdf2(self, mock_pypdf2):
        """Test getting PDF info using PyPDF2."""
        mock_reader = Mock()
        mock_reader.pages = [Mock(), Mock(), Mock()]  # 3 pages
        mock_reader.metadata = {
            '/Title': 'Test Document',
            '/Author': 'Test Author',
            '/Subject': 'Test Subject'
        }
        mock_reader.is_encrypted = False
        mock_pypdf2.PdfReader.return_value = mock_reader
        
        with patch('builtins.open', mock_open()):
            info = self.processor.get_pdf_info("test.pdf")
        
        assert info is not None
        assert info['page_count'] == 3
        assert info['title'] == 'Test Document'
        assert info['author'] == 'Test Author'
        assert info['encrypted'] is False
    
    def test_get_pdf_info_exception(self):
        """Test get_pdf_info handles exceptions gracefully."""
        with patch('legal_document_processor.services.pdf_processor.PYMUPDF_AVAILABLE', True):
            with patch('legal_document_processor.services.pdf_processor.fitz.open', side_effect=Exception("Error")):
                info = self.processor.get_pdf_info("test.pdf")
        
        assert info is None
    
    def test_generate_non_pdf_filename_basic(self):
        """Test generating non-PDF filename with basic filename."""
        original_path = "/path/to/SCAN-document.txt"
        expected_path = "/path/to/__SCAN-document__.txt"
        
        result = self.processor._generate_non_pdf_filename(original_path)
        
        assert result == expected_path
    
    def test_generate_non_pdf_filename_no_extension(self):
        """Test generating non-PDF filename for file without extension."""
        original_path = "/path/to/SCAN-document"
        expected_path = "/path/to/__SCAN-document__"
        
        result = self.processor._generate_non_pdf_filename(original_path)
        
        assert result == expected_path
    
    def test_generate_non_pdf_filename_multiple_dots(self):
        """Test generating non-PDF filename with multiple dots in filename."""
        original_path = "/path/to/SCAN-document.backup.txt"
        expected_path = "/path/to/__SCAN-document.backup__.txt"
        
        result = self.processor._generate_non_pdf_filename(original_path)
        
        assert result == expected_path
    
    def test_generate_non_pdf_filename_different_extensions(self):
        """Test generating non-PDF filename with various extensions."""
        test_cases = [
            ("/path/SCAN-doc.docx", "/path/__SCAN-doc__.docx"),
            ("/path/SCAN-img.jpg", "/path/__SCAN-img__.jpg"),
            ("/path/SCAN-data.xlsx", "/path/__SCAN-data__.xlsx"),
            ("/path/SCAN-archive.zip", "/path/__SCAN-archive__.zip")
        ]
        
        for original, expected in test_cases:
            result = self.processor._generate_non_pdf_filename(original)
            assert result == expected
    
    def test_handle_non_pdf_success(self):
        """Test successful non-PDF file handling."""
        # Create a temporary non-PDF file
        original_file = os.path.join(self.temp_dir, "SCAN-document.txt")
        with open(original_file, 'w') as f:
            f.write("This is not a PDF file")
        
        result = self.processor.handle_non_pdf(original_file)
        
        expected_path = os.path.join(self.temp_dir, "__SCAN-document__.txt")
        
        assert result.success is True
        assert result.original_path == original_file
        assert result.new_path == expected_path
        assert result.error_message is None
        assert result.processing_time >= 0
        
        # Verify the file was actually renamed
        assert not os.path.exists(original_file)
        assert os.path.exists(expected_path)
        
        # Verify content is preserved
        with open(expected_path, 'r') as f:
            content = f.read()
        assert content == "This is not a PDF file"
    
    def test_handle_non_pdf_file_not_exists(self):
        """Test handling non-PDF file that doesn't exist."""
        nonexistent_file = os.path.join(self.temp_dir, "nonexistent.txt")
        
        result = self.processor.handle_non_pdf(nonexistent_file)
        
        assert result.success is False
        assert result.original_path == nonexistent_file
        assert result.new_path is None
        assert "No such file or directory" in result.error_message or "cannot find the file" in result.error_message.lower()
    
    def test_handle_non_pdf_permission_error(self):
        """Test handling non-PDF file with permission error."""
        original_file = os.path.join(self.temp_dir, "SCAN-document.txt")
        with open(original_file, 'w') as f:
            f.write("Test content")
        
        with patch('os.rename', side_effect=PermissionError("Permission denied")):
            result = self.processor.handle_non_pdf(original_file)
        
        assert result.success is False
        assert result.original_path == original_file
        assert result.new_path is None
        assert "Permission denied" in result.error_message
    
    def test_handle_non_pdf_preserves_extension(self):
        """Test that non-PDF handling preserves various file extensions."""
        test_extensions = ['.txt', '.docx', '.jpg', '.png', '.xlsx', '.zip', '.xml']
        
        for ext in test_extensions:
            original_file = os.path.join(self.temp_dir, f"SCAN-test{ext}")
            with open(original_file, 'w') as f:
                f.write(f"Test content for {ext}")
            
            result = self.processor.handle_non_pdf(original_file)
            
            assert result.success is True
            expected_filename = f"__SCAN-test__{ext}"
            expected_path = os.path.join(self.temp_dir, expected_filename)
            assert result.new_path == expected_path
            assert os.path.exists(expected_path)
            
            # Clean up for next iteration
            os.remove(expected_path)
    
    def test_handle_non_pdf_no_extension(self):
        """Test handling non-PDF file without extension."""
        original_file = os.path.join(self.temp_dir, "SCAN-document")
        with open(original_file, 'w') as f:
            f.write("No extension file")
        
        result = self.processor.handle_non_pdf(original_file)
        
        expected_path = os.path.join(self.temp_dir, "__SCAN-document__")
        
        assert result.success is True
        assert result.new_path == expected_path
        assert os.path.exists(expected_path)
    
    def test_handle_non_pdf_complex_filename(self):
        """Test handling non-PDF file with complex filename."""
        original_file = os.path.join(self.temp_dir, "SCAN-client_report_2023-12-01.docx")
        with open(original_file, 'w') as f:
            f.write("Complex filename test")
        
        result = self.processor.handle_non_pdf(original_file)
        
        expected_path = os.path.join(self.temp_dir, "__SCAN-client_report_2023-12-01__.docx")
        
        assert result.success is True
        assert result.new_path == expected_path
        assert os.path.exists(expected_path)


class TestPDFProcessorIntegration:
    """Integration tests for PDF processor with real file operations."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.processor = PDFProcessor(temp_dir=self.temp_dir)
    
    def teardown_method(self):
        """Clean up after tests."""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_process_non_pdf_file(self):
        """Test processing a non-PDF file."""
        # Create a text file
        text_file = os.path.join(self.temp_dir, "test.txt")
        with open(text_file, 'w') as f:
            f.write("This is not a PDF")
        
        result = self.processor.process_pdf(text_file)
        
        assert result.success is False
        assert "not a valid PDF" in result.error_message
        assert result.original_path == text_file
    
    def test_process_nonexistent_file(self):
        """Test processing a non-existent file."""
        nonexistent = os.path.join(self.temp_dir, "nonexistent.pdf")
        
        result = self.processor.process_pdf(nonexistent)
        
        assert result.success is False
        assert result.original_path == nonexistent


class TestPDFProcessorError:
    """Test cases for PDFProcessorError exception."""
    
    def test_pdf_processor_error_creation(self):
        """Test creating PDFProcessorError."""
        error = PDFProcessorError("Test error message")
        assert str(error) == "Test error message"
    
    def test_pdf_processor_error_inheritance(self):
        """Test PDFProcessorError inherits from Exception."""
        error = PDFProcessorError("Test error")
        assert isinstance(error, Exception)