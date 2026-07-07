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

# Hardcoded authentication token - REMOVED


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

        # Users table - with token usage tracking
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                is_admin BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP,
                total_prompt_tokens INTEGER DEFAULT 0,
                total_completion_tokens INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0
            )
        ''')

        # Migration: Add token usage columns if they don't exist (for existing databases)
        try:
            cursor.execute('ALTER TABLE users ADD COLUMN total_prompt_tokens INTEGER DEFAULT 0')
        except sqlite3.OperationalError:
            pass  # Column already exists
        try:
            cursor.execute('ALTER TABLE users ADD COLUMN total_completion_tokens INTEGER DEFAULT 0')
        except sqlite3.OperationalError:
            pass  # Column already exists
        try:
            cursor.execute('ALTER TABLE users ADD COLUMN total_tokens INTEGER DEFAULT 0')
        except sqlite3.OperationalError:
            pass  # Column already exists

        # Migration: Add Keycloak OIDC columns for AD authentication
        try:
            cursor.execute('ALTER TABLE users ADD COLUMN keycloak_id TEXT UNIQUE')
        except sqlite3.OperationalError:
            pass  # Column already exists
        try:
            cursor.execute('ALTER TABLE users ADD COLUMN email TEXT')
        except sqlite3.OperationalError:
            pass  # Column already exists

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
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            )
        ''')

        # Migration: Add token columns to messages if they don't exist
        for col in ['prompt_tokens', 'completion_tokens', 'total_tokens']:
            try:
                cursor.execute(f'ALTER TABLE messages ADD COLUMN {col} INTEGER')
            except sqlite3.OperationalError:
                pass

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
                is_encrypted BOOLEAN DEFAULT 0,
                encryption_algorithm TEXT,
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
            print("Added file_hash column to files table")

        # Add is_encrypted column to files table if it doesn't exist (migration)
        try:
            cursor.execute("SELECT is_encrypted FROM files LIMIT 1")
        except sqlite3.OperationalError:
            cursor.execute("ALTER TABLE files ADD COLUMN is_encrypted BOOLEAN DEFAULT 0")
            conn.commit()
            print("Added is_encrypted column to files table")

        # Add encryption_algorithm column to files table if it doesn't exist (migration)
        try:
            cursor.execute("SELECT encryption_algorithm FROM files LIMIT 1")
        except sqlite3.OperationalError:
            cursor.execute("ALTER TABLE files ADD COLUMN encryption_algorithm TEXT")
            conn.commit()
            print("Added encryption_algorithm column to files table")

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

        # RAG indexed documents table - tracks which files have been indexed for RAG
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS rag_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id TEXT UNIQUE NOT NULL,
                user_id INTEGER NOT NULL,
                file_id INTEGER,
                conversation_id TEXT,
                filename TEXT NOT NULL,
                content_length INTEGER NOT NULL,
                chunk_count INTEGER NOT NULL,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            )
        ''')

        # Mini Verses table - specialized chat environments with custom RAG
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verses (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                domain TEXT NOT NULL,
                system_prompt TEXT,
                icon TEXT DEFAULT '🌐',
                color TEXT DEFAULT '#10a37f',
                enable_web_search BOOLEAN DEFAULT 0,
                enable_agentic BOOLEAN DEFAULT 0,
                is_shared BOOLEAN DEFAULT 0,
                is_draft BOOLEAN DEFAULT 0,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')

        # Mini Verse documents table - documents indexed in a Mini Verse
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verse_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mini_verse_id TEXT NOT NULL,
                doc_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                file_path TEXT,
                file_size INTEGER NOT NULL,
                content_length INTEGER NOT NULL,
                chunk_count INTEGER NOT NULL,
                has_images BOOLEAN DEFAULT 0,
                image_descriptions TEXT,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (mini_verse_id) REFERENCES mini_verses(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')

        # Mini Verse URLs table - URLs indexed in a Mini Verse
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verse_urls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mini_verse_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                url TEXT NOT NULL,
                title TEXT,
                content_length INTEGER DEFAULT 0,
                chunk_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'pending',
                error_message TEXT,
                last_fetched TIMESTAMP,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (mini_verse_id) REFERENCES mini_verses(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')

        # Mini Verse conversations table - chats within a Mini Verse
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verse_conversations (
                id TEXT PRIMARY KEY,
                mini_verse_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (mini_verse_id) REFERENCES mini_verses(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')

        # Mini Verse messages table - messages within Mini Verse conversations
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verse_messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                display_content TEXT,
                thinking TEXT,
                enhanced_prompt TEXT,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                FOREIGN KEY (conversation_id) REFERENCES mini_verse_conversations(id) ON DELETE CASCADE
            )
        ''')

        # Migration: Add token columns to mini_verse_messages if they don't exist
        for col in ['prompt_tokens', 'completion_tokens', 'total_tokens']:
            try:
                cursor.execute(f'ALTER TABLE mini_verse_messages ADD COLUMN {col} INTEGER')
            except sqlite3.OperationalError:
                pass

        # Mini Verse favorites table - users can favorite shared Mini Verses for easy access
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verse_favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mini_verse_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(mini_verse_id, user_id),
                FOREIGN KEY (mini_verse_id) REFERENCES mini_verses(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')

        # Mini Verse shared conversations table - share individual conversations
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verse_shared_conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                share_token TEXT UNIQUE NOT NULL,
                conversation_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP,
                FOREIGN KEY (conversation_id) REFERENCES mini_verse_conversations(id) ON DELETE CASCADE,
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
                    'is_admin': False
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
                'is_admin': bool(user['is_admin'])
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
                    'is_admin': True
                }
            except sqlite3.IntegrityError:
                return None

    @staticmethod
    def get_all_users() -> List[Dict[str, Any]]:
        """Get all users with their information including token usage."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, username, is_admin, created_at, last_login,
                       COALESCE(total_prompt_tokens, 0) as total_prompt_tokens,
                       COALESCE(total_completion_tokens, 0) as total_completion_tokens,
                       COALESCE(total_tokens, 0) as total_tokens
                FROM users
                ORDER BY created_at DESC
            ''')
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def delete_user(user_id: int, admin_user_id: int) -> bool:
        """Delete a user (admin only, cannot delete self)."""
        if user_id == admin_user_id:
            return False

        with get_db_connection() as conn:
            cursor = conn.cursor()

            # Check if user exists
            cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
            if not cursor.fetchone():
                return False

            # Get all conversation IDs for this user
            cursor.execute('SELECT id FROM conversations WHERE user_id = ?', (user_id,))
            conversation_ids = [row['id'] for row in cursor.fetchall()]

            # Delete in proper order to respect foreign key constraints
            for conv_id in conversation_ids:
                # Delete message attachments for messages in this conversation
                cursor.execute('''
                    DELETE FROM message_attachments
                    WHERE message_id IN (SELECT id FROM messages WHERE conversation_id = ?)
                ''', (conv_id,))
                # Delete messages
                cursor.execute('DELETE FROM messages WHERE conversation_id = ?', (conv_id,))
                # Delete shared conversations
                cursor.execute('DELETE FROM shared_conversations WHERE conversation_id = ?', (conv_id,))

            # Delete files owned by user
            cursor.execute('DELETE FROM files WHERE user_id = ?', (user_id,))

            # Delete conversations
            cursor.execute('DELETE FROM conversations WHERE user_id = ?', (user_id,))

            # Clear registration token used_by reference (set to NULL instead of deleting)
            cursor.execute('UPDATE registration_tokens SET used_by = NULL, used_at = NULL WHERE used_by = ?', (user_id,))

            # Delete user
            cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
            conn.commit()
            return True

    @staticmethod
    def toggle_admin(user_id: int, admin_user_id: int) -> Optional[Dict[str, Any]]:
        """Toggle admin status of a user (cannot toggle self)."""
        if user_id == admin_user_id:
            return None

        with get_db_connection() as conn:
            cursor = conn.cursor()

            # Get current user info
            cursor.execute('SELECT id, username, is_admin FROM users WHERE id = ?', (user_id,))
            user = cursor.fetchone()

            if not user:
                return None

            new_admin_status = 0 if user['is_admin'] else 1

            cursor.execute('UPDATE users SET is_admin = ? WHERE id = ?', (new_admin_status, user_id))
            conn.commit()

            return {
                'id': user['id'],
                'username': user['username'],
                'is_admin': bool(new_admin_status)
            }

    @staticmethod
    def reset_user_password(user_id: int, new_password: str) -> bool:
        """Reset a user's password (admin only)."""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # Check if user exists
            cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
            if not cursor.fetchone():
                return False

            password_hash = hash_password(new_password)
            cursor.execute('UPDATE users SET password_hash = ? WHERE id = ?', (password_hash, user_id))
            conn.commit()
            return True

    @staticmethod
    def update_token_usage(user_id: int, prompt_tokens: int, completion_tokens: int) -> bool:
        """Update user's cumulative token usage."""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            total_tokens = prompt_tokens + completion_tokens

            cursor.execute('''
                UPDATE users
                SET total_prompt_tokens = total_prompt_tokens + ?,
                    total_completion_tokens = total_completion_tokens + ?,
                    total_tokens = total_tokens + ?
                WHERE id = ?
            ''', (prompt_tokens, completion_tokens, total_tokens, user_id))

            conn.commit()
            return cursor.rowcount > 0

    @staticmethod
    def get_user_token_usage(user_id: int) -> Optional[Dict[str, int]]:
        """Get a user's token usage statistics."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT total_prompt_tokens, total_completion_tokens, total_tokens
                FROM users WHERE id = ?
            ''', (user_id,))
            row = cursor.fetchone()
            if row:
                return {
                    'total_prompt_tokens': row['total_prompt_tokens'] or 0,
                    'total_completion_tokens': row['total_completion_tokens'] or 0,
                    'total_tokens': row['total_tokens'] or 0
                }
            return None

    @staticmethod
    def get_user_by_keycloak_id(keycloak_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a user by their Keycloak ID (for OIDC authentication).

        Args:
            keycloak_id: The Keycloak subject ID (sub claim)

        Returns:
            User dict with id, username, is_admin, or None if not found
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, username, is_admin, email, keycloak_id
                FROM users WHERE keycloak_id = ?
            ''', (keycloak_id,))
            user = cursor.fetchone()

            if user:
                return {
                    'id': user['id'],
                    'username': user['username'],
                    'is_admin': bool(user['is_admin']),
                    'email': user['email'],
                    'keycloak_id': user['keycloak_id'],
                    'auth_token': None
                }
            return None

    @staticmethod
    def create_user_from_keycloak(keycloak_id: str, username: str, email: str = None) -> Optional[Dict[str, Any]]:
        """
        Create a new user from Keycloak OIDC authentication.
        No password required since authentication is handled by Keycloak/AD.

        Args:
            keycloak_id: The Keycloak subject ID (sub claim)
            username: The preferred username from Keycloak
            email: Optional email address

        Returns:
            User dict with id, username, is_admin, or None if creation failed
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # Generate a random placeholder password hash (not used for Keycloak users)
            placeholder_hash = hashlib.sha256(secrets.token_bytes(32)).hexdigest()

            # Check if any admin exists - first Keycloak user becomes admin
            cursor.execute('SELECT COUNT(*) as count FROM users WHERE is_admin = 1')
            admin_count = cursor.fetchone()['count']
            is_admin = 1 if admin_count == 0 else 0

            try:
                cursor.execute('''
                    INSERT INTO users (username, password_hash, is_admin, keycloak_id, email)
                    VALUES (?, ?, ?, ?, ?)
                ''', (username, placeholder_hash, is_admin, keycloak_id, email))

                user_id = cursor.lastrowid
                conn.commit()

                print(f"[Keycloak] Created new user: {username} (ID: {user_id}, Admin: {bool(is_admin)})")

                return {
                    'id': user_id,
                    'username': username,
                    'is_admin': bool(is_admin),
                    'email': email,
                    'keycloak_id': keycloak_id,
                    'auth_token': None
                }
            except sqlite3.IntegrityError as e:
                print(f"[Keycloak] Failed to create user: {e}")
                # Username might already exist, try with a modified username
                try:
                    modified_username = f"{username}_{keycloak_id[:8]}"
                    cursor.execute('''
                        INSERT INTO users (username, password_hash, is_admin, keycloak_id, email)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (modified_username, placeholder_hash, is_admin, keycloak_id, email))

                    user_id = cursor.lastrowid
                    conn.commit()

                    print(f"[Keycloak] Created user with modified username: {modified_username}")

                    return {
                        'id': user_id,
                        'username': modified_username,
                        'is_admin': bool(is_admin),
                        'email': email,
                        'keycloak_id': keycloak_id,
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
        """Get all registration tokens with user statistics."""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            if include_used:
                cursor.execute('''
                    SELECT rt.*,
                           u1.username as created_by_username,
                           u2.username as used_by_username,
                           u2.last_login as user_last_login,
                           u2.created_at as user_created_at,
                           u2.is_admin as user_is_admin,
                           (SELECT COUNT(*) FROM conversations WHERE user_id = rt.used_by) as user_conversation_count,
                           (SELECT COUNT(*) FROM messages m
                            JOIN conversations c ON m.conversation_id = c.id
                            WHERE c.user_id = rt.used_by) as user_message_count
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

    @staticmethod
    def use_token(token: str, user_id: int) -> bool:
        """Mark a registration token as used by a user."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE registration_tokens
                SET used_by = ?, used_at = CURRENT_TIMESTAMP, is_active = 0
                WHERE token = ? AND is_active = 1 AND used_by IS NULL
            ''', (user_id, token))
            conn.commit()
            return cursor.rowcount > 0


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
        """Get all conversations for a user, ordered by latest message time."""
        from datetime import datetime
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       COALESCE(
                           (SELECT MAX(timestamp) FROM messages WHERE conversation_id = c.id),
                           CAST((strftime('%s', c.created_at)) AS INTEGER) * 1000
                       ) as last_msg_time
                FROM conversations c
                WHERE c.user_id = ?
                ORDER BY last_msg_time DESC
            ''', (user_id,))
            rows = cursor.fetchall()
            conversations = []
            for row in rows:
                conv = dict(row)
                # Convert SQLite timestamps to JavaScript timestamps (milliseconds)
                if conv.get('created_at'):
                    dt = datetime.fromisoformat(conv['created_at'].replace(' ', 'T'))
                    conv['createdAt'] = int(dt.timestamp() * 1000)
                if conv.get('last_msg_time'):
                    conv['updatedAt'] = conv['last_msg_time']
                elif conv.get('updated_at'):
                    dt = datetime.fromisoformat(conv['updated_at'].replace(' ', 'T'))
                    conv['updatedAt'] = int(dt.timestamp() * 1000)
                # Remove the snake_case and temporary versions
                conv.pop('created_at', None)
                conv.pop('updated_at', None)
                conv.pop('last_msg_time', None)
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
                SELECT id, role, content, timestamp, display_content, thinking, prompt_tokens, completion_tokens, total_tokens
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
                
                # Format token usage for frontend
                if message.get('total_tokens') is not None:
                    message['tokenUsage'] = {
                        'prompt_tokens': message.pop('prompt_tokens', 0),
                        'completion_tokens': message.pop('completion_tokens', 0),
                        'total_tokens': message.pop('total_tokens', 0)
                    }
                else:
                    # Clean up unused fields
                    message.pop('prompt_tokens', None)
                    message.pop('completion_tokens', None)
                    message.pop('total_tokens', None)

            # Get attachments for each message
            for message in messages:
                cursor.execute('''
                    SELECT f.id, f.filename, f.original_filename, f.file_size,
                           f.file_type, f.mime_type, f.is_image, f.file_path, ma.attachment_data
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
                                'mimeType': original_data.get('mimeType', att['mime_type']),
                                'fileId': att['id']  # Include file ID for retrieval
                            }
                            # Include imageData if it exists in original data
                            if 'imageData' in original_data:
                                attachment['imageData'] = original_data['imageData']
                            elif att['is_image'] and att.get('file_path'):
                                # Load image from file storage if not in attachment_data
                                from file_storage import FileStorage
                                import base64
                                file_content = FileStorage.get_file(att['file_path'])
                                if file_content:
                                    attachment['imageData'] = base64.b64encode(file_content).decode('utf-8')
                            attachments.append(attachment)
                        except Exception as e:
                            print(f"Error parsing attachment data: {e}")
                            # Fallback to constructing from database fields
                            attachment = {
                                'filename': att['original_filename'],
                                'text': '',  # Don't include file content for display
                                'size': att['file_size'],
                                'type': att['file_type'],
                                'isImage': att['is_image'],
                                'mimeType': att['mime_type'],
                                'fileId': att['id']
                            }
                            # Load image from file storage
                            if att['is_image'] and att.get('file_path'):
                                from file_storage import FileStorage
                                import base64
                                file_content = FileStorage.get_file(att['file_path'])
                                if file_content:
                                    attachment['imageData'] = base64.b64encode(file_content).decode('utf-8')
                            attachments.append(attachment)
                    else:
                        # Construct from database fields
                        attachment = {
                            'filename': att['original_filename'],
                            'text': '',  # Don't include file content for display
                            'size': att['file_size'],
                            'type': att['file_type'],
                            'isImage': att['is_image'],
                            'mimeType': att['mime_type'],
                            'fileId': att['id']
                        }
                        # Load image from file storage
                        if att['is_image'] and att.get('file_path'):
                            from file_storage import FileStorage
                            import base64
                            file_content = FileStorage.get_file(att['file_path'])
                            if file_content:
                                attachment['imageData'] = base64.b64encode(file_content).decode('utf-8')
                        attachments.append(attachment)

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
                     thinking: str = None, prompt_tokens: int = None,
                     completion_tokens: int = None, total_tokens: int = None) -> bool:
        """Save a message to a conversation. Uses INSERT OR REPLACE to handle duplicates."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO messages 
                    (id, conversation_id, role, content, timestamp, display_content, thinking, prompt_tokens, completion_tokens, total_tokens)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (message_id, conversation_id, role, content, timestamp, display_content, thinking, prompt_tokens, completion_tokens, total_tokens))
                # Update conversation updated_at
                cursor.execute('''
                    UPDATE conversations SET updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (conversation_id,))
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
                  file_hash: str = None, is_encrypted: bool = False,
                  encryption_algorithm: str = None) -> Optional[int]:
        """Save file metadata to database including encryption status."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO files (user_id, conversation_id, message_id, filename,
                                     original_filename, file_path, file_size, file_type,
                                     mime_type, is_image, image_description, file_hash,
                                     is_encrypted, encryption_algorithm)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (user_id, conversation_id, message_id, filename, original_filename,
                      file_path, file_size, file_type, mime_type, is_image, image_description,
                      file_hash, is_encrypted, encryption_algorithm))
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
                           file_type, mime_type, is_image, image_description, created_at,
                           conversation_id, is_encrypted, encryption_algorithm
                    FROM files
                    WHERE user_id = ? AND conversation_id = ?
                    ORDER BY created_at DESC
                ''', (user_id, conversation_id))
            else:
                cursor.execute('''
                    SELECT id, filename, original_filename, file_path, file_size,
                           file_type, mime_type, is_image, image_description, created_at,
                           conversation_id, is_encrypted, encryption_algorithm
                    FROM files
                    WHERE user_id = ?
                    ORDER BY created_at DESC
                ''', (user_id,))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def get_file(file_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific file's metadata including encryption status."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, filename, original_filename, file_path, file_size,
                       file_type, mime_type, is_image, image_description, created_at,
                       conversation_id, is_encrypted, encryption_algorithm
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
                       file_type, mime_type, is_image, image_description, created_at,
                       conversation_id, is_encrypted, encryption_algorithm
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


class RAGDatabase:
    """Database operations for RAG document management."""

    @staticmethod
    def save_rag_document(doc_id: str, user_id: int, filename: str, content_length: int,
                          chunk_count: int, file_id: int = None, conversation_id: str = None) -> bool:
        """Save RAG document metadata to database."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO rag_documents
                    (doc_id, user_id, file_id, conversation_id, filename, content_length, chunk_count, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (doc_id, user_id, file_id, conversation_id, filename, content_length, chunk_count))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error saving RAG document: {str(e)}")
            return False

    @staticmethod
    def get_rag_document(doc_id: str) -> Optional[Dict]:
        """Get RAG document by doc_id."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM rag_documents WHERE doc_id = ? AND is_active = 1', (doc_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            print(f"Error getting RAG document: {str(e)}")
            return None

    @staticmethod
    def get_user_rag_documents(user_id: int) -> List[Dict]:
        """Get all RAG documents for a user."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM rag_documents
                    WHERE user_id = ? AND is_active = 1
                    ORDER BY created_at DESC
                ''', (user_id,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting user RAG documents: {str(e)}")
            return []

    @staticmethod
    def get_conversation_rag_documents(conversation_id: str, user_id: int) -> List[Dict]:
        """Get RAG documents for a specific conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM rag_documents
                    WHERE conversation_id = ? AND user_id = ? AND is_active = 1
                    ORDER BY created_at DESC
                ''', (conversation_id, user_id))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting conversation RAG documents: {str(e)}")
            return []

    @staticmethod
    def delete_rag_document(doc_id: str, user_id: int) -> bool:
        """Soft delete a RAG document."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE rag_documents SET is_active = 0, updated_at = CURRENT_TIMESTAMP
                    WHERE doc_id = ? AND user_id = ?
                ''', (doc_id, user_id))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting RAG document: {str(e)}")
            return False

    @staticmethod
    def is_document_indexed(doc_id: str) -> bool:
        """Check if a document is already indexed."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT 1 FROM rag_documents WHERE doc_id = ? AND is_active = 1', (doc_id,))
                return cursor.fetchone() is not None
        except Exception as e:
            print(f"Error checking if document indexed: {str(e)}")
            return False


class MiniVerseDatabase:
    """Database operations for Mini Verse management."""

    @staticmethod
    def create_mini_verse(mini_verse_id: str, user_id: int, name: str, domain: str,
                          description: str = None, system_prompt: str = None,
                          icon: str = '🌐', color: str = '#10a37f',
                          enable_web_search: bool = False, enable_agentic: bool = False,
                          is_shared: bool = False, is_draft: bool = False) -> bool:
        """Create a new Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO mini_verses (id, user_id, name, description, domain, system_prompt, icon, color, enable_web_search, enable_agentic, is_shared, is_draft)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (mini_verse_id, user_id, name, description, domain, system_prompt, icon, color, enable_web_search, enable_agentic, is_shared, is_draft))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error creating Mini Verse: {str(e)}")
            return False

    @staticmethod
    def get_mini_verse(mini_verse_id: str, user_id: int = None) -> Optional[Dict]:
        """Get a Mini Verse by ID. If user_id is None, gets any active Mini Verse (for shared access)."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if user_id is not None:
                    # Get user's own or shared Mini Verse
                    cursor.execute('''
                        SELECT * FROM mini_verses
                        WHERE id = ? AND (user_id = ? OR is_shared = 1) AND is_active = 1
                    ''', (mini_verse_id, user_id))
                else:
                    # Get any active Mini Verse
                    cursor.execute('''
                        SELECT * FROM mini_verses WHERE id = ? AND is_active = 1
                    ''', (mini_verse_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            print(f"Error getting Mini Verse: {str(e)}")
            return None

    @staticmethod
    def get_user_mini_verses(user_id: int, include_shared: bool = True) -> List[Dict]:
        """Get all Mini Verses for a user, including shared ones with favorite status."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if include_shared:
                    # Get user's own + all shared Mini Verses with favorite status
                    cursor.execute('''
                        SELECT mv.*,
                               CASE WHEN mv.user_id = ? THEN 1 ELSE 0 END as is_owner,
                               CASE WHEN fav.id IS NOT NULL THEN 1 ELSE 0 END as is_favorited,
                               u.username as owner_username
                        FROM mini_verses mv
                        LEFT JOIN mini_verse_favorites fav ON mv.id = fav.mini_verse_id AND fav.user_id = ?
                        LEFT JOIN users u ON mv.user_id = u.id
                        WHERE (mv.user_id = ? OR mv.is_shared = 1) AND mv.is_active = 1
                        ORDER BY is_owner DESC, is_favorited DESC, mv.updated_at DESC
                    ''', (user_id, user_id, user_id))
                else:
                    cursor.execute('''
                        SELECT mv.*, 1 as is_owner, 0 as is_favorited, u.username as owner_username
                        FROM mini_verses mv
                        LEFT JOIN users u ON mv.user_id = u.id
                        WHERE mv.user_id = ? AND mv.is_active = 1
                        ORDER BY mv.updated_at DESC
                    ''', (user_id,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting user Mini Verses: {str(e)}")
            return []

    @staticmethod
    def get_shared_mini_verses() -> List[Dict]:
        """Get all shared Mini Verses."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT mv.*, u.username as owner_username
                    FROM mini_verses mv
                    JOIN users u ON mv.user_id = u.id
                    WHERE mv.is_shared = 1 AND mv.is_active = 1
                    ORDER BY mv.updated_at DESC
                ''')
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting shared Mini Verses: {str(e)}")
            return []

    @staticmethod
    def update_mini_verse(mini_verse_id: str, user_id: int, **kwargs) -> bool:
        """Update a Mini Verse. Only the owner can update."""
        allowed_fields = ['name', 'description', 'domain', 'system_prompt', 'icon', 'color', 'enable_web_search', 'enable_agentic', 'is_shared', 'is_draft']
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields and v is not None}
        if not updates:
            return True
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                set_clause = ', '.join([f"{k} = ?" for k in updates.keys()])
                values = list(updates.values()) + [mini_verse_id, user_id]
                cursor.execute(f'''
                    UPDATE mini_verses SET {set_clause}, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND user_id = ?
                ''', values)
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating Mini Verse: {str(e)}")
            return False

    @staticmethod
    def delete_mini_verse(mini_verse_id: str, user_id: int) -> bool:
        """Soft delete a Mini Verse and all associated data (documents, URLs, conversations)."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()

                # Soft delete the Mini Verse itself
                cursor.execute('''
                    UPDATE mini_verses SET is_active = 0, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND user_id = ?
                ''', (mini_verse_id, user_id))

                if cursor.rowcount == 0:
                    return False

                # Cascade soft delete to all associated documents
                cursor.execute('''
                    UPDATE mini_verse_documents SET is_active = 0
                    WHERE mini_verse_id = ?
                ''', (mini_verse_id,))

                # Cascade soft delete to all associated URLs
                cursor.execute('''
                    UPDATE mini_verse_urls SET is_active = 0
                    WHERE mini_verse_id = ?
                ''', (mini_verse_id,))

                # Delete all conversations and messages for this Mini Verse
                cursor.execute('''
                    DELETE FROM mini_verse_messages
                    WHERE conversation_id IN (
                        SELECT id FROM mini_verse_conversations WHERE mini_verse_id = ?
                    )
                ''', (mini_verse_id,))

                cursor.execute('''
                    DELETE FROM mini_verse_shared_conversations
                    WHERE conversation_id IN (
                        SELECT id FROM mini_verse_conversations WHERE mini_verse_id = ?
                    )
                ''', (mini_verse_id,))

                cursor.execute('''
                    DELETE FROM mini_verse_conversations WHERE mini_verse_id = ?
                ''', (mini_verse_id,))

                conn.commit()
                return True
        except Exception as e:
            print(f"Error deleting Mini Verse: {str(e)}")
            return False

    @staticmethod
    def add_document(mini_verse_id: str, doc_id: str, user_id: int, filename: str,
                     file_size: int, content_length: int, chunk_count: int,
                     file_path: str = None, has_images: bool = False,
                     image_descriptions: str = None) -> bool:
        """Add a document to a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO mini_verse_documents
                    (mini_verse_id, doc_id, user_id, filename, file_path, file_size, content_length, chunk_count, has_images, image_descriptions)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (mini_verse_id, doc_id, user_id, filename, file_path, file_size, content_length, chunk_count, has_images, image_descriptions))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error adding document to Mini Verse: {str(e)}")
            return False

    @staticmethod
    def get_mini_verse_documents(mini_verse_id: str, user_id: int) -> List[Dict]:
        """Get all documents in a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM mini_verse_documents
                    WHERE mini_verse_id = ? AND user_id = ? AND is_active = 1
                    ORDER BY created_at DESC
                ''', (mini_verse_id, user_id))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting Mini Verse documents: {str(e)}")
            return []

    @staticmethod
    def delete_document(doc_id: str, mini_verse_id: str, user_id: int) -> bool:
        """Soft delete a document from a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE mini_verse_documents SET is_active = 0
                    WHERE doc_id = ? AND mini_verse_id = ? AND user_id = ?
                ''', (doc_id, mini_verse_id, user_id))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting document from Mini Verse: {str(e)}")
            return False

    @staticmethod
    def create_conversation(conversation_id: str, mini_verse_id: str, user_id: int, title: str) -> bool:
        """Create a conversation in a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO mini_verse_conversations (id, mini_verse_id, user_id, title)
                    VALUES (?, ?, ?, ?)
                ''', (conversation_id, mini_verse_id, user_id, title))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error creating Mini Verse conversation: {str(e)}")
            return False

    @staticmethod
    def get_mini_verse_conversations(mini_verse_id: str, user_id: int) -> List[Dict]:
        """Get all conversations in a Mini Verse."""
        from datetime import datetime
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM mini_verse_conversations
                    WHERE mini_verse_id = ? AND user_id = ?
                    ORDER BY updated_at DESC
                ''', (mini_verse_id, user_id))
                conversations = []
                for row in cursor.fetchall():
                    conv = dict(row)
                    if conv.get('created_at'):
                        dt = datetime.fromisoformat(conv['created_at'].replace(' ', 'T'))
                        conv['createdAt'] = int(dt.timestamp() * 1000)
                    if conv.get('updated_at'):
                        dt = datetime.fromisoformat(conv['updated_at'].replace(' ', 'T'))
                        conv['updatedAt'] = int(dt.timestamp() * 1000)
                    conversations.append(conv)
                return conversations
        except Exception as e:
            print(f"Error getting Mini Verse conversations: {str(e)}")
            return []

    @staticmethod
    def save_message(conversation_id: str, message_id: str, role: str, content: str,
                     timestamp: int, display_content: str = None, thinking: str = None,
                     enhanced_prompt: str = None, prompt_tokens: int = None,
                     completion_tokens: int = None, total_tokens: int = None) -> bool:
        """Save a message to a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO mini_verse_messages
                    (id, conversation_id, role, content, timestamp, display_content, thinking, enhanced_prompt, prompt_tokens, completion_tokens, total_tokens)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (message_id, conversation_id, role, content, timestamp, display_content, thinking, enhanced_prompt, prompt_tokens, completion_tokens, total_tokens))
                # Update conversation updated_at
                cursor.execute('''
                    UPDATE mini_verse_conversations SET updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (conversation_id,))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error saving Mini Verse message: {str(e)}")
            return False

    @staticmethod
    def get_conversation_messages(conversation_id: str) -> List[Dict]:
        """Get all messages in a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT id, role, content, timestamp, display_content, thinking, enhanced_prompt, prompt_tokens, completion_tokens, total_tokens
                    FROM mini_verse_messages
                    WHERE conversation_id = ?
                    ORDER BY timestamp ASC
                ''', (conversation_id,))
                messages = [dict(row) for row in cursor.fetchall()]
                
                # Transform to frontend format
                for msg in messages:
                    if msg.get('display_content'):
                        msg['displayContent'] = msg.pop('display_content')
                    
                    if msg.get('total_tokens') is not None:
                        msg['tokenUsage'] = {
                            'prompt_tokens': msg.pop('prompt_tokens', 0),
                            'completion_tokens': msg.pop('completion_tokens', 0),
                            'total_tokens': msg.pop('total_tokens', 0)
                        }
                    else:
                        msg.pop('prompt_tokens', None)
                        msg.pop('completion_tokens', None)
                        msg.pop('total_tokens', None)
                
                return messages
        except Exception as e:
            print(f"Error getting Mini Verse messages: {str(e)}")
            return []

    @staticmethod
    def delete_conversation(conversation_id: str, user_id: int) -> bool:
        """Delete a Mini Verse conversation and all its messages."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                # Delete messages first (foreign key constraint)
                cursor.execute('''
                    DELETE FROM mini_verse_messages
                    WHERE conversation_id = ?
                ''', (conversation_id,))
                # Delete shared conversation records
                cursor.execute('''
                    DELETE FROM mini_verse_shared_conversations
                    WHERE conversation_id = ?
                ''', (conversation_id,))
                # Delete conversation
                cursor.execute('''
                    DELETE FROM mini_verse_conversations
                    WHERE id = ? AND user_id = ?
                ''', (conversation_id, user_id))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting Mini Verse conversation: {str(e)}")
            return False

    @staticmethod
    def share_conversation(conversation_id: str, user_id: int) -> Optional[str]:
        """Create a share link for a Mini Verse conversation. Returns the share token."""
        import secrets
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                # Verify the conversation belongs to the user
                cursor.execute('''
                    SELECT id FROM mini_verse_conversations WHERE id = ? AND user_id = ?
                ''', (conversation_id, user_id))
                if not cursor.fetchone():
                    return None
                # Check if already shared
                cursor.execute('''
                    SELECT share_token FROM mini_verse_shared_conversations
                    WHERE conversation_id = ? AND user_id = ? AND is_active = 1
                ''', (conversation_id, user_id))
                existing = cursor.fetchone()
                if existing:
                    return existing['share_token']
                # Generate new token
                share_token = secrets.token_urlsafe(16)
                cursor.execute('''
                    INSERT INTO mini_verse_shared_conversations (share_token, conversation_id, user_id)
                    VALUES (?, ?, ?)
                ''', (share_token, conversation_id, user_id))
                conn.commit()
                return share_token
        except Exception as e:
            print(f"Error sharing Mini Verse conversation: {str(e)}")
            return None

    @staticmethod
    def revoke_conversation_share(conversation_id: str, user_id: int) -> bool:
        """Revoke sharing for a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE mini_verse_shared_conversations
                    SET is_active = 0
                    WHERE conversation_id = ? AND user_id = ?
                ''', (conversation_id, user_id))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error revoking Mini Verse conversation share: {str(e)}")
            return False

    @staticmethod
    def get_conversation_share_info(conversation_id: str, user_id: int) -> Optional[Dict]:
        """Get share info for a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT share_token, created_at FROM mini_verse_shared_conversations
                    WHERE conversation_id = ? AND user_id = ? AND is_active = 1
                ''', (conversation_id, user_id))
                row = cursor.fetchone()
                if row:
                    return {'share_token': row['share_token'], 'created_at': row['created_at']}
                return None
        except Exception as e:
            print(f"Error getting Mini Verse conversation share info: {str(e)}")
            return None

    @staticmethod
    def update_conversation(conversation_id: str, user_id: int, title: str) -> bool:
        """Update a Mini Verse conversation's title."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE mini_verse_conversations
                    SET title = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND user_id = ?
                ''', (title, conversation_id, user_id))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating Mini Verse conversation: {str(e)}")
            return False

    # URL management methods
    @staticmethod
    def add_url(mini_verse_id: str, user_id: int, url: str, title: str = None) -> Optional[int]:
        """Add a URL to a Mini Verse. Returns the URL ID."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO mini_verse_urls (mini_verse_id, user_id, url, title, status)
                    VALUES (?, ?, ?, ?, 'pending')
                ''', (mini_verse_id, user_id, url, title))
                conn.commit()
                return cursor.lastrowid
        except Exception as e:
            print(f"Error adding URL to Mini Verse: {str(e)}")
            return None

    @staticmethod
    def get_mini_verse_urls(mini_verse_id: str, user_id: int) -> List[Dict]:
        """Get all URLs in a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM mini_verse_urls
                    WHERE mini_verse_id = ? AND user_id = ? AND is_active = 1
                    ORDER BY created_at DESC
                ''', (mini_verse_id, user_id))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting Mini Verse URLs: {str(e)}")
            return []

    @staticmethod
    def update_url_status(url_id: int, status: str, title: str = None,
                          content_length: int = None, chunk_count: int = None,
                          error_message: str = None) -> bool:
        """Update a URL's indexing status."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                updates = ['status = ?', 'last_fetched = CURRENT_TIMESTAMP']
                values = [status]
                if title is not None:
                    updates.append('title = ?')
                    values.append(title)
                if content_length is not None:
                    updates.append('content_length = ?')
                    values.append(content_length)
                if chunk_count is not None:
                    updates.append('chunk_count = ?')
                    values.append(chunk_count)
                if error_message is not None:
                    updates.append('error_message = ?')
                    values.append(error_message)
                values.append(url_id)
                cursor.execute(f'''
                    UPDATE mini_verse_urls SET {', '.join(updates)}
                    WHERE id = ?
                ''', values)
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating URL status: {str(e)}")
            return False

    @staticmethod
    def delete_url(url_id: int, mini_verse_id: str, user_id: int) -> bool:
        """Soft delete a URL from a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE mini_verse_urls SET is_active = 0
                    WHERE id = ? AND mini_verse_id = ? AND user_id = ?
                ''', (url_id, mini_verse_id, user_id))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting URL from Mini Verse: {str(e)}")
            return False

    @staticmethod
    def get_url_by_id(url_id: int) -> Optional[Dict]:
        """Get a URL by its ID."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM mini_verse_urls WHERE id = ? AND is_active = 1
                ''', (url_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            print(f"Error getting URL: {str(e)}")
            return None

    # Favorites management methods
    @staticmethod
    def toggle_favorite(mini_verse_id: str, user_id: int) -> bool:
        """Toggle favorite status for a Mini Verse. Returns True if now favorited, False if unfavorited."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                # Check if already favorited
                cursor.execute('''
                    SELECT id FROM mini_verse_favorites
                    WHERE mini_verse_id = ? AND user_id = ?
                ''', (mini_verse_id, user_id))
                existing = cursor.fetchone()

                if existing:
                    # Remove from favorites
                    cursor.execute('''
                        DELETE FROM mini_verse_favorites
                        WHERE mini_verse_id = ? AND user_id = ?
                    ''', (mini_verse_id, user_id))
                    conn.commit()
                    return False
                else:
                    # Add to favorites
                    cursor.execute('''
                        INSERT INTO mini_verse_favorites (mini_verse_id, user_id)
                        VALUES (?, ?)
                    ''', (mini_verse_id, user_id))
                    conn.commit()
                    return True
        except Exception as e:
            print(f"Error toggling Mini Verse favorite: {str(e)}")
            return False

    @staticmethod
    def is_favorited(mini_verse_id: str, user_id: int) -> bool:
        """Check if a Mini Verse is favorited by a user."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT id FROM mini_verse_favorites
                    WHERE mini_verse_id = ? AND user_id = ?
                ''', (mini_verse_id, user_id))
                return cursor.fetchone() is not None
        except Exception as e:
            print(f"Error checking Mini Verse favorite: {str(e)}")
            return False

    @staticmethod
    def get_user_favorites(user_id: int) -> List[str]:
        """Get list of Mini Verse IDs that user has favorited."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT mini_verse_id FROM mini_verse_favorites
                    WHERE user_id = ?
                ''', (user_id,))
                return [row['mini_verse_id'] for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting user favorites: {str(e)}")
            return []


# Initialize database on module import
init_database()

