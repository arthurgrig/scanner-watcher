"""
Tests for the logging system.
"""

import json
import logging
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from legal_document_processor.utils.logger import (
    JSONFormatter,
    LoggerConfig,
    LoggerManager,
    get_logger,
    log_api_call,
    log_daemon_event,
    log_file_processing,
    logger_manager,
    setup_logging,
)


class TestJSONFormatter:
    """Test cases for JSONFormatter."""
    
    def test_format_basic_record(self):
        """Test formatting a basic log record."""
        formatter = JSONFormatter()
        
        # Create a mock log record
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname="/path/to/file.py",
            lineno=42,
            msg="Test message",
            args=(),
            exc_info=None,
            func="test_function",
        )
        record.module = "test_module"
        
        result = formatter.format(record)
        log_data = json.loads(result)
        
        assert log_data["level"] == "INFO"
        assert log_data["logger"] == "test.logger"
        assert log_data["message"] == "Test message"
        assert log_data["module"] == "test_module"
        assert log_data["function"] == "test_function"
        assert log_data["line"] == 42
        assert "timestamp" in log_data
    
    def test_format_with_exception(self):
        """Test formatting a log record with exception information."""
        formatter = JSONFormatter()
        
        try:
            raise ValueError("Test exception")
        except ValueError:
            import sys
            exc_info = sys.exc_info()
            
            record = logging.LogRecord(
                name="test.logger",
                level=logging.ERROR,
                pathname="/path/to/file.py",
                lineno=42,
                msg="Error occurred",
                args=(),
                exc_info=exc_info,
                func="test_function",
            )
            record.module = "test_module"
            
            result = formatter.format(record)
            log_data = json.loads(result)
            
            assert log_data["level"] == "ERROR"
            assert log_data["message"] == "Error occurred"
            assert "exception" in log_data
            assert "ValueError: Test exception" in log_data["exception"]
    
    def test_format_with_extra_fields(self):
        """Test formatting a log record with extra fields."""
        formatter = JSONFormatter()
        
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname="/path/to/file.py",
            lineno=42,
            msg="Test message",
            args=(),
            exc_info=None,
            func="test_function",
        )
        record.module = "test_module"
        record.extra_fields = {
            "filename": "test.pdf",
            "action": "process",
            "duration": 1.23,
        }
        
        result = formatter.format(record)
        log_data = json.loads(result)
        
        assert log_data["filename"] == "test.pdf"
        assert log_data["action"] == "process"
        assert log_data["duration"] == 1.23


class TestLoggerConfig:
    """Test cases for LoggerConfig."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = LoggerConfig()
        
        assert config.log_level == logging.INFO
        assert config.log_dir == Path("logs")
        assert config.max_bytes == 10 * 1024 * 1024
        assert config.backup_count == 5
        assert config.console_logging is True
        assert config.file_logging is True
    
    def test_custom_config(self):
        """Test custom configuration values."""
        with tempfile.TemporaryDirectory() as temp_dir:
            config = LoggerConfig(
                log_level="DEBUG",
                log_dir=temp_dir,
                max_bytes=5 * 1024 * 1024,
                backup_count=3,
                console_logging=False,
                file_logging=True,
            )
            
            assert config.log_level == logging.DEBUG
            assert config.log_dir == Path(temp_dir)
            assert config.max_bytes == 5 * 1024 * 1024
            assert config.backup_count == 3
            assert config.console_logging is False
            assert config.file_logging is True
    
    def test_log_directory_creation(self):
        """Test that log directory is created if it doesn't exist."""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_dir = Path(temp_dir) / "new_logs"
            assert not log_dir.exists()
            
            config = LoggerConfig(log_dir=str(log_dir))
            assert log_dir.exists()


