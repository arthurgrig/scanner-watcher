# Design Document

## Overview

The Legal Document Processor is a Python-based daemon service that uses file system monitoring, PDF processing, and OpenAI API integration to automatically classify and rename legal documents. The system follows a modular architecture with clear separation of concerns between file monitoring, document processing, AI integration, and file management.

## Architecture

The system uses an event-driven architecture with the following high-level flow:

```mermaid
graph TD
    A[Directory Watcher] --> B[File Filter]
    B --> C[PDF Validator]
    C --> D[PDF Processor]
    D --> E[AI Document Classifier]
    E --> F[File Renamer]
    F --> G[Logging System]
    
    C --> H[Non-PDF Handler]
    H --> G
```

### Core Components

1. **Daemon Service**: Main orchestrator that manages the lifecycle and coordinates all components
2. **Directory Watcher**: Monitors filesystem events using the `watchdog` library
3. **File Processor**: Handles PDF validation, extraction, and processing logic
4. **AI Service**: Manages OpenAI API interactions for document classification
5. **File Manager**: Handles file operations including renaming and validation
6. **Configuration Manager**: Manages application settings and document type enums
7. **Logging System**: Provides comprehensive logging across all components

## Components and Interfaces

### 1. Daemon Service (`daemon.py`)

**Purpose**: Main entry point and service orchestrator

**Key Methods**:
- `start()`: Initialize all components and start monitoring
- `stop()`: Graceful shutdown with resource cleanup
- `_signal_handler()`: Handle system signals (SIGTERM, SIGINT)

**Dependencies**: All other components

### 2. Directory Watcher (`watcher.py`)

**Purpose**: Monitor directory for new files matching the SCAN- pattern

**Key Methods**:
- `start_watching(directory_path: str)`: Begin monitoring specified directory
- `stop_watching()`: Stop monitoring and cleanup
- `_on_file_created(event)`: Handle file creation events

**Dependencies**: 
- `watchdog.observers.Observer`
- `watchdog.events.FileSystemEventHandler`

**Configuration**:
- Target directory path
- File pattern regex (^SCAN-.*)

### 3. File Processor (`processor.py`)

**Purpose**: Handle PDF validation, extraction, and processing

**Key Methods**:
- `process_file(file_path: str) -> ProcessingResult`
- `_validate_pdf(file_path: str) -> bool`
- `_extract_first_page(pdf_path: str) -> str`: Returns temp file path
- `_handle_non_pdf(file_path: str)`: Add __ prefix/suffix

**Dependencies**:
- `PyPDF2` or `pymupdf` for PDF operations
- `python-magic` for file type detection

### 4. AI Service (`ai_service.py`)

**Purpose**: Interface with OpenAI API for document classification

**Key Methods**:
- `classify_document(image_path: str) -> ClassificationResult`
- `_prepare_prompt() -> str`: Generate classification prompt
- `_parse_response(response: str) -> ClassificationResult`
- `_make_api_call()`: Make API call with structured output and retry logic

**Dependencies**:
- `openai` Python client
- `Pillow` for image processing

**Configuration**:
- OpenAI API key
- Model selection (GPT-4o-mini)
- Retry parameters

### 5. File Manager (`file_manager.py`)

**Purpose**: Handle file operations and naming

**Key Methods**:
- `rename_file(original_path: str, doc_type: str, client_name: str) -> str`
- `_generate_filename(doc_type: str, client_name: str) -> str`
- `_sanitize_filename(name: str) -> str`
- `_ensure_unique_filename(target_path: str) -> str`

### 6. Configuration Manager (`config.py`)

**Purpose**: Manage application configuration and enums

