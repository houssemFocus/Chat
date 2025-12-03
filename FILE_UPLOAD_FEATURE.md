# File Upload and Processing Feature

## Overview
The chat application now supports uploading and processing various document formats. Files are automatically parsed and their content is extracted and included in the chat context.

## Supported File Types

The following file formats are supported:

- **PDF Documents** (`.pdf`)
- **Text Files** (`.txt`)
- **Microsoft Word** (`.docx`, `.doc`)
- **Microsoft Excel** (`.xlsx`, `.xls`)
- **Microsoft PowerPoint** (`.pptx`, `.ppt`)
- **CSV Files** (`.csv`)

## Features

### File Size Limit
- Maximum file size: **10 MB**
- Files exceeding this limit will be rejected with an error message

### File Processing
- **PDF**: Extracts text from all pages, preserving page structure
- **DOCX**: Extracts paragraphs and table content
- **XLSX**: Extracts data from all sheets, preserving row/column structure
- **PPTX**: Extracts text from all slides
- **CSV**: Preserves tabular structure with pipe-separated values
- **TXT**: Direct text extraction with UTF-8 and Latin-1 encoding support

### User Interface
- **Attachment Button**: Click the paperclip icon to select files
- **Multiple Files**: Upload multiple files at once
- **File Chips**: Visual indicators showing attached files with name and size
- **Remove Files**: Click the X button on any file chip to remove it
- **File Display**: Attached files are shown in the message history

### Error Handling
- Unsupported file types are rejected with clear error messages
- Corrupted or unreadable files display specific error information
- File size violations are caught before upload
- Network errors during upload are handled gracefully

## Installation

### Backend Dependencies

Install the required Python packages:

```bash
cd backend
pip install -r requirements.txt
```

New dependencies added:
- `PyPDF2==3.0.1` - PDF processing
- `python-docx==1.1.0` - Word document processing
- `openpyxl==3.1.2` - Excel spreadsheet processing
- `python-pptx==0.6.23` - PowerPoint presentation processing
- `pandas==2.1.4` - CSV and data processing

### Frontend

No additional dependencies required. The feature uses existing React and TypeScript setup.

## Usage

### For Users

1. **Start a conversation** or select an existing one
2. **Click the paperclip icon** in the chat input area
3. **Select one or more files** from your computer
4. **Wait for processing** - a loading indicator will appear
5. **Review attached files** - they appear as chips above the input
6. **Type your message** (optional) or send files directly
7. **Click send** - the file content will be included in the chat context

### For Developers

#### Backend API

**Upload Endpoint**: `POST /api/upload`

Request:
- Content-Type: `multipart/form-data`
- Body: File in `file` field

Response (Success):
```json
{
  "success": true,
  "filename": "document.pdf",
  "text": "Extracted text content...",
  "size": 12345,
  "type": ".pdf"
}
```

Response (Error):
```json
{
  "success": false,
  "error": "Error message",
  "filename": "document.pdf"
}
```

#### Frontend Components

**FileUpload Component**:
```typescript
import { FileUpload } from './components/FileUpload';

<FileUpload 
  onFilesProcessed={(files) => console.log(files)} 
  disabled={false} 
/>
```

**ChatInput with Attachments**:
```typescript
const handleSend = (message: string, attachments?: FileAttachment[]) => {
  // Handle message with attachments
};

<ChatInput onSend={handleSend} disabled={false} />
```

## Architecture

### File Processing Flow

1. User selects file(s) in the UI
2. Frontend validates file type and size
3. File is uploaded to `/api/upload` endpoint
4. Backend processes file using appropriate parser
5. Extracted text is returned to frontend
6. Text is stored in message attachments
7. When sending, file content is injected into the prompt
8. AI receives the full context including file content

### Message Structure

Messages now support an optional `attachments` field:

```typescript
interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
  attachments?: FileAttachment[];
}

interface FileAttachment {
  filename: string;
  text: string;
  size: number;
  type: string;
}
```

## Limitations

- Maximum file size: 10 MB
- Only text content is extracted (images, charts, etc. are ignored)
- Complex formatting may be simplified during extraction
- Very large files may take longer to process
- Scanned PDFs without OCR will not extract text

## Future Enhancements

Potential improvements for future versions:
- OCR support for scanned documents
- Image analysis and description
- Support for additional file formats (RTF, ODT, etc.)
- File content caching to avoid re-processing
- Batch file processing optimization
- File preview before sending
- Drag-and-drop file upload

