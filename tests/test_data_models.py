"""
Unit tests for data models in the legal document processor.
"""

import pytest
from datetime import datetime
from legal_document_processor.models import ProcessingResult, ClassificationResult, FileEvent
from legal_document_processor.config.config import DocumentType


class TestProcessingResult:
    """Test cases for ProcessingResult dataclass."""

    def test_successful_processing_result(self):
        """Test creating a successful ProcessingResult."""
        result = ProcessingResult(
            success=True,
            original_path="/path/to/original.pdf",
            new_path="/path/to/renamed.pdf",
            error_message=None,
            processing_time=2.5
        )
        
        assert result.success is True
        assert result.original_path == "/path/to/original.pdf"
        assert result.new_path == "/path/to/renamed.pdf"
        assert result.error_message is None
        assert result.processing_time == 2.5

    def test_failed_processing_result(self):
        """Test creating a failed ProcessingResult."""
        result = ProcessingResult(
            success=False,
            original_path="/path/to/original.pdf",
            new_path=None,
            error_message="PDF validation failed",
            processing_time=0.1
        )
        
        assert result.success is False
        assert result.original_path == "/path/to/original.pdf"
        assert result.new_path is None
        assert result.error_message == "PDF validation failed"
        assert result.processing_time == 0.1

    def test_processing_result_validation_success_without_new_path(self):
        """Test that successful result requires new_path."""
        with pytest.raises(ValueError, match="new_path must be provided when success is True"):
            ProcessingResult(
                success=True,
                original_path="/path/to/original.pdf",
                new_path=None,
                error_message=None,
                processing_time=1.0
            )

    def test_processing_result_validation_failure_without_error(self):
        """Test that failed result requires error_message."""
        with pytest.raises(ValueError, match="error_message must be provided when success is False"):
            ProcessingResult(
                success=False,
                original_path="/path/to/original.pdf",
                new_path=None,
                error_message=None,
                processing_time=1.0
            )

    def test_processing_result_validation_negative_time(self):
        """Test that processing_time cannot be negative."""
        with pytest.raises(ValueError, match="processing_time must be non-negative"):
            ProcessingResult(
                success=True,
                original_path="/path/to/original.pdf",
                new_path="/path/to/renamed.pdf",
                error_message=None,
                processing_time=-1.0
            )

    def test_processing_result_zero_time(self):
        """Test that zero processing time is allowed."""
        result = ProcessingResult(
            success=True,
            original_path="/path/to/original.pdf",
            new_path="/path/to/renamed.pdf",
            error_message=None,
            processing_time=0.0
        )
        assert result.processing_time == 0.0


class TestClassificationResult:
    """Test cases for ClassificationResult dataclass."""

    def test_valid_classification_result(self):
        """Test creating a valid ClassificationResult."""
        result = ClassificationResult(
            document_type=DocumentType.MEDICAL_REPORT,
            client_name="John_Doe",
            confidence=0.95,
            raw_response="Document classified as medical report for John Doe"
        )
        
        assert result.document_type == DocumentType.MEDICAL_REPORT
        assert result.client_name == "John_Doe"
        assert result.confidence == 0.95
        assert result.raw_response == "Document classified as medical report for John Doe"

    def test_classification_result_unknown_type(self):
        """Test ClassificationResult with UNKNOWN document type."""
        result = ClassificationResult(
            document_type=DocumentType.UNKNOWN,
            client_name="UNKNOWN_CLIENT",
            confidence=0.1,
            raw_response="Could not determine document type"
        )
        
        assert result.document_type == DocumentType.UNKNOWN
        assert result.client_name == "UNKNOWN_CLIENT"
        assert result.confidence == 0.1

    def test_classification_result_confidence_validation_too_high(self):
        """Test that confidence cannot be greater than 1.0."""
        with pytest.raises(ValueError, match="confidence must be between 0.0 and 1.0"):
            ClassificationResult(
                document_type=DocumentType.MEDICAL_REPORT,
                client_name="John_Doe",
                confidence=1.5,
                raw_response="Invalid confidence"
            )

    def test_classification_result_confidence_validation_too_low(self):
        """Test that confidence cannot be less than 0.0."""
        with pytest.raises(ValueError, match="confidence must be between 0.0 and 1.0"):
            ClassificationResult(
                document_type=DocumentType.MEDICAL_REPORT,
                client_name="John_Doe",
                confidence=-0.1,
                raw_response="Invalid confidence"
            )

    def test_classification_result_confidence_boundary_values(self):
        """Test that confidence boundary values (0.0 and 1.0) are valid."""
        # Test 0.0
        result_zero = ClassificationResult(
            document_type=DocumentType.UNKNOWN,
            client_name="Test_Client",
            confidence=0.0,
            raw_response="Zero confidence"
        )
        assert result_zero.confidence == 0.0
        
        # Test 1.0
        result_one = ClassificationResult(
            document_type=DocumentType.MEDICAL_REPORT,
            client_name="Test_Client",
            confidence=1.0,
            raw_response="Perfect confidence"
        )
        assert result_one.confidence == 1.0

    def test_classification_result_empty_client_name(self):
        """Test that client_name cannot be empty."""
        with pytest.raises(ValueError, match="client_name cannot be empty or whitespace"):
            ClassificationResult(
                document_type=DocumentType.MEDICAL_REPORT,
                client_name="",
                confidence=0.8,
                raw_response="Empty client name"
            )

    def test_classification_result_whitespace_client_name(self):
        """Test that client_name cannot be only whitespace."""
        with pytest.raises(ValueError, match="client_name cannot be empty or whitespace"):
            ClassificationResult(
                document_type=DocumentType.MEDICAL_REPORT,
                client_name="   ",
                confidence=0.8,
                raw_response="Whitespace client name"
            )

    def test_classification_result_invalid_document_type(self):
        """Test that document_type must be a DocumentType enum."""
        with pytest.raises(ValueError, match="document_type must be a DocumentType enum value"):
            ClassificationResult(
                document_type="INVALID_TYPE",  # String instead of enum
                client_name="John_Doe",
                confidence=0.8,
                raw_response="Invalid document type"
            )


