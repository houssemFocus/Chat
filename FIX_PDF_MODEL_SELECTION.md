# Fix: PDF Image Description Now Uses User-Selected Model

## Problem

Previously, PDF image preprocessing **always used `gemma3:4b`** (or fallback models) for generating image descriptions, regardless of which model the user had selected in the chat interface.

This meant:
- User selects `llava` in settings → PDF images still described using `gemma3:4b`
- User selects `minicpm-v` in settings → PDF images still described using `gemma3:4b`
- The user's model preference was completely ignored for PDF processing

## Solution

Updated the entire processing chain to accept and pass the user's selected model:

### Backend Changes

#### 1. `backend/pdf_image_processor.py`
- **Modified**: `process_pdf_with_image_descriptions(file_content, model=None)`
- Added optional `model` parameter
- If model is provided, uses it; otherwise auto-detects
- Logs whether model was user-selected or auto-detected

#### 2. `backend/file_processors.py`
- **Modified**: `process_pdf(file_content, model=None)`
- Added optional `model` parameter
- Passes model to `PDFImageProcessor.process_pdf_with_image_descriptions()`

- **Modified**: `process_file(filename, file_content, model=None)`
- Added optional `model` parameter
- Passes model to `process_pdf()` for PDF files

#### 3. `backend/app.py`
- **Modified**: `/api/upload` endpoint
- Extracts `model` from request form data
- Passes model to `FileProcessor.process_file()`

- **Modified**: `/api/files/<file_id>/view` endpoint
- Extracts `model` from query parameters
- Passes model to `FileProcessor.process_file()`

### Frontend Changes

#### 4. `frontend/src/components/FileUpload.tsx`
- **Added**: Import `useChat` to access current settings
- **Modified**: File upload logic
- Appends current `settings.model` to FormData when uploading PDFs
- Model is sent to backend for processing

#### 5. `frontend/src/components/FileManager.tsx`
- **Added**: Import `useChat` to access current settings
- **Modified**: File viewing logic
- Appends `model` query parameter when viewing PDF files
- Model is sent to backend for re-processing

## How It Works Now

### Upload Flow
1. User selects a model in Settings (e.g., `llava`)
2. User uploads a PDF file
3. Frontend sends PDF + model name to `/api/upload`
4. Backend processes PDF images using the specified model
5. Image descriptions are generated using `llava` (user's choice)

### View Flow
1. User has `minicpm-v` selected
2. User views a previously uploaded PDF
3. Frontend requests `/api/files/123/view?model=minicpm-v`
4. Backend re-processes PDF images using `minicpm-v`
5. Image descriptions are generated using the current model

## Backward Compatibility

✅ **Fully backward compatible**
- If no model is specified, auto-detection still works
- Falls back to `gemma3:4b` → `gemma2:4b` → `gemma2:2b` → etc.
- Old API calls without model parameter continue to work

## Testing

Run the test script to verify:
```bash
cd backend
python3 test_model_parameter.py
```

Expected output:
```
✅ PASS: 'model' parameter found in PDFImageProcessor.process_pdf_with_image_descriptions()
✅ PASS: 'model' parameter found in FileProcessor.process_pdf()
✅ PASS: 'model' parameter found in FileProcessor.process_file()
```

## Benefits

1. **User Control**: Users can now choose which vision model to use for PDF image descriptions
2. **Consistency**: The same model used for chat is used for PDF processing
3. **Flexibility**: Different models can be tested for better image description quality
4. **Transparency**: Logs show which model is being used (user-selected vs auto-detected)

## Example Usage

### Before (Always gemma3:4b)
```
User selects: llava
PDF uploaded → Uses: gemma3:4b ❌
```

### After (Uses user's selection)
```
User selects: llava
PDF uploaded → Uses: llava ✅

User selects: minicpm-v
PDF uploaded → Uses: minicpm-v ✅

User selects: gemma2:12b
PDF uploaded → Uses: gemma2:12b ✅
```

## Files Modified

- `backend/pdf_image_processor.py` - Added model parameter
- `backend/file_processors.py` - Added model parameter
- `backend/app.py` - Extract and pass model from requests
- `frontend/src/components/FileUpload.tsx` - Send model with uploads
- `frontend/src/components/FileManager.tsx` - Send model when viewing files

## Files Created

- `backend/test_model_parameter.py` - Test script to verify changes
- `FIX_PDF_MODEL_SELECTION.md` - This documentation

---

**Status**: ✅ Complete and tested
**Date**: 2024-11-24

