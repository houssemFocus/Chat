# PDF Image Extraction and Description Generation Feature

## Overview

This feature enhances the PDF processing capability by extracting images from uploaded PDF files and generating AI-powered text descriptions for each image. The descriptions are then embedded into the text output, creating a fully text-based document with image descriptions in place of the actual images.

## Implementation Details

### Components

#### 1. **pdf_image_processor.py** (New Module)
A dedicated module for handling PDF image extraction and AI-based description generation.

**Key Classes:**
- `PDFImageProcessor`: Main class with static methods for image processing

**Key Methods:**
- `extract_images_from_pdf(file_content)`: Extracts all images from a PDF using PyMuPDF
- `generate_image_description(image_base64, model)`: Generates text descriptions using Gemma/vision models
- `get_available_model()`: Auto-detects the best available model for image description
- `process_pdf_with_image_descriptions(file_content)`: Main processing method that combines text extraction with image descriptions

#### 2. **file_processors.py** (Updated)
Modified the `process_pdf()` method to use the new image processing functionality.

**Changes:**
- Imports `PDFImageProcessor` from the new module
- Updated `process_pdf()` to call `PDFImageProcessor.process_pdf_with_image_descriptions()`
- Added fallback to basic text extraction if image processing fails
- Maintains backward compatibility

### How It Works

1. **PDF Upload**: User uploads a PDF file through the existing `/api/upload` endpoint
2. **Image Extraction**: PyMuPDF (fitz) scans each page and extracts all embedded images
3. **Image Description**: Each extracted image is sent to a Gemma or vision model (via Ollama) to generate a detailed text description
4. **Text Assembly**: The final output combines:
   - Original text content from the PDF
   - AI-generated descriptions for each image
   - Page structure and organization
5. **Response**: The processed text (with image descriptions) is returned to the frontend

### Model Selection

The system automatically selects the best available model in this priority order:
1. `gemma2:4b` (default, best balance of quality and speed)
2. `gemma2:2b` (faster, lighter)
3. `gemma3:1b` (fallback)
4. `llava` (vision-specific model)
5. `minicpm-v` (alternative vision model)
6. Any other available model

### Output Format

```
[PDF processed with X image(s) extracted and described]

--- Page 1 ---
[Original text content from page 1]

[Images on this page]

Image 1: [AI-generated description of the first image, including details about objects, text, colors, and context]

Image 2: [AI-generated description of the second image...]

--- Page 2 ---
[Original text content from page 2]
...
```

## Installation

### Backend Dependencies

Add PyMuPDF to your Python environment:

```bash
cd backend
pip install PyMuPDF==1.23.8
```

Or install all dependencies:

```bash
pip install -r requirements.txt
```

**New dependency added:**
- `PyMuPDF==1.23.8` - Advanced PDF processing with image extraction

### Model Requirements

You need a vision-capable or Gemma model installed in Ollama:

```bash
# Option 1: Install Gemma 4B (recommended)
ollama pull gemma2:4b

# Option 2: Install a vision model
ollama pull llava

# Option 3: Install a lighter Gemma model
ollama pull gemma2:2b
```

## Testing

### Run the Test Script

```bash
cd backend
python3 test_pdf_image_processing.py
```

This will verify:
- All required modules are installed
- PyMuPDF is working correctly
- Ollama connection is active
- A suitable model is available

### Manual Testing

1. Start the backend server:
   ```bash
   cd backend
   python3 app.py
   ```

2. Upload a PDF with images through the frontend or via curl:
   ```bash
   curl -X POST http://localhost:5000/api/upload \
     -F "file=@your_document.pdf"
   ```

3. Check the response - it should include image descriptions in the text field

## Error Handling

The implementation includes robust error handling:

1. **Missing PyMuPDF**: Falls back to basic PDF text extraction (PyPDF2)
2. **No Model Available**: Returns error message in description field
3. **Image Extraction Failure**: Continues processing other images
4. **Model Inference Error**: Returns error message instead of description
5. **Corrupted PDF**: Returns appropriate error message

## Performance Considerations

- **Processing Time**: Depends on number of images and model size
  - Gemma 4B: ~2-5 seconds per image
  - Gemma 2B: ~1-3 seconds per image
  - Vision models: ~3-7 seconds per image

- **Memory Usage**: PyMuPDF is memory-efficient, but large PDFs with many high-resolution images may require more RAM

- **Concurrent Requests**: Each PDF is processed sequentially; consider implementing a queue for high-traffic scenarios

## API Changes

No breaking changes to existing APIs. The `/api/upload` endpoint behavior is enhanced but remains backward compatible:

**Request**: Same as before (multipart/form-data with file)

**Response**: Same structure, but the `text` field now includes image descriptions

```json
{
  "success": true,
  "filename": "document.pdf",
  "text": "[PDF processed with 3 image(s)...]\n\n--- Page 1 ---\n...",
  "size": 123456,
  "type": ".pdf"
}
```

## Future Enhancements

Potential improvements for future versions:

1. **Parallel Processing**: Process multiple images concurrently
2. **Caching**: Cache image descriptions to avoid re-processing
3. **Custom Prompts**: Allow users to customize the description prompt
4. **Image Quality Detection**: Skip low-quality or decorative images
5. **OCR Integration**: Extract text from images using OCR
6. **Multi-language Support**: Generate descriptions in different languages

## Troubleshooting

### PyMuPDF Installation Issues

If you encounter issues installing PyMuPDF:

```bash
# Try upgrading pip first
pip install --upgrade pip

# Install with specific version
pip install PyMuPDF==1.23.8

# Or try the latest version
pip install PyMuPDF
```

### Model Not Found

If no suitable model is available:

```bash
# Check available models
ollama list

# Pull a recommended model
ollama pull gemma2:4b
```

### Slow Processing

If image description generation is too slow:

1. Use a smaller model: `ollama pull gemma2:2b`
2. Reduce image resolution (future enhancement)
3. Process PDFs with fewer images

## Files Modified/Created

### Created Files
- `backend/pdf_image_processor.py` - New module for PDF image processing
- `backend/test_pdf_image_processing.py` - Test script
- `PDF_IMAGE_EXTRACTION_FEATURE.md` - This documentation

### Modified Files
- `backend/requirements.txt` - Added PyMuPDF dependency
- `backend/file_processors.py` - Updated process_pdf() method

## License & Credits

This feature uses:
- **PyMuPDF (fitz)**: GNU AGPL v3 / Commercial license
- **Ollama**: MIT License
- **Gemma Models**: Google's Gemma license

