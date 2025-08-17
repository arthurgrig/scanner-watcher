#!/bin/bash
# Setup script for Legal Document Processor development environment
# Usage: source setup-env.sh

set -e

echo "Setting up Legal Document Processor development environment..."

# Check if Python 3.12 is available
if ! command -v python3.12 &> /dev/null; then
    echo "❌ Error: python3.12 not found"
    echo ""
    echo "Please install Python 3.12.3 first:"
    echo "  macOS (Homebrew): brew install python@3.12"
    echo "  macOS (Official): Download from https://www.python.org/downloads/"
    echo "  Ubuntu/Debian: sudo apt install python3.12 python3.12-pip"
    echo ""
    echo "See DEVELOPMENT.md for detailed instructions."
    return 1 2>/dev/null || exit 1
fi

# Verify Python version
PYTHON_VERSION=$(python3.12 --version 2>&1 | cut -d' ' -f2)
REQUIRED_VERSION="3.12.3"

if [[ "$PYTHON_VERSION" != "$REQUIRED_VERSION" ]]; then
    echo "⚠️  Warning: Found Python $PYTHON_VERSION, but $REQUIRED_VERSION is recommended"
    echo "   Continuing anyway, but you may encounter issues."
fi

# Set up aliases for the current shell session
alias python="python3.12"
alias pip="python3.12 -m pip"
alias pytest="python3.12 -m pytest"

# Export environment variables
export PYTHON_VERSION="$PYTHON_VERSION"
export PYTHON_BIN="python3.12"
export PYTHONPATH="${PWD}:${PYTHONPATH}"

# Development command aliases
alias test-all="python3.12 -m pytest tests/ -v"
alias test-integration="python3.12 -m pytest tests/ -k integration -v"
alias test-workflow="python3.12 -m pytest tests/test_complete_workflow_integration.py -v"
alias format-code="python3.12 -m black legal_document_processor/ tests/"
alias lint-code="python3.12 -m flake8 legal_document_processor/ tests/"
alias type-check="python3.12 -m mypy legal_document_processor/"

# Check if dependencies are installed
echo "Checking dependencies..."
if ! python3.12 -c "import pytest, watchdog, openai" &> /dev/null; then
    echo "📦 Installing dependencies..."
    python3.12 -m pip install -r requirements.txt
else
    echo "✓ Dependencies already installed"
fi

# Verify setup
echo ""
echo "🎉 Environment setup complete!"
echo ""
echo "Python Information:"
echo "  Version: $(python3.12 --version)"
echo "  Path: $(which python3.12)"
echo "  Pip: $(python3.12 -m pip --version | cut -d' ' -f1-2)"
echo ""
echo "Available commands:"
echo "  make help       - Show all available make targets"
echo "  test-all        - Run all tests"
echo "  test-integration - Run integration tests only"
echo "  test-workflow   - Run workflow integration tests"
echo "  format-code     - Format code with black"
echo "  lint-code       - Run flake8 linter"
echo "  type-check      - Run mypy type checker"
echo ""
echo "Quick verification:"
echo "  Run 'make test' to verify everything works"
echo "  Run 'python3.12 -c \"import legal_document_processor; print('✓ Package imports correctly')\"' to test imports"