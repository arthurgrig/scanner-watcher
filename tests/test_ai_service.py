"""
Unit tests for the AI service module.

This module contains comprehensive tests for the AIService class,
including mocked API responses and error handling scenarios.
"""

import json
import pytest
from unittest.mock import Mock, patch, mock_open
import base64
import time

from legal_document_processor.services.ai_service import AIService
from legal_document_processor.config.config import Config, DocumentType
from legal_document_processor.models.data_models import ClassificationResult


@pytest.fixture
def mock_config():
    """Create a mock configuration for testing."""
    return Config(
        watch_directory="/test/watch",
        openai_api_key="sk-test-key-123",
        log_level="INFO",
        retry_attempts=3,
        temp_dir="/tmp/test"
    )


@pytest.fixture
def ai_service(mock_config):
    """Create an AIService instance for testing."""
    with patch('legal_document_processor.services.ai_service.OpenAI'):
        return AIService(mock_config)


class TestAIService:
    """Test cases for the AIService class."""
    
    def test_init(self, mock_config):
        """Test AIService initialization."""
        with patch('legal_document_processor.services.ai_service.OpenAI') as mock_openai:
            service = AIService(mock_config)
            
            assert service.config == mock_config
            assert service.retry_attempts == 3
            mock_openai.assert_called_once_with(api_key="sk-test-key-123")
    
    def test_encode_image_success(self, ai_service):
        """Test successful image encoding."""
        test_image_data = b"fake_image_data"
        expected_base64 = base64.b64encode(test_image_data).decode('utf-8')
        
        with patch("builtins.open", mock_open(read_data=test_image_data)):
            with patch("os.path.exists", return_value=True):
                with patch("os.path.isfile", return_value=True):
                    with patch("os.access", return_value=True):
                        with patch("os.path.getsize", return_value=1000):
                            result = ai_service._encode_image("/test/image.jpg")
            
        assert result == expected_base64
    
    def test_encode_image_file_not_found(self, ai_service):
        """Test image encoding when file doesn't exist."""
        with patch("builtins.open", side_effect=FileNotFoundError("File not found")):
            with pytest.raises(FileNotFoundError):
                ai_service._encode_image("/nonexistent/image.jpg")
    
    def test_prepare_prompt(self, ai_service):
        """Test prompt preparation."""
        prompt = ai_service._prepare_prompt()
        
        # Check that prompt contains expected elements
        assert "workers' compensation" in prompt.lower()
        assert "MEDICAL_REPORT" in prompt
        assert "CLAIM_FORM" in prompt
        assert "document type" in prompt.lower()
        assert "client name" in prompt.lower()
        assert "confidence" in prompt.lower()
        
        # Ensure UNKNOWN is not in the document types list
        assert "UNKNOWN" not in prompt or prompt.count("UNKNOWN") == 1  # Only in instructions
    
    def test_sanitize_client_name_normal(self, ai_service):
        """Test client name sanitization with normal input."""
        test_cases = [
            ("John Doe", "john_doe"),
            ("Mary Jane Smith", "mary_jane_smith"),
            ("Robert O'Connor", "robert_oconnor"),
            ("Jane Smith-Johnson", "jane_smith-johnson"),
            ("", "john_doe"),
            ("   ", "john_doe"),
            ("John/Doe\\Test", "johndoetest"),
            ("Test<>Name", "testname"),
            ("A" * 60, "a" * 50),  # Length limit test
        ]
        
        for input_name, expected in test_cases:
            result = ai_service._sanitize_client_name(input_name)
            assert result == expected, f"Failed for input: '{input_name}'"
    
    def test_sanitize_client_name_special_characters(self, ai_service):
        """Test client name sanitization with various special characters."""
        test_cases = [
            ("John*Doe", "johndoe"),
            ("Mary?Jane", "maryjane"),
            ("Robert|Smith", "robertsmith"),
            ("Jane:Doe", "janedoe"),
            ("Test\"Name", "testname"),
            ("Name<>Test", "nametest"),
            ("User\\Path", "userpath"),
            ("File/Name", "filename"),
            ("Test?*<>:\"|\\Name", "testname"),
        ]
        
        for input_name, expected in test_cases:
            result = ai_service._sanitize_client_name(input_name)
            assert result == expected, f"Failed for input: '{input_name}'"
    
    def test_sanitize_client_name_edge_cases(self, ai_service):
        """Test client name sanitization edge cases."""
        test_cases = [
            (None, "john_doe"),
            ("", "john_doe"),
            ("   ", "john_doe"),
            ("___", "john_doe"),  # Only underscores
            ("123", "123"),  # Numbers only
            ("John123", "john123"),  # Alphanumeric
            ("   John   Doe   ", "john_doe"),  # Extra whitespace
            ("JOHN DOE", "john_doe"),  # Uppercase
            ("john_doe", "john_doe"),  # Already sanitized
        ]
        
        for input_name, expected in test_cases:
            result = ai_service._sanitize_client_name(input_name)
            assert result == expected, f"Failed for input: '{input_name}'"
    
    def test_client_name_extraction_fallback(self, ai_service):
        """Test that john_doe is used when no client name is found."""
        test_cases = [
            {},  # Missing client_name field
            {"client_name": ""},  # Empty client_name
            {"client_name": None},  # None client_name
            {"client_name": "   "},  # Whitespace only
        ]
        
        for response_data in test_cases:
            response_data.update({
                "document_type": "MEDICAL_REPORT",
                "confidence": 0.8
            })
            
            mock_response = Mock()
            mock_response.choices = [Mock()]
            mock_response.choices[0].message.content = json.dumps(response_data)
            
            result = ai_service._parse_response(mock_response)
            assert result.client_name == "john_doe", f"Failed for response: {response_data}"
    
    def test_parse_response_success(self, ai_service):
        """Test successful response parsing."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            "document_type": "MEDICAL_REPORT",
            "client_name": "John Doe",
            "confidence": 0.95
        })
        
        result = ai_service._parse_response(mock_response)
        
        assert isinstance(result, ClassificationResult)
        assert result.document_type == DocumentType.MEDICAL_REPORT
        assert result.client_name == "john_doe"
        assert result.confidence == 0.95
        assert "MEDICAL_REPORT" in result.raw_response
    
    def test_parse_response_invalid_document_type(self, ai_service):
        """Test response parsing with invalid document type."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            "document_type": "INVALID_TYPE",
            "client_name": "John Doe",
            "confidence": 0.8
        })
        
        result = ai_service._parse_response(mock_response)
        
        assert result.document_type == DocumentType.UNKNOWN
        assert result.client_name == "john_doe"
        assert result.confidence == 0.8
    
    def test_parse_response_malformed_json(self, ai_service):
        """Test response parsing with malformed JSON."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = "This is not valid JSON"
        
        # With structured outputs, this should be very rare, but we should handle it gracefully
        # The error handler will catch the exception and the classify_document method will return fallback
        with pytest.raises(ValueError, match="Invalid JSON in API response"):
            ai_service._parse_response(mock_response)
    
    def test_parse_response_missing_fields(self, ai_service):
        """Test response parsing with missing fields."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            "document_type": "CLAIM_FORM"
            # Missing client_name and confidence
        })
        
        result = ai_service._parse_response(mock_response)
        
        assert result.document_type == DocumentType.CLAIM_FORM
        assert result.client_name == "john_doe"
        assert result.confidence == 0.0
    
    def test_parse_response_confidence_clamping(self, ai_service):
        """Test that confidence values are clamped to valid range."""
        test_cases = [
            (-0.5, 0.0),
            (1.5, 1.0),
            (0.5, 0.5),
            (0.0, 0.0),
            (1.0, 1.0)
        ]
        
        for input_confidence, expected_confidence in test_cases:
            mock_response = Mock()
            mock_response.choices = [Mock()]
            mock_response.choices[0].message.content = json.dumps({
                "document_type": "MEDICAL_REPORT",
                "client_name": "John Doe",
                "confidence": input_confidence
            })
            
            result = ai_service._parse_response(mock_response)
            assert result.confidence == expected_confidence
    
    def test_make_api_call_parameters(self, ai_service):
        """Test that API call uses correct parameters."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message = Mock()
        mock_response.choices[0].message.content = '{"document_type": "MEDICAL_REPORT", "client_name": "test", "confidence": 0.9}'
        ai_service.client.chat.completions.create.return_value = mock_response
        
        ai_service._make_api_call("test_base64", "test_prompt")
        
        call_args = ai_service.client.chat.completions.create.call_args
        assert call_args[1]["model"] == "gpt-4o-mini"
        assert call_args[1]["max_tokens"] == 500
        assert call_args[1]["temperature"] == 0.1
        
        # Check response format for structured output
        assert "response_format" in call_args[1]
        response_format = call_args[1]["response_format"]
        assert response_format["type"] == "json_schema"
        assert "json_schema" in response_format
        assert response_format["json_schema"]["name"] == "DocumentClassification"
        assert response_format["json_schema"]["strict"] == True
        
        # Check message structure
        messages = call_args[1]["messages"]
        assert len(messages) == 1
        assert messages[0]["role"] == "user"
        assert len(messages[0]["content"]) == 2
        assert messages[0]["content"][0]["type"] == "text"
        assert messages[0]["content"][0]["text"] == "test_prompt"
        assert messages[0]["content"][1]["type"] == "image_url"
        assert "data:image/jpeg;base64,test_base64" in messages[0]["content"][1]["image_url"]["url"]
    
    @patch('legal_document_processor.services.ai_service.AIService._encode_image')
    @patch('legal_document_processor.services.ai_service.AIService._make_api_call')
    @patch('legal_document_processor.services.ai_service.AIService._parse_response')
    def test_classify_document_success(self, mock_parse, mock_api_call, mock_encode, ai_service):
        """Test successful document classification."""
        # Setup mocks
        mock_encode.return_value = "fake_base64"
        mock_api_response = Mock()
        mock_api_call.return_value = mock_api_response
        expected_result = ClassificationResult(
            document_type=DocumentType.MEDICAL_REPORT,
            client_name="john_doe",
            confidence=0.9,
            raw_response="test response"
        )
        mock_parse.return_value = expected_result
        
        # Execute
        result = ai_service.classify_document("/test/image.jpg")
        
        # Verify
        assert result == expected_result
        mock_encode.assert_called_once_with("/test/image.jpg")
        mock_api_call.assert_called_once()
        mock_parse.assert_called_once_with(mock_api_response)
    
    @patch('legal_document_processor.services.ai_service.AIService._encode_image')
    def test_classify_document_encoding_failure(self, mock_encode, ai_service):
        """Test document classification when image encoding fails."""
        mock_encode.side_effect = FileNotFoundError("Image not found")
        
        result = ai_service.classify_document("/nonexistent/image.jpg")
        
        # Should return fallback result
        assert result.document_type == DocumentType.UNKNOWN
        assert result.client_name == "john_doe"
        assert result.confidence == 0.0
        assert "Error:" in result.raw_response
    
    @patch('legal_document_processor.services.ai_service.AIService._encode_image')
    @patch('legal_document_processor.services.ai_service.AIService._make_api_call')
    def test_classify_document_api_failure(self, mock_api_call, mock_encode, ai_service):
        """Test document classification when API calls fail."""
        mock_encode.return_value = "fake_base64"
        mock_api_call.side_effect = Exception("API failure")
        
        result = ai_service.classify_document("/test/image.jpg")
        
        # Should return fallback result
        assert result.document_type == DocumentType.UNKNOWN
        assert result.client_name == "john_doe"
        assert result.confidence == 0.0
        assert "Error:" in result.raw_response
    
    def test_multiple_client_names_handling(self, ai_service):
        """Test handling of multiple potential client names (requirement 6.3)."""
        # Test that the AI service prompt instructs to use the most prominent or first occurrence
        prompt = ai_service._prepare_prompt()
        assert "most prominent or first occurrence" in prompt
        
        # Test that when AI returns a client name, it's properly sanitized
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            "document_type": "MEDICAL_REPORT",
            "client_name": "John Doe, Jane Smith",  # Multiple names scenario
            "confidence": 0.9
        })
        
        result = ai_service._parse_response(mock_response)
        
        # The sanitization should handle this appropriately
        assert result.client_name == "john_doe_jane_smith"
        assert result.document_type == DocumentType.MEDICAL_REPORT
        assert result.confidence == 0.9


class TestAIServiceIntegration:
    """Integration tests for AIService (these would use real API calls in a full test suite)."""
    
    def test_full_workflow_mock(self, ai_service):
        """Test the complete workflow with mocked components."""
        # This test demonstrates how the full workflow would work
        # In a real scenario, you might have integration tests that use actual API calls
        
        test_image_data = b"fake_image_data"
        mock_api_response = {
            "document_type": "INJURY_REPORT",
            "client_name": "Jane Smith",
            "confidence": 0.85
        }
        
        with patch("builtins.open", mock_open(read_data=test_image_data)):
            with patch("os.path.exists", return_value=True):
                with patch("os.path.isfile", return_value=True):
                    with patch("os.access", return_value=True):
                        with patch("os.path.getsize", return_value=1000):
                            with patch.object(ai_service.client.chat.completions, 'create') as mock_create:
                                # Setup mock response
                                mock_response = Mock()
                                mock_response.choices = [Mock()]
                                mock_response.choices[0].message = Mock()
                                mock_response.choices[0].message.content = json.dumps(mock_api_response)
                                mock_create.return_value = mock_response
                                
                                # Execute classification
                                result = ai_service.classify_document("/test/injury_report.jpg")
                                
                                # Verify results
                                assert result.document_type == DocumentType.INJURY_REPORT
                                assert result.client_name == "jane_smith"
                                assert result.confidence == 0.85
                                assert mock_create.called
    
    def test_client_name_extraction_workflow(self, ai_service):
        """Test the complete client name extraction and sanitization workflow."""
        test_cases = [
            # (AI response client_name, expected sanitized name)
            ("John Doe", "john_doe"),
            ("Mary Jane O'Connor", "mary_jane_oconnor"),
            ("Robert Smith-Johnson", "robert_smith-johnson"),
            ("", "john_doe"),  # Empty name fallback
            ("Test/Name\\With*Special?Chars", "testnamewithspecialchars"),
            ("   Whitespace   Name   ", "whitespace_name"),
        ]
        
        test_image_data = b"fake_image_data"
        
        for ai_client_name, expected_sanitized in test_cases:
            mock_api_response = {
                "document_type": "MEDICAL_REPORT",
                "client_name": ai_client_name,
                "confidence": 0.9
            }
            
            with patch("builtins.open", mock_open(read_data=test_image_data)):
                with patch("os.path.exists", return_value=True):
                    with patch("os.path.isfile", return_value=True):
                        with patch("os.access", return_value=True):
                            with patch("os.path.getsize", return_value=1000):
                                with patch.object(ai_service.client.chat.completions, 'create') as mock_create:
                                    # Setup mock response
                                    mock_response = Mock()
                                    mock_response.choices = [Mock()]
                                    mock_response.choices[0].message = Mock()
                                    mock_response.choices[0].message.content = json.dumps(mock_api_response)
                                    mock_create.return_value = mock_response
                                    
                                    # Execute classification
                                    result = ai_service.classify_document("/test/document.jpg")
                                    
                                    # Verify client name is properly extracted and sanitized
                                    assert result.client_name == expected_sanitized, f"Failed for input: '{ai_client_name}'"
                                    assert result.document_type == DocumentType.MEDICAL_REPORT
                                    assert result.confidence == 0.9