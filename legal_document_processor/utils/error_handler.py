"""
Comprehensive error handling utilities for the Legal Document Processor.

This module provides centralized error handling strategies, retry logic,
and recovery mechanisms for all components of the system.
"""

import functools
import logging
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Type, Union
from enum import Enum
from dataclasses import dataclass
from datetime import datetime, timedelta

from ..utils.logger import get_logger

logger = get_logger(__name__)


class ErrorSeverity(Enum):
    """Error severity levels for categorizing different types of errors."""
    LOW = "low"           # Non-critical errors that don't affect core functionality
    MEDIUM = "medium"     # Errors that affect individual operations but not system stability
    HIGH = "high"         # Errors that affect system functionality but are recoverable
    CRITICAL = "critical" # Errors that require immediate attention and may cause system failure


class ErrorCategory(Enum):
    """Categories of errors for different handling strategies."""
    FILE_SYSTEM = "file_system"         # File access, permissions, disk space
    NETWORK = "network"                 # API calls, connectivity issues
    PROCESSING = "processing"           # PDF processing, AI classification
    CONFIGURATION = "configuration"    # Missing settings, invalid config
    RESOURCE = "resource"              # Memory, disk space, temp files
    VALIDATION = "validation"          # Input validation, data integrity
    EXTERNAL_SERVICE = "external_service"  # OpenAI API, third-party services


@dataclass
class ErrorContext:
    """Context information for error handling and recovery."""
    component: str
    operation: str
    error_type: Type[Exception]
    error_message: str
    severity: ErrorSeverity
    category: ErrorCategory
    timestamp: datetime
    retry_count: int = 0
    max_retries: int = 3
    backoff_factor: float = 1.0
    context_data: Optional[Dict[str, Any]] = None


class RetryStrategy:
    """Defines retry strategies for different types of errors."""
    
    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        backoff_factor: float = 2.0,
        jitter: bool = True
    ):
        """
        Initialize retry strategy.
        
        Args:
            max_retries: Maximum number of retry attempts
            base_delay: Base delay between retries in seconds
            max_delay: Maximum delay between retries in seconds
            backoff_factor: Exponential backoff multiplier
            jitter: Whether to add random jitter to delays
        """
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.backoff_factor = backoff_factor
        self.jitter = jitter
    
    def get_delay(self, attempt: int) -> float:
        """
        Calculate delay for a given retry attempt.
        
        Args:
            attempt: Current retry attempt number (0-based)
            
        Returns:
            Delay in seconds before next retry
        """
        delay = self.base_delay * (self.backoff_factor ** attempt)
        delay = min(delay, self.max_delay)
        
        if self.jitter:
            import random
            # Add ±25% jitter
            jitter_range = delay * 0.25
            delay += random.uniform(-jitter_range, jitter_range)
        
        return max(0, delay)