class TestFileEvent:
    """Test cases for FileEvent dataclass."""

    def test_valid_file_event(self):
        """Test creating a valid FileEvent."""
        timestamp = datetime.now()
        event = FileEvent(
            file_path="/path/to/SCAN-document.pdf",
            event_type="created",
            timestamp=timestamp
        )
        
        assert event.file_path == "/path/to/SCAN-document.pdf"
        assert event.event_type == "created"
        assert event.timestamp == timestamp

    def test_file_event_different_event_types(self):
        """Test FileEvent with different event types."""
        timestamp = datetime.now()
        
        # Test created event
        created_event = FileEvent(
            file_path="/path/to/file.pdf",
            event_type="created",
            timestamp=timestamp
        )
        assert created_event.event_type == "created"
        
        # Test modified event
        modified_event = FileEvent(
            file_path="/path/to/file.pdf",
            event_type="modified",
            timestamp=timestamp
        )
        assert modified_event.event_type == "modified"

    def test_file_event_empty_file_path(self):
        """Test that file_path cannot be empty."""
        with pytest.raises(ValueError, match="file_path cannot be empty or whitespace"):
            FileEvent(
                file_path="",
                event_type="created",
                timestamp=datetime.now()
            )

    def test_file_event_whitespace_file_path(self):
        """Test that file_path cannot be only whitespace."""
        with pytest.raises(ValueError, match="file_path cannot be empty or whitespace"):
            FileEvent(
                file_path="   ",
                event_type="created",
                timestamp=datetime.now()
            )

    def test_file_event_empty_event_type(self):
        """Test that event_type cannot be empty."""
        with pytest.raises(ValueError, match="event_type cannot be empty or whitespace"):
            FileEvent(
                file_path="/path/to/file.pdf",
                event_type="",
                timestamp=datetime.now()
            )

    def test_file_event_whitespace_event_type(self):
        """Test that event_type cannot be only whitespace."""
        with pytest.raises(ValueError, match="event_type cannot be empty or whitespace"):
            FileEvent(
                file_path="/path/to/file.pdf",
                event_type="   ",
                timestamp=datetime.now()
            )

    def test_file_event_invalid_timestamp(self):
        """Test that timestamp must be a datetime object."""
        with pytest.raises(ValueError, match="timestamp must be a datetime object"):
            FileEvent(
                file_path="/path/to/file.pdf",
                event_type="created",
                timestamp="2023-01-01"  # String instead of datetime
            )

    def test_file_event_with_specific_timestamp(self):
        """Test FileEvent with a specific timestamp."""
        specific_time = datetime(2023, 12, 25, 10, 30, 45)
        event = FileEvent(
            file_path="/path/to/holiday_scan.pdf",
            event_type="created",
            timestamp=specific_time
        )
        
        assert event.timestamp.year == 2023
        assert event.timestamp.month == 12
        assert event.timestamp.day == 25
        assert event.timestamp.hour == 10
        assert event.timestamp.minute == 30
        assert event.timestamp.second == 45