"""
Logging configuration and utilities for the Legal Document Processor.

This module provides structured JSON logging with rotation and different log levels
for various components of the system.
"""

import json
import logging
import logging.handlers
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


class JSONFormatter(logging.Formatter):
    """Custom formatter that outputs structured JSON logs."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add exception information if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields if present
        if hasattr(record, 'extra_fields'):
            log_entry.update(record.extra_fields)
            
        return json.dumps(log_entry, ensure_ascii=False)


class LoggerConfig:
    """Configuration class for logging setup."""
    
    def __init__(
        self,
        log_level: str = "INFO",
        log_dir: Optional[str] = None,
        max_bytes: int = 10 * 1024 * 1024,  # 10MB
        backup_count: int = 5,
        console_logging: bool = True,
        file_logging: bool = True,
    ):
        """
        Initialize logging configuration.
        
        Args:
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            log_dir: Directory for log files (defaults to ./logs)
            max_bytes: Maximum size of each log file before rotation
            backup_count: Number of backup files to keep
            console_logging: Whether to enable console logging
            file_logging: Whether to enable file logging
        """
        self.log_level = getattr(logging, log_level.upper())
        self.log_dir = Path(log_dir) if log_dir else Path("logs")
        self.max_bytes = max_bytes
        self.backup_count = backup_count
        self.console_logging = console_logging
        self.file_logging = file_logging
        
        # Ensure log directory exists
        if self.file_logging:
            self.log_dir.mkdir(exist_ok=True)


class LoggerManager:
    """Manages logger configuration and provides logging utilities."""
    
    _instance: Optional['LoggerManager'] = None
    _initialized: bool = False
    
    def __new__(cls) -> 'LoggerManager':
        """Singleton pattern implementation."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize the logger manager."""
        if not self._initialized:
            self.config: Optional[LoggerConfig] = None
            self._loggers: Dict[str, logging.Logger] = {}
            LoggerManager._initialized = True
    
    def setup_logging(self, config: LoggerConfig) -> None:
        """
        Set up logging configuration for the application.
        
        Args:
            config: LoggerConfig instance with logging settings
        """
        self.config = config
        
        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(config.log_level)
        
        # Clear existing handlers
        root_logger.handlers.clear()
        
        # Create JSON formatter
        json_formatter = JSONFormatter()
        
        # Set up console handler
        if config.console_logging:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(config.log_level)
            console_handler.setFormatter(json_formatter)
            root_logger.addHandler(console_handler)
        
        # Set up file handler with rotation
        if config.file_logging:
            log_file = config.log_dir / "legal_document_processor.log"
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=config.max_bytes,
                backupCount=config.backup_count,
                encoding='utf-8'
            )
            file_handler.setLevel(config.log_level)
            file_handler.setFormatter(json_formatter)
            root_logger.addHandler(file_handler)
    
    def get_logger(self, name: str, component: Optional[str] = None) -> logging.Logger:
        """
        Get a logger instance for a specific component.
        
        Args:
            name: Logger name (usually __name__)
            component: Component name for categorization
            
        Returns:
            Configured logger instance
        """
        logger_key = f"{name}.{component}" if component else name
        
        if logger_key not in self._loggers:
            logger = logging.getLogger(logger_key)
            self._loggers[logger_key] = logger
        
        return self._loggers[logger_key]
    
    def log_with_context(
        self,
        logger: logging.Logger,
        level: int,
        message: str,
        **context: Any
    ) -> None:
        """
        Log a message with additional context fields.
        
        Args:
            logger: Logger instance
            level: Logging level
            message: Log message
            **context: Additional context fields to include
        """
        # Create a log record with extra fields
        record = logger.makeRecord(
            logger.name,
            level,
            "",
            0,
            message,
            (),
            None
        )
        record.extra_fields = context
        logger.handle(record)


# Global logger manager instance
logger_manager = LoggerManager()


def setup_logging(
    log_level: str = None,
    log_dir: str = None,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
    console_logging: bool = True,
    file_logging: bool = True,
) -> None:
    """
    Convenience function to set up logging.
    
    Args:
        log_level: Logging level from environment or default to INFO
        log_dir: Log directory path
        max_bytes: Maximum log file size before rotation
        backup_count: Number of backup files to keep
        console_logging: Enable console logging
        file_logging: Enable file logging
    """
    # Get log level from environment if not provided
    if log_level is None:
        log_level = os.getenv("LEGAL_DOC_PROCESSOR_LOG_LEVEL", "INFO")
    
    # Get log directory from environment if not provided
    if log_dir is None:
        log_dir = os.getenv("LEGAL_DOC_PROCESSOR_LOG_DIR", "logs")
    
    config = LoggerConfig(
        log_level=log_level,
        log_dir=log_dir,
        max_bytes=max_bytes,
        backup_count=backup_count,
        console_logging=console_logging,
        file_logging=file_logging,
    )
    
    logger_manager.setup_logging(config)


def get_logger(name: str, component: Optional[str] = None) -> logging.Logger:
    """
    Get a logger instance.
    
    Args:
        name: Logger name (usually __name__)
        component: Component name for categorization
        
    Returns:
        Configured logger instance
    """
    return logger_manager.get_logger(name, component)


def log_file_processing(
    logger: logging.Logger,
    action: str,
    filename: str,
    **context: Any
) -> None:
    """
    Log file processing activities with structured context.
    
    Args:
        logger: Logger instance
        action: Action being performed
        filename: Name of the file being processed
        **context: Additional context information
    """
    logger_manager.log_with_context(
        logger,
        logging.INFO,
        f"File processing: {action}",
        action=action,
        filename=filename,
        **context
    )


def log_api_call(
    logger: logging.Logger,
    service: str,
    operation: str,
    duration: Optional[float] = None,
    success: bool = True,
    **context: Any
) -> None:
    """
    Log API calls with structured context.
    
    Args:
        logger: Logger instance
        service: Service name (e.g., 'openai')
        operation: Operation being performed
        duration: Duration of the API call in seconds
        success: Whether the API call was successful
        **context: Additional context information
    """
    logger_manager.log_with_context(
        logger,
        logging.INFO,
        f"API call: {service}.{operation}",
        service=service,
        operation=operation,
        duration=duration,
        success=success,
        **context
    )


def log_daemon_event(
    logger: logging.Logger,
    event: str,
    **context: Any
) -> None:
    """
    Log daemon lifecycle events.
    
    Args:
        logger: Logger instance
        event: Event type (start, stop, error, etc.)
        **context: Additional context information
    """
    logger_manager.log_with_context(
        logger,
        logging.INFO,
        f"Daemon event: {event}",
        event=event,
        **context
    )