# Legal Document Processor - Development Makefile
# Ensures consistent Python version usage across all development tasks

PYTHON := python3.12
PIP := $(PYTHON) -m pip
PYTEST := $(PYTHON) -m pytest
BLACK := $(PYTHON) -m black
FLAKE8 := $(PYTHON) -m flake8
MYPY := $(PYTHON) -m mypy

# Default target
.PHONY: help
help:
	@echo "Legal Document Processor Development Commands"
	@echo "============================================="
	@echo ""
	@echo "Setup:"
	@echo "  install     Install all dependencies"
	@echo "  check-py    Check Python version"
	@echo ""
	@echo "Testing:"
	@echo "  test        Run all tests"
	@echo "  test-daemon Run daemon service tests only"
	@echo "  test-cov    Run tests with coverage report"
	@echo "  test-watch  Run tests in watch mode"
	@echo ""
	@echo "Code Quality:"
	@echo "  format      Format code with black"
	@echo "  lint        Run flake8 linter"
	@echo "  typecheck   Run mypy type checker"
	@echo "  quality     Run all quality checks"
	@echo ""
	@echo "Development:"
	@echo "  clean       Clean up temporary files"
	@echo "  dev-setup   Complete development setup"

# Setup targets
.PHONY: check-py
check-py:
	@echo "Checking Python version..."
	@$(PYTHON) --version
	@echo "Python path: $$(which $(PYTHON))"

.PHONY: install
install: check-py
	@echo "Installing dependencies..."
	$(PIP) install -r requirements.txt

.PHONY: dev-setup
dev-setup: check-py install
	@echo "Development setup complete!"
	@echo "Run 'make test' to verify everything works"

# Testing targets
.PHONY: test
test:
	@echo "Running all tests..."
	$(PYTEST) tests/ -v

.PHONY: test-daemon
test-daemon:
	@echo "Running daemon service tests..."
	$(PYTEST) tests/test_daemon_service.py -v

.PHONY: test-cov
test-cov:
	@echo "Running tests with coverage..."
	$(PYTEST) tests/ --cov=legal_document_processor --cov-report=html --cov-report=term

.PHONY: test-watch
test-watch:
	@echo "Running tests in watch mode..."
	$(PYTEST) tests/ -v --tb=short -x --looponfail

# Code quality targets
.PHONY: format
format:
	@echo "Formatting code with black..."
	$(BLACK) legal_document_processor/ tests/

.PHONY: lint
lint:
	@echo "Running flake8 linter..."
	$(FLAKE8) legal_document_processor/ tests/

.PHONY: typecheck
typecheck:
	@echo "Running mypy type checker..."
	$(MYPY) legal_document_processor/

.PHONY: quality
quality: format lint typecheck
	@echo "All quality checks completed!"

# Utility targets
.PHONY: clean
clean:
	@echo "Cleaning up temporary files..."
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf .pytest_cache/
	rm -rf htmlcov/
	rm -rf .coverage
	rm -rf .mypy_cache/

# Quick verification
.PHONY: verify
verify: check-py test
	@echo "✓ Project verification complete!"
	@echo "✓ Python version: $$($(PYTHON) --version)"
	@echo "✓ All tests passing"