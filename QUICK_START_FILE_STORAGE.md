# Quick Start: User File Storage Feature

## Prerequisites

- Python 3.8+ with Flask and dependencies installed
- Node.js 16+ with npm
- Ollama running locally (for chat functionality)

## Installation

### 1. Install Backend Dependencies

```bash
cd backend
pip install -r requirements.txt
```

The existing dependencies should cover the new features. No additional packages required.

### 2. Install Frontend Dependencies

```bash
cd frontend
npm install
```

No new dependencies needed - using existing packages.

## Running the Application

### 1. Start the Backend

```bash
cd backend
python app.py
```

The backend will:
- Initialize the database with new tables (conversations, messages, files, message_attachments)
- Create the `user_files/` directory structure automatically
- Start the Flask server on `http://localhost:5000`

### 2. Start the Frontend

```bash
cd frontend
npm run dev
```

The frontend will start on `http://localhost:5173`

## Testing the Feature

### Step 1: Login or Create Account

1. Open `http://localhost:5173` in your browser
2. If first time, create admin account
3. Or login with existing credentials

### Step 2: Create a Conversation

1. Click "New Chat" button in sidebar
2. A new conversation will be created in the backend database
3. Send a message to test

### Step 3: Upload Files

1. In the chat input, click the paperclip icon
2. Select one or more files (PDF, Word, Excel, images, etc.)
3. Files will be uploaded and processed
4. Send the message - files are saved to backend

### Step 4: View Your Files

1. Click "My Files" button in the sidebar
2. You'll see all your uploaded files
3. Each file shows:
   - File name
   - File size
   - Upload date
   - Action buttons (View, Download, Delete)

### Step 5: View File Content

1. Click the eye icon (👁️) on any file
2. For images: View full image in modal
3. For documents: View extracted text content
4. Click X to close the viewer

### Step 6: Download Files

1. Click the download icon (⬇️) on any file
2. File will be downloaded to your browser's download folder
3. Original filename is preserved

### Step 7: Delete Files

1. Click the trash icon (🗑️) on any file
2. Confirm the deletion
3. File is removed from:
   - Database
   - File system
   - UI immediately updates

### Step 8: Delete Conversations

1. In the sidebar, hover over a conversation
2. Click the trash icon
3. Confirm deletion
4. All associated files are automatically deleted

## Verifying Backend Storage

### Check Database

```bash
cd backend
sqlite3 chatapp.db

# View conversations
SELECT * FROM conversations;

# View messages
SELECT * FROM messages;

# View files
SELECT * FROM files;

# View message attachments
SELECT * FROM message_attachments;
```

### Check File System

```bash
cd backend
ls -R user_files/

# You should see structure like:
# user_files/
#   1/                          # user_id
#     conversations/
#       1234567890/             # conversation_id
#         files/
#           abc123_document.pdf
#           def456_image.jpg
#     general_files/
```

## API Testing with curl

### Get User's Conversations

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:5000/api/conversations
```

### Get Specific Conversation

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:5000/api/conversations/CONVERSATION_ID
```

### List User's Files

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:5000/api/files
```

### Upload a File

```bash
curl -X POST \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@/path/to/file.pdf" \
  -F "conversation_id=CONVERSATION_ID" \
  http://localhost:5000/api/files/upload
```

### Download a File

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:5000/api/files/FILE_ID \
  --output downloaded_file.pdf
```

### View File Content

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:5000/api/files/FILE_ID/view
```

### Delete a File

```bash
curl -X DELETE \
  -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:5000/api/files/FILE_ID
```

## Troubleshooting

### Files Not Appearing

1. Check browser console for errors
2. Verify auth token is valid
3. Check backend logs for errors
4. Ensure `user_files/` directory has write permissions

### Upload Fails

1. Check file size (max 10MB)
2. Verify file type is supported
3. Check backend logs for processing errors
4. Ensure sufficient disk space

### Database Errors

1. Delete `chatapp.db` to reset (WARNING: loses all data)
2. Restart backend to recreate tables
3. Check file permissions on database

### File System Errors

1. Check `user_files/` directory permissions
2. Ensure sufficient disk space
3. Check backend logs for path errors

## Migration from localStorage

**Note**: Existing conversations in localStorage are NOT automatically migrated to the backend.

To migrate manually:
1. Export conversations from browser localStorage
2. Use the API to create conversations and messages
3. Or start fresh with the new backend storage

## Next Steps

- Explore the FileManager UI
- Test different file types
- Try viewing documents and images
- Test conversation deletion with files
- Check the comprehensive documentation in `USER_FILE_STORAGE_FEATURE.md`

## Support

For issues or questions:
1. Check `USER_FILE_STORAGE_FEATURE.md` for detailed documentation
2. Review backend logs in terminal
3. Check browser console for frontend errors
4. Verify database schema with SQLite commands

