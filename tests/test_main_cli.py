"""
Tests for the main CLI interface.

This module tests the command-line interface functionality including
argument parsing, daemon management, and command handling.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock, mock_open
import argparse
import json
import os
import signal
import tempfile
from pathlib import Path

from legal_document_processor.main import (
    DaemonManager,
    create_argument_parser,
    load_configuration,
    handle_start_command,
    handle_stop_command,
    handle_status_command,
    main
)
from legal_document_processor.config.config import Config


class TestArgumentParser(unittest.TestCase):
    """Test the command-line argument parser."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.parser = create_argument_parser()
    
    def test_start_command_basic(self):
        """Test basic start command parsing."""
        args = self.parser.parse_args(['start'])
        self.assertEqual(args.command, 'start')
        self.assertFalse(args.detach)
    
    def test_start_command_with_detach(self):
        """Test start command with detach flag."""
        args = self.parser.parse_args(['start', '--detach'])
        self.assertEqual(args.command, 'start')
        self.assertTrue(args.detach)
    
    def test_start_command_with_options(self):
        """Test start command with various options."""
        args = self.parser.parse_args([
            'start',
            '--watch-dir', '/test/path',
            '--log-level', 'DEBUG',
            '--temp-dir', '/tmp/test'
        ])
        self.assertEqual(args.command, 'start')
        self.assertEqual(args.watch_dir, '/test/path')
        self.assertEqual(args.log_level, 'DEBUG')
        self.assertEqual(args.temp_dir, '/tmp/test')
    
    def test_stop_command(self):
        """Test stop command parsing."""
        args = self.parser.parse_args(['stop'])
        self.assertEqual(args.command, 'stop')
    
    def test_status_command_basic(self):
        """Test basic status command parsing."""
        args = self.parser.parse_args(['status'])
        self.assertEqual(args.command, 'status')
        self.assertFalse(args.json)
    
    def test_status_command_with_json(self):
        """Test status command with JSON output."""
        args = self.parser.parse_args(['status', '--json'])
        self.assertEqual(args.command, 'status')
        self.assertTrue(args.json)
    
    def test_invalid_log_level(self):
        """Test that invalid log level raises error."""
        with self.assertRaises(SystemExit):
            self.parser.parse_args(['start', '--log-level', 'INVALID'])
    
    def test_no_command(self):
        """Test parsing with no command specified."""
        args = self.parser.parse_args([])
        self.assertIsNone(args.command)


