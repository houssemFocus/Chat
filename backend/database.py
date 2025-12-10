"""
Database module for user authentication and token management.
Uses SQLite for simplicity and persistence.
"""

import sqlite3
import hashlib
import secrets
import os
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

DATABASE_PATH = os.path.join(os.path.dirname(__file__), 'chatapp.db')

# Hardcoded authentication token shared by all users
HARDCODED_AUTH_TOKEN = "chatapp-shared-token-2025"


@contextmanager
def get_db_connection():
    """Context manager for database connections."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database():
    """Initialize the database with required tables."""
    with get_db_connection() as conn:
        cursor = conn.cursor()

        # Users table - NO TOKENS
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                is_admin BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP
            )
        ''')

        # Registration tokens table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS registration_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token TEXT UNIQUE NOT NULL,
                created_by INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                used_by INTEGER,
                used_at TIMESTAMP,
                is_active BOOLEAN DEFAULT 1,
                FOREIGN KEY (created_by) REFERENCES users(id),
                FOREIGN KEY (used_by) REFERENCES users(id)
            )
        ''')

        # Conversations table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')

        # Messages table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                display_content TEXT,
                thinking TEXT,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            )
        ''')

        # Migration: Add thinking column if it doesn't exist
        try:
            cursor.execute("SELECT thinking FROM messages LIMIT 1")
        except sqlite3.OperationalError:
            # Column doesn't exist, add it
            cursor.execute("ALTER TABLE messages ADD COLUMN thinking TEXT")

        # Files table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                conversation_id TEXT,
                message_id TEXT,
                filename TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                file_type TEXT NOT NULL,
                mime_type TEXT,
                is_image BOOLEAN DEFAULT 0,
                image_description TEXT,
                file_hash TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
                FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
            )
        ''')

        # Add image_description column to files table if it doesn't exist (migration)
        try:
            cursor.execute("SELECT image_description FROM files LIMIT 1")
        except:
            cursor.execute("ALTER TABLE files ADD COLUMN image_description TEXT")

        # Add file_hash column to files table if it doesn't exist (migration)
        try:
            cursor.execute("SELECT file_hash FROM files LIMIT 1")
        except sqlite3.OperationalError:
            cursor.execute("ALTER TABLE files ADD COLUMN file_hash TEXT")
            conn.commit()
            print("Added image_description column to files table")

        # Message attachments table (for linking files to messages)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS message_attachments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id TEXT NOT NULL,
                file_id INTEGER NOT NULL,
                attachment_data TEXT,
                FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE,
                FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
            )
        ''')

        # Shared conversations table for sharing via links
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS shared_conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                share_token TEXT UNIQUE NOT NULL,
                conversation_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP,
                is_active BOOLEAN DEFAULT 1,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')

        conn.commit()


def hash_password(password: str) -> str:
    """Hash a password using SHA-256 with salt."""
    salt = secrets.token_hex(16)
    pwd_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    return f"{salt}${pwd_hash}"


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against its hash."""
    try:
        salt, pwd_hash = password_hash.split('$')
        return hashlib.sha256((password + salt).encode()).hexdigest() == pwd_hash
    except Exception:
        return False


def generate_registration_token() -> str:
    """Generate a registration token."""
    return secrets.token_urlsafe(16)


