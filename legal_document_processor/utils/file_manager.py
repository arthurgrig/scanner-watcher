"""
File management utilities for the legal document processor.

This module provides the FileManager class for handling file operations
including filename generation, sanitization, and safe renaming operations.
"""

import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from ..config.config import DocumentType
from ..utils.logger import get_logger

logger = get_logger(__name__)


class FileManager:
    """
    Handles file operations including renaming and filename generation.
    
    This class provides methods for generating standardized filenames,
    sanitizing client names, handling duplicate filenames, and performing
    safe file renaming operations.
    """
    
    def __init__(self):
        """Initialize the FileManager."""
        pass
    
    def rename_file(self, original_path: str, doc_type: DocumentType, client_name: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Rename a file using the standardized naming pattern.
        
        Args:
            original_path: Path to the original file
            doc_type: Document type from the DocumentType enum
            client_name: Client name extracted from the document
            
        Returns:
            Tuple containing:
            - bool: Success status
            - Optional[str]: New file path if successful, None if failed
            - Optional[str]: Error message if failed, None if successful
        """
        try:
            # Validate inputs
            if not os.path.exists(original_path):
                error_msg = f"Original file does not exist: {original_path}"
                logger.error(error_msg)
                return False, None, error_msg
            
            if not isinstance(doc_type, DocumentType):
                error_msg = f"Invalid document type: {doc_type}"
                logger.error(error_msg)
                return False, None, error_msg
            
            # Generate the new filename
            new_filename = self._generate_filename(doc_type, client_name)
            
            # Get the directory of the original file
            original_dir = os.path.dirname(original_path)
            new_path = os.path.join(original_dir, new_filename)
            
            # Ensure the filename is unique
            unique_path = self._ensure_unique_filename(new_path)
            
            # Perform the rename operation
            logger.info(f"Renaming file from {original_path} to {unique_path}")
            shutil.move(original_path, unique_path)
            
            logger.info(f"Successfully renamed file to {unique_path}")
            return True, unique_path, None
            
        except PermissionError as e:
            error_msg = f"Permission denied when renaming file: {e}"
            logger.error(error_msg)
            return False, None, error_msg
        except OSError as e:
            error_msg = f"OS error when renaming file: {e}"
            logger.error(error_msg)
            return False, None, error_msg
        except Exception as e:
            error_msg = f"Unexpected error when renaming file: {e}"
            logger.error(error_msg)
            return False, None, error_msg
    
    def _generate_filename(self, doc_type: DocumentType, client_name: str) -> str:
        """
        Generate a filename using the standardized pattern.
        
        Pattern: __doc_type__client_name_YYYY-MM-DD.pdf
        
        Args:
            doc_type: Document type from the DocumentType enum
            client_name: Client name to include in filename
            
        Returns:
            str: Generated filename
        """
        # Sanitize the client name for filesystem use
        sanitized_client = self._sanitize_filename(client_name)
        
        # Use john_doe if no valid client name
        if not sanitized_client:
            sanitized_client = "john_doe"
        
        # Get today's date in YYYY-MM-DD format
        today = datetime.now().strftime("%Y-%m-%d")
        
        # Generate filename using the required pattern
        filename = f"__{doc_type.value}__{sanitized_client}_{today}.pdf"
        
        logger.debug(f"Generated filename: {filename}")
        return filename
    
    def _sanitize_filename(self, name: str) -> str:
        """
        Sanitize a name to be filesystem-safe.
        
        Removes or replaces characters that are not safe for filenames
        across different operating systems.
        
        Args:
            name: Name to sanitize
            
        Returns:
            str: Sanitized name safe for filesystem use
        """
        if not name or not name.strip():
            return ""
        
        # Convert to lowercase and strip whitespace
        sanitized = name.strip().lower()
        
        # Replace spaces with underscores
        sanitized = re.sub(r'\s+', '_', sanitized)
        
        # Remove or replace problematic characters
        # Keep only alphanumeric characters, underscores, and hyphens
        sanitized = re.sub(r'[^a-z0-9_-]', '', sanitized)
        
        # Remove multiple consecutive underscores
        sanitized = re.sub(r'_+', '_', sanitized)
        
        # Remove leading/trailing underscores and hyphens
        sanitized = sanitized.strip('_-')
        
        # Limit length to reasonable filesystem limits
        if len(sanitized) > 50:
            sanitized = sanitized[:50].rstrip('_-')
        
        logger.debug(f"Sanitized '{name}' to '{sanitized}'")
        return sanitized
    
    def _ensure_unique_filename(self, target_path: str) -> str:
        """
        Ensure the target filename is unique by adding numeric suffixes if needed.
        
        If the target file already exists, appends _001, _002, etc. until
        a unique filename is found.
        
        Args:
            target_path: Desired target file path
            
        Returns:
            str: Unique file path
        """
        if not os.path.exists(target_path):
            return target_path
        
        # Split the path into directory, name, and extension
        path_obj = Path(target_path)
        directory = path_obj.parent
        stem = path_obj.stem
        suffix = path_obj.suffix
        
        # Try adding numeric suffixes until we find a unique name
        counter = 1
        while True:
            new_stem = f"{stem}_{counter:03d}"
            new_path = directory / f"{new_stem}{suffix}"
            
            if not new_path.exists():
                unique_path = str(new_path)
                logger.debug(f"Generated unique filename: {unique_path}")
                return unique_path
            
            counter += 1
            
            # Safety check to prevent infinite loops
            if counter > 999:
                # This is extremely unlikely, but we'll handle it gracefully
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                new_stem = f"{stem}_{timestamp}"
                unique_path = str(directory / f"{new_stem}{suffix}")
                logger.warning(f"Used timestamp for unique filename: {unique_path}")
                return unique_path