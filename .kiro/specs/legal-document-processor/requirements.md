# Requirements Document

## Introduction

The Legal Document Processor is a daemon service that monitors a specified directory for new files matching a specific naming pattern (starting with "SCAN-"). When such files are detected, the system validates if they are PDF documents, processes them using AI to identify document type and extract client information, and renames them according to a standardized naming convention for workers' compensation legal documents.

## Requirements

### Requirement 1

**User Story:** As a workers' compensation lawyer, I want a daemon service to automatically monitor a directory for new documents, so that I don't have to manually check for new files throughout the day.

#### Acceptance Criteria

1. WHEN the daemon service starts THEN the system SHALL monitor the specified directory continuously for new files
2. WHEN a new file is created in the monitored directory THEN the system SHALL detect it within 5 seconds
3. WHEN the daemon encounters an error THEN the system SHALL log the error and continue monitoring without crashing
4. WHEN the daemon is stopped THEN the system SHALL gracefully shut down and release all resources

### Requirement 2

**User Story:** As a workers' compensation lawyer, I want the system to only process files that start with "SCAN-", so that it ignores other files in the directory.

#### Acceptance Criteria

1. WHEN a new file is created AND the filename starts with "SCAN-" THEN the system SHALL process the file
2. WHEN a new file is created AND the filename does not start with "SCAN-" THEN the system SHALL ignore the file
3. WHEN checking the filename pattern THEN the system SHALL use case-sensitive matching for "SCAN-"

### Requirement 3

**User Story:** As a workers' compensation lawyer, I want the system to validate that processed files are PDFs, so that only valid documents are processed through the AI analysis.

#### Acceptance Criteria

1. WHEN a file matches the "SCAN-" pattern THEN the system SHALL validate if it is a PDF file
2. WHEN a file is not a PDF THEN the system SHALL rename it by adding "__" prefix and suffix to the original filename
3. WHEN a file is not a PDF THEN the system SHALL not perform AI analysis on it
4. WHEN validating PDF format THEN the system SHALL check both file extension and file header/magic bytes

### Requirement 4

**User Story:** As a workers' compensation lawyer, I want the system to extract the first page of PDF documents for AI analysis, so that processing is efficient and cost-effective.

#### Acceptance Criteria

1. WHEN a valid PDF file is detected THEN the system SHALL extract only the first page
2. WHEN extracting the first page THEN the system SHALL create a temporary file for AI processing
3. WHEN the AI analysis is complete THEN the system SHALL delete the temporary first-page file
4. WHEN PDF extraction fails THEN the system SHALL log the error and skip AI processing for that file

### Requirement 5

**User Story:** As a workers' compensation lawyer, I want the system to use AI to identify document types from a predefined list of legal documents, so that files are categorized correctly.

#### Acceptance Criteria

1. WHEN analyzing a PDF first page THEN the system SHALL send it to OpenAI API for document classification
2. WHEN the AI analyzes the document THEN the system SHALL select from a predefined enum of workers' comp legal document types
3. WHEN the AI cannot determine the document type THEN the system SHALL use "unknown" as the document type
4. WHEN the API call fails THEN the system SHALL retry up to 3 times before marking as "unknown"

### Requirement 6

**User Story:** As a workers' compensation lawyer, I want the system to extract client names from documents, so that files can be organized by client.

#### Acceptance Criteria

1. WHEN analyzing a PDF with AI THEN the system SHALL attempt to extract the client name from the document
2. WHEN no client name is found THEN the system SHALL use "john_doe" as the client name
3. WHEN multiple potential client names are found THEN the system SHALL use the most prominent or first occurrence
4. WHEN extracting client names THEN the system SHALL sanitize the name to be filesystem-safe (remove special characters)

### Requirement 7

**User Story:** As a workers' compensation lawyer, I want files to be renamed with a standardized format, so that I can easily identify and organize documents.

#### Acceptance Criteria

1. WHEN AI analysis is complete THEN the system SHALL rename the file using the pattern "__doc_type__client_name_todays_date.pdf"
2. WHEN generating the new filename THEN the system SHALL use today's date in YYYY-MM-DD format
3. WHEN the target filename already exists THEN the system SHALL append a numeric suffix (e.g., "_001") to make it unique
4. WHEN renaming fails THEN the system SHALL log the error and leave the original file unchanged

### Requirement 8

**User Story:** As a workers' compensation lawyer, I want the system to support specific legal document types relevant to workers' compensation cases, so that categorization is accurate and useful.

#### Acceptance Criteria

1. WHEN defining document types THEN the system SHALL include an enum with the following workers' comp legal document types:
   - MEDICAL_REPORT
   - INJURY_REPORT
   - CLAIM_FORM
   - DEPOSITION
   - EXPERT_WITNESS_REPORT
   - SETTLEMENT_AGREEMENT
   - COURT_ORDER
   - INSURANCE_CORRESPONDENCE
   - WAGE_STATEMENT
   - VOCATIONAL_REPORT
   - IME_REPORT (Independent Medical Examination)
   - SURVEILLANCE_REPORT
   - SUBPOENA
   - MOTION
   - BRIEF
2. WHEN the AI cannot match to any predefined type THEN the system SHALL use "unknown" as the document type

### Requirement 9

**User Story:** As a workers' compensation lawyer, I want comprehensive logging of all system activities, so that I can troubleshoot issues and track processing history.

#### Acceptance Criteria

1. WHEN any file processing occurs THEN the system SHALL log the activity with timestamp, filename, and action taken
2. WHEN errors occur THEN the system SHALL log detailed error information including stack traces
3. WHEN the daemon starts or stops THEN the system SHALL log the event
4. WHEN AI API calls are made THEN the system SHALL log the request and response (excluding sensitive content)