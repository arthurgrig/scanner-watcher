"""
Example usage of the logging system for the Legal Document Processor.

This module demonstrates how to use the logging utilities in different components.
"""

from legal_document_processor.utils.logger import (
    get_logger,
    log_api_call,
    log_daemon_event,
    log_file_processing,
    setup_logging,
)


def example_daemon_usage():
    """Example of how to use logging in the daemon component."""
    # Set up logging (typically done once at application startup)
    setup_logging(log_level="INFO")
    
    # Get a logger for the daemon component
    logger = get_logger(__name__, "daemon")
    
    # Log daemon startup
    log_daemon_event(
        logger,
        "start",
        pid=12345,
        watch_directory="/path/to/watch",
        config_file="/etc/legal-doc-processor.conf",
    )
    
    # Regular logging
    logger.info("Daemon initialized successfully")
    
    # Log daemon shutdown
    log_daemon_event(logger, "stop")


def example_file_processor_usage():
    """Example of how to use logging in the file processor component."""
    logger = get_logger(__name__, "processor")
    
    filename = "SCAN-medical-report.pdf"
    
    # Log file validation
    log_file_processing(
        logger,
        "validate",
        filename,
        file_size=2048,
        is_pdf=True,
    )
    
    # Log PDF processing
    log_file_processing(
        logger,
        "extract_first_page",
        filename,
        temp_file="/tmp/page1.pdf",
        extraction_time=0.5,
    )
    
    # Log file renaming
    log_file_processing(
        logger,
        "rename",
        filename,
        new_filename="__MEDICAL_REPORT__john_doe_2025-08-16.pdf",
        success=True,
    )


def example_ai_service_usage():
    """Example of how to use logging in the AI service component."""
    logger = get_logger(__name__, "ai_service")
    
    # Log successful API call
    log_api_call(
        logger,
        "openai",
        "classify_document",
        duration=2.3,
        success=True,
        tokens_used=150,
        model="gpt-4o-mini",
        document_type="MEDICAL_REPORT",
        client_name="John Doe",
    )
    
    # Log failed API call
    log_api_call(
        logger,
        "openai",
        "classify_document",
        duration=5.0,
        success=False,
        error_code="rate_limit_exceeded",
        retry_attempt=2,
    )


def example_error_handling():
    """Example of how to handle and log errors."""
    logger = get_logger(__name__, "processor")
    
    try:
        # Simulate some processing that might fail
        raise ValueError("PDF file is corrupted")
    except ValueError as e:
        # Log the error with context
        logger.error(
            "Failed to process PDF file",
            extra={
                "filename": "SCAN-corrupted.pdf",
                "error_type": type(e).__name__,
                "error_message": str(e),
            }
        )
        
        # Or use the exception method for full stack trace
        logger.exception("PDF processing failed")


if __name__ == "__main__":
    # Run examples
    print("Running logging examples...")
    
    example_daemon_usage()
    example_file_processor_usage()
    example_ai_service_usage()
    example_error_handling()
    
    print("Examples completed. Check the logs directory for output.")