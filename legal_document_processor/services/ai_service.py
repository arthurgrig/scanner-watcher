"""
AI service for document classification using OpenAI API.

This module provides the AIService class that interfaces with OpenAI's GPT-4o-mini API
to classify legal documents and extract client names from PDF first pages.
"""

import base64
import json
import time
from typing import Optional, Dict, Any
import logging

from openai import OpenAI
from openai.types.chat import ChatCompletion
from openai.types.chat.chat_completion import ChatCompletion

from ..config.config import Config, DocumentType
from ..models.data_models import ClassificationResult
from ..utils.error_handler import (
    with_error_handling, ErrorCategory, ErrorSeverity, 
    get_error_handler, handle_critical_error, is_transient_error
)


logger = logging.getLogger(__name__)


class AIService:
    """
    Service class for AI-powered document classification and client name extraction.
    
    This class handles communication with OpenAI's GPT-4o-mini API to analyze
    legal documents and extract relevant information.
    """
    
    def __init__(self, config: Config):
        """
        Initialize the AI service with configuration.
        
        Args:
            config: Configuration object containing API key and retry settings.
        """
        self.config = config
        self.client = OpenAI(api_key=config.openai_api_key)
        self.retry_attempts = config.retry_attempts
        
    @with_error_handling(
        component="AIService",
        operation="classify_document",
        category=ErrorCategory.EXTERNAL_SERVICE,
        severity=ErrorSeverity.HIGH,
        max_retries=3
    )
    def classify_document(self, image_path: str) -> ClassificationResult:
        """
        Classify a document image and extract client information.
        
        Args:
            image_path: Path to the image file (first page of PDF).
            
        Returns:
            ClassificationResult: Classification results including document type and client name.
            
        Raises:
            Exception: If all retry attempts fail or if the image cannot be processed.
        """
        logger.info(f"Starting document classification for: {image_path}")
        
        try:
            # Validate input
            if not image_path or not image_path.strip():
                raise ValueError("Image path cannot be empty")
            
            # Encode image to base64
            image_base64 = self._encode_image(image_path)
            
            # Prepare the prompt
            prompt = self._prepare_prompt()
            
            # Make API call with enhanced error handling
            response = self._make_api_call(image_base64, prompt)
            
            # Parse the response
            result = self._parse_response(response)
            
            logger.info(f"Classification completed for {image_path}: {result.document_type.value}, client: {result.client_name}")
            return result
            
        except Exception as e:
            # Log the error with context
            logger.error(f"Document classification failed for {image_path}")
            logger.error(f"Exception type: {type(e).__name__}")
            logger.error(f"Exception message: {str(e)}")
            
            context_data = {"image_path": image_path}
            handle_critical_error("AIService", "classify_document", e, context_data)
            
            # Return unknown classification as fallback
            logger.info(f"Returning fallback classification for {image_path}")
            return ClassificationResult(
                document_type=DocumentType.UNKNOWN,
                client_name="john_doe",
                confidence=0.0,
                raw_response=f"Error: {str(e)}"
            )
    
    @with_error_handling(
        component="AIService",
        operation="encode_image",
        category=ErrorCategory.FILE_SYSTEM,
        severity=ErrorSeverity.MEDIUM,
        max_retries=2
    )
    def _encode_image(self, image_path: str) -> str:
        """
        Encode an image file to base64 string.
        
        Args:
            image_path: Path to the image file.
            
        Returns:
            str: Base64 encoded image string.
            
        Raises:
            FileNotFoundError: If the image file doesn't exist.
            Exception: If encoding fails.
        """
        import os
        
        # Validate file exists and is readable
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image file not found: {image_path}")
        
        if not os.path.isfile(image_path):
            raise ValueError(f"Path is not a file: {image_path}")
        
        if not os.access(image_path, os.R_OK):
            raise PermissionError(f"Cannot read image file: {image_path}")
        
        # Check file size (prevent loading extremely large files)
        file_size = os.path.getsize(image_path)
        max_size = 20 * 1024 * 1024  # 20MB limit
        if file_size > max_size:
            raise ValueError(f"Image file too large: {file_size} bytes (max: {max_size})")
        
        if file_size == 0:
            raise ValueError(f"Image file is empty: {image_path}")
        
        try:
            with open(image_path, "rb") as image_file:
                encoded = base64.b64encode(image_file.read()).decode('utf-8')
                logger.debug(f"Successfully encoded image: {image_path} ({file_size} bytes)")
                return encoded
        except MemoryError:
            raise ValueError(f"Not enough memory to encode image: {image_path}")
        except Exception as e:
            logger.error(f"Failed to encode image {image_path}: {str(e)}")
            raise
    
    def _prepare_prompt(self) -> str:
        """
        Prepare the prompt for document classification.
        
        Returns:
            str: Formatted prompt for the AI model.
        """
        document_types = [doc_type.value for doc_type in DocumentType if doc_type != DocumentType.UNKNOWN]
        
        prompt = f"""
You are an expert legal document classifier specializing in workers' compensation cases. 
Analyze the provided document image and extract the following information:

1. DOCUMENT TYPE: Classify the document into one of these specific categories:
{chr(10).join(f"   - {doc_type}" for doc_type in document_types)}

2. CLIENT NAME: Extract the client/claimant name from the document. Look for:
   - Patient name on medical reports
   - Claimant name on claim forms
   - Injured worker name on any document
   - The person who is the subject of the workers' compensation case
   - If multiple potential client names are found, use the most prominent or first occurrence

IMPORTANT INSTRUCTIONS:
- If you cannot determine the document type with confidence, use "UNKNOWN"
- If you cannot find a clear client name, use "john_doe"
- The confidence should be a number between 0.0 and 1.0 representing how certain you are about the classification.
"""
        return prompt.strip()
    
    @with_error_handling(
        component="AIService",
        operation="api_call",
        category=ErrorCategory.EXTERNAL_SERVICE,
        severity=ErrorSeverity.HIGH,
        max_retries=3
    )
    def _make_api_call(self, image_base64: str, prompt: str) -> ChatCompletion:
        """
        Make API call to OpenAI with comprehensive error handling using structured outputs.
        
        Args:
            image_base64: Base64 encoded image string.
            prompt: Prompt text for classification.
            
        Returns:
            ChatCompletion: OpenAI API response.
            
        Raises:
            Exception: If API call fails after all retries.
        """
        # Validate inputs
        if not image_base64:
            raise ValueError("Image base64 data cannot be empty")
        
        if not prompt:
            raise ValueError("Prompt cannot be empty")
        
        # Check if API key is configured
        if not self.config.openai_api_key or self.config.openai_api_key.strip() == "":
            logger.error("OpenAI API key is not configured")
            raise ValueError("OpenAI API key is not configured")
        
        # Log API key status (without exposing the actual key)
        api_key = self.config.openai_api_key.strip()
        if api_key.startswith("sk-"):
            logger.info(f"API key configured: {api_key[:10]}...{api_key[-4:]}")
        else:
            logger.warning(f"API key format may be invalid: {api_key[:10]}...")
        
        # Define the JSON schema for structured output
        schema = {
            "name": "DocumentClassification",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "document_type": {
                        "type": "string", 
                        "enum": [doc_type.value for doc_type in DocumentType]
                    },
                    "client_name": {
                        "type": "string"
                    },
                    "confidence": {
                        "type": "number", 
                        "minimum": 0, 
                        "maximum": 1
                    }
                },
                "required": ["document_type", "client_name", "confidence"],
                "additionalProperties": False
            }
        }
        
        try:
            logger.info("Making OpenAI API call for document classification")
            logger.info(f"Using model: gpt-4o-mini")
            logger.info(f"Image size: {len(image_base64)} characters (base64)")
            logger.info(f"Prompt length: {len(prompt)} characters")
            
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": prompt
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_base64}"
                                }
                            }
                        ]
                    }
                ],
                response_format={
                    "type": "json_schema", 
                    "json_schema": schema
                },
                max_tokens=500,
                temperature=0.1  # Low temperature for consistent classification
            )
            
            # Validate response
            if not response or not response.choices:
                raise ValueError("Empty response from OpenAI API")
            
            if not response.choices[0].message.content:
                raise ValueError("Empty content in OpenAI API response")
            
            # Log the full response for debugging
            logger.info(f"OpenAI API call successful")
            logger.info(f"Response model: {response.model}")
            logger.info(f"Response usage: {response.usage}")
            logger.info(f"Response content: {response.choices[0].message.content}")
            
            return response
            
        except Exception as e:
            # Log detailed error information
            logger.error(f"OpenAI API call failed with exception: {type(e).__name__}")
            logger.error(f"Error message: {str(e)}")
            logger.error(f"Error details: {repr(e)}")
            
            # Categorize the error for better handling
            error_message = str(e).lower()
            
            if "rate limit" in error_message:
                logger.warning("OpenAI API rate limit exceeded")
                raise ConnectionError("API rate limit exceeded")
            elif "authentication" in error_message or "api key" in error_message:
                logger.error("OpenAI API authentication failed")
                logger.error("Please check your API key configuration")
                raise ValueError("API authentication failed - check API key")
            elif "timeout" in error_message:
                logger.warning("OpenAI API request timed out")
                raise TimeoutError("API request timed out")
            elif "connection" in error_message or "network" in error_message:
                logger.warning("Network error during API call")
                raise ConnectionError("Network error during API call")
            elif "quota" in error_message or "billing" in error_message:
                logger.error("OpenAI API quota/billing issue")
                logger.error("Please check your OpenAI account billing status")
                raise ValueError("API quota/billing issue - check OpenAI account")
            else:
                logger.error(f"OpenAI API call failed with unknown error: {str(e)}")
                raise
    
    @with_error_handling(
        component="AIService",
        operation="parse_response",
        category=ErrorCategory.PROCESSING,
        severity=ErrorSeverity.MEDIUM,
        max_retries=1
    )
    def _parse_response(self, response: ChatCompletion) -> ClassificationResult:
        """
        Parse the OpenAI API response into a ClassificationResult.
        
        Args:
            response: OpenAI API response object.
            
        Returns:
            ClassificationResult: Parsed classification result.
        """
        # Validate response structure
        if not response or not hasattr(response, 'choices') or not response.choices:
            raise ValueError("Invalid API response structure")
        
        if not response.choices[0].message or not response.choices[0].message.content:
            raise ValueError("Empty response content")
        
        try:
            # Extract the response content
            content = response.choices[0].message.content.strip()
            logger.info(f"Raw API response: {content}")
            
            if not content:
                raise ValueError("Empty response content after stripping")
            
            # Parse JSON response (structured output guarantees valid JSON)
            parsed_data = json.loads(content)
            
            # Validate required fields
            if not isinstance(parsed_data, dict):
                raise ValueError("Response is not a JSON object")
            
            # Extract and validate document type
            doc_type_str = parsed_data.get("document_type", "UNKNOWN").upper().strip()
            try:
                document_type = DocumentType(doc_type_str)
            except ValueError:
                logger.warning(f"Invalid document type '{doc_type_str}', using UNKNOWN")
                document_type = DocumentType.UNKNOWN
            
            # Extract and sanitize client name
            client_name = parsed_data.get("client_name", "john_doe")
            if client_name is None:
                client_name = "john_doe"
            elif not isinstance(client_name, str):
                client_name = str(client_name)
            client_name = self._sanitize_client_name(client_name)
            
            # Extract and validate confidence
            confidence_raw = parsed_data.get("confidence", 0.0)
            try:
                confidence = float(confidence_raw)
                confidence = max(0.0, min(1.0, confidence))  # Clamp between 0.0 and 1.0
            except (ValueError, TypeError):
                logger.warning(f"Invalid confidence value '{confidence_raw}', using 0.0")
                confidence = 0.0
            
            result = ClassificationResult(
                document_type=document_type,
                client_name=client_name,
                confidence=confidence,
                raw_response=content
            )
            
            logger.info(f"Successfully parsed response: {document_type.value}, {client_name}, {confidence}")
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {str(e)}")
            logger.debug(f"Raw response content: {content}")
            raise ValueError(f"Invalid JSON in API response: {str(e)}")
        
        except Exception as e:
            logger.error(f"Failed to parse API response: {str(e)}")
            logger.debug(f"Raw response content: {content}")
            raise
    

    
    def _sanitize_client_name(self, client_name: str) -> str:
        """
        Sanitize client name to be filesystem-safe.
        
        Args:
            client_name: Raw client name from AI response.
            
        Returns:
            str: Sanitized client name safe for use in filenames.
        """
        if not client_name or not client_name.strip():
            return "john_doe"
        
        # Remove or replace problematic characters
        sanitized = client_name.strip()
        
        # Replace multiple spaces with single spaces first
        import re
        sanitized = re.sub(r'\s+', ' ', sanitized)
        
        # Replace spaces with underscores
        sanitized = sanitized.replace(" ", "_")
        
        # Remove special characters that are problematic in filenames
        problematic_chars = '<>:"/\\|?*'
        for char in problematic_chars:
            sanitized = sanitized.replace(char, "")
        
        # Remove any remaining non-alphanumeric characters except underscores and hyphens
        sanitized = ''.join(c for c in sanitized if c.isalnum() or c in '_-')
        
        # Convert to lowercase for consistency
        sanitized = sanitized.lower()
        
        # Clean up multiple underscores
        sanitized = re.sub(r'_+', '_', sanitized)
        
        # Remove leading/trailing underscores
        sanitized = sanitized.strip('_')
        
        # Ensure it's not empty after sanitization and not just underscores
        if not sanitized or sanitized.replace('_', '').replace('-', '') == '':
            return "john_doe"
        
        # Limit length to reasonable filename length
        if len(sanitized) > 50:
            sanitized = sanitized[:50]
        
        return sanitized