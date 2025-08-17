# Legal Document Processor

An automated legal document processing system that monitors directories for new files, processes PDFs with AI classification, and organizes documents based on their content.

## Features

- **Automated File Monitoring**: Watches directories for files with "SCAN-" prefix
- **AI-Powered Classification**: Uses OpenAI to classify legal documents into categories
- **PDF Processing**: Extracts first page of PDFs for classification
- **Intelligent File Naming**: Renames files based on document type and client information
- **Daemon Service**: Robust background service with lifecycle management
- **Error Recovery**: Automatic recovery from component failures
- **Comprehensive Logging**: Detailed logging for monitoring and debugging

## ⚠️ Important: Python Version Requirement

**This project requires Python 3.12.3 specifically.** Always use `python3.12` for all commands.

```bash
# Verify you have the correct version
python3.12 --version
# Should output: Python 3.12.3

# If not available, install it:
# macOS: brew install python@3.12
# Ubuntu: sudo apt install python3.12
```

## Quick Start

### Prerequisites

- **Python 3.12.3** (required - see above)
- OpenAI API key

### Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd legal-document-processor
   ```

2. **Check development setup:**
   ```bash
   ./scripts/dev-check.sh
   ```

3. **Install dependencies:**
   ```bash
   make install
   # or manually:
   python3.12 -m pip install -r requirements.txt
   ```

4. **Set up environment variables:**
   ```bash
   export LEGAL_DOC_PROCESSOR_WATCH_DIR="/path/to/watch/directory"
   export LEGAL_DOC_PROCESSOR_OPENAI_API_KEY="sk-your-api-key-here"
   ```

### Usage

```python
from legal_document_processor.config.config import Config
from legal_document_processor.services.daemon_service import DaemonService

# Create configuration
config = Config.from_environment()

# Create and start daemon
daemon = DaemonService(config)
daemon.run()  # Blocking mode

# Or run in background
daemon.run_detached()  # Non-blocking mode
```

## Development

### Quick Commands

```bash
# Check Python version and setup
make check-py

# Run all tests
make test

# Run daemon tests only
make test-daemon

# Format code
make format

# Run linting
make lint

# See all available commands
make help
```

### Development Setup

See [DEVELOPMENT.md](DEVELOPMENT.md) for detailed development instructions, including:

- Python version management
- IDE configuration
- Testing guidelines
- Code quality tools
- Troubleshooting common issues

### Project Structure

```
legal-document-processor/
├── legal_document_processor/    # Main package
│   ├── config/                 # Configuration management
│   ├── models/                 # Data models
│   ├── services/               # Core services
│   └── utils/                  # Utility functions
├── tests/                      # Test files
├── scripts/                    # Development scripts
├── .python-version            # Python version specification
├── DEVELOPMENT.md             # Development guide
├── Makefile                   # Development commands
└── pyproject.toml            # Project configuration
```

## Configuration

### Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `LEGAL_DOC_PROCESSOR_WATCH_DIR` | Directory to monitor | Yes | - |
| `LEGAL_DOC_PROCESSOR_OPENAI_API_KEY` | OpenAI API key | Yes | - |
| `LEGAL_DOC_PROCESSOR_LOG_LEVEL` | Logging level | No | `INFO` |
| `LEGAL_DOC_PROCESSOR_RETRY_ATTEMPTS` | Retry attempts for failed operations | No | `3` |
| `LEGAL_DOC_PROCESSOR_TEMP_DIR` | Temporary directory for processing | No | `/tmp/legal_doc_processor` |

### Document Types

The system can classify documents into these categories:

- Medical Report
- Injury Report
- Claim Form
- Deposition
- Expert Witness Report
- Settlement Agreement
- Court Order
- Insurance Correspondence
- Wage Statement
- Vocational Report
- IME Report
- Surveillance Report
- Subpoena
- Motion
- Brief

## Testing

```bash
# Run all tests
make test

# Run with coverage
make test-cov

# Run specific test file
python3.12 -m pytest tests/test_daemon_service.py -v

# Run specific test
python3.12 -m pytest tests/test_daemon_service.py::TestDaemonService::test_successful_startup -v
```

## Architecture

### Core Components

1. **DaemonService**: Main orchestrator managing all components
2. **DirectoryWatcher**: Monitors filesystem for new files
3. **FileProcessor**: Coordinates PDF processing and AI classification
4. **AIService**: Handles OpenAI API interactions
5. **PDFProcessor**: Extracts pages from PDF files
6. **FileManager**: Manages file operations and renaming

### Processing Flow

1. File with "SCAN-" prefix is detected
2. File is validated and checked if it's a PDF
3. For PDFs: First page is extracted as image
4. AI service classifies the document
5. File is renamed based on classification
6. Temporary files are cleaned up

## Troubleshooting

### Common Issues

1. **Python version errors**: Always use `python3.12` explicitly
2. **Module not found**: Install dependencies with `python3.12 -m pip install -r requirements.txt`
3. **Permission errors**: Ensure watch directory is readable/writable
4. **OpenAI API errors**: Verify API key and network connectivity

### Getting Help

1. Run the development check: `./scripts/dev-check.sh`
2. Check the logs for detailed error information
3. Verify your environment variables are set correctly
4. See [DEVELOPMENT.md](DEVELOPMENT.md) for detailed troubleshooting

## License

[Add your license information here]

## Contributing

1. Fork the repository
2. Create a feature branch
3. Follow the development guidelines in [DEVELOPMENT.md](DEVELOPMENT.md)
4. Run tests: `make test`
5. Submit a pull request