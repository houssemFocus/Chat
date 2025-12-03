# User File Storage Feature

## Overview

This feature implements a comprehensive file storage system where each user has their own local folder to save conversations and files. Users can upload, view, download, and delete files with support for various file types including PDF, Word, Excel, PowerPoint, and text files.

## Features

### 1. **User-Specific File Storage**
- Each user has a dedicated folder structure: `user_files/{user_id}/`
- Files are organized by conversation: `user_files/{user_id}/conversations/{conversation_id}/files/`
- General files (not tied to conversations): `user_files/{user_id}/general_files/`

### 2. **Conversation Management**
- Conversations are now stored in the backend database
- Each conversation is linked to a specific user
- Messages are persisted with their attachments
- Automatic synchronization between frontend and backend

### 3. **File Management**
- Upload files to specific conversations or general storage
- View files directly in the browser (images and documents)
- Download files to local machine
- Delete files with confirmation
- File metadata tracking (size, type, upload date)

### 4. **Supported File Types**
- **Images**: JPG, JPEG, PNG, GIF, WebP
- **Documents**: PDF, DOCX, DOC, XLSX, XLS, PPTX, PPT, CSV, TXT
- **Viewing**: Images displayed inline, documents show extracted text

## Architecture

### Backend Components

#### 1. **Database Schema** (`backend/database.py`)

**New Tables:**
- `conversations`: Stores user conversations
  - `id` (TEXT): Unique conversation ID
  - `user_id` (INTEGER): Owner of the conversation
  - `title` (TEXT): Conversation title
  - `created_at`, `updated_at` (TIMESTAMP)

- `messages`: Stores conversation messages
  - `id` (TEXT): Unique message ID
  - `conversation_id` (TEXT): Parent conversation
  - `role` (TEXT): 'user' or 'assistant'
  - `content` (TEXT): Message content
  - `timestamp` (INTEGER): Message timestamp
  - `display_content` (TEXT): Content for UI display

- `files`: Stores file metadata
  - `id` (INTEGER): Auto-increment primary key
  - `user_id` (INTEGER): File owner
  - `conversation_id` (TEXT): Associated conversation (nullable)
  - `message_id` (TEXT): Associated message (nullable)
  - `filename` (TEXT): Safe filename on disk
  - `original_filename` (TEXT): Original upload name
  - `file_path` (TEXT): Full path on disk
  - `file_size` (INTEGER): Size in bytes
  - `file_type` (TEXT): File extension
  - `mime_type` (TEXT): MIME type
  - `is_image` (BOOLEAN): Image flag
  - `created_at` (TIMESTAMP)

- `message_attachments`: Links files to messages
  - `message_id` (TEXT): Message reference
  - `file_id` (INTEGER): File reference
  - `attachment_data` (TEXT): JSON attachment metadata

**New Database Classes:**
- `ConversationDatabase`: Manages conversations and messages
- `FileDatabase`: Manages file metadata

#### 2. **File Storage** (`backend/file_storage.py`)

**FileStorage Class:**
- `save_file()`: Save file to disk with safe filename
- `get_file()`: Retrieve file content
- `delete_file()`: Remove file from disk
- `delete_conversation_files()`: Remove all conversation files
- Automatic directory creation
- Safe filename generation with random prefixes

#### 3. **API Endpoints** (`backend/app.py`)

**Conversation Endpoints:**
- `GET /api/conversations`: List user's conversations
- `GET /api/conversations/<id>`: Get conversation with messages
- `POST /api/conversations`: Create new conversation
- `PUT /api/conversations/<id>`: Update conversation title
- `DELETE /api/conversations/<id>`: Delete conversation and files
- `POST /api/conversations/<id>/messages`: Save message

**File Endpoints:**
- `GET /api/files`: List user's files (optional conversation filter)
- `GET /api/files/<id>`: Download/view file
- `GET /api/files/<id>/view`: Get file content (text/image)
- `DELETE /api/files/<id>`: Delete file
- `POST /api/files/upload`: Upload new file

### Frontend Components

#### 1. **Updated ChatContext** (`frontend/src/contexts/ChatContext.tsx`)

