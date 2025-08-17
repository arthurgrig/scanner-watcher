#!/usr/bin/env python3.12
"""
Setup verification script for Legal Document Processor.
This script verifies that the development environment is properly configured.
"""

import sys
import subprocess
import importlib
import os
from pathlib import Path


def check_python_version():
    """Check if the correct Python version is being used."""
    print("🐍 Checking Python version...")
    
    required_version = (3, 12, 3)
    current_version = sys.version_info[:3]
    
    print(f"   Current: Python {'.'.join(map(str, current_version))}")
    print(f"   Required: Python {'.'.join(map(str, required_version))}")
    
    if current_version >= required_version:
        print("   ✅ Python version is compatible")
        return True
    else:
        print("   ❌ Python version is too old")
        return False


def check_python_executable():
    """Check if python3.12 is available and being used."""
    print("\n🔧 Checking Python executable...")
    
    try:
        result = subprocess.run(['which', 'python3.12'], 
                              capture_output=True, text=True, check=True)
        python_path = result.stdout.strip()
        print(f"   python3.12 path: {python_path}")
        
        # Check if current executable matches python3.12
        current_executable = sys.executable
        print(f"   Current executable: {current_executable}")
        
        if 'python3.12' in current_executable or current_executable == python_path:
            print("   ✅ Using correct Python executable")
            return True
        else:
            print("   ⚠️  Warning: Not using python3.12 directly")
            print("   Consider running with: python3.12 verify-setup.py")
            return True  # Still allow to continue
            
    except subprocess.CalledProcessError:
        print("   ❌ python3.12 not found in PATH")
        print("   Please install Python 3.12.3 following DEVELOPMENT.md")
        return False


def check_dependencies():
    """Check if all required dependencies are installed."""
    print("\n📦 Checking dependencies...")
    
    required_packages = [
        'watchdog',
        'openai', 
        'magic',
        'PIL',
        'PyPDF2',
        'fitz',  # PyMuPDF
        'pytest',
        'black',
        'flake8',
        'mypy'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            importlib.import_module(package)
            print(f"   ✅ {package}")
        except ImportError:
            print(f"   ❌ {package} (missing)")
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n   Missing packages: {', '.join(missing_packages)}")
        print("   Run: python3.12 -m pip install -r requirements.txt")
        return False
    else:
        print("   ✅ All dependencies installed")
        return True


def check_project_structure():
    """Check if the project structure is correct."""
    print("\n📁 Checking project structure...")
    
    required_files = [
        'legal_document_processor/__init__.py',
        'tests/__init__.py',
        'requirements.txt',
        'pyproject.toml',
        '.python-version',
        'DEVELOPMENT.md',
        'Makefile'
    ]
    
    required_dirs = [
        'legal_document_processor',
        'tests',
        '.vscode'
    ]
    
    missing_items = []
    
    # Check files
    for file_path in required_files:
        if Path(file_path).exists():
            print(f"   ✅ {file_path}")
        else:
            print(f"   ❌ {file_path} (missing)")
            missing_items.append(file_path)
    
    # Check directories
    for dir_path in required_dirs:
        if Path(dir_path).is_dir():
            print(f"   ✅ {dir_path}/")
        else:
            print(f"   ❌ {dir_path}/ (missing)")
            missing_items.append(dir_path)
    
    if missing_items:
        print(f"\n   Missing items: {', '.join(missing_items)}")
        return False
    else:
        print("   ✅ Project structure is correct")
        return True


def check_package_import():
    """Check if the main package can be imported."""
    print("\n📥 Checking package import...")
    
    try:
        import legal_document_processor
        print("   ✅ legal_document_processor package imports successfully")
        
        # Check main components
        from legal_document_processor.config.config import Config
        from legal_document_processor.services.daemon_service import DaemonService
        from legal_document_processor.services.file_processor import FileProcessor
        print("   ✅ Main components import successfully")
        
        return True
        
    except ImportError as e:
        print(f"   ❌ Import failed: {e}")
        print("   Make sure you're in the project root directory")
        return False


def run_quick_test():
    """Run a quick test to verify everything works."""
    print("\n🧪 Running quick test...")
    
    try:
        result = subprocess.run([
            'python3.12', '-m', 'pytest', 
            'tests/test_config.py', '-v', '--tb=short'
        ], capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print("   ✅ Quick test passed")
            return True
        else:
            print("   ❌ Quick test failed")
            print("   Output:", result.stdout[-200:] if result.stdout else "No output")
            print("   Error:", result.stderr[-200:] if result.stderr else "No error")
            return False
            
    except subprocess.TimeoutExpired:
        print("   ❌ Test timed out")
        return False
    except Exception as e:
        print(f"   ❌ Test execution failed: {e}")
        return False


def main():
    """Main verification function."""
    print("Legal Document Processor - Setup Verification")
    print("=" * 50)
    
    checks = [
        ("Python Version", check_python_version),
        ("Python Executable", check_python_executable),
        ("Dependencies", check_dependencies),
        ("Project Structure", check_project_structure),
        ("Package Import", check_package_import),
        ("Quick Test", run_quick_test),
    ]
    
    results = []
    
    for check_name, check_func in checks:
        try:
            result = check_func()
            results.append((check_name, result))
        except Exception as e:
            print(f"   ❌ {check_name} check failed with error: {e}")
            results.append((check_name, False))
    
    # Summary
    print("\n" + "=" * 50)
    print("📋 VERIFICATION SUMMARY")
    print("=" * 50)
    
    passed = 0
    total = len(results)
    
    for check_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status:8} {check_name}")
        if result:
            passed += 1
    
    print(f"\nResults: {passed}/{total} checks passed")
    
    if passed == total:
        print("\n🎉 All checks passed! Your development environment is ready.")
        print("\nNext steps:")
        print("  • Run 'make test' to run all tests")
        print("  • Run 'make help' to see all available commands")
        print("  • Check DEVELOPMENT.md for detailed usage instructions")
        return 0
    else:
        print(f"\n⚠️  {total - passed} checks failed. Please fix the issues above.")
        print("\nFor help:")
        print("  • Check DEVELOPMENT.md for setup instructions")
        print("  • Run 'source setup-env.sh' to configure your shell")
        print("  • Make sure you're using python3.12")
        return 1


if __name__ == "__main__":
    sys.exit(main())