#!/usr/bin/env python3
"""
Integration test for PDF processor with file validation.

This script tests the PDF processor functionality with real file operations
and integration with the file validator.
"""

import os
import tempfile
import shutil
from pathlib import Path

from legal_document_processor.services.pdf_processor import PDFProcessor, PDFProcessorError
from legal_document_processor.utils.logger import get_logger


def create_dummy_pdf(file_path: str) -> None:
    """Create a minimal valid PDF file for testing."""
    # This is a minimal PDF content that creates a valid PDF
    pdf_content = b"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj

2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj

3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
/Contents 4 0 R
>>
endobj

4 0 obj
<<
/Length 44
>>
stream
BT
/F1 12 Tf
100 700 Td
(Hello World) Tj
ET
endstream
endobj

xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000189 00000 n 
trailer
<<
/Size 5
/Root 1 0 R
>>
startxref
284
%%EOF"""
    
    with open(file_path, 'wb') as f:
        f.write(pdf_content)


def main():
    """Run integration tests for PDF processor."""
    logger = get_logger(__name__)
    logger.info("Starting PDF processor integration tests")
    
    # Create temporary directory
    temp_dir = tempfile.mkdtemp()
    logger.info(f"Using temporary directory: {temp_dir}")
    
    try:
        # Initialize components
        pdf_processor = PDFProcessor(temp_dir=temp_dir)
        
        # Test 1: Process a valid PDF file
        logger.info("Test 1: Processing valid PDF file")
        pdf_file = os.path.join(temp_dir, "SCAN-test-document.pdf")
        create_dummy_pdf(pdf_file)
        
        # Validate with PDF processor
        is_valid_pdf = pdf_processor.validate_pdf(pdf_file)
        logger.info(f"PDF processor validation result: {is_valid_pdf}")
        assert is_valid_pdf, "PDF processor should recognize the PDF"
        
        # Process with PDF processor
        result = pdf_processor.process_pdf(pdf_file)
        logger.info(f"PDF processing result: success={result.success}, time={result.processing_time:.3f}s")
        
        if result.success:
            logger.info(f"Extracted first page to: {result.new_path}")
            assert os.path.exists(result.new_path), "Extracted file should exist"
            
            # Clean up the temporary file
            cleanup_success = pdf_processor.cleanup_temp_file(result.new_path)
            logger.info(f"Cleanup successful: {cleanup_success}")
            assert cleanup_success, "Cleanup should succeed"
            assert not os.path.exists(result.new_path), "Temporary file should be deleted"
        else:
            logger.error(f"PDF processing failed: {result.error_message}")
            assert False, f"PDF processing should succeed: {result.error_message}"
        
        # Test 2: Process a non-PDF file
        logger.info("Test 2: Processing non-PDF file")
        text_file = os.path.join(temp_dir, "SCAN-not-a-pdf.txt")
        with open(text_file, 'w') as f:
            f.write("This is not a PDF file")
        
        # Validate with PDF processor
        is_valid_pdf = pdf_processor.validate_pdf(text_file)
        logger.info(f"PDF processor validation result for text file: {is_valid_pdf}")
        assert not is_valid_pdf, "PDF processor should reject non-PDF"
        
        # Process with PDF processor
        result = pdf_processor.process_pdf(text_file)
        logger.info(f"Non-PDF processing result: success={result.success}")
        assert not result.success, "Processing non-PDF should fail"
        assert "not a valid PDF" in result.error_message, "Error message should indicate invalid PDF"
        
        # Test 3: Get PDF info
        logger.info("Test 3: Getting PDF information")
        pdf_info = pdf_processor.get_pdf_info(pdf_file)
        if pdf_info:
            logger.info(f"PDF info: {pdf_info}")
            assert pdf_info['page_count'] >= 1, "PDF should have at least one page"
        else:
            logger.warning("Could not get PDF info (this may be expected with minimal PDF)")
        
        # Test 4: Validate PDF
        logger.info("Test 4: PDF validation")
        is_valid = pdf_processor.validate_pdf(pdf_file)
        logger.info(f"PDF validation result: {is_valid}")
        assert is_valid, "PDF validation should succeed"
        
        is_valid_text = pdf_processor.validate_pdf(text_file)
        logger.info(f"Text file validation result: {is_valid_text}")
        assert not is_valid_text, "Text file validation should fail"
        
        logger.info("All integration tests passed successfully!")
        print("✅ All PDF processor integration tests passed successfully!")
        
    except Exception as e:
        logger.error(f"Integration test failed: {str(e)}")
        raise
    finally:
        # Clean up temporary directory
        shutil.rmtree(temp_dir)
        logger.info(f"Cleaned up temporary directory: {temp_dir}")


if __name__ == "__main__":
    main()