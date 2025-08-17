#!/usr/bin/env python3
"""
Main entry point for the Legal Document Processor daemon.

This module provides the command-line interface for managing the daemon,
including start, stop, status, and configuration options.
"""

import argparse
import sys
import os
import time
import signal
import json
from pathlib import Path
from typing import Optional, Dict, Any

from .config.config import Config
from .services.daemon_service import DaemonService
from .utils.logger import get_logger, setup_logging


class DaemonManager:
    """
    Manager class for daemon lifecycle operations.
    
    Handles starting, stopping, and checking status of the daemon process.
    """
    
    def __init__(self, config: Config):
        """
        Initialize the daemon manager.
        
        Args:
            config: Configuration object.
        """
        self.config = config
        self.logger = get_logger(__name__)
        self.daemon_service: Optional[DaemonService] = None
        
        # PID file for daemon management
        self.pid_file = Path("/tmp/legal_doc_processor.pid")
    
    def start_daemon(self, detached: bool = False) -> int:
        """
        Start the daemon service.
        
        Args:
            detached: If True, run daemon in background. If False, run in foreground.
            
        Returns:
            int: Exit code (0 for success, non-zero for failure).
        """
        try:
            # Check if daemon is already running
            if self._is_daemon_running():
                self.logger.error("Daemon is already running")
                return 1
            
            # Initialize daemon service
            self.daemon_service = DaemonService(self.config)
            
            if detached:
                # Run in background
                if self.daemon_service.run_detached():
                    # Write PID file
                    self._write_pid_file()
                    self.logger.info("Daemon started in background")
                    return 0
                else:
                    self.logger.error("Failed to start daemon in background")
                    return 1
            else:
                # Run in foreground
                self.logger.info("Starting daemon in foreground (Ctrl+C to stop)")
                self.daemon_service.run()
                return 0
                
        except KeyboardInterrupt:
            self.logger.info("Received keyboard interrupt, stopping daemon")
            if self.daemon_service:
                self.daemon_service.stop()
            return 0
        except Exception as e:
            self.logger.error(f"Failed to start daemon: {str(e)}")
            return 1
    
    def stop_daemon(self) -> int:
        """
        Stop the daemon service.
        
        Returns:
            int: Exit code (0 for success, non-zero for failure).
        """
        try:
            # Check if daemon is running
            pid = self._get_daemon_pid()
            if not pid:
                self.logger.info("Daemon is not running")
                return 0
            
            # Send SIGTERM to daemon process
            try:
                os.kill(pid, signal.SIGTERM)
                self.logger.info(f"Sent SIGTERM to daemon process (PID: {pid})")
                
                # Wait for daemon to stop (up to 30 seconds)
                timeout = 30
                for _ in range(timeout):
                    if not self._is_process_running(pid):
                        break
                    time.sleep(1)
                else:
                    # Force kill if still running
                    self.logger.warning("Daemon did not stop gracefully, sending SIGKILL")
                    os.kill(pid, signal.SIGKILL)
                    time.sleep(2)
                
                # Clean up PID file
                self._remove_pid_file()
                
                if not self._is_process_running(pid):
                    self.logger.info("Daemon stopped successfully")
                    return 0
                else:
                    self.logger.error("Failed to stop daemon")
                    return 1
                    
            except ProcessLookupError:
                # Process doesn't exist
                self.logger.info("Daemon process not found, cleaning up PID file")
                self._remove_pid_file()
                return 0
            except PermissionError:
                self.logger.error("Permission denied when trying to stop daemon")
                return 1
                
        except Exception as e:
            self.logger.error(f"Error stopping daemon: {str(e)}")
            return 1
    
    def get_daemon_status(self) -> Dict[str, Any]:
        """
        Get the current status of the daemon.
        
        Returns:
            Dict[str, Any]: Status information.
        """
        status = {
            "running": False,
            "pid": None,
            "uptime": None,
            "config": {
                "watch_directory": self.config.watch_directory,
                "log_level": self.config.log_level,
                "temp_dir": self.config.temp_dir
            }
        }
        
        try:
            pid = self._get_daemon_pid()
            if pid and self._is_process_running(pid):
                status["running"] = True
                status["pid"] = pid
                
                # Try to get uptime from process
                try:
                    import psutil
                    process = psutil.Process(pid)
                    create_time = process.create_time()
                    uptime = time.time() - create_time
                    status["uptime"] = uptime
                except (ImportError, psutil.NoSuchProcess):
                    # psutil not available or process not found
                    pass
            
        except Exception as e:
            self.logger.error(f"Error getting daemon status: {str(e)}")
        
        return status
    
    def _is_daemon_running(self) -> bool:
        """
        Check if the daemon is currently running.
        
        Returns:
            bool: True if daemon is running, False otherwise.
        """
        pid = self._get_daemon_pid()
        return pid is not None and self._is_process_running(pid)
    
    def _get_daemon_pid(self) -> Optional[int]:
        """
        Get the PID of the running daemon from the PID file.
        
        Returns:
            Optional[int]: PID if found, None otherwise.
        """
        try:
            if self.pid_file.exists():
                with open(self.pid_file, 'r') as f:
                    pid_str = f.read().strip()
                    return int(pid_str)
        except (FileNotFoundError, ValueError, IOError):
            pass
        return None
    
    def _is_process_running(self, pid: int) -> bool:
        """
        Check if a process with the given PID is running.
        
        Args:
            pid: Process ID to check.
            
        Returns:
            bool: True if process is running, False otherwise.
        """
        try:
            # Send signal 0 to check if process exists
            os.kill(pid, 0)
            return True
        except (ProcessLookupError, PermissionError):
            return False
    
    def _write_pid_file(self) -> None:
        """Write the current process PID to the PID file."""
        try:
            with open(self.pid_file, 'w') as f:
                f.write(str(os.getpid()))
        except IOError as e:
            self.logger.warning(f"Could not write PID file: {str(e)}")
    
    def _remove_pid_file(self) -> None:
        """Remove the PID file."""
        try:
            if self.pid_file.exists():
                self.pid_file.unlink()
        except IOError as e:
            self.logger.warning(f"Could not remove PID file: {str(e)}")