**Changes:**
- Removed localStorage for conversations (now uses backend)
- Added `loadConversations()`: Fetch from backend
- Updated `createNewConversation()`: Creates on backend
- Updated `selectConversation()`: Loads full conversation from backend
- Updated `deleteConversation()`: Deletes from backend
- Updated `addMessage()`: Saves user messages to backend
- Updated `updateLastMessage()`: Saves assistant messages to backend
- Added `saveMessageToBackend()`: Helper for message persistence

#### 2. **FileManager Component** (`frontend/src/components/FileManager.tsx`)

**Features:**
- Display all user files or filter by conversation
- File list with metadata (name, size, date)
- Action buttons: View, Download, Delete
- Modal viewer for images and documents
- Real-time file operations

**UI Elements:**
- File icon with type indicator
- File name and metadata display
- Action buttons with icons
- Modal overlay for file viewing
- Responsive design

#### 3. **Updated Sidebar** (`frontend/src/components/Sidebar.tsx`)

**Changes:**
- Added "My Files" button to open FileManager
- Updated props to include `onOpenFileManager`

#### 4. **Updated App** (`frontend/src/App.tsx`)

**Changes:**
- Added FileManager state management
- Toggle between ChatContainer and FileManager
- Pass file manager handler to Sidebar

## Usage

### For Users

1. **Viewing Files**
   - Click "My Files" button in sidebar
   - Browse all uploaded files
   - Click eye icon to view file content
   - Click download icon to save locally

2. **Uploading Files**
   - Use the existing file upload in chat
   - Files are automatically saved to backend
   - Associated with current conversation

3. **Deleting Files**
   - Click trash icon on any file
   - Confirm deletion
   - File removed from database and disk

4. **Managing Conversations**
   - Conversations automatically saved
   - Delete conversation removes all associated files
   - Messages persist across sessions

### For Developers

**Adding New File Types:**
1. Update `FileProcessor` in `backend/file_processors.py`
2. Add MIME type mapping in FileManager
3. Update supported types in FileUpload component

**Database Migrations:**
- Run the app to auto-create new tables
- Existing data in localStorage won't be migrated automatically
- Users will start fresh with backend storage

## Security Considerations

1. **Authentication Required**: All endpoints require valid auth token
2. **User Isolation**: Users can only access their own files
3. **Safe Filenames**: Random prefixes prevent conflicts and path traversal
4. **File Size Limits**: 10MB maximum (configurable)
5. **MIME Type Validation**: Server validates file types
6. **SQL Injection Protection**: Parameterized queries throughout

## File Structure

```
backend/
├── database.py          # Database schema and operations
├── file_storage.py      # File system management
├── app.py              # API endpoints
└── user_files/         # User file storage (created automatically)
    └── {user_id}/
        ├── conversations/
        │   └── {conversation_id}/
        │       └── files/
        └── general_files/

frontend/
├── src/
│   ├── components/
│   │   ├── FileManager.tsx    # File management UI
│   │   ├── Sidebar.tsx        # Updated with file manager button
│   │   └── App.tsx            # Updated with file manager integration
│   ├── contexts/
│   │   └── ChatContext.tsx    # Updated for backend integration
│   └── styles/
│       └── FileManager.css    # File manager styles
```

## Testing

1. **Test File Upload**
   - Upload various file types
   - Verify files appear in FileManager
   - Check file storage on disk

2. **Test File Viewing**
   - View images (should display inline)
   - View documents (should show extracted text)
   - Test unsupported types (should show error)

3. **Test File Download**
   - Download files
   - Verify correct filename and content

4. **Test File Deletion**
   - Delete files
   - Verify removal from UI and disk
   - Check database cleanup

5. **Test Conversation Management**
   - Create conversations
   - Add messages with attachments
   - Delete conversations
   - Verify cascade deletion of files

## Future Enhancements

- File search and filtering
- Bulk file operations
- File sharing between users
- File versioning
- Thumbnail generation for images
- Preview for more file types
- File compression for storage
- Cloud storage integration
- File encryption at rest

