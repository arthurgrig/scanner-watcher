# Python Version Setup Guide

This document provides a comprehensive guide for setting up the correct Python version (3.12.3) for the Legal Document Processor project.

## Quick Start

### Automated Setup (Recommended)
```bash
# 1. Set up environment and install dependencies
source setup-env.sh

# 2. Verify everything is working
python3.12 verify-setup.py
```

### Manual Verification
```bash
# Check Python version
python3.12 --version  # Should output: Python 3.12.3

# Run tests
python3.12 -m pytest tests/ -v

# Use make commands
make test
```

## Configuration Files

The project includes several configuration files to ensure consistent Python version usage:

### 1. `.python-version`
```
3.12.3
```
Specifies the exact Python version for tools like pyenv.

### 2. `pyproject.toml`
```toml
[project]
requires-python = ">=3.12"

[tool.black]
target-version = ['py312']

[tool.mypy]
python_version = "3.12"
```
Configures project metadata and development tools.

### 3. `.vscode/settings.json`
```json
{
    "python.defaultInterpreterPath": "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12"
}
```
Configures VS Code to use the correct Python interpreter.

### 4. `Makefile`
```makefile
PYTHON := python3.12
PIP := $(PYTHON) -m pip
PYTEST := $(PYTHON) -m pytest
```
Ensures all make commands use the correct Python version.

## Setup Tools

### `setup-env.sh`
Automated environment setup script that:
- Checks for Python 3.12 availability
- Sets up shell aliases
- Installs dependencies
- Configures environment variables

### `verify-setup.py`
Comprehensive verification script that checks:
- Python version compatibility
- Python executable path
- Dependency installation
- Project structure
- Package imports
- Quick test execution

### `.envrc`
Environment configuration for direnv users:
- Sets Python version variables
- Creates helpful aliases
- Configures PYTHONPATH

## Installation Methods

### macOS

#### Homebrew (Recommended)
```bash
brew install python@3.12
```

#### Official Python.org
1. Download Python 3.12.3 from [python.org](https://www.python.org/downloads/)
2. Run the installer
3. Verify installation: `python3.12 --version`

### Ubuntu/Debian
```bash
sudo apt update
sudo apt install python3.12 python3.12-pip python3.12-venv
```

### Windows
1. Download Python 3.12.3 from [python.org](https://www.python.org/downloads/)
2. Run installer with "Add Python to PATH" checked
3. Verify: `python --version` or `py -3.12 --version`

## Development Workflow

### Daily Development
```bash
# Activate environment (if using setup script)
source setup-env.sh

# Run tests
make test
# or
test-all

# Format code
make format
# or
format-code

# Run linting
make lint
# or
lint-code
```

### IDE Integration

#### VS Code
The project includes `.vscode/settings.json` with proper Python interpreter configuration. VS Code should automatically detect and use Python 3.12.

#### PyCharm
1. Go to **File → Settings → Project → Python Interpreter**
2. Select **Add Interpreter → System Interpreter**
3. Choose `/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12`

#### Other IDEs
Point your IDE to use: `/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12`

## Troubleshooting

### Common Issues

#### "python3.12: command not found"
**Solution:** Install Python 3.12 using one of the methods above.

#### "ModuleNotFoundError"
**Solution:** 
```bash
python3.12 -m pip install -r requirements.txt
```

#### Wrong Python version being used
**Solution:**
```bash
# Always use explicit python3.12
python3.12 -m pytest tests/

# Or use the setup script
source setup-env.sh
```

#### VS Code using wrong interpreter
**Solution:**
1. Press `Cmd+Shift+P` (macOS) or `Ctrl+Shift+P` (Windows/Linux)
2. Type "Python: Select Interpreter"
3. Choose the Python 3.12.3 interpreter

### Verification Commands

```bash
# Check Python version
python3.12 --version

# Check pip version
python3.12 -m pip --version

# Check installed packages
python3.12 -m pip list | grep -E "(pytest|watchdog|openai)"

# Test package import
python3.12 -c "import legal_document_processor; print('✓ Package imports correctly')"

# Run verification script
python3.12 verify-setup.py
```

## Virtual Environment (Optional)

For isolated development:

```bash
# Create virtual environment
python3.12 -m venv venv

# Activate (macOS/Linux)
source venv/bin/activate

# Activate (Windows)
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Now you can use 'python' and 'pip' directly
python -m pytest tests/ -v
```

## Environment Variables

The setup tools configure these environment variables:

```bash
export PYTHON_VERSION="3.12.3"
export PYTHON_BIN="python3.12"
export PYTHONPATH="${PWD}:${PYTHONPATH}"
```

## Make Commands

All make commands are configured to use Python 3.12:

```bash
make help        # Show all available commands
make install     # Install dependencies
make test        # Run all tests
make test-cov    # Run tests with coverage
make format      # Format code with black
make lint        # Run flake8 linter
make typecheck   # Run mypy type checker
make clean       # Clean temporary files
make verify      # Verify setup
```

## Summary

The project is configured to use Python 3.12.3 consistently across all tools and environments. Use the provided setup tools for the best experience:

1. **Quick setup:** `source setup-env.sh`
2. **Verification:** `python3.12 verify-setup.py`
3. **Daily development:** Use `make` commands or the shell aliases
4. **IDE configuration:** Use the provided `.vscode/settings.json`

For any issues, refer to the troubleshooting section or check `DEVELOPMENT.md` for detailed instructions.