"""
Tests for the error handling utilities.

This module contains comprehensive tests for the ErrorHandler class,
retry strategies, error categorization, and recovery mechanisms.
"""

import time
import unittest
from unittest.mock import Mock, patch, call
from datetime import datetime, timedelta

from legal_document_processor.utils.error_handler import (
    ErrorHandler, ErrorContext, ErrorSeverity, ErrorCategory,
    RetryStrategy, with_error_handling, get_error_handler,
    handle_critical_error, is_transient_error
)


class TestRetryStrategy(unittest.TestCase):
    """Test cases for the RetryStrategy class."""
    
    def test_retry_strategy_initialization(self):
        """Test retry strategy initialization with default values."""
        strategy = RetryStrategy()
        
        self.assertEqual(strategy.max_retries, 3)
        self.assertEqual(strategy.base_delay, 1.0)
        self.assertEqual(strategy.max_delay, 60.0)
        self.assertEqual(strategy.backoff_factor, 2.0)
        self.assertTrue(strategy.jitter)
    
    def test_retry_strategy_custom_values(self):
        """Test retry strategy initialization with custom values."""
        strategy = RetryStrategy(
            max_retries=5,
            base_delay=0.5,
            max_delay=30.0,
            backoff_factor=1.5,
            jitter=False
        )
        
        self.assertEqual(strategy.max_retries, 5)
        self.assertEqual(strategy.base_delay, 0.5)
        self.assertEqual(strategy.max_delay, 30.0)
        self.assertEqual(strategy.backoff_factor, 1.5)
        self.assertFalse(strategy.jitter)
    
    def test_get_delay_exponential_backoff(self):
        """Test exponential backoff delay calculation."""
        strategy = RetryStrategy(base_delay=1.0, backoff_factor=2.0, jitter=False)
        
        # Test exponential backoff
        self.assertEqual(strategy.get_delay(0), 1.0)  # 1.0 * 2^0
        self.assertEqual(strategy.get_delay(1), 2.0)  # 1.0 * 2^1
        self.assertEqual(strategy.get_delay(2), 4.0)  # 1.0 * 2^2
        self.assertEqual(strategy.get_delay(3), 8.0)  # 1.0 * 2^3
    
    def test_get_delay_max_delay_cap(self):
        """Test that delay is capped at max_delay."""
        strategy = RetryStrategy(base_delay=1.0, max_delay=5.0, backoff_factor=2.0, jitter=False)
        
        # Should be capped at max_delay
        self.assertEqual(strategy.get_delay(10), 5.0)
    
    def test_get_delay_with_jitter(self):
        """Test delay calculation with jitter."""
        strategy = RetryStrategy(base_delay=2.0, backoff_factor=1.0, jitter=True)
        
        # With jitter, delay should vary around base_delay
        delays = [strategy.get_delay(0) for _ in range(10)]
        
        # All delays should be positive
        self.assertTrue(all(delay >= 0 for delay in delays))
        
        # Should have some variation (not all the same)
        self.assertTrue(len(set(delays)) > 1)


class TestErrorContext(unittest.TestCase):
    """Test cases for the ErrorContext dataclass."""
    
    def test_error_context_creation(self):
        """Test error context creation with required fields."""
        context = ErrorContext(
            component="TestComponent",
            operation="test_operation",
            error_type=ValueError,
            error_message="Test error",
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.VALIDATION,
            timestamp=datetime.now()
        )
        
        self.assertEqual(context.component, "TestComponent")
        self.assertEqual(context.operation, "test_operation")
        self.assertEqual(context.error_type, ValueError)
        self.assertEqual(context.error_message, "Test error")
        self.assertEqual(context.severity, ErrorSeverity.MEDIUM)
        self.assertEqual(context.category, ErrorCategory.VALIDATION)
        self.assertEqual(context.retry_count, 0)
        self.assertEqual(context.max_retries, 3)
        self.assertIsNone(context.context_data)


