#!/usr/bin/env python3
"""
Demonstration script for PDF image processing with Gemma 3 4B.
This script shows how to use the PDF image processor to extract images
and generate brief descriptions.
"""

import sys
import os
from pdf_image_processor import PDFImageProcessor


def create_sample_pdf_with_text():
    """
    Create a simple PDF with text for demonstration.
    Note: This creates a text-only PDF. For testing with images,
    use a real PDF file with embedded images.
    """
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        import io
        
        buffer = io.BytesIO()
        c = canvas.Canvas(buffer, pagesize=letter)
        
        # Page 1
        c.drawString(100, 750, "Sample PDF Document")
        c.drawString(100, 730, "This is a demonstration of PDF processing")
        c.drawString(100, 710, "with image extraction and AI-powered descriptions.")
        c.showPage()
        
        # Page 2
        c.drawString(100, 750, "Page 2 - Additional Content")
        c.drawString(100, 730, "The system uses Gemma 3 4B model")
        c.drawString(100, 710, "to generate brief, concise descriptions.")
        c.showPage()
        
        c.save()
        return buffer.getvalue()
    except ImportError:
        print("Note: reportlab not installed. Cannot create sample PDF.")
        print("Install with: pip install reportlab")
        return None


def demo_basic_usage():
    """Demonstrate basic PDF processing."""
    print("=" * 70)
    print("DEMO 1: Basic PDF Processing")
    print("=" * 70)
    
    # For this demo, we'll show how to use the processor
    # In real usage, you would read a PDF file with images
    
    print("\nUsage Example:")
    print("-" * 70)
    print("""
# Read PDF file
with open('document_with_images.pdf', 'rb') as f:
    pdf_content = f.read()

# Process PDF with image descriptions
from pdf_image_processor import PDFImageProcessor
result = PDFImageProcessor.process_pdf_with_image_descriptions(pdf_content)

# The result contains:
# - Original text from the PDF
# - AI-generated descriptions for each image
# - Page structure maintained
print(result)
    """)
    
    print("\nExpected Output Format:")
    print("-" * 70)
    print("""
[PDF processed with 2 image(s) extracted and described]

--- Page 1 ---
Introduction to Machine Learning

This document covers the basics of ML algorithms.

[Images on this page]

Image 1: A neural network diagram showing three layers with interconnected nodes.

--- Page 2 ---
Deep Learning Concepts

[Images on this page]

Image 2: A bar chart comparing model accuracy across different algorithms.
    """)


def demo_model_info():
    """Show information about the model being used."""
    print("\n" + "=" * 70)
    print("DEMO 2: Model Information")
    print("=" * 70)
    
    print(f"\nDefault Model: {PDFImageProcessor.DEFAULT_DESCRIPTION_MODEL}")
    print(f"Fallback Models: {', '.join(PDFImageProcessor.FALLBACK_MODELS)}")
    
    selected_model = PDFImageProcessor.get_available_model()
    print(f"\nCurrently Selected Model: {selected_model}")
    
    if selected_model == PDFImageProcessor.DEFAULT_DESCRIPTION_MODEL:
        print("✓ Using preferred Gemma 3 4B model")
    else:
        print(f"⚠ Using fallback model: {selected_model}")


def demo_api_integration():
    """Show how the feature integrates with the API."""
    print("\n" + "=" * 70)
    print("DEMO 3: API Integration")
    print("=" * 70)
    
    print("\nThe PDF processing is automatically used when uploading PDFs:")
    print("-" * 70)
    print("""
# Frontend uploads PDF
POST /api/upload
Content-Type: multipart/form-data
file: document.pdf

# Backend processes it
1. FileProcessor.process_file() is called
2. For PDFs, it calls PDFImageProcessor.process_pdf_with_image_descriptions()
3. Images are extracted using PyMuPDF
4. Each image is sent to Gemma 3 4B for description
5. Descriptions are embedded in the text output

# Response
{
  "success": true,
  "filename": "document.pdf",
  "text": "[PDF processed with 3 image(s)...]\\n\\n--- Page 1 ---\\n...",
  "size": 123456,
  "type": ".pdf"
}
    """)


def demo_workflow():
    """Show the complete processing workflow."""
    print("\n" + "=" * 70)
    print("DEMO 4: Processing Workflow")
    print("=" * 70)
    
    print("\nStep-by-step workflow:")
    print("-" * 70)
    print("""
1. PDF Upload
   └─> User uploads PDF through frontend

2. Image Extraction (PyMuPDF)
   └─> Extract all images from PDF
   └─> Get image positions and metadata
   └─> Convert images to base64

3. Description Generation (Gemma 3 4B)
   └─> For each image:
       ├─> Send to Gemma 3 4B model
       ├─> Prompt: "Provide a brief, concise description..."
       └─> Receive 1-2 sentence description

4. Text Assembly
   └─> Combine original PDF text
   └─> Insert image descriptions at correct positions
   └─> Maintain page structure

5. Response
   └─> Return processed text to frontend
   └─> User can chat about content including images
    """)


def main():
    """Run all demonstrations."""
    print("\n" + "=" * 70)
    print("PDF Image Processing with Gemma 3 4B - Demonstration")
    print("=" * 70 + "\n")
    
    demo_basic_usage()
    demo_model_info()
    demo_api_integration()
    demo_workflow()
    
    print("\n" + "=" * 70)
    print("Key Features")
    print("=" * 70)
    print("✓ Uses Gemma 3 4B model for high-quality descriptions")
    print("✓ Brief, concise descriptions (1-2 sentences)")
    print("✓ Maintains exact image positions in document")
    print("✓ Preserves all original text content")
    print("✓ Automatic fallback to other models if needed")
    print("✓ Seamless integration with existing upload API")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()

