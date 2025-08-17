# Development Guide

## Python Version Management

This project requires **Python 3.12.3** for development and testing.

### Quick Setup

**Option 1: Automated Setup (Recommended)**
```bash
# Set up environment and install dependencies
source setup-env.sh

# Verify everything is working
python3.12 verify-setup.py
```

**Option 2: Manual Setup**
1. **Check your Python version:**
   ```bash
   python3.12 --version
   # Should output: Python 3.12.3
   ```

2. **Install dependencies:**
   ```bash
   python3.12 -m pip install -r requirements.txt
   ```

3. **Run tests:**
   ```bash
   python3.12 -m pytest tests/ -v
   ```

4. **Verify setup:**
   ```bash
   python3.12 verify-setup.py
   ```

### Python Version Issues

If you encounter `ModuleNotFoundError` or similar issues:

1. **Always use `python3.12` explicitly** instead of `python` or `python3`
2. **Check which Python version you're using:**
   ```bash
   which python3.12
   python3.12 --version
   ```

3. **If python3.12 is not available, install it:**
   - **macOS (Homebrew):** `brew install python@3.12`
   - **macOS (Official):** Download from [python.org](https://www.python.org/downloads/)
   - **Ubuntu/Debian:** `sudo apt install python3.12 python3.12-pip`

### Development Commands

Always use these specific commands for consistency:

```bash
# Install dependencies
python3.12 -m pip install -r requirements.txt

# Run all tests
python3.12 -m pytest tests/ -v

# Run specific test file
python3.12 -m pytest tests/test_daemon_service.py -v

# Run specific test
python3.12 -m pytest tests/test_daemon_service.py::TestDaemonService::test_successful_startup -v

# Run with coverage
python3.12 -m pytest tests/ --cov=legal_document_processor --cov-report=html

# Format code
python3.12 -m black legal_document_processor/ tests/

# Lint code
python3.12 -m flake8 legal_document_processor/ tests/

# Type checking
python3.12 -m mypy legal_document_processor/
```

### IDE Configuration

#### VS Code
Add to your `.vscode/settings.json`:
```json
{
    "python.defaultInterpreterPath": "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12",
    "python.terminal.activateEnvironment": true,
    "python.testing.pytestEnabled": true,
    "python.testing.pytestArgs": [
        "tests"
    ]
}
```

#### PyCharm
1. Go to **File → Settings → Project → Python Interpreter**
2. Select **Add Interpreter → System Interpreter**
3. Choose `/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12`

### Virtual Environment (Recommended)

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

### Troubleshooting

#### Common Issues:

1. **`python: No module named pytest`**
   - Solution: Use `python3.12 -m pytest` instead of `python -m pytest`

2. **`ModuleNotFoundError: No module named 'watchdog'`**
   - Solution: Install dependencies with `python3.12 -m pip install -r requirements.txt`

3. **Different Python versions in different terminals**
   - Solution: Always use `python3.12` explicitly or set up a virtual environment

#### Check Your Setup:
```bash
# Verify Python version
python3.12 --version

# Verify pip is using correct Python
python3.12 -m pip --version

# Verify installed packages
python3.12 -m pip list | grep -E "(pytest|watchdog|openai)"

# Test import
python3.12 -c "import legal_document_processor; print('✓ Package imports correctly')"
```

### Project Structure

```
legal-document-processor/
├── .python-version              # Python version specification (3.12.3)
├── .envrc                       # Environment configuration (for direnv)
├── setup-env.sh                 # Environment setup script
├── verify-setup.py              # Setup verification script
├── requirements.txt             # Dependencies
├── pyproject.toml              # Project configuration
├── Makefile                    # Development commands
├── DEVELOPMENT.md              # This file
├── legal_document_processor/   # Main package
├── tests/                      # Test files
└── .vscode/                    # VS Code configuration
```

### Setup Tools

- **`setup-env.sh`**: Automated environment setup script
- **`verify-setup.py`**: Comprehensive setup verification
- **`.envrc`**: Environment configuration (works with direnv)
- **`Makefile`**: Consistent development commands

### Git Hooks (Optional)

Add to `.git/hooks/pre-commit`:
```bash
#!/bin/bash
# Run tests before commit
python3.12 -m pytest tests/ -x
if [ $? -ne 0 ]; then
    echo "Tests failed. Commit aborted."
    exit 1
fi
```

Make it executable:
```bash
chmod +x .git/hooks/pre-commit
```