class TestErrorHandler(unittest.TestCase):
    """Test cases for the ErrorHandler class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.error_handler = ErrorHandler()
    
    def test_error_handler_initialization(self):
        """Test error handler initialization."""
        self.assertEqual(len(self.error_handler.error_history), 0)
        self.assertEqual(len(self.error_handler.recovery_callbacks), 0)
        self.assertEqual(len(self.error_handler.custom_strategies), 0)
    
    def test_register_recovery_callback(self):
        """Test registering recovery callbacks."""
        callback = Mock()
        
        self.error_handler.register_recovery_callback(ErrorCategory.NETWORK, callback)
        
        self.assertIn(ErrorCategory.NETWORK, self.error_handler.recovery_callbacks)
        self.assertIn(callback, self.error_handler.recovery_callbacks[ErrorCategory.NETWORK])
    
    def test_set_custom_strategy(self):
        """Test setting custom retry strategies."""
        strategy = RetryStrategy(max_retries=5)
        
        self.error_handler.set_custom_strategy("test_operation", strategy)
        
        self.assertIn("test_operation", self.error_handler.custom_strategies)
        self.assertEqual(self.error_handler.custom_strategies["test_operation"], strategy)
    
    def test_handle_error_retryable(self):
        """Test handling a retryable error."""
        error_context = ErrorContext(
            component="TestComponent",
            operation="test_operation",
            error_type=ConnectionError,
            error_message="Network error",
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.NETWORK,
            timestamp=datetime.now(),
            retry_count=0
        )
        
        should_retry = self.error_handler.handle_error(error_context)
        
        self.assertTrue(should_retry)
        self.assertEqual(len(self.error_handler.error_history), 1)
    
    def test_handle_error_non_retryable(self):
        """Test handling a non-retryable error."""
        error_context = ErrorContext(
            component="TestComponent",
            operation="test_operation",
            error_type=ValueError,
            error_message="Invalid input",
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.VALIDATION,
            timestamp=datetime.now(),
            retry_count=0
        )
        
        should_retry = self.error_handler.handle_error(error_context)
        
        self.assertFalse(should_retry)
        self.assertEqual(len(self.error_handler.error_history), 1)
    
    def test_handle_error_max_retries_exceeded(self):
        """Test handling error when max retries exceeded."""
        error_context = ErrorContext(
            component="TestComponent",
            operation="test_operation",
            error_type=ConnectionError,
            error_message="Network error",
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.NETWORK,
            timestamp=datetime.now(),
            retry_count=5,  # Exceeds default max_retries of 3
            max_retries=3
        )
        
        should_retry = self.error_handler.handle_error(error_context)
        
        self.assertFalse(should_retry)
    
    def test_execute_recovery_callbacks(self):
        """Test execution of recovery callbacks."""
        callback1 = Mock()
        callback2 = Mock()
        
        self.error_handler.register_recovery_callback(ErrorCategory.NETWORK, callback1)
        self.error_handler.register_recovery_callback(ErrorCategory.NETWORK, callback2)
        
        error_context = ErrorContext(
            component="TestComponent",
            operation="test_operation",
            error_type=ConnectionError,
            error_message="Network error",
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.NETWORK,
            timestamp=datetime.now()
        )
        
        self.error_handler.handle_error(error_context)
        
        callback1.assert_called_once_with(error_context)
        callback2.assert_called_once_with(error_context)
    
    def test_get_error_statistics_empty(self):
        """Test getting error statistics when no errors recorded."""
        stats = self.error_handler.get_error_statistics()
        
        self.assertEqual(stats["total_errors"], 0)
        self.assertEqual(stats["by_category"], {})
        self.assertEqual(stats["by_severity"], {})
        self.assertEqual(stats["by_component"], {})
        self.assertEqual(stats["recent_errors"], [])
    
    def test_get_error_statistics_with_errors(self):
        """Test getting error statistics with recorded errors."""
        # Add some test errors
        error1 = ErrorContext(
            component="Component1",
            operation="op1",
            error_type=ValueError,
            error_message="Error 1",
            severity=ErrorSeverity.HIGH,
            category=ErrorCategory.VALIDATION,
            timestamp=datetime.now()
        )
        
        error2 = ErrorContext(
            component="Component2",
            operation="op2",
            error_type=ConnectionError,
            error_message="Error 2",
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.NETWORK,
            timestamp=datetime.now()
        )
        
        self.error_handler.handle_error(error1)
        self.error_handler.handle_error(error2)
        
        stats = self.error_handler.get_error_statistics()
        
        self.assertEqual(stats["total_errors"], 2)
        self.assertEqual(stats["by_category"]["validation"], 1)
        self.assertEqual(stats["by_category"]["network"], 1)
        self.assertEqual(stats["by_severity"]["high"], 1)
        self.assertEqual(stats["by_severity"]["medium"], 1)
        self.assertEqual(stats["by_component"]["Component1"], 1)
        self.assertEqual(stats["by_component"]["Component2"], 1)
        self.assertEqual(len(stats["recent_errors"]), 2)
    
    def test_clear_error_history(self):
        """Test clearing error history."""
        # Add a test error
        error_context = ErrorContext(
            component="TestComponent",
            operation="test_operation",
            error_type=ValueError,
            error_message="Test error",
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.VALIDATION,
            timestamp=datetime.now()
        )
        
        self.error_handler.handle_error(error_context)
        self.assertEqual(len(self.error_handler.error_history), 1)
        
        # Clear history
        self.error_handler.clear_error_history()
        self.assertEqual(len(self.error_handler.error_history), 0)
    
    def test_clear_error_history_with_age_filter(self):
        """Test clearing error history with age filter."""
        # Add old error
        old_error = ErrorContext(
            component="TestComponent",
            operation="test_operation",
            error_type=ValueError,
            error_message="Old error",
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.VALIDATION,
            timestamp=datetime.now() - timedelta(hours=2)
        )
        
        # Add recent error
        recent_error = ErrorContext(
            component="TestComponent",
            operation="test_operation",
            error_type=ValueError,
            error_message="Recent error",
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.VALIDATION,
            timestamp=datetime.now()
        )
        
        self.error_handler.handle_error(old_error)
        self.error_handler.handle_error(recent_error)
        self.assertEqual(len(self.error_handler.error_history), 2)
        
        # Clear errors older than 1 hour
        self.error_handler.clear_error_history(older_than=timedelta(hours=1))
        
        # Should only have the recent error
        self.assertEqual(len(self.error_handler.error_history), 1)
        self.assertEqual(self.error_handler.error_history[0].error_message, "Recent error")


class TestErrorHandlingDecorator(unittest.TestCase):
    """Test cases for the error handling decorator."""
    
    def setUp(self):
        """Set up test fixtures."""
        # Clear global error handler
        global_handler = get_error_handler()
        global_handler.clear_error_history()
    
    def test_decorator_success(self):
        """Test decorator with successful function execution."""
        @with_error_handling(
            component="TestComponent",
            operation="test_function",
            category=ErrorCategory.PROCESSING,
            severity=ErrorSeverity.MEDIUM
        )
        def test_function():
            return "success"
        
        result = test_function()
        self.assertEqual(result, "success")
        
        # No errors should be recorded
        error_handler = get_error_handler()
        self.assertEqual(len(error_handler.error_history), 0)
    
    def test_decorator_with_retryable_error(self):
        """Test decorator with retryable error that eventually succeeds."""
        call_count = 0
        
        @with_error_handling(
            component="TestComponent",
            operation="test_function",
            category=ErrorCategory.NETWORK,
            severity=ErrorSeverity.MEDIUM,
            max_retries=2
        )
        def test_function():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("Network error")
            return "success"
        
        with patch('time.sleep'):  # Mock sleep to speed up test
            result = test_function()
        
        self.assertEqual(result, "success")
        self.assertEqual(call_count, 3)  # Should have been called 3 times
        
        # Should have recorded 2 errors (the failed attempts)
        error_handler = get_error_handler()
        self.assertEqual(len(error_handler.error_history), 2)
    
    def test_decorator_with_non_retryable_error(self):
        """Test decorator with non-retryable error."""
        @with_error_handling(
            component="TestComponent",
            operation="test_function",
            category=ErrorCategory.VALIDATION,
            severity=ErrorSeverity.MEDIUM
        )
        def test_function():
            raise ValueError("Invalid input")
        
        with self.assertRaises(ValueError):
            test_function()
        
        # Should have recorded 1 error
        error_handler = get_error_handler()
        self.assertEqual(len(error_handler.error_history), 1)
    
    def test_decorator_max_retries_exceeded(self):
        """Test decorator when max retries are exceeded."""
        @with_error_handling(
            component="TestComponent",
            operation="test_function",
            category=ErrorCategory.NETWORK,
            severity=ErrorSeverity.MEDIUM,
            max_retries=2
        )
        def test_function():
            raise ConnectionError("Persistent network error")
        
        with patch('time.sleep'):  # Mock sleep to speed up test
            with self.assertRaises(ConnectionError):
                test_function()
        
        # Should have recorded errors for each attempt (initial + retries)
        error_handler = get_error_handler()
        self.assertGreaterEqual(len(error_handler.error_history), 3)


class TestUtilityFunctions(unittest.TestCase):
    """Test cases for utility functions."""
    
    def test_handle_critical_error(self):
        """Test handling critical errors."""
        error_handler = get_error_handler()
        error_handler.clear_error_history()
        
        test_error = ValueError("Critical error")
        context_data = {"key": "value"}
        
        handle_critical_error("TestComponent", "test_operation", test_error, context_data)
        
        # Should have recorded 1 critical error
        self.assertEqual(len(error_handler.error_history), 1)
        
        recorded_error = error_handler.error_history[0]
        self.assertEqual(recorded_error.component, "TestComponent")
        self.assertEqual(recorded_error.operation, "test_operation")
        self.assertEqual(recorded_error.error_type, ValueError)
        self.assertEqual(recorded_error.severity, ErrorSeverity.CRITICAL)
        self.assertEqual(recorded_error.context_data, context_data)
    
    def test_is_transient_error_by_type(self):
        """Test transient error detection by error type."""
        # Transient errors
        self.assertTrue(is_transient_error(ConnectionError("Connection failed")))
        self.assertTrue(is_transient_error(TimeoutError("Request timed out")))
        self.assertTrue(is_transient_error(OSError("OS error")))
        self.assertTrue(is_transient_error(IOError("IO error")))
        
        # Non-transient errors
        self.assertFalse(is_transient_error(ValueError("Invalid value")))
        self.assertFalse(is_transient_error(TypeError("Type error")))
        self.assertFalse(is_transient_error(KeyError("Key not found")))
    
    def test_is_transient_error_by_message(self):
        """Test transient error detection by error message."""
        # Transient error messages
        transient_messages = [
            "Connection timeout",
            "Network unreachable",
            "Service temporarily unavailable",
            "Resource busy",
            "File locked",
            "Rate limit exceeded",
            "Internal server error"
        ]
        
        for message in transient_messages:
            error = Exception(message)
            self.assertTrue(is_transient_error(error), f"Should be transient: {message}")
        
        # Non-transient error messages
        non_transient_messages = [
            "Invalid input format",
            "Permission denied",
            "File not found",
            "Authentication failed"
        ]
        
        for message in non_transient_messages:
            error = Exception(message)
            self.assertFalse(is_transient_error(error), f"Should not be transient: {message}")


if __name__ == '__main__':
    unittest.main()