class TestLoadConfiguration(unittest.TestCase):
    """Test configuration loading from environment and arguments."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_env = {
            'LEGAL_DOC_PROCESSOR_WATCH_DIR': '/test/watch',
            'LEGAL_DOC_PROCESSOR_OPENAI_API_KEY': 'sk-test123',
            'LEGAL_DOC_PROCESSOR_LOG_LEVEL': 'INFO',
            'LEGAL_DOC_PROCESSOR_RETRY_ATTEMPTS': '3',
            'LEGAL_DOC_PROCESSOR_TEMP_DIR': '/tmp/test'
        }
    
    @patch.dict(os.environ, {}, clear=True)
    def test_missing_required_env_vars(self):
        """Test that missing required environment variables raise error."""
        args = argparse.Namespace()
        
        with self.assertRaises(ValueError) as context:
            load_configuration(args)
        
        self.assertIn("LEGAL_DOC_PROCESSOR_WATCH_DIR", str(context.exception))
    
    @patch.dict(os.environ)
    @patch('os.path.exists')
    @patch('os.path.isdir')
    def test_load_from_environment(self, mock_isdir, mock_exists):
        """Test loading configuration from environment variables."""
        # Setup environment
        os.environ.update(self.test_env)
        mock_exists.return_value = True
        mock_isdir.return_value = True
        
        args = argparse.Namespace()
        config = load_configuration(args)
        
        self.assertEqual(config.watch_directory, '/test/watch')
        self.assertEqual(config.openai_api_key, 'sk-test123')
        self.assertEqual(config.log_level, 'INFO')
        self.assertEqual(config.retry_attempts, 3)
        self.assertEqual(config.temp_dir, '/tmp/test')
    
    @patch.dict(os.environ)
    @patch('os.path.exists')
    @patch('os.path.isdir')
    def test_command_line_overrides(self, mock_isdir, mock_exists):
        """Test that command-line arguments override environment variables."""
        # Setup environment
        os.environ.update(self.test_env)
        mock_exists.return_value = True
        mock_isdir.return_value = True
        
        args = argparse.Namespace(
            watch_dir='/override/watch',
            log_level='DEBUG',
            temp_dir='/override/temp'
        )
        
        config = load_configuration(args)
        
        self.assertEqual(config.watch_directory, '/override/watch')
        self.assertEqual(config.log_level, 'DEBUG')
        self.assertEqual(config.temp_dir, '/override/temp')
        # Environment values should still be used for non-overridden settings
        self.assertEqual(config.openai_api_key, 'sk-test123')
    
    @patch.dict(os.environ)
    @patch('os.path.exists')
    def test_invalid_watch_directory(self, mock_exists):
        """Test that invalid watch directory raises error."""
        os.environ.update(self.test_env)
        mock_exists.return_value = False
        
        args = argparse.Namespace()
        
        with self.assertRaises(ValueError) as context:
            load_configuration(args)
        
        self.assertIn("Watch directory does not exist", str(context.exception))


class TestDaemonManager(unittest.TestCase):
    """Test the DaemonManager class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = Config(
            watch_directory='/test/watch',
            openai_api_key='sk-test123',
            log_level='INFO',
            retry_attempts=3,
            temp_dir='/tmp/test'
        )
        
        # Use a temporary PID file for testing
        self.temp_dir = tempfile.mkdtemp()
        self.pid_file = Path(self.temp_dir) / "test_daemon.pid"
        
        self.daemon_manager = DaemonManager(self.config)
        self.daemon_manager.pid_file = self.pid_file
    
    def tearDown(self):
        """Clean up test fixtures."""
        # Clean up temporary files
        if self.pid_file.exists():
            self.pid_file.unlink()
        os.rmdir(self.temp_dir)
    
    def test_init(self):
        """Test DaemonManager initialization."""
        self.assertEqual(self.daemon_manager.config, self.config)
        self.assertIsNone(self.daemon_manager.daemon_service)
    
    def test_write_and_read_pid_file(self):
        """Test writing and reading PID file."""
        # Write PID file
        self.daemon_manager._write_pid_file()
        
        # Check file exists and contains current PID
        self.assertTrue(self.pid_file.exists())
        
        # Read PID
        pid = self.daemon_manager._get_daemon_pid()
        self.assertEqual(pid, os.getpid())
    
    def test_remove_pid_file(self):
        """Test removing PID file."""
        # Create PID file
        self.daemon_manager._write_pid_file()
        self.assertTrue(self.pid_file.exists())
        
        # Remove PID file
        self.daemon_manager._remove_pid_file()
        self.assertFalse(self.pid_file.exists())
    
    def test_get_daemon_pid_no_file(self):
        """Test getting PID when no PID file exists."""
        pid = self.daemon_manager._get_daemon_pid()
        self.assertIsNone(pid)
    
    def test_is_process_running_current_process(self):
        """Test checking if current process is running."""
        current_pid = os.getpid()
        self.assertTrue(self.daemon_manager._is_process_running(current_pid))
    
    def test_is_process_running_nonexistent_process(self):
        """Test checking if non-existent process is running."""
        # Use a very high PID that's unlikely to exist
        fake_pid = 999999
        self.assertFalse(self.daemon_manager._is_process_running(fake_pid))
    
    @patch('legal_document_processor.main.DaemonService')
    def test_start_daemon_foreground_success(self, mock_daemon_service_class):
        """Test starting daemon in foreground mode successfully."""
        # Setup mock
        mock_daemon_service = Mock()
        mock_daemon_service_class.return_value = mock_daemon_service
        
        # Test start daemon
        result = self.daemon_manager.start_daemon(detached=False)
        
        # Verify
        self.assertEqual(result, 0)
        mock_daemon_service_class.assert_called_once_with(self.config)
        mock_daemon_service.run.assert_called_once()
    
    @patch('legal_document_processor.main.DaemonService')
    def test_start_daemon_detached_success(self, mock_daemon_service_class):
        """Test starting daemon in detached mode successfully."""
        # Setup mock
        mock_daemon_service = Mock()
        mock_daemon_service.run_detached.return_value = True
        mock_daemon_service_class.return_value = mock_daemon_service
        
        # Test start daemon
        result = self.daemon_manager.start_daemon(detached=True)
        
        # Verify
        self.assertEqual(result, 0)
        mock_daemon_service.run_detached.assert_called_once()
        # PID file should be created
        self.assertTrue(self.pid_file.exists())
    
    @patch('legal_document_processor.main.DaemonService')
    def test_start_daemon_detached_failure(self, mock_daemon_service_class):
        """Test starting daemon in detached mode with failure."""
        # Setup mock
        mock_daemon_service = Mock()
        mock_daemon_service.run_detached.return_value = False
        mock_daemon_service_class.return_value = mock_daemon_service
        
        # Test start daemon
        result = self.daemon_manager.start_daemon(detached=True)
        
        # Verify
        self.assertEqual(result, 1)
    
    def test_start_daemon_already_running(self):
        """Test starting daemon when it's already running."""
        # Create PID file with current process PID
        self.daemon_manager._write_pid_file()
        
        # Test start daemon
        result = self.daemon_manager.start_daemon()
        
        # Should fail because daemon appears to be running
        self.assertEqual(result, 1)
    
    @patch('os.kill')
    def test_stop_daemon_success(self, mock_kill):
        """Test stopping daemon successfully."""
        # Create PID file with fake PID
        fake_pid = 12345
        with open(self.pid_file, 'w') as f:
            f.write(str(fake_pid))
        
        # Mock process stopping
        def kill_side_effect(pid, sig):
            if sig == signal.SIGTERM:
                # Simulate process stopping
                pass
            elif sig == 0:
                # First call: process exists, second call: process stopped
                if not hasattr(kill_side_effect, 'called'):
                    kill_side_effect.called = True
                    return  # Process exists
                else:
                    raise ProcessLookupError()  # Process stopped
        
        mock_kill.side_effect = kill_side_effect
        
        # Test stop daemon
        result = self.daemon_manager.stop_daemon()
        
        # Verify
        self.assertEqual(result, 0)
        self.assertFalse(self.pid_file.exists())
    
    def test_stop_daemon_not_running(self):
        """Test stopping daemon when it's not running."""
        # No PID file exists
        result = self.daemon_manager.stop_daemon()
        
        # Should succeed (daemon not running)
        self.assertEqual(result, 0)
    
    @patch('os.kill')
    def test_stop_daemon_process_not_found(self, mock_kill):
        """Test stopping daemon when process doesn't exist."""
        # Create PID file with fake PID
        fake_pid = 12345
        with open(self.pid_file, 'w') as f:
            f.write(str(fake_pid))
        
        # Mock process not found
        mock_kill.side_effect = ProcessLookupError()
        
        # Test stop daemon
        result = self.daemon_manager.stop_daemon()
        
        # Should succeed (process cleaned up)
        self.assertEqual(result, 0)
        self.assertFalse(self.pid_file.exists())
    
    def test_get_daemon_status_not_running(self):
        """Test getting daemon status when not running."""
        status = self.daemon_manager.get_daemon_status()
        
        self.assertFalse(status['running'])
        self.assertIsNone(status['pid'])
        self.assertIsNone(status['uptime'])
        self.assertEqual(status['config']['watch_directory'], '/test/watch')
    
    def test_get_daemon_status_running(self):
        """Test getting daemon status when running."""
        # Create PID file with current process PID
        self.daemon_manager._write_pid_file()
        
        status = self.daemon_manager.get_daemon_status()
        
        self.assertTrue(status['running'])
        self.assertEqual(status['pid'], os.getpid())
        self.assertEqual(status['config']['watch_directory'], '/test/watch')