class ErrorHandler:
    """Centralized error handler with retry logic and recovery strategies."""
    
    # Default retry strategies for different error categories
    DEFAULT_STRATEGIES = {
        ErrorCategory.NETWORK: RetryStrategy(max_retries=3, base_delay=1.0, backoff_factor=2.0),
        ErrorCategory.EXTERNAL_SERVICE: RetryStrategy(max_retries=3, base_delay=2.0, backoff_factor=2.0),
        ErrorCategory.FILE_SYSTEM: RetryStrategy(max_retries=2, base_delay=0.5, backoff_factor=1.5),
        ErrorCategory.PROCESSING: RetryStrategy(max_retries=1, base_delay=1.0, backoff_factor=1.0),
        ErrorCategory.RESOURCE: RetryStrategy(max_retries=2, base_delay=1.0, backoff_factor=1.5),
        ErrorCategory.VALIDATION: RetryStrategy(max_retries=0, base_delay=0.0, backoff_factor=1.0),
        ErrorCategory.CONFIGURATION: RetryStrategy(max_retries=0, base_delay=0.0, backoff_factor=1.0),
    }
    
    def __init__(self):
        """Initialize the error handler."""
        self.error_history: List[ErrorContext] = []
        self.recovery_callbacks: Dict[ErrorCategory, List[Callable]] = {}
        self.custom_strategies: Dict[str, RetryStrategy] = {}
    
    def register_recovery_callback(self, category: ErrorCategory, callback: Callable):
        """
        Register a recovery callback for a specific error category.
        
        Args:
            category: Error category to handle
            callback: Function to call for recovery
        """
        if category not in self.recovery_callbacks:
            self.recovery_callbacks[category] = []
        self.recovery_callbacks[category].append(callback)
    
    def set_custom_strategy(self, operation: str, strategy: RetryStrategy):
        """
        Set a custom retry strategy for a specific operation.
        
        Args:
            operation: Operation name
            strategy: Custom retry strategy
        """
        self.custom_strategies[operation] = strategy
    
    def handle_error(self, error_context: ErrorContext) -> bool:
        """
        Handle an error with appropriate retry and recovery logic.
        
        Args:
            error_context: Context information about the error
            
        Returns:
            True if error was handled and operation should be retried, False otherwise
        """
        # Record error in history
        self.error_history.append(error_context)
        
        # Log the error
        self._log_error(error_context)
        
        # Determine if we should retry
        if self._should_retry(error_context):
            # Execute recovery callbacks
            self._execute_recovery_callbacks(error_context)
            return True
        
        return False
    
    def _should_retry(self, error_context: ErrorContext) -> bool:
        """
        Determine if an operation should be retried based on error context.
        
        Args:
            error_context: Error context information
            
        Returns:
            True if operation should be retried, False otherwise
        """
        # Get retry strategy
        strategy = self._get_retry_strategy(error_context)
        
        # Check if we've exceeded max retries
        if error_context.retry_count >= strategy.max_retries:
            logger.warning(f"Max retries ({strategy.max_retries}) exceeded for {error_context.operation}")
            return False
        
        # Check if error type is retryable
        if not self._is_retryable_error(error_context):
            logger.info(f"Error type {error_context.error_type.__name__} is not retryable")
            return False
        
        return True
    
    def _get_retry_strategy(self, error_context: ErrorContext) -> RetryStrategy:
        """
        Get the appropriate retry strategy for an error context.
        
        Args:
            error_context: Error context information
            
        Returns:
            Retry strategy to use
        """
        # Check for custom strategy first
        if error_context.operation in self.custom_strategies:
            return self.custom_strategies[error_context.operation]
        
        # Use default strategy for category
        return self.DEFAULT_STRATEGIES.get(
            error_context.category,
            RetryStrategy(max_retries=1, base_delay=1.0)
        )
    
    def _is_retryable_error(self, error_context: ErrorContext) -> bool:
        """
        Determine if an error type is retryable.
        
        Args:
            error_context: Error context information
            
        Returns:
            True if error is retryable, False otherwise
        """
        # Configuration and validation errors are generally not retryable
        if error_context.category in [ErrorCategory.CONFIGURATION, ErrorCategory.VALIDATION]:
            return False
        
        # Check specific error types that are not retryable
        non_retryable_errors = [
            ValueError,
            TypeError,
            AttributeError,
            KeyError,
            FileNotFoundError,  # File doesn't exist - retrying won't help
        ]
        
        if error_context.error_type in non_retryable_errors:
            return False
        
        # Network and external service errors are generally retryable
        if error_context.category in [ErrorCategory.NETWORK, ErrorCategory.EXTERNAL_SERVICE]:
            return True
        
        # File system errors might be retryable (permissions, temporary locks)
        if error_context.category == ErrorCategory.FILE_SYSTEM:
            retryable_fs_errors = [
                PermissionError,
                OSError,
                IOError,
            ]
            return error_context.error_type in retryable_fs_errors
        
        # Default to retryable for other categories
        return True
    
    def _execute_recovery_callbacks(self, error_context: ErrorContext):
        """
        Execute recovery callbacks for the error category.
        
        Args:
            error_context: Error context information
        """
        callbacks = self.recovery_callbacks.get(error_context.category, [])
        
        for callback in callbacks:
            try:
                logger.debug(f"Executing recovery callback for {error_context.category.value}")
                callback(error_context)
            except Exception as e:
                logger.error(f"Recovery callback failed: {str(e)}")
    
    def _log_error(self, error_context: ErrorContext):
        """
        Log error information based on severity.
        
        Args:
            error_context: Error context information
        """
        log_message = (
            f"Error in {error_context.component}.{error_context.operation}: "
            f"{error_context.error_message} "
            f"(attempt {error_context.retry_count + 1}/{error_context.max_retries + 1})"
        )
        
        if error_context.severity == ErrorSeverity.CRITICAL:
            logger.critical(log_message)
        elif error_context.severity == ErrorSeverity.HIGH:
            logger.error(log_message)
        elif error_context.severity == ErrorSeverity.MEDIUM:
            logger.warning(log_message)
        else:
            logger.info(log_message)
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about handled errors.
        
        Returns:
            Dictionary containing error statistics
        """
        if not self.error_history:
            return {
                "total_errors": 0,
                "by_category": {},
                "by_severity": {},
                "by_component": {},
                "recent_errors": []
            }
        
        # Count errors by category
        by_category = {}
        for error in self.error_history:
            category = error.category.value
            by_category[category] = by_category.get(category, 0) + 1
        
        # Count errors by severity
        by_severity = {}
        for error in self.error_history:
            severity = error.severity.value
            by_severity[severity] = by_severity.get(severity, 0) + 1
        
        # Count errors by component
        by_component = {}
        for error in self.error_history:
            component = error.component
            by_component[component] = by_component.get(component, 0) + 1
        
        # Get recent errors (last 10)
        recent_errors = [
            {
                "timestamp": error.timestamp.isoformat(),
                "component": error.component,
                "operation": error.operation,
                "category": error.category.value,
                "severity": error.severity.value,
                "message": error.error_message,
                "retry_count": error.retry_count
            }
            for error in self.error_history[-10:]
        ]
        
        return {
            "total_errors": len(self.error_history),
            "by_category": by_category,
            "by_severity": by_severity,
            "by_component": by_component,
            "recent_errors": recent_errors
        }
    
    def clear_error_history(self, older_than: Optional[timedelta] = None):
        """
        Clear error history, optionally keeping recent errors.
        
        Args:
            older_than: Only clear errors older than this timedelta
        """
        if older_than is None:
            self.error_history.clear()
        else:
            cutoff_time = datetime.now() - older_than
            self.error_history = [
                error for error in self.error_history
                if error.timestamp > cutoff_time
            ]


# Global error handler instance
_global_error_handler = ErrorHandler()


def get_error_handler() -> ErrorHandler:
    """Get the global error handler instance."""
    return _global_error_handler


def with_error_handling(
    component: str,
    operation: str,
    category: ErrorCategory,
    severity: ErrorSeverity = ErrorSeverity.MEDIUM,
    max_retries: Optional[int] = None,
    context_data: Optional[Dict[str, Any]] = None
):
    """
    Decorator for adding comprehensive error handling to functions.
    
    Args:
        component: Component name for logging
        operation: Operation name for logging
        category: Error category for retry strategy
        severity: Error severity level
        max_retries: Override max retries for this operation
        context_data: Additional context data
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            error_handler = get_error_handler()
            
            # Set custom retry strategy if max_retries is specified
            if max_retries is not None:
                strategy = RetryStrategy(max_retries=max_retries)
                error_handler.set_custom_strategy(f"{component}.{operation}", strategy)
            
            retry_count = 0
            
            while True:
                try:
                    return func(*args, **kwargs)
                
                except Exception as e:
                    error_context = ErrorContext(
                        component=component,
                        operation=operation,
                        error_type=type(e),
                        error_message=str(e),
                        severity=severity,
                        category=category,
                        timestamp=datetime.now(),
                        retry_count=retry_count,
                        context_data=context_data
                    )
                    
                    # Handle the error
                    should_retry = error_handler.handle_error(error_context)
                    
                    if not should_retry:
                        # Re-raise the original exception
                        raise
                    
                    # Calculate delay and wait before retry
                    strategy = error_handler._get_retry_strategy(error_context)
                    delay = strategy.get_delay(retry_count)
                    
                    if delay > 0:
                        logger.info(f"Retrying {operation} in {delay:.2f} seconds...")
                        time.sleep(delay)
                    
                    retry_count += 1
        
        return wrapper
    return decorator