def create_argument_parser() -> argparse.ArgumentParser:
    """
    Create and configure the command-line argument parser.
    
    Returns:
        argparse.ArgumentParser: Configured argument parser.
    """
    parser = argparse.ArgumentParser(
        description="Legal Document Processor Daemon",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s start                    # Start daemon in foreground
  %(prog)s start --detach           # Start daemon in background
  %(prog)s stop                     # Stop running daemon
  %(prog)s status                   # Show daemon status
  %(prog)s start --watch-dir /path  # Start with custom watch directory
        """
    )
    
    # Subcommands
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Start command
    start_parser = subparsers.add_parser('start', help='Start the daemon')
    start_parser.add_argument(
        '--detach', '-d',
        action='store_true',
        help='Run daemon in background (detached mode)'
    )
    start_parser.add_argument(
        '--watch-dir', '-w',
        type=str,
        help='Directory to watch for files (overrides environment variable)'
    )
    start_parser.add_argument(
        '--log-level', '-l',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
        help='Set logging level (overrides environment variable)'
    )
    start_parser.add_argument(
        '--temp-dir', '-t',
        type=str,
        help='Temporary directory for processing (overrides environment variable)'
    )
    
    # Stop command
    stop_parser = subparsers.add_parser('stop', help='Stop the daemon')
    
    # Status command
    status_parser = subparsers.add_parser('status', help='Show daemon status')
    status_parser.add_argument(
        '--json',
        action='store_true',
        help='Output status in JSON format'
    )
    
    # Global options
    parser.add_argument(
        '--version', '-v',
        action='version',
        version='Legal Document Processor 1.0.0'
    )
    
    return parser


def load_configuration(args: argparse.Namespace) -> Config:
    """
    Load configuration from environment variables and command-line arguments.
    
    Args:
        args: Parsed command-line arguments.
        
    Returns:
        Config: Configuration object.
        
    Raises:
        ValueError: If configuration is invalid.
    """
    try:
        # Start with environment-based config
        config = Config.from_environment()
        
        # Override with command-line arguments if provided
        if hasattr(args, 'watch_dir') and args.watch_dir:
            config.watch_directory = args.watch_dir
        
        if hasattr(args, 'log_level') and args.log_level:
            config.log_level = args.log_level
        
        if hasattr(args, 'temp_dir') and args.temp_dir:
            config.temp_dir = args.temp_dir
        
        # Validate configuration
        config.validate()
        
        return config
        
    except Exception as e:
        raise ValueError(f"Configuration error: {str(e)}")


def handle_start_command(args: argparse.Namespace) -> int:
    """
    Handle the start command.
    
    Args:
        args: Parsed command-line arguments.
        
    Returns:
        int: Exit code.
    """
    try:
        # Load configuration
        config = load_configuration(args)
        
        # Setup logging
        setup_logging(config.log_level)
        
        # Create daemon manager and start daemon
        daemon_manager = DaemonManager(config)
        return daemon_manager.start_daemon(detached=args.detach)
        
    except ValueError as e:
        print(f"Configuration error: {str(e)}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error starting daemon: {str(e)}", file=sys.stderr)
        return 1


def handle_stop_command(args: argparse.Namespace) -> int:
    """
    Handle the stop command.
    
    Args:
        args: Parsed command-line arguments.
        
    Returns:
        int: Exit code.
    """
    try:
        # We need minimal config for daemon manager
        # Try to load from environment, but don't fail if missing
        try:
            config = Config.from_environment()
        except ValueError:
            # Create minimal config for stop operation
            config = Config(
                watch_directory="/tmp",  # Dummy value
                openai_api_key="sk-dummy"  # Dummy value
            )
        
        # Setup basic logging
        setup_logging("INFO")
        
        # Create daemon manager and stop daemon
        daemon_manager = DaemonManager(config)
        return daemon_manager.stop_daemon()
        
    except Exception as e:
        print(f"Error stopping daemon: {str(e)}", file=sys.stderr)
        return 1


def handle_status_command(args: argparse.Namespace) -> int:
    """
    Handle the status command.
    
    Args:
        args: Parsed command-line arguments.
        
    Returns:
        int: Exit code.
    """
    try:
        # We need minimal config for daemon manager
        try:
            config = Config.from_environment()
        except ValueError:
            # Create minimal config for status operation
            config = Config(
                watch_directory="/tmp",  # Dummy value
                openai_api_key="sk-dummy"  # Dummy value
            )
        
        # Create daemon manager and get status
        daemon_manager = DaemonManager(config)
        status = daemon_manager.get_daemon_status()
        
        if args.json:
            # Output JSON format
            print(json.dumps(status, indent=2))
        else:
            # Output human-readable format
            print("Legal Document Processor Daemon Status")
            print("=" * 40)
            print(f"Running: {'Yes' if status['running'] else 'No'}")
            
            if status['running']:
                print(f"PID: {status['pid']}")
                if status['uptime']:
                    uptime_hours = status['uptime'] / 3600
                    print(f"Uptime: {uptime_hours:.2f} hours")
            
            print(f"Watch Directory: {status['config']['watch_directory']}")
            print(f"Log Level: {status['config']['log_level']}")
            print(f"Temp Directory: {status['config']['temp_dir']}")
        
        return 0
        
    except Exception as e:
        print(f"Error getting daemon status: {str(e)}", file=sys.stderr)
        return 1


def main() -> int:
    """
    Main entry point for the CLI application.
    
    Returns:
        int: Exit code (0 for success, non-zero for failure).
    """
    try:
        # Parse command-line arguments
        parser = create_argument_parser()
        args = parser.parse_args()
        
        # Handle commands
        if args.command == 'start':
            return handle_start_command(args)
        elif args.command == 'stop':
            return handle_stop_command(args)
        elif args.command == 'status':
            return handle_status_command(args)
        else:
            # No command specified, show help
            parser.print_help()
            return 1
            
    except KeyboardInterrupt:
        print("\nOperation cancelled by user", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Unexpected error: {str(e)}", file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())