class TestLoggerManager:
    """Test cases for LoggerManager."""
    
    def setup_method(self):
        """Set up test environment."""
        # Reset the singleton for testing
        LoggerManager._instance = None
        LoggerManager._initialized = False
    
    def test_singleton_pattern(self):
        """Test that LoggerManager follows singleton pattern."""
        manager1 = LoggerManager()
        manager2 = LoggerManager()
        
        assert manager1 is manager2
    
    def test_setup_logging_console_only(self, capsys):
        """Test setting up console-only logging."""
        manager = LoggerManager()
        config = LoggerConfig(
            log_level="DEBUG",
            console_logging=True,
            file_logging=False,
        )
        
        manager.setup_logging(config)
        
        # Test that logging works
        logger = logging.getLogger("test")
        logger.info("Test message")
        
        # Check that the message was logged to stdout
        captured = capsys.readouterr()
        assert "Test message" in captured.out
    
    def test_setup_logging_with_file(self):
        """Test setting up logging with file output."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = LoggerManager()
            config = LoggerConfig(
                log_level="INFO",
                log_dir=temp_dir,
                console_logging=False,
                file_logging=True,
            )
            
            manager.setup_logging(config)
            
            # Test that logging works
            logger = logging.getLogger("test")
            logger.info("Test file message")
            
            # Check that log file was created
            log_file = Path(temp_dir) / "legal_document_processor.log"
            assert log_file.exists()
            
            # Check log content
            log_content = log_file.read_text()
            log_data = json.loads(log_content.strip())
            assert log_data["message"] == "Test file message"
            assert log_data["level"] == "INFO"
    
    def test_get_logger(self):
        """Test getting logger instances."""
        manager = LoggerManager()
        
        logger1 = manager.get_logger("test.module")
        logger2 = manager.get_logger("test.module")
        logger3 = manager.get_logger("test.module", "component")
        
        # Same name should return same logger
        assert logger1 is logger2
        
        # Different name should return different logger
        assert logger1 is not logger3
        
        assert logger1.name == "test.module"
        assert logger3.name == "test.module.component"
    
    def test_log_with_context(self):
        """Test logging with additional context."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = LoggerManager()
            config = LoggerConfig(
                log_dir=temp_dir,
                console_logging=False,
                file_logging=True,
            )
            manager.setup_logging(config)
            
            logger = manager.get_logger("test")
            manager.log_with_context(
                logger,
                logging.INFO,
                "Context test",
                filename="test.pdf",
                action="process",
                duration=1.5,
            )
            
            # Check log content
            log_file = Path(temp_dir) / "legal_document_processor.log"
            log_content = log_file.read_text()
            log_data = json.loads(log_content.strip())
            
            assert log_data["message"] == "Context test"
            assert log_data["filename"] == "test.pdf"
            assert log_data["action"] == "process"
            assert log_data["duration"] == 1.5


