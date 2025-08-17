"""
File validation utilities for the Legal Document Processor.

This module provides functions to validate file types, specifically focusing on
PDF validation using both file extensions and magic bytes/headers.
"""

import os
import magic
from pathlib import Path
from typing import Tuple, Optional
from legal_document_processor.utils.logger import get_logger

logger = get_logger(__name__)


class FileValidationError(Exception):
    """Exception raised when file validation fails."""
    pass


def is_pdf_file(file_path: str) -> bool:
    """
    Validate if a file is a PDF by checking both extension and file headers.
    
    Args:
        file_path: Path to the file to validate
        
    Returns:
        True if the file is a valid PDF, False otherwise
        
    Raises:
        FileValidationError: If file cannot be accessed or read
    """
    try:
        path = Path(file_path)
        
        # Check if file exists
        if not path.exists():
            logger.error(f"File does not exist: {file_path}")
            raise FileValidationError(f"File does not exist: {file_path}")
        
        # Check if it's a file (not a directory)
        if not path.is_file():
            logger.error(f"Path is not a file: {file_path}")
            raise FileValidationError(f"Path is not a file: {file_path}")
        
        # Check file extension
        has_pdf_extension = path.suffix.lower() == '.pdf'
        
        # Check file magic bytes/MIME type
        has_pdf_magic = _check_pdf_magic_bytes(file_path)
        
        is_valid_pdf = has_pdf_extension and has_pdf_magic
        
        logger.debug(f"PDF validation for {file_path}: extension={has_pdf_extension}, "
                    f"magic={has_pdf_magic}, valid={is_valid_pdf}")
        
        return is_valid_pdf
        
    except Exception as e:
        logger.error(f"Error validating PDF file {file_path}: {str(e)}")
        raise FileValidationError(f"Error validating PDF file {file_path}: {str(e)}")


def _check_pdf_magic_bytes(file_path: str) -> bool:
    """
    Check if file has PDF magic bytes/headers.
    
    Args:
        file_path: Path to the file to check
        
    Returns:
        True if file has PDF magic bytes, False otherwise
    """
    try:
        # Use python-magic to detect MIME type
        mime_type = magic.from_file(file_path, mime=True)
        
        # Also check the file description
        file_description = magic.from_file(file_path)
        
        # PDF files should have MIME type 'application/pdf'
        has_pdf_mime = mime_type == 'application/pdf'
        
        # Also check if description contains 'PDF'
        has_pdf_description = 'PDF' in file_description.upper()
        
        logger.debug(f"Magic bytes check for {file_path}: mime={mime_type}, "
                    f"description={file_description}, has_pdf_mime={has_pdf_mime}")
        
        return has_pdf_mime or has_pdf_description
        
    except Exception as e:
        logger.warning(f"Could not check magic bytes for {file_path}: {str(e)}")
        return False


def get_file_type_info(file_path: str) -> Tuple[str, str]:
    """
    Get detailed file type information using magic bytes.
    
    Args:
        file_path: Path to the file to analyze
        
    Returns:
        Tuple of (mime_type, description)
        
    Raises:
        FileValidationError: If file cannot be accessed
    """
    try:
        if not os.path.exists(file_path):
            raise FileValidationError(f"File does not exist: {file_path}")
        
        mime_type = magic.from_file(file_path, mime=True)
        description = magic.from_file(file_path)
        
        logger.debug(f"File type info for {file_path}: mime={mime_type}, desc={description}")
        
        return mime_type, description
        
    except Exception as e:
        logger.error(f"Error getting file type info for {file_path}: {str(e)}")
        raise FileValidationError(f"Error getting file type info for {file_path}: {str(e)}")


def is_file_corrupted(file_path: str) -> bool:
    """
    Check if a file appears to be corrupted based on basic validation.
    
    Args:
        file_path: Path to the file to check
        
    Returns:
        True if file appears corrupted, False otherwise
    """
    try:
        path = Path(file_path)
        
        # Check if file exists and is readable
        if not path.exists() or not path.is_file():
            return True
        
        # Check if file has zero size
        if path.stat().st_size == 0:
            logger.warning(f"File has zero size: {file_path}")
            return True
        
        # Try to read the first few bytes
        try:
            with open(file_path, 'rb') as f:
                first_bytes = f.read(1024)  # Read first 1KB
                if len(first_bytes) == 0:
                    return True
        except (IOError, OSError) as e:
            logger.warning(f"Cannot read file {file_path}: {str(e)}")
            return True
        
        # For PDF files, do additional validation
        if file_path.lower().endswith('.pdf'):
            return _is_pdf_corrupted(file_path)
        
        return False
        
    except Exception as e:
        logger.error(f"Error checking if file is corrupted {file_path}: {str(e)}")
        return True


def _is_pdf_corrupted(file_path: str) -> bool:
    """
    Check if a PDF file is corrupted by examining its structure.
    
    Args:
        file_path: Path to the PDF file
        
    Returns:
        True if PDF appears corrupted, False otherwise
    """
    try:
        with open(file_path, 'rb') as f:
            # Check PDF header
            header = f.read(8)
            if not header.startswith(b'%PDF-'):
                logger.warning(f"PDF file missing proper header: {file_path}")
                return True
            
            # Get file size
            f.seek(0, 2)  # Go to end
            file_size = f.tell()
            
            # If file is too small, it's likely corrupted
            if file_size < 10:
                logger.warning(f"PDF file too small: {file_path}")
                return True
            
            # Try to find EOF marker - read from end, but handle small files
            read_size = min(1024, file_size)
            f.seek(-read_size, 2)  # Go to last read_size bytes
            tail = f.read()
            if b'%%EOF' not in tail:
                logger.warning(f"PDF file missing EOF marker: {file_path}")
                return True
        
        return False
        
    except Exception as e:
        logger.warning(f"Error checking PDF corruption for {file_path}: {str(e)}")
        return True


def validate_file_access(file_path: str) -> bool:
    """
    Validate that a file can be accessed and read.
    
    Args:
        file_path: Path to the file to validate
        
    Returns:
        True if file can be accessed, False otherwise
    """
    try:
        path = Path(file_path)
        
        # Check existence
        if not path.exists():
            logger.error(f"File does not exist: {file_path}")
            return False
        
        # Check if it's a file
        if not path.is_file():
            logger.error(f"Path is not a file: {file_path}")
            return False
        
        # Check read permissions
        if not os.access(file_path, os.R_OK):
            logger.error(f"File is not readable: {file_path}")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"Error validating file access for {file_path}: {str(e)}")
        return False