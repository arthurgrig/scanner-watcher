#!/bin/bash
# Development environment check script
# Run this to verify your development setup

set -e

echo "🔍 Legal Document Processor - Development Environment Check"
echo "=========================================================="
echo

# Check Python version
echo "1. Checking Python version..."
if command -v python3.12 &> /dev/null; then
    PYTHON_VERSION=$(python3.12 --version)
    echo "✓ Found: $PYTHON_VERSION"
    PYTHON_PATH=$(which python3.12)
    echo "  Path: $PYTHON_PATH"
else
    echo "❌ python3.12 not found!"
    echo "   Please install Python 3.12.3"
    echo "   macOS: brew install python@3.12"
    echo "   Or download from: https://www.python.org/downloads/"
    exit 1
fi

echo

# Check pip
echo "2. Checking pip..."
if python3.12 -m pip --version &> /dev/null; then
    PIP_VERSION=$(python3.12 -m pip --version)
    echo "✓ pip available: $PIP_VERSION"
else
    echo "❌ pip not available for python3.12"
    exit 1
fi

echo

# Check if dependencies are installed
echo "3. Checking dependencies..."
MISSING_DEPS=()

# Check key dependencies
DEPS=("watchdog" "openai" "pytest" "black" "flake8" "mypy")
for dep in "${DEPS[@]}"; do
    if python3.12 -c "import $dep" 2>/dev/null; then
        echo "✓ $dep installed"
    else
        echo "❌ $dep missing"
        MISSING_DEPS+=("$dep")
    fi
done

if [ ${#MISSING_DEPS[@]} -gt 0 ]; then
    echo
    echo "Missing dependencies detected. Installing..."
    python3.12 -m pip install -r requirements.txt
    echo "✓ Dependencies installed"
fi

echo

# Check project structure
echo "4. Checking project structure..."
REQUIRED_DIRS=("legal_document_processor" "tests")
for dir in "${REQUIRED_DIRS[@]}"; do
    if [ -d "$dir" ]; then
        echo "✓ $dir/ directory exists"
    else
        echo "❌ $dir/ directory missing"
        exit 1
    fi
done

echo

# Test imports
echo "5. Testing package imports..."
if python3.12 -c "
import legal_document_processor
from legal_document_processor.config.config import Config
from legal_document_processor.services.daemon_service import DaemonService
print('✓ All imports successful')
" 2>/dev/null; then
    echo "✓ Package imports working"
else
    echo "❌ Package import failed"
    echo "   Try: python3.12 -m pip install -e ."
    exit 1
fi

echo

# Run a quick test
echo "6. Running quick test..."
if python3.12 -m pytest tests/test_daemon_service.py::TestDaemonService::test_daemon_initialization -v -q; then
    echo "✓ Quick test passed"
else
    echo "❌ Quick test failed"
    exit 1
fi

echo
echo "🎉 Development environment check complete!"
echo
echo "Next steps:"
echo "  • Run tests: make test"
echo "  • Format code: make format"
echo "  • See all commands: make help"
echo
echo "Development commands:"
echo "  python3.12 -m pytest tests/ -v    # Run all tests"
echo "  python3.12 -m black .             # Format code"
echo "  python3.12 -m flake8 .            # Lint code"
echo