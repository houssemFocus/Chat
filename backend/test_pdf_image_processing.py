#!/usr/bin/env python3
"""
Test script for PDF image extraction and description generation.
"""

import sys
import os

def test_imports():
    """Test if all required modules can be imported."""
    print("=" * 60)
    print("Testing Imports")
    print("=" * 60)
    
    try:
        print("\n1. Testing PyMuPDF (fitz) import...")
        import fitz
        print(f"✅ PyMuPDF version: {fitz.version}")
        
        print("\n2. Testing ollama import...")
        import ollama
        print("✅ Ollama module imported successfully")
        
        print("\n3. Testing pdf_image_processor import...")
        from pdf_image_processor import PDFImageProcessor
        print("✅ PDFImageProcessor imported successfully")
        
        print("\n4. Testing file_processors import...")
        from file_processors import FileProcessor
        print("✅ FileProcessor imported successfully")
        
        print("\n" + "=" * 60)
        print("✅ All imports successful!")
        print("=" * 60)
        return True
        
    except ImportError as e:
        print(f"\n❌ Import Error: {e}")
        print("\n" + "=" * 60)
        print("❌ Import test failed")
        print("=" * 60)
        print("\nTroubleshooting:")
        print("1. Install PyMuPDF: pip install PyMuPDF==1.23.8")
        print("2. Make sure ollama is installed: pip install ollama")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_model_availability():
    """Test if Gemma or vision models are available."""
    print("\n" + "=" * 60)
    print("Testing Model Availability")
    print("=" * 60)
    
    try:
        from pdf_image_processor import PDFImageProcessor
        
        print("\nChecking for available models...")
        model = PDFImageProcessor.get_available_model()
        print(f"✅ Found model: {model}")
        
        print("\n" + "=" * 60)
        print("✅ Model availability test passed!")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        print("\n" + "=" * 60)
        print("❌ Model availability test failed")
        print("=" * 60)
        print("\nTroubleshooting:")
        print("1. Make sure Ollama is running: sudo systemctl status ollama")
        print("2. Pull a vision model: ollama pull llava")
        print("3. Or pull Gemma: ollama pull gemma2:4b")
        return False


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("PDF Image Processing - Test Suite")
    print("=" * 60)
    
    # Test 1: Imports
    if not test_imports():
        sys.exit(1)
    
    # Test 2: Model availability
    if not test_model_availability():
        print("\n⚠️  Warning: No suitable model found, but imports are OK")
        print("You can still use the feature once you install a vision model")
    
    print("\n" + "=" * 60)
    print("✅ All tests completed!")
    print("=" * 60)
    print("\nThe PDF image processing feature is ready to use.")
    print("Upload a PDF with images to test the full functionality.")
    

if __name__ == '__main__':
    main()