**Key Classes**:
```python
class DocumentType(Enum):
    MEDICAL_REPORT = "MEDICAL_REPORT"
    INJURY_REPORT = "INJURY_REPORT"
    CLAIM_FORM = "CLAIM_FORM"
    DEPOSITION = "DEPOSITION"
    EXPERT_WITNESS_REPORT = "EXPERT_WITNESS_REPORT"
    SETTLEMENT_AGREEMENT = "SETTLEMENT_AGREEMENT"
    COURT_ORDER = "COURT_ORDER"
    INSURANCE_CORRESPONDENCE = "INSURANCE_CORRESPONDENCE"
    WAGE_STATEMENT = "WAGE_STATEMENT"
    VOCATIONAL_REPORT = "VOCATIONAL_REPORT"
    IME_REPORT = "IME_REPORT"
    SURVEILLANCE_REPORT = "SURVEILLANCE_REPORT"
    SUBPOENA = "SUBPOENA"
    MOTION = "MOTION"
    BRIEF = "BRIEF"
    UNKNOWN = "UNKNOWN"

class Config:
    WATCH_DIRECTORY: str
    OPENAI_API_KEY: str
    LOG_LEVEL: str
    RETRY_ATTEMPTS: int = 3
    TEMP_DIR: str
```

## Data Models

### ProcessingResult
```python
@dataclass
class ProcessingResult:
    success: bool
    original_path: str
    new_path: Optional[str]
    error_message: Optional[str]
    processing_time: float
```

### ClassificationResult
```python
@dataclass
class ClassificationResult:
    document_type: DocumentType
    client_name: str
    confidence: float
    raw_response: str
```

### FileEvent
```python
@dataclass
class FileEvent:
    file_path: str
    event_type: str
    timestamp: datetime
```

## Error Handling

### Error Categories

1. **File System Errors**:
   - Permission denied
   - File not found
   - Disk space issues
   - **Strategy**: Log error, skip file, continue monitoring

2. **PDF Processing Errors**:
   - Corrupted PDF files
   - Password-protected PDFs
   - **Strategy**: Log error, treat as non-PDF, add __ markers

3. **API Errors**:
   - Network connectivity issues
   - API rate limits
   - Authentication failures
   - **Strategy**: Implement exponential backoff retry, fallback to UNKNOWN classification

4. **Configuration Errors**:
   - Missing API keys
   - Invalid directory paths
   - **Strategy**: Fail fast at startup with clear error messages

### Retry Logic

- API calls: 3 attempts with exponential backoff (1s, 2s, 4s)
- File operations: 2 attempts with 1s delay
- Critical failures: Log and continue processing other files

## Testing Strategy

### Unit Tests

1. **File Processor Tests**:
   - PDF validation with various file types
   - First page extraction accuracy
   - Non-PDF handling

2. **AI Service Tests**:
   - Mock API responses for different document types
   - Error handling and retry logic
   - Response parsing accuracy

3. **File Manager Tests**:
   - Filename generation and sanitization
   - Unique filename creation
   - File renaming operations

4. **Configuration Tests**:
   - Enum validation
   - Configuration loading and validation

### Integration Tests

1. **End-to-End Processing**:
   - Complete workflow from file detection to renaming
   - Error scenarios and recovery
   - Multiple file processing

2. **API Integration**:
   - Real OpenAI API calls with test documents
   - Rate limiting and error handling

### Performance Tests

1. **Load Testing**:
   - Multiple simultaneous file processing
   - Large PDF handling
   - Memory usage monitoring

2. **Reliability Tests**:
   - Long-running daemon stability
   - Resource leak detection
   - Error recovery testing

## Security Considerations

1. **API Key Management**:
   - Store API keys in environment variables
   - Never log API keys or responses containing sensitive data

2. **File System Security**:
   - Validate file paths to prevent directory traversal
   - Set appropriate file permissions on created files
   - Sanitize all user-derived filenames

3. **Temporary File Handling**:
   - Secure temporary file creation
   - Guaranteed cleanup of temporary files
   - Restrict access to temporary files

## Deployment and Configuration

### Environment Variables
```bash
LEGAL_DOC_PROCESSOR_WATCH_DIR=/path/to/watch/directory
LEGAL_DOC_PROCESSOR_OPENAI_API_KEY=sk-...
LEGAL_DOC_PROCESSOR_LOG_LEVEL=INFO
LEGAL_DOC_PROCESSOR_TEMP_DIR=/tmp/legal_doc_processor
```

### Systemd Service Configuration
The daemon will be configured as a systemd service for automatic startup and management.

### Logging Configuration
- Structured logging with JSON format
- Log rotation to prevent disk space issues
- Separate log levels for different components