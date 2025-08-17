"""
Main file processor orchestrator for the Legal Document Processor.

This module provides the FileProcessor class that coordinates all processing steps
including PDF validation, extraction, AI classification, and file renaming.
"""

import os
import time
from typing import Optional, Tuple
from pathlib import Path

from ..config.config import Config, DocumentType
from ..models.data_models import ProcessingResult, ClassificationResult
from ..services.pdf_processor import PDFProcessor
from ..services.ai_service import AIService
from ..utils.file_manager import FileManager
from ..utils.file_validator import is_pdf_file, validate_file_access
from ..utils.logger import get_logger
from ..utils.error_handler import (
    with_error_handling, ErrorCategory, ErrorSeverity,
    get_error_handler, handle_critical_error
)


class FileProcessor:
    """
    Main orchestrator that coordinates all file processing steps.
    
    This class integrates PDF validation, extraction, AI classification,
    and file renaming into a complete processing workflow.
    """
    
    def __init__(self, config: Config):
        """
        Initialize the file processor with all required components.
        
        Args:
            config: Configuration object containing all settings.
        """
        self.config = config
        self.logger = get_logger(__name__)
        
        # Initialize all processing components
        self.pdf_processor = PDFProcessor(temp_dir=config.temp_dir)
        self.ai_service = AIService(config)
        self.file_manager = FileManager()
        
        self.logger.info("FileProcessor initialized successfully")
    
    def process_file(self, file_path: str) -> ProcessingResult:
        """
        Process a single file through the complete workflow.
        
        This method coordinates all processing steps:
        1. Validate file access and type
        2. Handle PDF vs non-PDF files differently
        3. For PDFs: extract first page, classify with AI, rename
        4. For non-PDFs: rename with __ prefix/suffix
        
        Args:
            file_path: Path to the file to process.
            
        Returns:
            ProcessingResult: Complete processing result with success status and details.
        """
        start_time = time.time()
        
        try:
            self.logger.info(f"Starting file processing for: {file_path}")
            
            # Input validation
            if not file_path or not file_path.strip():
                return ProcessingResult(
                    success=False,
                    original_path=file_path or "",
                    new_path=None,
                    error_message="File path cannot be empty",
                    processing_time=time.time() - start_time
                )
            
            # Step 1: Validate file access with enhanced error handling
            try:
                if not self._validate_file_access(file_path):
                    return ProcessingResult(
                        success=False,
                        original_path=file_path,
                        new_path=None,
                        error_message="File cannot be accessed or does not exist",
                        processing_time=time.time() - start_time
                    )
            except Exception as e:
                self.logger.error(f"File access validation failed for {file_path}: {str(e)}")
                return ProcessingResult(
                    success=False,
                    original_path=file_path,
                    new_path=None,
                    error_message=f"File access validation failed: {str(e)}",
                    processing_time=time.time() - start_time
                )
            
            # Step 2: Check if file is PDF with error handling
            try:
                is_pdf = self._is_pdf_file(file_path)
            except Exception as e:
                self.logger.error(f"PDF validation failed for {file_path}: {str(e)}")
                # Treat as non-PDF if validation fails
                is_pdf = False
            
            # Step 3: Process based on file type
            if is_pdf:
                return self._process_pdf_file(file_path, start_time)
            else:
                return self._process_non_pdf_file(file_path, start_time)
                
        except Exception as e:
            # Handle critical errors
            context_data = {"file_path": file_path, "processing_time": time.time() - start_time}
            handle_critical_error("FileProcessor", "process_file", e, context_data)
            
            return ProcessingResult(
                success=False,
                original_path=file_path,
                new_path=None,
                error_message=f"Critical processing error: {str(e)}",
                processing_time=time.time() - start_time
            )
    
    def _validate_file_access(self, file_path: str) -> bool:
        """
        Validate that the file can be accessed and processed.
        
        Args:
            file_path: Path to the file to validate.
            
        Returns:
            bool: True if file can be accessed, False otherwise.
        """
        try:
            return validate_file_access(file_path)
        except Exception as e:
            self.logger.error(f"Error validating file access for {file_path}: {str(e)}")
            return False
    
    def _is_pdf_file(self, file_path: str) -> bool:
        """
        Check if the file is a valid PDF.
        
        Args:
            file_path: Path to the file to check.
            
        Returns:
            bool: True if file is a valid PDF, False otherwise.
        """
        try:
            return is_pdf_file(file_path)
        except Exception as e:
            self.logger.warning(f"Error checking if file is PDF {file_path}: {str(e)}")
            return False
    
    @with_error_handling(
        component="FileProcessor",
        operation="process_pdf_file",
        category=ErrorCategory.PROCESSING,
        severity=ErrorSeverity.HIGH,
        max_retries=2
    )
    def _process_pdf_file(self, file_path: str, start_time: float) -> ProcessingResult:
        """
        Process a PDF file through the complete workflow.
        
        Steps:
        1. Extract first page
        2. Classify with AI
        3. Rename file based on classification
        4. Clean up temporary files
        
        Args:
            file_path: Path to the PDF file.
            start_time: Processing start time for timing calculation.
            
        Returns:
            ProcessingResult: Complete processing result.
        """
        temp_image_path = None
        
        try:
            self.logger.info(f"Processing PDF file: {file_path}")
            
            # Step 1: Extract first page with error handling
            self.logger.debug("Step 1: Extracting first page")
            try:
                extraction_result = self.pdf_processor.process_pdf(file_path)
                
                if not extraction_result.success:
                    error_msg = f"PDF extraction failed: {extraction_result.error_message}"
                    self.logger.error(error_msg)
                    return ProcessingResult(
                        success=False,
                        original_path=file_path,
                        new_path=None,
                        error_message=error_msg,
                        processing_time=time.time() - start_time
                    )
                
                temp_image_path = extraction_result.new_path
                self.logger.debug(f"First page extracted to: {temp_image_path}")
                
            except Exception as e:
                error_msg = f"PDF extraction error: {str(e)}"
                self.logger.error(error_msg)
                return ProcessingResult(
                    success=False,
                    original_path=file_path,
                    new_path=None,
                    error_message=error_msg,
                    processing_time=time.time() - start_time
                )
            
            # Step 2: Classify document with AI and error handling
            self.logger.debug("Step 2: Classifying document with AI")
            try:
                classification_result = self.ai_service.classify_document(temp_image_path)
                
                # Validate classification result
                if not classification_result:
                    raise ValueError("AI service returned empty classification result")
                
                self.logger.info(f"Document classified as: {classification_result.document_type.value}, "
                               f"client: {classification_result.client_name}, "
                               f"confidence: {classification_result.confidence:.2f}")
                
            except Exception as e:
                # AI classification failed, but we can still process with unknown type
                self.logger.warning(f"AI classification failed, using fallback: {str(e)}")
                classification_result = ClassificationResult(
                    document_type=DocumentType.UNKNOWN,
                    client_name="john_doe",
                    confidence=0.0,
                    raw_response=f"Classification failed: {str(e)}"
                )
            
            # Step 3: Rename file based on classification with error handling
            self.logger.debug("Step 3: Renaming file")
            try:
                rename_success, new_path, rename_error = self.file_manager.rename_file(
                    file_path,
                    classification_result.document_type,
                    classification_result.client_name
                )
                
                if not rename_success:
                    error_msg = f"File renaming failed: {rename_error}"
                    self.logger.error(error_msg)
                    return ProcessingResult(
                        success=False,
                        original_path=file_path,
                        new_path=None,
                        error_message=error_msg,
                        processing_time=time.time() - start_time
                    )
                
                self.logger.info(f"Successfully processed PDF file. Renamed to: {new_path}")
                
                return ProcessingResult(
                    success=True,
                    original_path=file_path,
                    new_path=new_path,
                    error_message=None,
                    processing_time=time.time() - start_time
                )
                
            except Exception as e:
                error_msg = f"File renaming error: {str(e)}"
                self.logger.error(error_msg)
                return ProcessingResult(
                    success=False,
                    original_path=file_path,
                    new_path=None,
                    error_message=error_msg,
                    processing_time=time.time() - start_time
                )
            
        except Exception as e:
            # Handle any unexpected errors
            context_data = {"file_path": file_path, "temp_image_path": temp_image_path}
            handle_critical_error("FileProcessor", "process_pdf_file", e, context_data)
            
            return ProcessingResult(
                success=False,
                original_path=file_path,
                new_path=None,
                error_message=f"Critical PDF processing error: {str(e)}",
                processing_time=time.time() - start_time
            )
        
        finally:
            # Step 4: Clean up temporary files with error handling
            if temp_image_path:
                self.logger.debug("Step 4: Cleaning up temporary files")
                try:
                    cleanup_success = self.pdf_processor.cleanup_temp_file(temp_image_path)
                    if not cleanup_success:
                        self.logger.warning(f"Failed to clean up temporary file: {temp_image_path}")
                except Exception as e:
                    self.logger.error(f"Error during temporary file cleanup: {str(e)}")
                    # Don't fail the entire operation due to cleanup issues
    
    @with_error_handling(
        component="FileProcessor",
        operation="process_non_pdf_file",
        category=ErrorCategory.FILE_SYSTEM,
        severity=ErrorSeverity.MEDIUM,
        max_retries=2
    )
    def _process_non_pdf_file(self, file_path: str, start_time: float) -> ProcessingResult:
        """
        Process a non-PDF file by renaming with __ prefix and suffix.
        
        Args:
            file_path: Path to the non-PDF file.
            start_time: Processing start time for timing calculation.
            
        Returns:
            ProcessingResult: Complete processing result.
        """
        try:
            self.logger.info(f"Processing non-PDF file: {file_path}")
            
            # Validate file still exists before processing
            if not os.path.exists(file_path):
                return ProcessingResult(
                    success=False,
                    original_path=file_path,
                    new_path=None,
                    error_message="File no longer exists",
                    processing_time=time.time() - start_time
                )
            
            # Use PDF processor's non-PDF handling method
            result = self.pdf_processor.handle_non_pdf(file_path)
            
            if result.success:
                self.logger.info(f"Successfully processed non-PDF file. Renamed to: {result.new_path}")
            else:
                self.logger.error(f"Failed to process non-PDF file: {result.error_message}")
            
            # Update processing time to reflect total time
            result.processing_time = time.time() - start_time
            
            return result
            
        except Exception as e:
            # Handle critical errors
            context_data = {"file_path": file_path}
            handle_critical_error("FileProcessor", "process_non_pdf_file", e, context_data)
            
            return ProcessingResult(
                success=False,
                original_path=file_path,
                new_path=None,
                error_message=f"Non-PDF processing error: {str(e)}",
                processing_time=time.time() - start_time
            )
    
    def get_processing_stats(self) -> dict:
        """
        Get processing statistics and component status.
        
        Returns:
            dict: Dictionary containing processing statistics and component status.
        """
        return {
            "pdf_processor_available": self.pdf_processor is not None,
            "ai_service_available": self.ai_service is not None,
            "file_manager_available": self.file_manager is not None,
            "temp_directory": self.config.temp_dir,
            "retry_attempts": self.config.retry_attempts
        }
    
    def health_check(self) -> Tuple[bool, str]:
        """
        Perform a health check on all components.
        
        Returns:
            Tuple[bool, str]: (is_healthy, status_message)
        """
        try:
            # Check if temp directory is accessible
            if not os.path.exists(self.config.temp_dir):
                try:
                    os.makedirs(self.config.temp_dir, exist_ok=True)
                except Exception as e:
                    return False, f"Cannot create temp directory: {str(e)}"
            
            # Check if temp directory is writable
            test_file = os.path.join(self.config.temp_dir, "health_check_test.tmp")
            try:
                with open(test_file, 'w') as f:
                    f.write("test")
                os.remove(test_file)
            except Exception as e:
                return False, f"Temp directory not writable: {str(e)}"
            
            # Check if all components are initialized
            if not all([self.pdf_processor, self.ai_service, self.file_manager]):
                return False, "Not all components are initialized"
            
            return True, "All components healthy"
            
        except Exception as e:
            return False, f"Health check failed: {str(e)}"