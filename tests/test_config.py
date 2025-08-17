"""
Unit tests for configuration management.
"""

import os
import tempfile
import unittest
from unittest.mock import patch

from legal_document_processor.config.config import (
    Config,
    DocumentType,
    get_document_types,
    is_valid_document_type
)


class TestDocumentType(unittest.TestCase):
    """Test cases for DocumentType enum."""
    
    def test_document_type_enum_values(self):
        """Test that all required document types are present."""
        expected_types = {
            'MEDICAL_REPORT',
            'INJURY_REPORT',
            'CLAIM_FORM',
            'DEPOSITION',
            'EXPERT_WITNESS_REPORT',
            'SETTLEMENT_AGREEMENT',
            'COURT_ORDER',
            'INSURANCE_CORRESPONDENCE',
            'WAGE_STATEMENT',
            'VOCATIONAL_REPORT',
            'IME_REPORT',
            'SURVEILLANCE_REPORT',
            'SUBPOENA',
            'MOTION',
            'BRIEF',
            'UNKNOWN'
        }
        
        actual_types = {doc_type.value for doc_type in DocumentType}
        self.assertEqual(expected_types, actual_types)
    
    def test_document_type_string_values(self):
        """Test that document type enum values are strings."""
        for doc_type in DocumentType:
            self.assertIsInstance(doc_type.value, str)
            self.assertEqual(doc_type.value, doc_type.name)


class TestConfigUtilityFunctions(unittest.TestCase):
    """Test cases for configuration utility functions."""
    
    def test_get_document_types(self):
        """Test get_document_types returns all document type values."""
        doc_types = get_document_types()
        self.assertEqual(len(doc_types), len(DocumentType))
        
        for doc_type in DocumentType:
            self.assertIn(doc_type.value, doc_types)
    
    def test_is_valid_document_type_valid(self):
        """Test is_valid_document_type with valid document types."""
        for doc_type in DocumentType:
            self.assertTrue(is_valid_document_type(doc_type.value))
    
    def test_is_valid_document_type_invalid(self):
        """Test is_valid_document_type with invalid document types."""
        invalid_types = ['INVALID_TYPE', 'medical_report', '', 'UNKNOWN_TYPE']
        
        for invalid_type in invalid_types:
            self.assertFalse(is_valid_document_type(invalid_type))