class TestCommandHandlers(unittest.TestCase):
    """Test the command handler functions."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_env = {
            'LEGAL_DOC_PROCESSOR_WATCH_DIR': '/test/watch',
            'LEGAL_DOC_PROCESSOR_OPENAI_API_KEY': 'sk-test123'
        }
    
    @patch.dict(os.environ)
    @patch('os.path.exists')
    @patch('os.path.isdir')
    @patch('legal_document_processor.main.setup_logging')
    @patch('legal_document_processor.main.DaemonManager')
    def test_handle_start_command_success(self, mock_daemon_manager_class, mock_setup_logging, mock_isdir, mock_exists):
        """Test successful start command handling."""
        # Setup mocks
        os.environ.update(self.test_env)
        mock_exists.return_value = True
        mock_isdir.return_value = True
        
        mock_daemon_manager = Mock()
        mock_daemon_manager.start_daemon.return_value = 0
        mock_daemon_manager_class.return_value = mock_daemon_manager
        
        # Create args
        args = argparse.Namespace(
            detach=False,
            watch_dir=None,
            log_level=None,
            temp_dir=None
        )
        
        # Test
        result = handle_start_command(args)
        
        # Verify
        self.assertEqual(result, 0)
        mock_setup_logging.assert_called_once_with('INFO')
        mock_daemon_manager.start_daemon.assert_called_once_with(detached=False)
    
    @patch.dict(os.environ, {}, clear=True)
    def test_handle_start_command_config_error(self):
        """Test start command with configuration error."""
        args = argparse.Namespace(
            detach=False,
            watch_dir=None,
            log_level=None,
            temp_dir=None
        )
        
        result = handle_start_command(args)
        
        # Should return error code
        self.assertEqual(result, 1)
    
    @patch('legal_document_processor.main.setup_logging')
    @patch('legal_document_processor.main.DaemonManager')
    def test_handle_stop_command_success(self, mock_daemon_manager_class, mock_setup_logging):
        """Test successful stop command handling."""
        # Setup mock
        mock_daemon_manager = Mock()
        mock_daemon_manager.stop_daemon.return_value = 0
        mock_daemon_manager_class.return_value = mock_daemon_manager
        
        args = argparse.Namespace()
        
        # Test
        result = handle_stop_command(args)
        
        # Verify
        self.assertEqual(result, 0)
        mock_daemon_manager.stop_daemon.assert_called_once()
    
    @patch('legal_document_processor.main.DaemonManager')
    @patch('builtins.print')
    def test_handle_status_command_human_readable(self, mock_print, mock_daemon_manager_class):
        """Test status command with human-readable output."""
        # Setup mock
        mock_daemon_manager = Mock()
        mock_daemon_manager.get_daemon_status.return_value = {
            'running': True,
            'pid': 12345,
            'uptime': 3600,  # 1 hour
            'config': {
                'watch_directory': '/test/watch',
                'log_level': 'INFO',
                'temp_dir': '/tmp/test'
            }
        }
        mock_daemon_manager_class.return_value = mock_daemon_manager
        
        args = argparse.Namespace(json=False)
        
        # Test
        result = handle_status_command(args)
        
        # Verify
        self.assertEqual(result, 0)
        # Check that print was called with expected content
        print_calls = [call[0][0] for call in mock_print.call_args_list]
        self.assertIn("Legal Document Processor Daemon Status", print_calls)
        self.assertIn("Running: Yes", print_calls)
        self.assertIn("PID: 12345", print_calls)
    
    @patch('legal_document_processor.main.DaemonManager')
    @patch('builtins.print')
    def test_handle_status_command_json_output(self, mock_print, mock_daemon_manager_class):
        """Test status command with JSON output."""
        # Setup mock
        status_data = {
            'running': False,
            'pid': None,
            'uptime': None,
            'config': {
                'watch_directory': '/test/watch',
                'log_level': 'INFO',
                'temp_dir': '/tmp/test'
            }
        }
        mock_daemon_manager = Mock()
        mock_daemon_manager.get_daemon_status.return_value = status_data
        mock_daemon_manager_class.return_value = mock_daemon_manager
        
        args = argparse.Namespace(json=True)
        
        # Test
        result = handle_status_command(args)
        
        # Verify
        self.assertEqual(result, 0)
        # Check that JSON was printed
        mock_print.assert_called_once_with(json.dumps(status_data, indent=2))


class TestMainFunction(unittest.TestCase):
    """Test the main function."""
    
    @patch('legal_document_processor.main.handle_start_command')
    @patch('sys.argv', ['main.py', 'start'])
    def test_main_start_command(self, mock_handle_start):
        """Test main function with start command."""
        mock_handle_start.return_value = 0
        
        result = main()
        
        self.assertEqual(result, 0)
        mock_handle_start.assert_called_once()
    
    @patch('legal_document_processor.main.handle_stop_command')
    @patch('sys.argv', ['main.py', 'stop'])
    def test_main_stop_command(self, mock_handle_stop):
        """Test main function with stop command."""
        mock_handle_stop.return_value = 0
        
        result = main()
        
        self.assertEqual(result, 0)
        mock_handle_stop.assert_called_once()
    
    @patch('legal_document_processor.main.handle_status_command')
    @patch('sys.argv', ['main.py', 'status'])
    def test_main_status_command(self, mock_handle_status):
        """Test main function with status command."""
        mock_handle_status.return_value = 0
        
        result = main()
        
        self.assertEqual(result, 0)
        mock_handle_status.assert_called_once()
    
    @patch('sys.argv', ['main.py'])
    @patch('legal_document_processor.main.create_argument_parser')
    def test_main_no_command(self, mock_create_parser):
        """Test main function with no command (should show help)."""
        mock_parser = Mock()
        mock_parser.parse_args.return_value = argparse.Namespace(command=None)
        mock_create_parser.return_value = mock_parser
        
        result = main()
        
        self.assertEqual(result, 1)
        mock_parser.print_help.assert_called_once()
    
    @patch('sys.argv', ['main.py', 'start'])
    @patch('legal_document_processor.main.handle_start_command')
    def test_main_keyboard_interrupt(self, mock_handle_start):
        """Test main function with keyboard interrupt."""
        mock_handle_start.side_effect = KeyboardInterrupt()
        
        result = main()
        
        self.assertEqual(result, 1)


if __name__ == '__main__':
    unittest.main()