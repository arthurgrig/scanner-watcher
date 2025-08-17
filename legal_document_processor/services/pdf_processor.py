"""
PDF processing service for the Legal Document Processor.

This module provides functionality for PDF validation, first page extraction,
and temporary file management for AI processing.
"""

import os
import tempfile
import time
from pathlib import Path
from typing import Optional, Tuple
import logging

try:
    import fitz  # pymupdf
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

try:
    import PyPDF2
    PYPDF2_AVAILABLE = True
except ImportError:
    PYPDF2_AVAILABLE = False

from ..models.data_models import ProcessingResult
from ..utils.logger import get_logger


class PDFProcessorError(Exception):
    """Custom exception for PDF processing errors."""
    pass


class PDFProcessor:
    """
    Handles PDF validation, first page extraction, and temporary file management.
    
    This class provides methods to validate PDF files, extract the first page
    for AI processing, and manage temporary files with proper cleanup.
    """
    
    def __init__(self, temp_dir: Optional[str] = None):
        """
        Initialize the PDF processor.
        
        Args:
            temp_dir: Directory for temporary files. If None, uses system temp directory.
        """
        self.logger = get_logger(__name__)
        self.temp_dir = temp_dir or tempfile.gettempdir()
        
        # Ensure temp directory exists
        os.makedirs(self.temp_dir, exist_ok=True)
        
        # Check available PDF libraries
        if not PYMUPDF_AVAILABLE and not PYPDF2_AVAILABLE:
            raise PDFProcessorError("No PDF processing library available. Install pymupdf or PyPDF2.")
        
        self.logger.info(f"PDF Processor initialized with temp_dir: {self.temp_dir}")
        self.logger.info(f"Available PDF libraries - PyMuPDF: {PYMUPDF_AVAILABLE}, PyPDF2: {PYPDF2_AVAILABLE}")
    
    def process_pdf(self, pdf_path: str) -> ProcessingResult:
        """
        Process a PDF file by extracting the first page for AI analysis.
        
        Args:
            pdf_path: Path to the PDF file to process.
            
        Returns:
            ProcessingResult: Result of the processing operation.
        """
        start_time = time.time()
        
        try:
            # Validate the PDF file
            if not self.validate_pdf(pdf_path):
                return ProcessingResult(
                    success=False,
                    original_path=pdf_path,
                    new_path=None,
                    error_message="File is not a valid PDF",
                    processing_time=time.time() - start_time
                )
            
            # Extract first page
            temp_image_path = self.extract_first_page(pdf_path)
            
            self.logger.info(f"Successfully extracted first page from {pdf_path} to {temp_image_path}")
            
            return ProcessingResult(
                success=True,
                original_path=pdf_path,
                new_path=temp_image_path,
                error_message=None,
                processing_time=time.time() - start_time
            )
            
        except Exception as e:
            self.logger.error(f"Error processing PDF {pdf_path}: {str(e)}")
            return ProcessingResult(
                success=False,
                original_path=pdf_path,
                new_path=None,
                error_message=str(e),
                processing_time=time.time() - start_time
            )
    
    def validate_pdf(self, file_path: str) -> bool:
        """
        Validate if a file is a valid PDF by checking both extension and content.
        
        Args:
            file_path: Path to the file to validate.
            
        Returns:
            bool: True if the file is a valid PDF, False otherwise.
        """
        try:
            # Check file extension
            if not file_path.lower().endswith('.pdf'):
                self.logger.debug(f"File {file_path} does not have PDF extension")
                return False
            
            # Check if file exists
            if not os.path.exists(file_path):
                self.logger.error(f"File does not exist: {file_path}")
                return False
            
            # Try to open with available PDF library
            if PYMUPDF_AVAILABLE:
                return self._validate_with_pymupdf(file_path)
            elif PYPDF2_AVAILABLE:
                return self._validate_with_pypdf2(file_path)
            else:
                raise PDFProcessorError("No PDF library available for validation")
                
        except Exception as e:
            self.logger.error(f"Error validating PDF {file_path}: {str(e)}")
            return False
    
    def _validate_with_pymupdf(self, file_path: str) -> bool:
        """Validate PDF using PyMuPDF."""
        try:
            doc = fitz.open(file_path)
            page_count = len(doc)
            doc.close()
            
            if page_count == 0:
                self.logger.warning(f"PDF {file_path} has no pages")
                return False
                
            return True
        except Exception as e:
            self.logger.debug(f"PyMuPDF validation failed for {file_path}: {str(e)}")
            return False
    
    def _validate_with_pypdf2(self, file_path: str) -> bool:
        """Validate PDF using PyPDF2."""
        try:
            with open(file_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                page_count = len(reader.pages)
                
                if page_count == 0:
                    self.logger.warning(f"PDF {file_path} has no pages")
                    return False
                    
                return True
        except Exception as e:
            self.logger.debug(f"PyPDF2 validation failed for {file_path}: {str(e)}")
            return False
    
    def extract_first_page(self, pdf_path: str) -> str:
        """
        Extract the first page of a PDF as an image for AI processing.
        
        Args:
            pdf_path: Path to the PDF file.
            
        Returns:
            str: Path to the temporary image file containing the first page.
            
        Raises:
            PDFProcessorError: If extraction fails.
        """
        try:
            if PYMUPDF_AVAILABLE:
                return self._extract_with_pymupdf(pdf_path)
            elif PYPDF2_AVAILABLE:
                return self._extract_with_pypdf2(pdf_path)
            else:
                raise PDFProcessorError("No PDF library available for extraction")
                
        except Exception as e:
            self.logger.error(f"Failed to extract first page from {pdf_path}: {str(e)}")
            raise PDFProcessorError(f"First page extraction failed: {str(e)}")
    
    def _extract_with_pymupdf(self, pdf_path: str) -> str:
        """Extract first page using PyMuPDF."""
        doc = None
        try:
            doc = fitz.open(pdf_path)
            
            if len(doc) == 0:
                raise PDFProcessorError("PDF has no pages")
            
            # Get first page
            page = doc[0]
            
            # Convert to image (PNG format)
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better quality
            
            # Create temporary file
            temp_fd, temp_path = tempfile.mkstemp(
                suffix='.png',
                prefix='pdf_page_',
                dir=self.temp_dir
            )
            
            try:
                # Save image to temporary file
                pix.save(temp_path)
                self.logger.debug(f"Extracted first page to {temp_path} using PyMuPDF")
                return temp_path
            finally:
                os.close(temp_fd)  # Close file descriptor
                
        finally:
            if doc:
                doc.close()
    
    def _extract_with_pypdf2(self, pdf_path: str) -> str:
        """
        Extract first page using PyPDF2.
        
        Note: PyPDF2 doesn't directly support image extraction, so this method
        creates a single-page PDF that can be processed by AI services.
        """
        try:
            with open(pdf_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                
                if len(reader.pages) == 0:
                    raise PDFProcessorError("PDF has no pages")
                
                # Create a new PDF with just the first page
                writer = PyPDF2.PdfWriter()
                writer.add_page(reader.pages[0])
                
                # Create temporary file
                temp_fd, temp_path = tempfile.mkstemp(
                    suffix='.pdf',
                    prefix='pdf_page_',
                    dir=self.temp_dir
                )
                
                try:
                    with os.fdopen(temp_fd, 'wb') as temp_file:
                        writer.write(temp_file)
                    
                    self.logger.debug(f"Extracted first page to {temp_path} using PyPDF2")
                    return temp_path
                except Exception:
                    os.close(temp_fd)  # Close if not already closed
                    raise
                    
        except Exception as e:
            raise PDFProcessorError(f"PyPDF2 extraction failed: {str(e)}")
    
    def cleanup_temp_file(self, temp_path: str) -> bool:
        """
        Clean up a temporary file created during processing.
        
        Args:
            temp_path: Path to the temporary file to delete.
            
        Returns:
            bool: True if cleanup was successful, False otherwise.
        """
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
                self.logger.debug(f"Cleaned up temporary file: {temp_path}")
                return True
            else:
                self.logger.warning(f"Temporary file not found for cleanup: {temp_path}")
                return False
        except Exception as e:
            self.logger.error(f"Error cleaning up temporary file {temp_path}: {str(e)}")
            return False
    
    def handle_non_pdf(self, file_path: str) -> ProcessingResult:
        """
        Handle non-PDF files by renaming them with __ prefix and suffix.
        
        Args:
            file_path: Path to the non-PDF file to rename.
            
        Returns:
            ProcessingResult: Result of the renaming operation.
        """
        start_time = time.time()
        
        try:
            # Generate new filename with __ prefix and suffix
            new_path = self._generate_non_pdf_filename(file_path)
            
            # Rename the file
            os.rename(file_path, new_path)
            
            self.logger.info(f"Renamed non-PDF file from {file_path} to {new_path}")
            
            return ProcessingResult(
                success=True,
                original_path=file_path,
                new_path=new_path,
                error_message=None,
                processing_time=time.time() - start_time
            )
            
        except Exception as e:
            self.logger.error(f"Error renaming non-PDF file {file_path}: {str(e)}")
            return ProcessingResult(
                success=False,
                original_path=file_path,
                new_path=None,
                error_message=str(e),
                processing_time=time.time() - start_time
            )
    
    def _generate_non_pdf_filename(self, file_path: str) -> str:
        """
        Generate a new filename for non-PDF files by adding __ prefix and suffix.
        
        Args:
            file_path: Original file path.
            
        Returns:
            str: New file path with __ prefix and suffix, preserving extension.
        """
        path_obj = Path(file_path)
        directory = path_obj.parent
        filename = path_obj.stem  # filename without extension
        extension = path_obj.suffix  # file extension including the dot
        
        # Add __ prefix and suffix to the filename, preserving extension
        new_filename = f"__{filename}__{extension}"
        new_path = directory / new_filename
        
        return str(new_path)

    def get_pdf_info(self, pdf_path: str) -> Optional[dict]:
        """
        Get basic information about a PDF file.
        
        Args:
            pdf_path: Path to the PDF file.
            
        Returns:
            dict: PDF information including page count, title, etc., or None if error.
        """
        try:
            if PYMUPDF_AVAILABLE:
                return self._get_info_with_pymupdf(pdf_path)
            elif PYPDF2_AVAILABLE:
                return self._get_info_with_pypdf2(pdf_path)
            else:
                return None
        except Exception as e:
            self.logger.error(f"Error getting PDF info for {pdf_path}: {str(e)}")
            return None
    
    def _get_info_with_pymupdf(self, pdf_path: str) -> dict:
        """Get PDF info using PyMuPDF."""
        doc = None
        try:
            doc = fitz.open(pdf_path)
            metadata = doc.metadata
            
            return {
                'page_count': len(doc),
                'title': metadata.get('title', ''),
                'author': metadata.get('author', ''),
                'subject': metadata.get('subject', ''),
                'creator': metadata.get('creator', ''),
                'producer': metadata.get('producer', ''),
                'creation_date': metadata.get('creationDate', ''),
                'modification_date': metadata.get('modDate', ''),
                'encrypted': doc.needs_pass
            }
        finally:
            if doc:
                doc.close()
    
    def _get_info_with_pypdf2(self, pdf_path: str) -> dict:
        """Get PDF info using PyPDF2."""
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            metadata = reader.metadata or {}
            
            return {
                'page_count': len(reader.pages),
                'title': metadata.get('/Title', ''),
                'author': metadata.get('/Author', ''),
                'subject': metadata.get('/Subject', ''),
                'creator': metadata.get('/Creator', ''),
                'producer': metadata.get('/Producer', ''),
                'creation_date': metadata.get('/CreationDate', ''),
                'modification_date': metadata.get('/ModDate', ''),
                'encrypted': reader.is_encrypted
            }