class TestConfig(unittest.TestCase):
    """Test cases for Config class."""
    
    def setUp(self):
        """Set up test fixtures."""
        # Create a temporary directory for testing
        self.temp_dir = tempfile.mkdtemp()
        self.temp_watch_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        """Clean up test fixtures."""
        # Clean up temporary directories
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        shutil.rmtree(self.temp_watch_dir, ignore_errors=True)
    
    def test_config_creation_with_valid_data(self):
        """Test Config creation with valid data."""
        config = Config(
            watch_directory=self.temp_watch_dir,
            openai_api_key='sk-test-key-123',
            log_level='DEBUG',
            retry_attempts=5,
            temp_dir=self.temp_dir
        )
        
        self.assertEqual(config.watch_directory, self.temp_watch_dir)
        self.assertEqual(config.openai_api_key, 'sk-test-key-123')
        self.assertEqual(config.log_level, 'DEBUG')
        self.assertEqual(config.retry_attempts, 5)
        self.assertEqual(config.temp_dir, self.temp_dir)
    
    def test_config_defaults(self):
        """Test Config default values."""
        config = Config(
            watch_directory=self.temp_watch_dir,
            openai_api_key='sk-test-key-123'
        )
        
        self.assertEqual(config.log_level, 'INFO')
        self.assertEqual(config.retry_attempts, 3)
        self.assertEqual(config.temp_dir, '/tmp/legal_doc_processor')
    
    @patch.dict(os.environ, {
        'LEGAL_DOC_PROCESSOR_WATCH_DIR': '/test/watch/dir',
        'LEGAL_DOC_PROCESSOR_OPENAI_API_KEY': 'sk-test-key-456',
        'LEGAL_DOC_PROCESSOR_LOG_LEVEL': 'WARNING',
        'LEGAL_DOC_PROCESSOR_RETRY_ATTEMPTS': '5',
        'LEGAL_DOC_PROCESSOR_TEMP_DIR': '/test/temp/dir'
    })
    def test_from_environment_all_variables(self):
        """Test Config.from_environment with all environment variables set."""
        config = Config.from_environment()
        
        self.assertEqual(config.watch_directory, '/test/watch/dir')
        self.assertEqual(config.openai_api_key, 'sk-test-key-456')
        self.assertEqual(config.log_level, 'WARNING')
        self.assertEqual(config.retry_attempts, 5)
        self.assertEqual(config.temp_dir, '/test/temp/dir')
    
    @patch.dict(os.environ, {
        'LEGAL_DOC_PROCESSOR_WATCH_DIR': '/test/watch/dir',
        'LEGAL_DOC_PROCESSOR_OPENAI_API_KEY': 'sk-test-key-789'
    }, clear=True)
    def test_from_environment_required_only(self):
        """Test Config.from_environment with only required variables."""
        config = Config.from_environment()
        
        self.assertEqual(config.watch_directory, '/test/watch/dir')
        self.assertEqual(config.openai_api_key, 'sk-test-key-789')
        self.assertEqual(config.log_level, 'INFO')  # default
        self.assertEqual(config.retry_attempts, 3)  # default
        self.assertEqual(config.temp_dir, '/tmp/legal_doc_processor')  # default
    
    @patch.dict(os.environ, {}, clear=True)
    def test_from_environment_missing_watch_dir(self):
        """Test Config.from_environment with missing watch directory."""
        with self.assertRaises(ValueError) as context:
            Config.from_environment()
        
        self.assertIn('LEGAL_DOC_PROCESSOR_WATCH_DIR', str(context.exception))
    
    @patch.dict(os.environ, {
        'LEGAL_DOC_PROCESSOR_WATCH_DIR': '/test/watch/dir'
    }, clear=True)
    def test_from_environment_missing_api_key(self):
        """Test Config.from_environment with missing API key."""
        with self.assertRaises(ValueError) as context:
            Config.from_environment()
        
        self.assertIn('LEGAL_DOC_PROCESSOR_OPENAI_API_KEY', str(context.exception))
    
    def test_validate_valid_config(self):
        """Test Config.validate with valid configuration."""
        config = Config(
            watch_directory=self.temp_watch_dir,
            openai_api_key='sk-test-key-123',
            log_level='INFO',
            retry_attempts=3,
            temp_dir=self.temp_dir
        )
        
        # Should not raise any exception
        config.validate()
    
    def test_validate_nonexistent_watch_directory(self):
        """Test Config.validate with non-existent watch directory."""
        config = Config(
            watch_directory='/nonexistent/directory',
            openai_api_key='sk-test-key-123'
        )
        
        with self.assertRaises(ValueError) as context:
            config.validate()
        
        self.assertIn('Watch directory does not exist', str(context.exception))
    
    def test_validate_watch_directory_is_file(self):
        """Test Config.validate when watch directory is a file."""
        # Create a temporary file
        temp_file = os.path.join(self.temp_dir, 'test_file')
        with open(temp_file, 'w') as f:
            f.write('test')
        
        config = Config(
            watch_directory=temp_file,
            openai_api_key='sk-test-key-123'
        )
        
        with self.assertRaises(ValueError) as context:
            config.validate()
        
        self.assertIn('Watch directory is not a directory', str(context.exception))
    
    def test_validate_invalid_log_level(self):
        """Test Config.validate with invalid log level."""
        config = Config(
            watch_directory=self.temp_watch_dir,
            openai_api_key='sk-test-key-123',
            log_level='INVALID'
        )
        
        with self.assertRaises(ValueError) as context:
            config.validate()
        
        self.assertIn('Invalid log level', str(context.exception))
    
    def test_validate_negative_retry_attempts(self):
        """Test Config.validate with negative retry attempts."""
        config = Config(
            watch_directory=self.temp_watch_dir,
            openai_api_key='sk-test-key-123',
            retry_attempts=-1
        )
        
        with self.assertRaises(ValueError) as context:
            config.validate()
        
        self.assertIn('Retry attempts must be non-negative', str(context.exception))
    
    def test_validate_invalid_api_key_format(self):
        """Test Config.validate with invalid API key format."""
        config = Config(
            watch_directory=self.temp_watch_dir,
            openai_api_key='invalid-key-format'
        )
        
        with self.assertRaises(ValueError) as context:
            config.validate()
        
        self.assertIn("OpenAI API key must start with 'sk-'", str(context.exception))
    
    def test_validate_nonexistent_temp_dir_parent(self):
        """Test Config.validate with non-existent temp directory parent."""
        config = Config(
            watch_directory=self.temp_watch_dir,
            openai_api_key='sk-test-key-123',
            temp_dir='/nonexistent/parent/temp'
        )
        
        with self.assertRaises(ValueError) as context:
            config.validate()
        
        self.assertIn('Temp directory parent does not exist', str(context.exception))


if __name__ == '__main__':
    unittest.main()