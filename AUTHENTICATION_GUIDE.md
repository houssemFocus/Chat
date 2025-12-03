# Authentication System Guide

## Overview

This ChatApp now includes a comprehensive token-based authentication system with user management capabilities. The system ensures secure access to the chat platform through registration tokens and user authentication.

## Features

### 🔐 Authentication & Security
- **Token-based registration**: Users must provide a valid registration token to create an account
- **Secure password hashing**: SHA-256 with salt for password storage
- **Session management**: 30-day authentication tokens for persistent sessions
- **Admin-only token management**: Only administrators can create and manage registration tokens

### 👥 User Management
- **Admin setup**: First-time setup creates the administrator account
- **User registration**: New users register with a valid token
- **Login/Logout**: Standard authentication flow with secure token handling
- **Role-based access**: Admin and regular user roles

### 🎨 User Interface
- **Modern login page**: Attractive design with privacy messaging
- **Registration page**: Token validation with real-time feedback
- **Admin setup**: First-time configuration wizard
- **Token management**: Admin dashboard for managing registration tokens

## Getting Started

### 1. First-Time Setup

When you first run the application:

1. Navigate to the application URL
2. You'll see the **Admin Setup** page
3. Create your administrator account:
   - Choose a username
   - Create a strong password (minimum 6 characters)
   - Click "Create Admin Account"

### 2. Creating Registration Tokens (Admin Only)

After logging in as admin:

1. Click the **Settings** button (gear icon) in the sidebar
2. Navigate to the **Registration Tokens** tab
3. Click **Create New Token**
4. The token will be automatically copied to your clipboard
5. Share this token with users you want to invite

### 3. User Registration

New users can register:

1. Click **Register here** on the login page
2. Enter the registration token provided by an admin
3. The system will validate the token in real-time
4. Choose a username and password
5. Click **Create Account**

### 4. Logging In

Existing users:

1. Enter your username and password
2. Click **Sign In**
3. Your session will be saved for 30 days

## API Endpoints

### Authentication Endpoints

- `GET /api/auth/check-setup` - Check if admin exists
- `POST /api/auth/setup-admin` - Create first admin user
- `POST /api/auth/register` - Register new user with token
- `POST /api/auth/login` - Login endpoint
- `POST /api/auth/logout` - Logout endpoint
- `POST /api/auth/verify` - Verify auth token

### Token Management Endpoints (Admin Only)

- `POST /api/tokens/create` - Create registration token
- `GET /api/tokens/list` - List all tokens
- `DELETE /api/tokens/delete/<id>` - Delete token
- `POST /api/tokens/validate` - Validate registration token

## Database Schema

### Users Table
```sql
- id: INTEGER PRIMARY KEY
- username: TEXT UNIQUE
- password_hash: TEXT
- is_admin: BOOLEAN
- auth_token: TEXT
- token_expires_at: TIMESTAMP
- created_at: TIMESTAMP
- last_login: TIMESTAMP
```

### Registration Tokens Table
```sql
- id: INTEGER PRIMARY KEY
- token: TEXT UNIQUE
- created_by: INTEGER (user_id)
- created_at: TIMESTAMP
- used_by: INTEGER (user_id, nullable)
- used_at: TIMESTAMP (nullable)
- is_active: BOOLEAN
```

## Security Best Practices

1. **Strong Passwords**: Enforce minimum 6 characters (consider increasing for production)
2. **Token Security**: Registration tokens are single-use and can be deleted
3. **Session Management**: Tokens expire after 30 days
4. **Admin Access**: Only admins can create registration tokens
5. **Password Hashing**: SHA-256 with salt (consider bcrypt for production)

## File Structure

### Backend
- `backend/database.py` - Database models and operations
- `backend/auth_middleware.py` - Authentication decorators
- `backend/app.py` - API endpoints (updated with auth routes)

### Frontend
- `frontend/src/contexts/AuthContext.tsx` - Authentication state management
- `frontend/src/components/Login.tsx` - Login page
- `frontend/src/components/Register.tsx` - Registration page
- `frontend/src/components/AdminSetup.tsx` - Admin setup wizard
- `frontend/src/components/TokenManagement.tsx` - Token management dashboard
- `frontend/src/styles/Auth.css` - Authentication page styles
- `frontend/src/styles/TokenManagement.css` - Token management styles

## Troubleshooting

### Can't access admin setup
- Delete `backend/chatapp.db` to reset the database
- Restart the backend server

### Token validation fails
- Ensure the backend server is running
- Check browser console for errors
- Verify the token hasn't been used already

### Session expires too quickly
- Check `token_expires_at` in the database
- Modify the expiration time in `database.py` (currently 30 days)

## Future Enhancements

- Email verification for registration
- Password reset functionality
- Two-factor authentication
- User profile management
- Activity logging and audit trails

