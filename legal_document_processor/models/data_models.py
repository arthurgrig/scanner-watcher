"""
Data models for the legal document processor.

This module contains dataclasses for tracking processing results,
AI classification responses, and file system events.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from ..config.config import DocumentType


@dataclass
class ProcessingResult:
    """
    Tracks the outcome of file processing operations.
    
    Attributes:
        success: Whether the processing completed successfully
        original_path: Path to the original file
        new_path: Path to the renamed file (None if processing failed)
        error_message: Error details if processing failed (None if successful)
        processing_time: Time taken to process the file in seconds
    """
    success: bool
    original_path: str
    new_path: Optional[str]
    error_message: Optional[str]
    processing_time: float

    def __post_init__(self):
        """Validate the ProcessingResult after initialization."""
        if self.success and self.new_path is None:
            raise ValueError("new_path must be provided when success is True")
        if not self.success and self.error_message is None:
            raise ValueError("error_message must be provided when success is False")
        if self.processing_time < 0:
            raise ValueError("processing_time must be non-negative")


@dataclass
class ClassificationResult:
    """
    Contains the results from AI document classification.
    
    Attributes:
        document_type: The classified document type from the enum
        client_name: Extracted client name (sanitized for filesystem use)
        confidence: AI confidence score (0.0 to 1.0)
        raw_response: Raw response from the AI service for debugging
    """
    document_type: DocumentType
    client_name: str
    confidence: float
    raw_response: str

    def __post_init__(self):
        """Validate the ClassificationResult after initialization."""
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("confidence must be between 0.0 and 1.0")
        if not self.client_name.strip():
            raise ValueError("client_name cannot be empty or whitespace")
        if not isinstance(self.document_type, DocumentType):
            raise ValueError("document_type must be a DocumentType enum value")


@dataclass
class FileEvent:
    """
    Represents a file system event for processing.
    
    Attributes:
        file_path: Full path to the file that triggered the event
        event_type: Type of file system event (e.g., 'created', 'modified')
        timestamp: When the event occurred
    """
    file_path: str
    event_type: str
    timestamp: datetime

    def __post_init__(self):
        """Validate the FileEvent after initialization."""
        if not self.file_path.strip():
            raise ValueError("file_path cannot be empty or whitespace")
        if not self.event_type.strip():
            raise ValueError("event_type cannot be empty or whitespace")
        if not isinstance(self.timestamp, datetime):
            raise ValueError("timestamp must be a datetime object")