class UserDatabase:
    """Database operations for user management."""
    
    @staticmethod
    def create_user(username: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Create a new user - NO REGISTRATION TOKEN.
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()

            password_hash = hash_password(password)

            try:
                cursor.execute('''
                    INSERT INTO users (username, password_hash)
                    VALUES (?, ?)
                ''', (username, password_hash))

                user_id = cursor.lastrowid
                conn.commit()

                return {
                    'id': user_id,
                    'username': username,
                    'is_admin': False,
                    'auth_token': HARDCODED_AUTH_TOKEN
                }
            except sqlite3.IntegrityError:
                return None

    @staticmethod
    def login_user(username: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Authenticate a user - NO TOKEN.
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()

            cursor.execute('''
                SELECT id, username, password_hash, is_admin
                FROM users WHERE username = ?
            ''', (username,))

            user = cursor.fetchone()

            if not user:
                return None

            if not verify_password(password, user['password_hash']):
                return None

            # Update last login
            cursor.execute('''
                UPDATE users
                SET last_login = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (user['id'],))

            conn.commit()

            return {
                'id': user['id'],
                'username': user['username'],
                'is_admin': bool(user['is_admin']),
                'auth_token': HARDCODED_AUTH_TOKEN
            }

    @staticmethod
    def logout_user() -> bool:
        """
        Logout a user - NO TOKEN NEEDED.
        """
        return True

    @staticmethod
    def check_admin_exists() -> bool:
        """Check if any admin user exists."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) as count FROM users WHERE is_admin = 1')
            result = cursor.fetchone()
            return result['count'] > 0

    @staticmethod
    def create_admin_user(username: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Create the first admin user (only if no admin exists) - NO TOKEN.
        """
        if UserDatabase.check_admin_exists():
            return None

        with get_db_connection() as conn:
            cursor = conn.cursor()

            password_hash = hash_password(password)

            try:
                cursor.execute('''
                    INSERT INTO users (username, password_hash, is_admin)
                    VALUES (?, ?, 1)
                ''', (username, password_hash))

                user_id = cursor.lastrowid
                conn.commit()

                return {
                    'id': user_id,
                    'username': username,
                    'is_admin': True,
                    'auth_token': HARDCODED_AUTH_TOKEN
                }
            except sqlite3.IntegrityError:
                return None


class TokenDatabase:
    """Database operations for registration token management."""

    @staticmethod
    def create_token(created_by_user_id: int) -> Optional[str]:
        """Create a new registration token."""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            token = generate_registration_token()

            try:
                cursor.execute('''
                    INSERT INTO registration_tokens (token, created_by)
                    VALUES (?, ?)
                ''', (token, created_by_user_id))
                conn.commit()
                return token
            except sqlite3.IntegrityError:
                return None

    @staticmethod
    def get_all_tokens(include_used: bool = False) -> List[Dict[str, Any]]:
        """Get all registration tokens."""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            if include_used:
                cursor.execute('''
                    SELECT rt.*, u1.username as created_by_username, u2.username as used_by_username
                    FROM registration_tokens rt
                    LEFT JOIN users u1 ON rt.created_by = u1.id
                    LEFT JOIN users u2 ON rt.used_by = u2.id
                    ORDER BY rt.created_at DESC
                ''')
            else:
                cursor.execute('''
                    SELECT rt.*, u1.username as created_by_username
                    FROM registration_tokens rt
                    LEFT JOIN users u1 ON rt.created_by = u1.id
                    WHERE rt.is_active = 1 AND rt.used_by IS NULL
                    ORDER BY rt.created_at DESC
                ''')

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def delete_token(token_id: int, user_id: int) -> bool:
        """Delete a registration token (admin only)."""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # Verify user is admin
            cursor.execute('SELECT is_admin FROM users WHERE id = ?', (user_id,))
            user = cursor.fetchone()
            if not user or not user['is_admin']:
                return False

            cursor.execute('''
                DELETE FROM registration_tokens WHERE id = ? AND used_by IS NULL
            ''', (token_id,))
            conn.commit()
            return cursor.rowcount > 0

    @staticmethod
    def validate_token(token: str) -> bool:
        """Check if a registration token is valid."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id FROM registration_tokens
                WHERE token = ? AND is_active = 1 AND used_by IS NULL
            ''', (token,))
            return cursor.fetchone() is not None


class ConversationDatabase:
    """Database operations for conversation management."""

    @staticmethod
    def create_conversation(user_id: int, conversation_id: str, title: str) -> bool:
        """Create a new conversation for a user."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO conversations (id, user_id, title, created_at, updated_at)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ''', (conversation_id, user_id, title))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error creating conversation: {str(e)}")
            return False

    @staticmethod
    def get_user_conversations(user_id: int) -> List[Dict[str, Any]]:
        """Get all conversations for a user."""
        from datetime import datetime
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, title, created_at, updated_at
                FROM conversations
                WHERE user_id = ?
                ORDER BY updated_at DESC
            ''', (user_id,))
            rows = cursor.fetchall()
            conversations = []
            for row in rows:
                conv = dict(row)
                # Convert SQLite timestamps to JavaScript timestamps (milliseconds)
                if conv.get('created_at'):
                    dt = datetime.fromisoformat(conv['created_at'].replace(' ', 'T'))
                    conv['createdAt'] = int(dt.timestamp() * 1000)
                if conv.get('updated_at'):
                    dt = datetime.fromisoformat(conv['updated_at'].replace(' ', 'T'))
                    conv['updatedAt'] = int(dt.timestamp() * 1000)
                # Remove the snake_case versions
                conv.pop('created_at', None)
                conv.pop('updated_at', None)
                conversations.append(conv)
            return conversations

    @staticmethod
    def get_conversation(conversation_id: str, user_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific conversation with all its messages."""
        from datetime import datetime
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # Get conversation
            cursor.execute('''
                SELECT id, title, created_at, updated_at
                FROM conversations
                WHERE id = ? AND user_id = ?
            ''', (conversation_id, user_id))

            conv_row = cursor.fetchone()
            if not conv_row:
                return None

            conversation = dict(conv_row)

            # Convert SQLite timestamps to JavaScript timestamps (milliseconds)
            if conversation.get('created_at'):
                dt = datetime.fromisoformat(conversation['created_at'].replace(' ', 'T'))
                conversation['createdAt'] = int(dt.timestamp() * 1000)
            if conversation.get('updated_at'):
                dt = datetime.fromisoformat(conversation['updated_at'].replace(' ', 'T'))
                conversation['updatedAt'] = int(dt.timestamp() * 1000)
            # Remove the snake_case versions
            conversation.pop('created_at', None)
            conversation.pop('updated_at', None)

            # Get messages
            cursor.execute('''
                SELECT id, role, content, timestamp, display_content, thinking
                FROM messages
                WHERE conversation_id = ?
                ORDER BY timestamp ASC
            ''', (conversation_id,))

            messages = [dict(row) for row in cursor.fetchall()]

            # Convert display_content to displayContent and thinking for frontend
            for message in messages:
                if 'display_content' in message:
                    display_content = message.pop('display_content')
                    # Only set displayContent if it's not None/null
                    if display_content is not None:
                        message['displayContent'] = display_content

            # Get attachments for each message
            for message in messages:
                cursor.execute('''
                    SELECT f.id, f.filename, f.original_filename, f.file_size,
                           f.file_type, f.mime_type, f.is_image, ma.attachment_data
                    FROM message_attachments ma
                    JOIN files f ON ma.file_id = f.id
                    WHERE ma.message_id = ?
                ''', (message['id'],))

                attachments_raw = [dict(row) for row in cursor.fetchall()]

                # Transform attachments to frontend format
                attachments = []
                for att in attachments_raw:
                    # Try to use the original attachment_data if available
                    if att.get('attachment_data'):
                        try:
                            import json
                            original_data = json.loads(att['attachment_data'])
                            # Use original data but ensure it has the correct format
                            attachment = {
                                'filename': original_data.get('filename', att['original_filename']),
                                'text': original_data.get('text', ''),  # Don't include file content for display
                                'size': original_data.get('size', att['file_size']),
                                'type': original_data.get('type', att['file_type']),
                                'isImage': original_data.get('isImage', att['is_image']),
                                'mimeType': original_data.get('mimeType', att['mime_type'])
                            }
                            # Include imageData if it exists in original data
                            if 'imageData' in original_data:
                                attachment['imageData'] = original_data['imageData']
                            attachments.append(attachment)
                        except:
                            # Fallback to constructing from database fields
                            attachments.append({
                                'filename': att['original_filename'],
                                'text': '',  # Don't include file content for display
                                'size': att['file_size'],
                                'type': att['file_type'],
                                'isImage': att['is_image'],
                                'mimeType': att['mime_type']
                            })
                    else:
                        # Construct from database fields
                        attachments.append({
                            'filename': att['original_filename'],
                            'text': '',  # Don't include file content for display
                            'size': att['file_size'],
                            'type': att['file_type'],
                            'isImage': att['is_image'],
                            'mimeType': att['mime_type']
                        })

                message['attachments'] = attachments

            conversation['messages'] = messages
            return conversation

    @staticmethod
    def update_conversation(conversation_id: str, user_id: int, title: str = None) -> bool:
        """Update a conversation's title."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()

                if title:
                    cursor.execute('''
                        UPDATE conversations
                        SET title = ?, updated_at = CURRENT_TIMESTAMP
                        WHERE id = ? AND user_id = ?
                    ''', (title, conversation_id, user_id))
                else:
                    cursor.execute('''
                        UPDATE conversations
                        SET updated_at = CURRENT_TIMESTAMP
                        WHERE id = ? AND user_id = ?
                    ''', (conversation_id, user_id))

                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating conversation: {str(e)}")
            return False

    @staticmethod
    def delete_conversation(conversation_id: str, user_id: int) -> bool:
        """Delete a conversation and all its messages."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM conversations
                    WHERE id = ? AND user_id = ?
                ''', (conversation_id, user_id))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting conversation: {str(e)}")
            return False

    @staticmethod
    def save_message(conversation_id: str, message_id: str, role: str,
                     content: str, timestamp: int, display_content: str = None,
                     thinking: str = None) -> bool:
        """Save a message to a conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO messages (id, conversation_id, role, content, timestamp, display_content, thinking)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (message_id, conversation_id, role, content, timestamp, display_content, thinking))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error saving message: {str(e)}")
            return False


class FileDatabase:
    """Database operations for file management."""

    @staticmethod
    def save_file(user_id: int, filename: str, original_filename: str, file_path: str,
                  file_size: int, file_type: str, mime_type: str = None, is_image: bool = False,
                  conversation_id: str = None, message_id: str = None, image_description: str = None,
                  file_hash: str = None) -> Optional[int]:
        """Save file metadata to database."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO files (user_id, conversation_id, message_id, filename,
                                     original_filename, file_path, file_size, file_type,
                                     mime_type, is_image, image_description, file_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (user_id, conversation_id, message_id, filename, original_filename,
                      file_path, file_size, file_type, mime_type, is_image, image_description, file_hash))
                conn.commit()
                return cursor.lastrowid
        except Exception as e:
            print(f"Error saving file: {str(e)}")
            return None

    @staticmethod
    def attach_file_to_message(message_id: str, file_id: int, attachment_data: str = None) -> bool:
        """Attach a file to a message."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO message_attachments (message_id, file_id, attachment_data)
                    VALUES (?, ?, ?)
                ''', (message_id, file_id, attachment_data))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error attaching file to message: {str(e)}")
            return False

    @staticmethod
    def get_user_files(user_id: int, conversation_id: str = None) -> List[Dict[str, Any]]:
        """Get all files for a user, optionally filtered by conversation."""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            if conversation_id:
                cursor.execute('''
                    SELECT id, filename, original_filename, file_path, file_size,
                           file_type, mime_type, is_image, image_description, created_at, conversation_id
                    FROM files
                    WHERE user_id = ? AND conversation_id = ?
                    ORDER BY created_at DESC
                ''', (user_id, conversation_id))
            else:
                cursor.execute('''
                    SELECT id, filename, original_filename, file_path, file_size,
                           file_type, mime_type, is_image, image_description, created_at, conversation_id
                    FROM files
                    WHERE user_id = ?
                    ORDER BY created_at DESC
                ''', (user_id,))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def get_file(file_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific file's metadata."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, filename, original_filename, file_path, file_size,
                       file_type, mime_type, is_image, image_description, created_at, conversation_id
                FROM files
                WHERE id = ? AND user_id = ?
            ''', (file_id, user_id))

            row = cursor.fetchone()
            return dict(row) if row else None

    @staticmethod
    def get_file_by_hash(user_id: int, file_hash: str) -> Optional[Dict[str, Any]]:
        """Check if a file with the same hash already exists for this user."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, filename, original_filename, file_path, file_size,
                       file_type, mime_type, is_image, image_description, created_at, conversation_id
                FROM files
                WHERE user_id = ? AND file_hash = ?
                LIMIT 1
            ''', (user_id, file_hash))

            row = cursor.fetchone()
            return dict(row) if row else None

    @staticmethod
    def delete_file(file_id: int, user_id: int) -> Optional[str]:
        """Delete a file from database and return its file path for deletion from disk."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()

                # Get file path before deleting
                cursor.execute('''
                    SELECT file_path FROM files
                    WHERE id = ? AND user_id = ?
                ''', (file_id, user_id))

                row = cursor.fetchone()
                if not row:
                    return None

                file_path = row['file_path']

                # Delete from database
                cursor.execute('''
                    DELETE FROM files
                    WHERE id = ? AND user_id = ?
                ''', (file_id, user_id))

                conn.commit()
                return file_path if cursor.rowcount > 0 else None
        except Exception as e:
            print(f"Error deleting file: {str(e)}")
            return None


class SharedConversationDatabase:
    """Database operations for sharing conversations."""

    @staticmethod
    def create_share(conversation_id: str, user_id: int, expires_in_days: int = None) -> Optional[str]:
        """Create a share link for a conversation. Returns the share token."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()

                # Verify the conversation belongs to the user
                cursor.execute('''
                    SELECT id FROM conversations WHERE id = ? AND user_id = ?
                ''', (conversation_id, user_id))

                if not cursor.fetchone():
                    return None

                # Check if a share already exists for this conversation
                cursor.execute('''
                    SELECT share_token FROM shared_conversations
                    WHERE conversation_id = ? AND user_id = ? AND is_active = 1
                ''', (conversation_id, user_id))

                existing = cursor.fetchone()
                if existing:
                    return existing['share_token']

                # Generate a unique share token
                share_token = secrets.token_urlsafe(16)

                # Calculate expiration if specified
                expires_at = None
                if expires_in_days:
                    expires_at = datetime.now() + timedelta(days=expires_in_days)

                cursor.execute('''
                    INSERT INTO shared_conversations (share_token, conversation_id, user_id, expires_at)
                    VALUES (?, ?, ?, ?)
                ''', (share_token, conversation_id, user_id, expires_at))

                conn.commit()
                return share_token
        except Exception as e:
            print(f"Error creating share: {str(e)}")
            return None

    @staticmethod
    def get_shared_conversation(share_token: str) -> Optional[Dict[str, Any]]:
        """Get a shared conversation by its token. Returns the conversation with messages."""
        from datetime import datetime as dt
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()

                # Get the share record
                cursor.execute('''
                    SELECT sc.*, c.title, u.username
                    FROM shared_conversations sc
                    JOIN conversations c ON sc.conversation_id = c.id
                    JOIN users u ON sc.user_id = u.id
                    WHERE sc.share_token = ? AND sc.is_active = 1
                ''', (share_token,))

                share = cursor.fetchone()
                if not share:
                    return None

                # Check expiration
                if share['expires_at']:
                    expires_at = dt.fromisoformat(share['expires_at'].replace(' ', 'T'))
                    if expires_at < dt.now():
                        return None

                # Get messages
                cursor.execute('''
                    SELECT id, role, content, timestamp, display_content, thinking
                    FROM messages
                    WHERE conversation_id = ?
                    ORDER BY timestamp ASC
                ''', (share['conversation_id'],))

                messages = []
                for row in cursor.fetchall():
                    msg = dict(row)
                    # Only include displayContent if it has a value
                    display_content = msg.pop('display_content', None)
                    if display_content:
                        msg['displayContent'] = display_content
                    messages.append(msg)

                print(f"DEBUG: Found {len(messages)} messages for conversation {share['conversation_id']}")
                for msg in messages:
                    print(f"DEBUG: Message role={msg['role']}, content_preview={msg['content'][:50] if msg['content'] else 'empty'}...")

                return {
                    'id': share['conversation_id'],
                    'title': share['title'],
                    'sharedBy': share['username'],
                    'messages': messages,
                    'createdAt': share['created_at'],
                }
        except Exception as e:
            print(f"Error getting shared conversation: {str(e)}")
            import traceback
            traceback.print_exc()
            return None

    @staticmethod
    def revoke_share(conversation_id: str, user_id: int) -> bool:
        """Revoke sharing for a conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE shared_conversations
                    SET is_active = 0
                    WHERE conversation_id = ? AND user_id = ?
                ''', (conversation_id, user_id))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error revoking share: {str(e)}")
            return False

    @staticmethod
    def get_share_token(conversation_id: str, user_id: int) -> Optional[str]:
        """Get the active share token for a conversation if it exists."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT share_token FROM shared_conversations
                    WHERE conversation_id = ? AND user_id = ? AND is_active = 1
                ''', (conversation_id, user_id))

                row = cursor.fetchone()
                return row['share_token'] if row else None
        except Exception as e:
            print(f"Error getting share token: {str(e)}")
            return None


# Initialize database on module import
init_database()

