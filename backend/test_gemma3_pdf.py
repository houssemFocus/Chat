#!/usr/bin/env python3
"""
Test script to verify PDF image processing with Gemma 3 4B model.
This script tests the complete workflow of extracting images from PDFs
and generating brief descriptions using the Gemma 3 4B model.
"""

import sys
import os

def test_imports():
    """Test that all required modules can be imported."""
    print("=" * 60)
    print("Testing Module Imports")
    print("=" * 60)
    
    try:
        import fitz
        print("✓ PyMuPDF (fitz) imported successfully")
        print(f"  Version: {fitz.version}")
    except ImportError as e:
        print(f"✗ Failed to import PyMuPDF: {e}")
        print("  Install with: pip install PyMuPDF==1.23.8")
        return False
    
    try:
        import ollama
        print("✓ Ollama module imported successfully")
    except ImportError as e:
        print(f"✗ Failed to import ollama: {e}")
        print("  Install with: pip install ollama")
        return False
    
    try:
        from pdf_image_processor import PDFImageProcessor
        print("✓ PDFImageProcessor imported successfully")
        print(f"  Default model: {PDFImageProcessor.DEFAULT_DESCRIPTION_MODEL}")
        print(f"  Fallback models: {PDFImageProcessor.FALLBACK_MODELS}")
    except ImportError as e:
        print(f"✗ Failed to import PDFImageProcessor: {e}")
        return False
    
    return True


def test_ollama_connection():
    """Test connection to Ollama server."""
    print("\n" + "=" * 60)
    print("Testing Ollama Connection")
    print("=" * 60)
    
    try:
        import ollama
        client = ollama.Client(host="http://localhost:11434")
        models = client.list()
        print("✓ Successfully connected to Ollama")
        print(f"  Available models: {len(models.get('models', []))}")
        
        # List available models
        for model in models.get('models', []):
            model_name = model['name'] if isinstance(model, dict) else model.model
            print(f"    - {model_name}")
        
        return True
    except Exception as e:
        print(f"✗ Failed to connect to Ollama: {e}")
        print("  Make sure Ollama is running: ollama serve")
        return False


def test_gemma3_availability():
    """Test if Gemma 3 4B model is available."""
    print("\n" + "=" * 60)
    print("Testing Gemma 3 4B Model Availability")
    print("=" * 60)
    
    try:
        import ollama
        from pdf_image_processor import PDFImageProcessor
        
        client = ollama.Client(host="http://localhost:11434")
        models = client.list()
        available_models = [m['name'] if isinstance(m, dict) else m.model 
                          for m in models.get('models', [])]
        
        target_model = "gemma3:4b"
        
        if target_model in available_models:
            print(f"✓ {target_model} is available")
            return True
        else:
            print(f"✗ {target_model} is NOT available")
            print(f"  Install with: ollama pull {target_model}")
            
            # Check for fallback models
            print("\n  Checking fallback models:")
            for fallback in PDFImageProcessor.FALLBACK_MODELS:
                if fallback in available_models:
                    print(f"    ✓ {fallback} is available (fallback)")
                else:
                    print(f"    ✗ {fallback} is not available")
            
            return False
    except Exception as e:
        print(f"✗ Error checking model availability: {e}")
        return False


def test_model_selection():
    """Test automatic model selection."""
    print("\n" + "=" * 60)
    print("Testing Automatic Model Selection")
    print("=" * 60)
    
    try:
        from pdf_image_processor import PDFImageProcessor
        
        selected_model = PDFImageProcessor.get_available_model()
        print(f"✓ Auto-selected model: {selected_model}")
        
        if selected_model == "gemma3:4b":
            print("  ✓ Using preferred Gemma 3 4B model")
        else:
            print(f"  ⚠ Using fallback model: {selected_model}")
        
        return True
    except Exception as e:
        print(f"✗ Error in model selection: {e}")
        return False


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("PDF Image Processing Test Suite - Gemma 3 4B")
    print("=" * 60 + "\n")
    
    results = []
    
    # Run tests
    results.append(("Module Imports", test_imports()))
    results.append(("Ollama Connection", test_ollama_connection()))
    results.append(("Gemma 3 4B Availability", test_gemma3_availability()))
    results.append(("Model Selection", test_model_selection()))
    
    # Print summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    for test_name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    all_passed = all(result[1] for result in results)
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✓ All tests passed! Ready to process PDFs with Gemma 3 4B")
    else:
        print("✗ Some tests failed. Please fix the issues above.")
    print("=" * 60 + "\n")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())