class TestLoggingFunctions:
    """Test cases for logging utility functions."""
    
    def setup_method(self):
        """Set up test environment."""
        # Reset the singleton for testing
        LoggerManager._instance = None
        LoggerManager._initialized = False
    
    @patch.dict(os.environ, {}, clear=True)
    def test_setup_logging_defaults(self):
        """Test setup_logging with default values."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Change to temp directory to avoid creating logs in project
            original_cwd = os.getcwd()
            os.chdir(temp_dir)
            
            try:
                setup_logging()
                
                # Test that logging works
                logger = get_logger(__name__)
                logger.info("Test default setup")
                
                # Check that log directory was created
                log_dir = Path("logs")
                assert log_dir.exists()
                
                # Check that log file was created
                log_file = log_dir / "legal_document_processor.log"
                assert log_file.exists()
            finally:
                os.chdir(original_cwd)
    
    @patch.dict(os.environ, {
        "LEGAL_DOC_PROCESSOR_LOG_LEVEL": "DEBUG",
        "LEGAL_DOC_PROCESSOR_LOG_DIR": "/tmp/test_logs",
    })
    def test_setup_logging_from_environment(self):
        """Test setup_logging with environment variables."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Override the environment variable for testing
            with patch.dict(os.environ, {"LEGAL_DOC_PROCESSOR_LOG_DIR": temp_dir}):
                setup_logging()
                
                # Test that logging works
                logger = get_logger(__name__)
                logger.debug("Test environment setup")
                
                # Check that log file was created in specified directory
                log_file = Path(temp_dir) / "legal_document_processor.log"
                assert log_file.exists()
                
                # Check log content
                log_content = log_file.read_text()
                log_data = json.loads(log_content.strip())
                assert log_data["message"] == "Test environment setup"
                assert log_data["level"] == "DEBUG"
    
    def test_get_logger_function(self):
        """Test the get_logger convenience function."""
        setup_logging(console_logging=True, file_logging=False)
        
        logger1 = get_logger(__name__)
        logger2 = get_logger(__name__, "component")
        
        assert logger1.name == __name__
        assert logger2.name == f"{__name__}.component"
    
    def test_log_file_processing(self):
        """Test log_file_processing utility function."""
        with tempfile.TemporaryDirectory() as temp_dir:
            setup_logging(
                log_dir=temp_dir,
                console_logging=False,
                file_logging=True,
            )
            
            logger = get_logger(__name__)
            log_file_processing(
                logger,
                "validate",
                "SCAN-document.pdf",
                file_size=1024,
                is_pdf=True,
            )
            
            # Check log content
            log_file = Path(temp_dir) / "legal_document_processor.log"
            log_content = log_file.read_text()
            log_data = json.loads(log_content.strip())
            
            assert log_data["message"] == "File processing: validate"
            assert log_data["action"] == "validate"
            assert log_data["filename"] == "SCAN-document.pdf"
            assert log_data["file_size"] == 1024
            assert log_data["is_pdf"] is True
    
    def test_log_api_call(self):
        """Test log_api_call utility function."""
        with tempfile.TemporaryDirectory() as temp_dir:
            setup_logging(
                log_dir=temp_dir,
                console_logging=False,
                file_logging=True,
            )
            
            logger = get_logger(__name__)
            log_api_call(
                logger,
                "openai",
                "classify_document",
                duration=2.5,
                success=True,
                tokens_used=150,
            )
            
            # Check log content
            log_file = Path(temp_dir) / "legal_document_processor.log"
            log_content = log_file.read_text()
            log_data = json.loads(log_content.strip())
            
            assert log_data["message"] == "API call: openai.classify_document"
            assert log_data["service"] == "openai"
            assert log_data["operation"] == "classify_document"
            assert log_data["duration"] == 2.5
            assert log_data["success"] is True
            assert log_data["tokens_used"] == 150
    
    def test_log_daemon_event(self):
        """Test log_daemon_event utility function."""
        with tempfile.TemporaryDirectory() as temp_dir:
            setup_logging(
                log_dir=temp_dir,
                console_logging=False,
                file_logging=True,
            )
            
            logger = get_logger(__name__)
            log_daemon_event(
                logger,
                "start",
                pid=12345,
                watch_directory="/path/to/watch",
            )
            
            # Check log content
            log_file = Path(temp_dir) / "legal_document_processor.log"
            log_content = log_file.read_text()
            log_data = json.loads(log_content.strip())
            
            assert log_data["message"] == "Daemon event: start"
            assert log_data["event"] == "start"
            assert log_data["pid"] == 12345
            assert log_data["watch_directory"] == "/path/to/watch"


class TestLogRotation:
    """Test cases for log rotation functionality."""
    
    def test_log_rotation(self):
        """Test that log rotation works correctly."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Set up logging with small max_bytes for testing
            setup_logging(
                log_dir=temp_dir,
                max_bytes=100,  # Very small for testing
                backup_count=2,
                console_logging=False,
                file_logging=True,
            )
            
            logger = get_logger(__name__)
            
            # Write enough logs to trigger rotation
            for i in range(20):
                logger.info(f"This is a test message number {i} with some extra content to make it longer")
            
            # Check that rotation occurred
            log_dir = Path(temp_dir)
            log_files = list(log_dir.glob("legal_document_processor.log*"))
            
            # Should have main log file plus rotated files
            assert len(log_files) > 1
            
            # Check that main log file exists
            main_log = log_dir / "legal_document_processor.log"
            assert main_log.exists()


if __name__ == "__main__":
    pytest.main([__file__])