def handle_critical_error(component: str, operation: str, error: Exception, context_data: Optional[Dict[str, Any]] = None):
    """
    Handle critical errors that require immediate attention.
    
    Args:
        component: Component where error occurred
        operation: Operation that failed
        error: The exception that occurred
        context_data: Additional context information
    """
    error_handler = get_error_handler()
    
    error_context = ErrorContext(
        component=component,
        operation=operation,
        error_type=type(error),
        error_message=str(error),
        severity=ErrorSeverity.CRITICAL,
        category=ErrorCategory.PROCESSING,  # Default category
        timestamp=datetime.now(),
        retry_count=0,
        max_retries=0,  # Critical errors are not retried
        context_data=context_data
    )
    
    error_handler.handle_error(error_context)


def is_transient_error(error: Exception) -> bool:
    """
    Determine if an error is likely transient and worth retrying.
    
    Args:
        error: The exception to check
        
    Returns:
        True if error is likely transient, False otherwise
    """
    # Network-related errors are usually transient
    transient_error_types = [
        ConnectionError,
        TimeoutError,
        OSError,  # Can include network issues
        IOError,  # File system issues that might be temporary
    ]
    
    # Check error type
    if type(error) in transient_error_types:
        return True
    
    # Check error message for transient indicators
    transient_indicators = [
        "timeout",
        "connection",
        "network",
        "temporary",
        "temporarily",
        "busy",
        "locked",
        "rate limit",
        "service unavailable",
        "internal server error"
    ]
    
    error_message = str(error).lower()
    return any(indicator in error_message for indicator in transient_indicators)