#!/usr/bin/env python3
"""
Integration test for file validation functionality.
This script tests the file validation with real files to ensure everything works correctly.
"""

import tempfile
import os
from pathlib import Path

from legal_document_processor.utils.file_validator import (
    is_pdf_file,
    get_file_type_info,
    is_file_corrupted,
    validate_file_access,
    FileValidationError
)

def test_file_validation_integration():
    """Test file validation with various real file scenarios."""
    
    print("Testing file validation integration...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        
        # Test 1: Create a mock PDF file
        print("\n1. Testing PDF validation...")
        pdf_file = temp_path / "test.pdf"
        pdf_content = b'%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\nxref\n0 1\n0000000000 65535 f \ntrailer\n<<\n/Size 1\n/Root 1 0 R\n>>\nstartxref\n9\n%%EOF'
        pdf_file.write_bytes(pdf_content)
        
        try:
            result = is_pdf_file(str(pdf_file))
            print(f"   PDF validation result: {result}")
            
            mime_type, description = get_file_type_info(str(pdf_file))
            print(f"   MIME type: {mime_type}")
            print(f"   Description: {description}")
            
        except Exception as e:
            print(f"   Error: {e}")
        
        # Test 2: Create a text file with PDF extension
        print("\n2. Testing fake PDF (text file with .pdf extension)...")
        fake_pdf = temp_path / "fake.pdf"
        fake_pdf.write_text("This is not a PDF file")
        
        try:
            result = is_pdf_file(str(fake_pdf))
            print(f"   Fake PDF validation result: {result}")
            
            mime_type, description = get_file_type_info(str(fake_pdf))
            print(f"   MIME type: {mime_type}")
            print(f"   Description: {description}")
            
        except Exception as e:
            print(f"   Error: {e}")
        
        # Test 3: Create a regular text file
        print("\n3. Testing text file...")
        txt_file = temp_path / "test.txt"
        txt_file.write_text("Hello, this is a text file!")
        
        try:
            result = is_pdf_file(str(txt_file))
            print(f"   Text file PDF validation result: {result}")
            
            mime_type, description = get_file_type_info(str(txt_file))
            print(f"   MIME type: {mime_type}")
            print(f"   Description: {description}")
            
        except Exception as e:
            print(f"   Error: {e}")
        
        # Test 4: Test file corruption detection
        print("\n4. Testing file corruption detection...")
        
        # Empty file
        empty_file = temp_path / "empty.txt"
        empty_file.touch()
        
        corrupted = is_file_corrupted(str(empty_file))
        print(f"   Empty file corruption check: {corrupted}")
        
        # Normal file
        normal_file = temp_path / "normal.txt"
        normal_file.write_text("This is a normal file with content")
        
        corrupted = is_file_corrupted(str(normal_file))
        print(f"   Normal file corruption check: {corrupted}")
        
        # Test 5: Test file access validation
        print("\n5. Testing file access validation...")
        
        access_ok = validate_file_access(str(normal_file))
        print(f"   Normal file access validation: {access_ok}")
        
        access_fail = validate_file_access("/nonexistent/file.txt")
        print(f"   Nonexistent file access validation: {access_fail}")
        
        # Test 6: Test with various file extensions
        print("\n6. Testing various file extensions...")
        
        test_files = [
            ("document.pdf", pdf_content),
            ("image.jpg", b'\xff\xd8\xff\xe0\x00\x10JFIF'),  # JPEG header
            ("archive.zip", b'PK\x03\x04'),  # ZIP header
            ("data.bin", b'\x00\x01\x02\x03\x04\x05'),
        ]
        
        for filename, content in test_files:
            test_file = temp_path / filename
            test_file.write_bytes(content)
            
            try:
                is_pdf = is_pdf_file(str(test_file))
                mime_type, description = get_file_type_info(str(test_file))
                print(f"   {filename}: PDF={is_pdf}, MIME={mime_type}")
            except Exception as e:
                print(f"   {filename}: Error - {e}")
    
    print("\nIntegration test completed!")

if __name__ == "__main__":
    test_file_validation_integration()