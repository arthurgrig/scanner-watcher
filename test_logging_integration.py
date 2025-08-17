#!/usr/bin/env python3
"""
Integration test for the logging system.
"""

import os
import tempfile
from pathlib import Path

from legal_document_processor.utils.logger import (
    get_logger,
    log_api_call,
    log_daemon_event,
    log_file_processing,
    setup_logging,
)


def main():
    """Test the logging system integration."""
    with tempfile.TemporaryDirectory() as temp_dir:
        print(f"Testing logging in: {temp_dir}")
        
        # Set up logging
        setup_logging(
            log_level="DEBUG",
            log_dir=temp_dir,
            console_logging=True,
            file_logging=True,
        )
        
        # Get loggers for different components
        daemon_logger = get_logger(__name__, "daemon")
        processor_logger = get_logger(__name__, "processor")
        ai_logger = get_logger(__name__, "ai_service")
        
        # Test daemon events
        log_daemon_event(
            daemon_logger,
            "start",
            pid=os.getpid(),
            watch_directory="/path/to/watch",
        )
        
        # Test file processing logs
        log_file_processing(
            processor_logger,
            "validate",
            "SCAN-document.pdf",
            file_size=1024,
            is_pdf=True,
        )
        
        log_file_processing(
            processor_logger,
            "extract_first_page",
            "SCAN-document.pdf",
            temp_file="/tmp/page1.pdf",
        )
        
        # Test API call logs
        log_api_call(
            ai_logger,
            "openai",
            "classify_document",
            duration=2.5,
            success=True,
            tokens_used=150,
            document_type="MEDICAL_REPORT",
        )
        
        # Test error logging
        try:
            raise ValueError("Test error for logging")
        except ValueError:
            processor_logger.exception("Error processing file")
        
        # Test daemon stop
        log_daemon_event(daemon_logger, "stop")
        
        # Check log file
        log_file = Path(temp_dir) / "legal_document_processor.log"
        if log_file.exists():
            print(f"\nLog file created: {log_file}")
            print(f"Log file size: {log_file.stat().st_size} bytes")
            print("\nLog contents:")
            print(log_file.read_text())
        else:
            print("ERROR: Log file was not created!")
            return 1
        
        print("\n✅ Logging integration test completed successfully!")
        return 0


if __name__ == "__main__":
    exit(main())