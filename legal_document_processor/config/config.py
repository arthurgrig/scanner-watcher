"""
Configuration management for the Legal Document Processor.

This module provides configuration classes and enums for managing
application settings and document type definitions.
"""

import os
from enum import Enum
from typing import Optional
from dataclasses import dataclass


class DocumentType(Enum):
    """Enumeration of workers' compensation legal document types."""
    
    MEDICAL_REPORT = "MEDICAL_REPORT"
    INJURY_REPORT = "INJURY_REPORT"
    CLAIM_FORM = "CLAIM_FORM"
    DEPOSITION = "DEPOSITION"
    EXPERT_WITNESS_REPORT = "EXPERT_WITNESS_REPORT"
    SETTLEMENT_AGREEMENT = "SETTLEMENT_AGREEMENT"
    COURT_ORDER = "COURT_ORDER"
    INSURANCE_CORRESPONDENCE = "INSURANCE_CORRESPONDENCE"
    WAGE_STATEMENT = "WAGE_STATEMENT"
    VOCATIONAL_REPORT = "VOCATIONAL_REPORT"
    IME_REPORT = "IME_REPORT"
    SURVEILLANCE_REPORT = "SURVEILLANCE_REPORT"
    SUBPOENA = "SUBPOENA"
    MOTION = "MOTION"
    BRIEF = "BRIEF"
    UNKNOWN = "UNKNOWN"


@dataclass
class Config:
    """Configuration class for managing environment variables and settings."""
    
    # Required settings
    watch_directory: str
    openai_api_key: str
    
    # Optional settings with defaults
    log_level: str = "INFO"
    retry_attempts: int = 3
    temp_dir: str = "/tmp/legal_doc_processor"
    
    @classmethod
    def from_environment(cls) -> 'Config':
        """
        Create a Config instance from environment variables.
        
        Returns:
            Config: Configuration instance populated from environment variables.
            
        Raises:
            ValueError: If required environment variables are missing.
        """
        # Required environment variables
        watch_directory = os.getenv('LEGAL_DOC_PROCESSOR_WATCH_DIR')
        openai_api_key = os.getenv('LEGAL_DOC_PROCESSOR_OPENAI_API_KEY')
        
        # Validate required variables
        if not watch_directory:
            raise ValueError("LEGAL_DOC_PROCESSOR_WATCH_DIR environment variable is required")
        
        if not openai_api_key:
            raise ValueError("LEGAL_DOC_PROCESSOR_OPENAI_API_KEY environment variable is required")
        
        # Optional environment variables with defaults
        log_level = os.getenv('LEGAL_DOC_PROCESSOR_LOG_LEVEL', 'INFO')
        retry_attempts = int(os.getenv('LEGAL_DOC_PROCESSOR_RETRY_ATTEMPTS', '3'))
        temp_dir = os.getenv('LEGAL_DOC_PROCESSOR_TEMP_DIR', '/tmp/legal_doc_processor')
        
        return cls(
            watch_directory=watch_directory,
            openai_api_key=openai_api_key,
            log_level=log_level,
            retry_attempts=retry_attempts,
            temp_dir=temp_dir
        )
    
    def validate(self) -> None:
        """
        Validate the configuration settings.
        
        Raises:
            ValueError: If any configuration values are invalid.
        """
        # Validate watch directory exists
        if not os.path.exists(self.watch_directory):
            raise ValueError(f"Watch directory does not exist: {self.watch_directory}")
        
        if not os.path.isdir(self.watch_directory):
            raise ValueError(f"Watch directory is not a directory: {self.watch_directory}")
        
        # Validate log level
        valid_log_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if self.log_level.upper() not in valid_log_levels:
            raise ValueError(f"Invalid log level: {self.log_level}. Must be one of {valid_log_levels}")
        
        # Validate retry attempts
        if self.retry_attempts < 0:
            raise ValueError(f"Retry attempts must be non-negative: {self.retry_attempts}")
        
        # Validate OpenAI API key format (basic check)
        if not self.openai_api_key.startswith('sk-'):
            raise ValueError("OpenAI API key must start with 'sk-'")
        
        # Validate temp directory parent exists
        temp_parent = os.path.dirname(self.temp_dir)
        if temp_parent and not os.path.exists(temp_parent):
            raise ValueError(f"Temp directory parent does not exist: {temp_parent}")


def get_document_types() -> list[str]:
    """
    Get a list of all available document type values.
    
    Returns:
        list[str]: List of document type string values.
    """
    return [doc_type.value for doc_type in DocumentType]


def is_valid_document_type(doc_type: str) -> bool:
    """
    Check if a string is a valid document type.
    
    Args:
        doc_type: String to validate.
        
    Returns:
        bool: True if the string is a valid document type, False otherwise.
    """
    try:
        DocumentType(doc_type)
        return True
    except ValueError:
        return False