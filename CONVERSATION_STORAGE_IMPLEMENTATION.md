# Conversation Storage System Implementation

## Overview

This document describes the implementation of a user-based conversation storage system with complete data isolation between users.

## Problem Identified

The original authentication system had a **critical flaw**: while users logged in with unique credentials, the authentication middleware always set `g.current_user` to a hardcoded user with `id: 1`. This meant:

- ❌ All users appeared as the same user (ID 1) to the backend
- ❌ All users shared the same conversations and files
- ❌ No data isolation between users

## Solution Implemented

### Session-Based User Identification

We implemented a **Flask session-based authentication system** that:

1. ✅ Maintains the hardcoded token preference (all users share the same token)
2. ✅ Properly identifies individual users through Flask sessions
3. ✅ Ensures complete data isolation between users

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    User Authentication Flow                  │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  1. User logs in with username/password                     │
│  2. Backend validates credentials against database          │
│  3. Backend creates Flask session with user ID              │
│  4. Backend returns: hardcoded token + sets session cookie  │
│  5. Frontend stores token in memory (AuthContext)           │
│  6. Frontend sends: Authorization header + session cookie   │
│  7. Backend validates token + retrieves user from session   │
│  8. Backend sets g.current_user with actual user data       │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Changes Made

### Backend Changes

#### 1. `backend/auth_middleware.py`
- Added session management functions: `set_user_session()`, `clear_user_session()`
- Updated `require_auth()` to retrieve user from session instead of hardcoded ID
- Updated `require_admin()` to verify admin status from session
- Now properly sets `g.current_user` with actual user data from session

#### 2. `backend/app.py`
- Added Flask session configuration with secure settings
- Updated CORS to support credentials (`supports_credentials=True`)
- Modified login endpoint to call `set_user_session()` after authentication
- Modified register endpoint to call `set_user_session()` after registration
- Modified setup-admin endpoint to call `set_user_session()` after setup
- Updated logout endpoint to call `clear_user_session()`

### Frontend Changes

#### 3. `frontend/src/contexts/AuthContext.tsx`
- Added `credentials: 'include'` to all fetch calls
- This ensures session cookies are sent with requests

#### 4. `frontend/src/contexts/ChatContext.tsx`
- Created `getFetchOptions()` helper function
- Updated all API calls to include `credentials: 'include'`
- Ensures session cookies are sent with all conversation/message requests

## Storage Structure

### File System Organization
```
user_files/
├── {user_id_1}/
│   ├── conversations/
│   │   ├── {conversation_id_1}/
│   │   │   └── files/
│   │   │       ├── file1.pdf
│   │   │       └── file2.png
│   │   └── {conversation_id_2}/
│   │       └── files/
│   └── general_files/
│       └── uploaded_file.docx
├── {user_id_2}/
│   ├── conversations/
│   │   └── {conversation_id_3}/
│   │       └── files/
│   └── general_files/
```

### Database Schema

**conversations table:**
- `id` (TEXT, PRIMARY KEY)
- `user_id` (INTEGER, FOREIGN KEY → users.id)
- `title` (TEXT)
- `created_at`, `updated_at` (TIMESTAMP)

**messages table:**
- `id` (TEXT, PRIMARY KEY)
- `conversation_id` (TEXT, FOREIGN KEY → conversations.id)
- `role`, `content`, `timestamp`, `display_content`

**files table:**
- `id` (INTEGER, PRIMARY KEY)
- `user_id` (INTEGER, FOREIGN KEY → users.id)
- `conversation_id` (TEXT, FOREIGN KEY → conversations.id)
- `message_id` (TEXT, FOREIGN KEY → messages.id)
- `filename`, `file_path`, `file_size`, `file_type`, etc.

## Data Isolation Features

### 1. User-Based Organization
- Each user has a dedicated folder: `user_files/{user_id}/`
- Conversations are organized within user folders
- Files are stored in conversation-specific subdirectories

### 2. Conversation Isolation
- Each conversation is saved as a separate entity in the database
- Conversations are linked to users via `user_id` foreign key
- All queries filter by `user_id` to ensure isolation

### 3. Data Persistence
- All conversation data (messages, metadata, timestamps) saved to SQLite database
- Files saved to file system with metadata in database
- Proper foreign key constraints ensure data integrity

### 4. User-Specific Data Access
- All API endpoints use `get_current_user()` to identify the user
- Database queries filter by `user_id`
- File operations use user-specific directories
- Users cannot access other users' data

## API Endpoints

All endpoints require authentication and automatically enforce user isolation:

- `GET /api/conversations` - Get user's conversations
- `POST /api/conversations` - Create new conversation
- `GET /api/conversations/{id}` - Get specific conversation (user must own it)
- `PUT /api/conversations/{id}` - Update conversation title
- `DELETE /api/conversations/{id}` - Delete conversation and files
- `POST /api/conversations/{id}/messages` - Save message to conversation
- `GET /api/files` - Get user's files
- `POST /api/files/upload` - Upload file for user

## Testing

Run the test script to verify user isolation:

```bash
cd backend
python test_user_isolation.py
```

The test will:
1. Create two test users
2. Create separate conversations for each user
3. Verify each user can only see their own conversations
4. Confirm complete data isolation

## Security Considerations

1. **Session Security**: Sessions use secure cookies with HttpOnly flag
2. **Token Validation**: All requests validate the hardcoded token
3. **User Verification**: Session data verified on every request
4. **Data Isolation**: All queries filter by authenticated user ID
5. **File Access**: File paths validated to prevent directory traversal

## Next Steps

To start using the system:

1. Start the backend server
2. Users register/login with their credentials
3. Each user gets their own isolated conversation space
4. All data is automatically organized by user ID
5. Complete isolation ensures privacy and security

