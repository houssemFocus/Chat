#!/usr/bin/env python3
"""
Example usage of the PDF image extraction and description feature.
This script demonstrates how to use the PDFImageProcessor directly.
"""

from pdf_image_processor import PDFImageProcessor
from file_processors import FileProcessor


def example_direct_usage():
    """Example: Using PDFImageProcessor directly."""
    print("=" * 60)
    print("Example 1: Direct PDFImageProcessor Usage")
    print("=" * 60)
    
    # Read a PDF file
    pdf_path = "sample.pdf"  # Replace with your PDF path
    
    try:
        with open(pdf_path, 'rb') as f:
            pdf_content = f.read()
        
        # Process PDF with image descriptions
        result = PDFImageProcessor.process_pdf_with_image_descriptions(pdf_content)
        
        print("\nProcessed PDF Content:")
        print("-" * 60)
        print(result)
        print("-" * 60)
        
    except FileNotFoundError:
        print(f"\n⚠️  File not found: {pdf_path}")
        print("Please provide a valid PDF file path")
    except Exception as e:
        print(f"\n❌ Error: {e}")


def example_file_processor_usage():
    """Example: Using FileProcessor (recommended for production)."""
    print("\n" + "=" * 60)
    print("Example 2: FileProcessor Usage (Production)")
    print("=" * 60)
    
    pdf_path = "sample.pdf"  # Replace with your PDF path
    
    try:
        with open(pdf_path, 'rb') as f:
            pdf_content = f.read()
        
        # Process using FileProcessor (same as API endpoint)
        result = FileProcessor.process_file("sample.pdf", pdf_content)
        
        if result['success']:
            print("\n✅ Processing successful!")
            print(f"Filename: {result['filename']}")
            print(f"Type: {result['type']}")
            print(f"Size: {result['size']} bytes")
            print("\nExtracted Text with Image Descriptions:")
            print("-" * 60)
            print(result['text'])
            print("-" * 60)
        else:
            print(f"\n❌ Processing failed: {result['error']}")
            
    except FileNotFoundError:
        print(f"\n⚠️  File not found: {pdf_path}")
        print("Please provide a valid PDF file path")
    except Exception as e:
        print(f"\n❌ Error: {e}")


def example_extract_images_only():
    """Example: Extract images without generating descriptions."""
    print("\n" + "=" * 60)
    print("Example 3: Extract Images Only")
    print("=" * 60)
    
    pdf_path = "sample.pdf"  # Replace with your PDF path
    
    try:
        with open(pdf_path, 'rb') as f:
            pdf_content = f.read()
        
        # Extract images
        images = PDFImageProcessor.extract_images_from_pdf(pdf_content)
        
        print(f"\n✅ Found {len(images)} image(s) in the PDF")
        
        for img in images:
            print(f"\nImage {img['image_index'] + 1}:")
            print(f"  - Page: {img['page_num']}")
            print(f"  - Format: {img['extension']}")
            print(f"  - Size: {img['size']} bytes")
            print(f"  - Position: {img['position']}")
            
    except FileNotFoundError:
        print(f"\n⚠️  File not found: {pdf_path}")
        print("Please provide a valid PDF file path")
    except Exception as e:
        print(f"\n❌ Error: {e}")


def example_custom_model():
    """Example: Using a specific model for descriptions."""
    print("\n" + "=" * 60)
    print("Example 4: Custom Model Selection")
    print("=" * 60)
    
    # Check available model
    try:
        model = PDFImageProcessor.get_available_model()
        print(f"\nAuto-detected model: {model}")
        
        # You can also specify a custom model
        custom_model = "llava"  # or "gemma2:4b", "minicpm-v", etc.
        
        print(f"You can use custom model: {custom_model}")
        print("\nTo generate description with custom model:")
        print(f"  description = PDFImageProcessor.generate_image_description(")
        print(f"      image_base64, model='{custom_model}')")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")


def main():
    """Run all examples."""
    print("\n" + "=" * 60)
    print("PDF Image Extraction - Usage Examples")
    print("=" * 60)
    
    print("\n📝 Note: These examples require a PDF file named 'sample.pdf'")
    print("in the current directory. Replace with your own PDF path.\n")
    
    # Uncomment the examples you want to run:
    
    # example_direct_usage()
    # example_file_processor_usage()
    # example_extract_images_only()
    example_custom_model()
    
    print("\n" + "=" * 60)
    print("Examples completed!")
    print("=" * 60)
    print("\n💡 Tip: In production, use FileProcessor.process_file()")
    print("as it's integrated with the API endpoint and includes")
    print("proper error handling and fallback mechanisms.")


if __name__ == '__main__':
    main()

