"""
PostgreSQL Database module for ChatApp.
Production-ready with connection pooling and audit logging.
Uses AD username as primary identifier.
Supports both AD authentication and local password-based authentication.
"""

import os
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from contextlib import contextmanager
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
import base64
from file_encryption import encrypt_file_content, decrypt_file_content, is_file_encrypted

def encrypt_db_text(text: Optional[str]) -> Optional[str]:
    """Encrypt a text string using AES-256-GCM and encode to base64 for DB storage."""
    if not text:
        return text
    try:
        encrypted_bytes = encrypt_file_content(text.encode('utf-8'))
        return base64.b64encode(encrypted_bytes).decode('utf-8')
    except Exception as e:
        print(f"[DB_Encryption] Failed to encrypt text: {e}")
        return text

def decrypt_db_text(encrypted_text: Optional[str]) -> Optional[str]:
    """Decrypt a base64 encoded AES-256-GCM encrypted text string from DB, with fallback."""
    if not encrypted_text:
        return encrypted_text
    try:
        decoded_bytes = base64.b64decode(encrypted_text.encode('utf-8'), validate=True)
        if is_file_encrypted(decoded_bytes):
            decrypted_bytes = decrypt_file_content(decoded_bytes)
            return decrypted_bytes.decode('utf-8')
    except Exception:
        pass
    return encrypted_text

# PostgreSQL Configuration
DB_HOST = os.environ.get('CHATAPP_DB_HOST', 'localhost')
DB_PORT = os.environ.get('CHATAPP_DB_PORT', '5433')
DB_NAME = os.environ.get('CHATAPP_DB_NAME', 'chatapp')
DB_USER = os.environ.get('CHATAPP_DB_USER', 'chatapp_user')
DB_PASSWORD = os.environ.get('CHATAPP_DB_PASSWORD', 'ChatApp2026!Secure')

# Connection pool
_connection_pool = None

# Hardcoded authentication token - REMOVED


def get_connection_pool():
    """Get or create the connection pool."""
    global _connection_pool
    if _connection_pool is None:
        _connection_pool = pool.ThreadedConnectionPool(
            minconn=2,
            maxconn=20,
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            cursor_factory=RealDictCursor
        )
    return _connection_pool


@contextmanager
def get_db_connection():
    """Context manager for database connections from pool."""
    conn = None
    try:
        conn = get_connection_pool().getconn()
        yield conn
        conn.commit()
    except Exception:
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            get_connection_pool().putconn(conn)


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


def init_database():
    """Initialize database connection and ensure schema exists."""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            print("[DB] PostgreSQL connection successful")

            # Check if users table exists, if not create schema
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_name = 'users'
                )
            """)
            table_exists = cursor.fetchone()['exists']

            if not table_exists:
                print("[DB] Creating database schema...")
                _create_schema(cursor)
                conn.commit()
                print("[DB] Database schema created successfully")
            else:
                print("[DB] Database schema already exists")

            # Ensure default admin exists
            _ensure_default_admin()
            
            # Run migrations for existing tables
            print("[DB] Checking for migrations...")
            _run_migrations(cursor)
            conn.commit()
            print("[DB] Migrations check completed")

            return True
    except Exception as e:
        print(f"[DB] PostgreSQL connection/init failed: {e}")
        return False


def _run_migrations(cursor):
    """
    Run migrations to update existing tables with new columns.
    This is critical for AKS deployments where the database persists
    but the code changes.
    """
    try:
        # Mini Verses migrations
        # Add is_draft column
        cursor.execute("""
            ALTER TABLE mini_verses 
            ADD COLUMN IF NOT EXISTS is_draft BOOLEAN DEFAULT FALSE
        """)
        
        # Add enable_agentic column
        cursor.execute("""
            ALTER TABLE mini_verses 
            ADD COLUMN IF NOT EXISTS enable_agentic BOOLEAN DEFAULT FALSE
        """)
        
        # Add is_shared column
        cursor.execute("""
            ALTER TABLE mini_verses 
            ADD COLUMN IF NOT EXISTS is_shared BOOLEAN DEFAULT FALSE
        """)
        
        # Add enable_web_search column
        cursor.execute("""
            ALTER TABLE mini_verses 
            ADD COLUMN IF NOT EXISTS enable_web_search BOOLEAN DEFAULT FALSE
        """)
        
        # Add icon column
        cursor.execute("""
            ALTER TABLE mini_verses 
            ADD COLUMN IF NOT EXISTS icon VARCHAR(50) DEFAULT '🌐'
        """)
        
        # Add color column
        cursor.execute("""
            ALTER TABLE mini_verses 
            ADD COLUMN IF NOT EXISTS color VARCHAR(50) DEFAULT '#10a37f'
        """)

        # ---------------------------------------------------------
        # Missing Tables Migration (Fix for existing deployments)
        # ---------------------------------------------------------

        # Create mini_verse_user_shares if not exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verse_user_shares (
                id SERIAL PRIMARY KEY,
                mini_verse_id TEXT NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(mini_verse_id, user_id)
            )
        ''')

        # Create mini_verse_shared_conversations if not exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verse_shared_conversations (
                id SERIAL PRIMARY KEY,
                share_token VARCHAR(255) UNIQUE NOT NULL,
                conversation_id TEXT NOT NULL REFERENCES mini_verse_conversations(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP WITH TIME ZONE
            )
        ''')

        # Create mini_verse_favorites if not exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mini_verse_favorites (
                id SERIAL PRIMARY KEY,
                mini_verse_id TEXT NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(mini_verse_id, user_id)
            )
        ''')

        # Mini Verse Messages migrations
        # Add token usage columns
        cursor.execute("""
            ALTER TABLE mini_verse_messages 
            ADD COLUMN IF NOT EXISTS prompt_tokens INTEGER DEFAULT 0
        """)
        cursor.execute("""
            ALTER TABLE mini_verse_messages 
            ADD COLUMN IF NOT EXISTS completion_tokens INTEGER DEFAULT 0
        """)
        cursor.execute("""
            ALTER TABLE mini_verse_messages 
            ADD COLUMN IF NOT EXISTS total_tokens INTEGER DEFAULT 0
        """)

        # AD/LDAP Configuration table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ad_config (
                id SERIAL PRIMARY KEY,
                server_url VARCHAR(255) NOT NULL,
                server_port INTEGER DEFAULT 389,
                use_tls BOOLEAN DEFAULT FALSE,
                bind_dn VARCHAR(500) NOT NULL,
                bind_password_encrypted BYTEA NOT NULL,
                base_dn VARCHAR(500) NOT NULL,
                user_filter VARCHAR(500) NOT NULL,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Add display_name column to users table
        cursor.execute("""
            ALTER TABLE users 
            ADD COLUMN IF NOT EXISTS display_name VARCHAR(255)
        """)

        # Add admin_usernames to ad_config table
        cursor.execute("""
            ALTER TABLE ad_config 
            ADD COLUMN IF NOT EXISTS admin_usernames TEXT
        """)

        # Add default penalty settings if they don't exist
        cursor.execute("""
            INSERT INTO system_settings (setting_key, setting_value, description)
            VALUES 
                ('temperature', '0.7', 'Response temperature/creativity (higher = more random, lower = more deterministic)'),
                ('frequency_penalty', '0.1', 'Discourages the model from repeating the same words/phrases'),
                ('presence_penalty', '0.1', 'Encourages the model to talk about new topics'),
                ('max_tokens', '4096', 'Maximum number of tokens to generate in a single response (up to 32k)')
            ON CONFLICT (setting_key) DO NOTHING
        """)

    except Exception as e:
        print(f"[DB] Migration warning: {e}")



# Default admin credentials - ALWAYS present in the application
DEFAULT_ADMIN_USERNAME = "ChatFocusAdmin"
DEFAULT_ADMIN_PASSWORD = "Ch@tF0cus_Adm!n#2026!"


def _ensure_default_admin():
    """
    Ensure the default admin account always exists.
    This account is built-in and cannot be deleted.
    Username: ChatFocusAdmin
    Password: Ch@tF0cus_Adm!n#2026!
    """
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # Check if default admin exists
            cursor.execute(
                'SELECT id, is_admin FROM users WHERE username = %s',
                (DEFAULT_ADMIN_USERNAME,)
            )
            existing = cursor.fetchone()

            if existing:
                # Ensure it's always an admin (in case someone tried to demote it)
                if not existing['is_admin']:
                    cursor.execute(
                        'UPDATE users SET is_admin = TRUE WHERE id = %s',
                        (existing['id'],)
                    )
                    conn.commit()
                    print(f"[DB] Restored admin status for default admin: {DEFAULT_ADMIN_USERNAME}")
                else:
                    print(f"[DB] Default admin already exists: {DEFAULT_ADMIN_USERNAME}")
            else:
                # Create the default admin
                password_hash = hash_password(DEFAULT_ADMIN_PASSWORD)
                cursor.execute('''
                    INSERT INTO users (username, password_hash, is_admin, last_login)
                    VALUES (%s, %s, TRUE, CURRENT_TIMESTAMP)
                ''', (DEFAULT_ADMIN_USERNAME, password_hash))
                conn.commit()
                print(f"[DB] Created default admin: {DEFAULT_ADMIN_USERNAME}")

    except Exception as e:
        print(f"[DB] Error ensuring default admin: {e}")


def _create_schema(cursor):
    """Create all required database tables."""
    # Enable required extensions
    cursor.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    cursor.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')

    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255),
            email VARCHAR(255),
            display_name VARCHAR(255),
            keycloak_id VARCHAR(255) UNIQUE,
            is_admin BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP WITH TIME ZONE,
            total_prompt_tokens INTEGER DEFAULT 0,
            total_completion_tokens INTEGER DEFAULT 0,
            total_tokens INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_keycloak_id ON users(keycloak_id)')

    # Registration tokens table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS registration_tokens (
            id SERIAL PRIMARY KEY,
            token VARCHAR(255) UNIQUE NOT NULL,
            created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            used_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            used_at TIMESTAMP WITH TIME ZONE
        )
    ''')

    # Conversations table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title VARCHAR(500) DEFAULT 'New Conversation',
            model VARCHAR(255),
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            is_temporary BOOLEAN DEFAULT FALSE
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_conversations_updated ON conversations(updated_at DESC)')

    # Messages table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY DEFAULT uuid_generate_v4()::TEXT,
            conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            role VARCHAR(50) NOT NULL,
            content TEXT NOT NULL,
            display_content TEXT,
            thinking TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            prompt_tokens INTEGER DEFAULT 0,
            completion_tokens INTEGER DEFAULT 0,
            total_tokens INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id)')

    # Files table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS files (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            conversation_id TEXT REFERENCES conversations(id) ON DELETE SET NULL,
            message_id TEXT,
            filename VARCHAR(500) NOT NULL,
            original_filename VARCHAR(500) NOT NULL,
            file_path TEXT NOT NULL,
            file_size BIGINT DEFAULT 0,
            file_type VARCHAR(100),
            mime_type VARCHAR(255),
            is_image BOOLEAN DEFAULT FALSE,
            image_description TEXT,
            file_hash VARCHAR(128),
            is_encrypted BOOLEAN DEFAULT FALSE,
            encryption_algorithm VARCHAR(50),
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_user ON files(user_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_conversation ON files(conversation_id)')

    # Message attachments table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS message_attachments (
            id SERIAL PRIMARY KEY,
            message_id TEXT NOT NULL,
            file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
            attachment_data TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # RAG Documents table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS rag_documents (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
            conversation_id TEXT REFERENCES conversations(id) ON DELETE SET NULL,
            filename VARCHAR(500) NOT NULL,
            content_length INTEGER DEFAULT 0,
            chunk_count INTEGER DEFAULT 0,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Shared conversations table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS shared_conversations (
            id SERIAL PRIMARY KEY,
            share_token VARCHAR(255) UNIQUE NOT NULL,
            conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP WITH TIME ZONE
        )
    ''')

    # Mini Verses table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mini_verses (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name VARCHAR(255) NOT NULL,
            description TEXT,
            domain VARCHAR(255) NOT NULL,
            system_prompt TEXT,
            icon VARCHAR(50) DEFAULT '🌐',
            color VARCHAR(50) DEFAULT '#10a37f',
            enable_web_search BOOLEAN DEFAULT FALSE,
            enable_agentic BOOLEAN DEFAULT FALSE,
            is_shared BOOLEAN DEFAULT FALSE,
            is_draft BOOLEAN DEFAULT FALSE,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Mini Verse Documents table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mini_verse_documents (
            id SERIAL PRIMARY KEY,
            mini_verse_id TEXT NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            doc_id TEXT NOT NULL,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            filename VARCHAR(500) NOT NULL,
            file_path TEXT,
            file_size BIGINT DEFAULT 0,
            content_length INTEGER DEFAULT 0,
            chunk_count INTEGER DEFAULT 0,
            has_images BOOLEAN DEFAULT FALSE,
            image_descriptions TEXT,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Mini Verse URLs table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mini_verse_urls (
            id SERIAL PRIMARY KEY,
            mini_verse_id TEXT NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            url TEXT NOT NULL,
            title VARCHAR(500),
            status VARCHAR(50) DEFAULT 'pending',
            content_length INTEGER DEFAULT 0,
            chunk_count INTEGER DEFAULT 0,
            error_message TEXT,
            last_fetched TIMESTAMP WITH TIME ZONE,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Mini Verse Conversations table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mini_verse_conversations (
            id TEXT PRIMARY KEY,
            mini_verse_id TEXT NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title VARCHAR(500) DEFAULT 'New Conversation',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Mini Verse Messages table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mini_verse_messages (
            id TEXT PRIMARY KEY,
            conversation_id TEXT NOT NULL REFERENCES mini_verse_conversations(id) ON DELETE CASCADE,
            role VARCHAR(50) NOT NULL,
            content TEXT NOT NULL,
            timestamp BIGINT NOT NULL,
            display_content TEXT,
            thinking TEXT,
            enhanced_prompt TEXT,
            prompt_tokens INTEGER DEFAULT 0,
            completion_tokens INTEGER DEFAULT 0,
            total_tokens INTEGER DEFAULT 0,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Mini Verse Favorites table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mini_verse_favorites (
            id SERIAL PRIMARY KEY,
            mini_verse_id TEXT NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(mini_verse_id, user_id)
        )
    ''')

    # Mini Verse Shared Conversations table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mini_verse_shared_conversations (
            id SERIAL PRIMARY KEY,
            share_token VARCHAR(255) UNIQUE NOT NULL,
            conversation_id TEXT NOT NULL REFERENCES mini_verse_conversations(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP WITH TIME ZONE
        )
    ''')

    # Mini Verse Granular User Shares table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mini_verse_user_shares (
            id SERIAL PRIMARY KEY,
            mini_verse_id TEXT NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(mini_verse_id, user_id)
        )
    ''')

    # Audit log table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS audit_log (
            id SERIAL PRIMARY KEY,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            action VARCHAR(100) NOT NULL,
            entity_type VARCHAR(100),
            entity_id VARCHAR(255),
            details JSONB,
            ip_address INET,
            user_agent TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # System Settings table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS system_settings (
            id SERIAL PRIMARY KEY,
            setting_key VARCHAR(255) UNIQUE NOT NULL,
            setting_value TEXT,
            description TEXT,
            updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # AD/LDAP Configuration table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ad_config (
            id SERIAL PRIMARY KEY,
            server_url VARCHAR(255) NOT NULL,
            server_port INTEGER DEFAULT 389,
            use_tls BOOLEAN DEFAULT FALSE,
            bind_dn VARCHAR(500) NOT NULL,
            bind_password_encrypted BYTEA NOT NULL,
            base_dn VARCHAR(500) NOT NULL,
            user_filter VARCHAR(500) NOT NULL,
            admin_usernames TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Insert default settings
    cursor.execute('''
        INSERT INTO system_settings (setting_key, setting_value, description)
        VALUES
            ('vision_model', 'qwen3-vl:32b', 'Vision model for chat image processing'),
            ('pdf_image_model', 'qwen3-vl:4b', 'Model for PDF image description generation')
        ON CONFLICT (setting_key) DO NOTHING
    ''')

    print("[DB] All tables created successfully")


class AuditLog:
    """Audit logging for compliance."""
    
    @staticmethod
    def log(user_id: int, action: str, entity_type: str = None, 
            entity_id: str = None, details: dict = None, 
            ip_address: str = None, user_agent: str = None):
        """Log an action for audit trail."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO audit_log (user_id, action, entity_type, entity_id, details, ip_address, user_agent)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                ''', (user_id, action, entity_type, entity_id, 
                      psycopg2.extras.Json(details) if details else None,
                      ip_address, user_agent))
        except Exception as e:
            print(f"[AUDIT] Failed to log: {e}")


class ADConfigDatabase:
    """Database operations for AD/LDAP configuration."""
    
    @staticmethod
    def get_config() -> Optional[Dict[str, Any]]:
        """Get the current AD configuration, if it exists."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            # We assume only one configuration row exists
            cursor.execute('SELECT * FROM ad_config ORDER BY id ASC LIMIT 1')
            config = cursor.fetchone()
            return dict(config) if config else None

    @staticmethod
    def save_config(
        server_url: str,
        server_port: int,
        use_tls: bool,
        bind_dn: str,
        bind_password_encrypted: bytes,
        base_dn: str,
        user_filter: str,
        admin_usernames: str = None
    ) -> Optional[Dict[str, Any]]:
        """Save or update AD configuration."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Check if config exists
            cursor.execute('SELECT id FROM ad_config ORDER BY id ASC LIMIT 1')
            existing = cursor.fetchone()
            
            if existing:
                # Update existing
                cursor.execute('''
                    UPDATE ad_config 
                    SET server_url = %s,
                        server_port = %s,
                        use_tls = %s,
                        bind_dn = %s,
                        bind_password_encrypted = %s,
                        base_dn = %s,
                        user_filter = %s,
                        admin_usernames = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING *
                ''', (server_url, server_port, use_tls, bind_dn, 
                      bind_password_encrypted, base_dn, user_filter, admin_usernames, existing['id']))
            else:
                # Insert new
                cursor.execute('''
                    INSERT INTO ad_config 
                    (server_url, server_port, use_tls, bind_dn, bind_password_encrypted, base_dn, user_filter, admin_usernames)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *
                ''', (server_url, server_port, use_tls, bind_dn, bind_password_encrypted, base_dn, user_filter, admin_usernames))
                
            config = cursor.fetchone()
            return dict(config) if config else None

    @staticmethod
    def delete_config() -> bool:
        """Delete all AD configurations."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM ad_config')
            return cursor.rowcount > 0


class UserDatabase:
    """Database operations for user management."""
    
    @staticmethod
    def get_or_create_ad_user(username: str, email: str = None, is_admin_from_keycloak: bool = False, display_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get or create a user based on AD username.
        Admin status is determined by Keycloak group membership (Admins group).
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # Check if user exists
            cursor.execute('SELECT * FROM users WHERE username = %s', (username,))
            user = cursor.fetchone()

            if user:
                # Update last login and sync admin status from Keycloak/AD
                # IMPORTANT: We only upgrade to admin status automatically, we NEVER demote
                # if the user was manually promoted via the UI.
                is_admin = bool(user['is_admin']) or is_admin_from_keycloak
                
                # Also update display_name if provided
                if display_name:
                    cursor.execute('''
                        UPDATE users SET last_login = CURRENT_TIMESTAMP, is_admin = %s, display_name = %s WHERE id = %s
                    ''', (is_admin, display_name, user['id']))
                else:
                    cursor.execute('''
                        UPDATE users SET last_login = CURRENT_TIMESTAMP, is_admin = %s WHERE id = %s
                    ''', (is_admin, user['id']))
                conn.commit()

                return {
                    'id': user['id'],
                    'username': user['username'],
                    'email': user['email'],
                    'display_name': display_name if display_name else user['display_name'],
                    'is_admin': is_admin
                }

            # Create new user - admin status from Keycloak group
            cursor.execute('''
                INSERT INTO users (username, email, display_name, is_admin, last_login)
                VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                RETURNING id, username, email, display_name, is_admin
            ''', (username, email, display_name, is_admin_from_keycloak))
            
            new_user = cursor.fetchone()
            conn.commit()
            
            print(f"[DB] Created new user: {username} (admin={is_admin_from_keycloak})")
            
            return {
                'id': new_user['id'],
                'username': new_user['username'],
                'email': new_user['email'],
                'display_name': new_user['display_name'],
                'is_admin': bool(new_user['is_admin'])
            }
    
    @staticmethod
    def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))
            user = cursor.fetchone()
            if user:
                user_dict = dict(user)
                # Ensure is_admin is boolean
                user_dict['is_admin'] = bool(user_dict['is_admin'])
                return user_dict
            return None

    @staticmethod
    def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
        """Get user by username."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM users WHERE username = %s', (username,))
            user = cursor.fetchone()
            if user:
                return {
                    'id': user['id'],
                    'username': user['username'],
                    'email': user['email'],
                    'display_name': user['display_name'],
                    'is_admin': bool(user['is_admin'])
                }
            return None

    @staticmethod
    def login_user(username: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Authenticate a user with username and password (for local accounts).
        Returns user dict if successful, None otherwise.
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()

            cursor.execute('''
                SELECT id, username, password_hash, email, display_name, is_admin
                FROM users WHERE username = %s AND password_hash IS NOT NULL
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
                WHERE id = %s
            ''', (user['id'],))

            conn.commit()

            return {
                'id': user['id'],
                'username': user['username'],
                'email': user['email'],
                'display_name': user['display_name'],
                'is_admin': bool(user['is_admin'])
            }

    @staticmethod
    def create_local_user(username: str, password: str, email: str = None, is_admin: bool = False) -> Optional[Dict[str, Any]]:
        """
        Create a local user with password authentication.
        Used for default Demo user and other local accounts.
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()

            password_hash = hash_password(password)

            try:
                cursor.execute('''
                    INSERT INTO users (username, password_hash, email, is_admin, last_login)
                    VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                    RETURNING id, username, email, is_admin
                ''', (username, password_hash, email, is_admin))

                new_user = cursor.fetchone()
                conn.commit()

                print(f"[DB] Created local user: {username} (admin={is_admin})")

                return {
                    'id': new_user['id'],
                    'username': new_user['username'],
                    'email': new_user['email'],
                    'is_admin': bool(new_user['is_admin'])
                }
            except psycopg2.IntegrityError:
                print(f"[DB] User {username} already exists")
                return None

    @staticmethod
    def get_all_users() -> List[Dict[str, Any]]:
        """Get all users with their information including token usage."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, username, email, display_name, is_admin, created_at, last_login,
                       COALESCE(total_prompt_tokens, 0) as total_prompt_tokens,
                       COALESCE(total_completion_tokens, 0) as total_completion_tokens,
                       COALESCE(total_tokens, 0) as total_tokens
                FROM users ORDER BY created_at DESC
            ''')
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def delete_user(user_id: int, admin_user_id: int) -> bool:
        """Delete a user (admin only, cannot delete self or default admin)."""
        if user_id == admin_user_id:
            return False
        with get_db_connection() as conn:
            cursor = conn.cursor()
            # Protect the default admin from deletion
            cursor.execute('SELECT username FROM users WHERE id = %s', (user_id,))
            user = cursor.fetchone()
            if user and user['username'] == DEFAULT_ADMIN_USERNAME:
                print(f"[DB] Cannot delete default admin: {DEFAULT_ADMIN_USERNAME}")
                return False
            cursor.execute('DELETE FROM users WHERE id = %s', (user_id,))
            return cursor.rowcount > 0

    @staticmethod
    def toggle_admin(user_id: int, admin_user_id: int) -> Optional[Dict[str, Any]]:
        """Toggle admin status of a user (cannot modify default admin)."""
        if user_id == admin_user_id:
            return None
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))
            user = cursor.fetchone()
            if not user:
                return None
            # Protect the default admin from being demoted
            if user['username'] == DEFAULT_ADMIN_USERNAME:
                print(f"[DB] Cannot modify admin status of default admin: {DEFAULT_ADMIN_USERNAME}")
                return None
            new_admin = not user['is_admin']
            cursor.execute('UPDATE users SET is_admin = %s WHERE id = %s', (new_admin, user_id))
            return {'id': user['id'], 'username': user['username'], 'is_admin': new_admin}

    @staticmethod
    def update_token_usage(user_id: int, prompt_tokens: int, completion_tokens: int) -> bool:
        """Update user's cumulative token usage."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE users SET
                    total_prompt_tokens = total_prompt_tokens + %s,
                    total_completion_tokens = total_completion_tokens + %s,
                    total_tokens = total_tokens + %s
                WHERE id = %s
            ''', (prompt_tokens, completion_tokens, prompt_tokens + completion_tokens, user_id))
            return cursor.rowcount > 0

    @staticmethod
    def get_user_token_usage(user_id: int) -> Optional[Dict[str, int]]:
        """Get a user's token usage statistics."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT total_prompt_tokens, total_completion_tokens, total_tokens
                FROM users WHERE id = %s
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
    def check_admin_exists() -> bool:
        """Check if any admin user exists."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) as count FROM users WHERE is_admin = TRUE')
            result = cursor.fetchone()
            return result['count'] > 0

    @staticmethod
    def create_admin_user(username: str, password: str) -> Optional[Dict[str, Any]]:
        """Create the first admin user (only if no admin exists)."""
        if UserDatabase.check_admin_exists():
            return None
        return UserDatabase.create_local_user(username, password, is_admin=True)

    @staticmethod
    def create_user(username: str, password: str) -> Optional[Dict[str, Any]]:
        """Create a new user - NO REGISTRATION TOKEN."""
        return UserDatabase.create_local_user(username, password, is_admin=False)

    @staticmethod
    def logout_user() -> bool:
        """Logout a user."""
        return True

    @staticmethod
    def reset_user_password(user_id: int, new_password: str) -> bool:
        """Reset a user's password (admin only)."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT id FROM users WHERE id = %s', (user_id,))
            if not cursor.fetchone():
                return False
            password_hash = hash_password(new_password)
            cursor.execute('UPDATE users SET password_hash = %s WHERE id = %s', (password_hash, user_id))
            return cursor.rowcount > 0

    @staticmethod
    def get_user_by_keycloak_id(keycloak_id: str) -> Optional[Dict[str, Any]]:
        """Get a user by their Keycloak ID (for OIDC authentication)."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, username, is_admin, email, keycloak_id
                FROM users WHERE keycloak_id = %s
            ''', (keycloak_id,))
            user = cursor.fetchone()
            if user:
                return {
                    'id': user['id'],
                    'username': user['username'],
                    'is_admin': bool(user['is_admin']),
                    'email': user['email'],
                    'keycloak_id': user['keycloak_id'],
                    'auth_token': HARDCODED_AUTH_TOKEN
                }
            return None

    @staticmethod
    def create_user_from_keycloak(keycloak_id: str, username: str, email: str = None) -> Optional[Dict[str, Any]]:
        """Create a new user from Keycloak OIDC authentication."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            placeholder_hash = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
            cursor.execute('SELECT COUNT(*) as count FROM users WHERE is_admin = TRUE')
            admin_count = cursor.fetchone()['count']
            is_admin = admin_count == 0
            try:
                cursor.execute('''
                    INSERT INTO users (username, password_hash, is_admin, keycloak_id, email)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id, username, is_admin, email, keycloak_id
                ''', (username, placeholder_hash, is_admin, keycloak_id, email))
                new_user = cursor.fetchone()
                print(f"[Keycloak] Created new user: {username} (ID: {new_user['id']}, Admin: {is_admin})")
                return {
                    'id': new_user['id'],
                    'username': new_user['username'],
                    'is_admin': bool(new_user['is_admin']),
                    'email': new_user['email'],
                    'keycloak_id': new_user['keycloak_id'],
                    'auth_token': HARDCODED_AUTH_TOKEN
                }
            except psycopg2.IntegrityError as e:
                print(f"[Keycloak] Failed to create user: {e}")
                conn.rollback()
                try:
                    modified_username = f"{username}_{keycloak_id[:8]}"
                    cursor.execute('''
                        INSERT INTO users (username, password_hash, is_admin, keycloak_id, email)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING id, username, is_admin, email, keycloak_id
                    ''', (modified_username, placeholder_hash, is_admin, keycloak_id, email))
                    new_user = cursor.fetchone()
                    return {
                        'id': new_user['id'],
                        'username': new_user['username'],
                        'is_admin': bool(new_user['is_admin']),
                        'email': new_user['email'],
                        'keycloak_id': new_user['keycloak_id'],
                        'auth_token': HARDCODED_AUTH_TOKEN
                    }
                except psycopg2.IntegrityError:
                    return None


def generate_registration_token() -> str:
    """Generate a registration token."""
    return secrets.token_urlsafe(16)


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
                    VALUES (%s, %s)
                ''', (token, created_by_user_id))
                return token
            except psycopg2.IntegrityError:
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
                    WHERE rt.is_active = TRUE AND rt.used_by IS NULL
                    ORDER BY rt.created_at DESC
                ''')
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def delete_token(token_id: int, user_id: int) -> bool:
        """Delete a registration token (admin only)."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT is_admin FROM users WHERE id = %s', (user_id,))
            user = cursor.fetchone()
            if not user or not user['is_admin']:
                return False
            cursor.execute('DELETE FROM registration_tokens WHERE id = %s AND used_by IS NULL', (token_id,))
            return cursor.rowcount > 0

    @staticmethod
    def validate_token(token: str) -> bool:
        """Check if a registration token is valid."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id FROM registration_tokens
                WHERE token = %s AND is_active = TRUE AND used_by IS NULL
            ''', (token,))
            return cursor.fetchone() is not None

    @staticmethod
    def use_token(token: str, user_id: int) -> bool:
        """Mark a registration token as used by a user."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE registration_tokens
                SET used_by = %s, used_at = CURRENT_TIMESTAMP, is_active = FALSE
                WHERE token = %s AND is_active = TRUE AND used_by IS NULL
            ''', (user_id, token))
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
                    INSERT INTO conversations (id, user_id, title)
                    VALUES (%s, %s, %s)
                ''', (conversation_id, user_id, encrypt_db_text(title)))
                return True
        except Exception as e:
            print(f"Error creating conversation: {e}")
            return False

    @staticmethod
    def get_user_conversations(user_id: int) -> List[Dict[str, Any]]:
        """Get all conversations for a user."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, title, created_at, updated_at
                FROM conversations
                WHERE user_id = %s
                ORDER BY updated_at DESC
            ''', (user_id,))
            rows = cursor.fetchall()
            conversations = []
            for row in rows:
                conv = dict(row)
                if conv.get('title'):
                    conv['title'] = decrypt_db_text(conv['title'])
                if conv.get('created_at'):
                    conv['createdAt'] = int(conv['created_at'].timestamp() * 1000)
                if conv.get('updated_at'):
                    conv['updatedAt'] = int(conv['updated_at'].timestamp() * 1000)
                conv.pop('created_at', None)
                conv.pop('updated_at', None)
                conversations.append(conv)
            return conversations

    @staticmethod
    def get_conversation(conversation_id: str, user_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific conversation with all its messages."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, title, created_at, updated_at
                FROM conversations WHERE id = %s AND user_id = %s
            ''', (conversation_id, user_id))
            conv_row = cursor.fetchone()
            if not conv_row:
                return None
            conversation = dict(conv_row)
            if conversation.get('title'):
                conversation['title'] = decrypt_db_text(conversation['title'])
            if conversation.get('created_at'):
                conversation['createdAt'] = int(conversation['created_at'].timestamp() * 1000)
            if conversation.get('updated_at'):
                conversation['updatedAt'] = int(conversation['updated_at'].timestamp() * 1000)
            conversation.pop('created_at', None)
            conversation.pop('updated_at', None)
            # Get messages
            cursor.execute('''
                SELECT id, role, content, created_at as timestamp, display_content, thinking
                FROM messages WHERE conversation_id = %s ORDER BY created_at ASC
            ''', (conversation_id,))
            messages = []
            for row in cursor.fetchall():
                msg = dict(row)
                if msg.get('content'):
                    msg['content'] = decrypt_db_text(msg['content'])
                if msg.get('thinking'):
                    msg['thinking'] = decrypt_db_text(msg['thinking'])
                if msg.get('timestamp'):
                    msg['timestamp'] = int(msg['timestamp'].timestamp() * 1000)
                # Convert display_content to displayContent for frontend
                display_content = msg.pop('display_content', None)
                if display_content is not None:
                    msg['displayContent'] = decrypt_db_text(display_content)
                messages.append(msg)

            # Get attachments for each message
            for message in messages:
                cursor.execute('''
                    SELECT f.id, f.filename, f.original_filename, f.file_size,
                           f.file_type, f.mime_type, f.is_image, f.file_path, ma.attachment_data
                    FROM message_attachments ma
                    JOIN files f ON ma.file_id = f.id
                    WHERE ma.message_id = %s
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
                            attachment = {
                                'filename': original_data.get('filename', att['original_filename']),
                                'text': original_data.get('text', ''),
                                'size': original_data.get('size', att['file_size']),
                                'type': original_data.get('type', att['file_type']),
                                'isImage': original_data.get('isImage', att['is_image']),
                                'mimeType': original_data.get('mimeType', att['mime_type']),
                                'fileId': att['id']
                            }
                            if 'imageData' in original_data:
                                attachment['imageData'] = original_data['imageData']
                            elif att['is_image'] and att.get('file_path'):
                                from file_storage import FileStorage
                                import base64
                                file_content = FileStorage.get_file(att['file_path'])
                                if file_content:
                                    attachment['imageData'] = base64.b64encode(file_content).decode('utf-8')
                            attachments.append(attachment)
                        except Exception as e:
                            print(f"Error parsing attachment data: {e}")
                            attachment = {
                                'filename': att['original_filename'],
                                'text': '',
                                'size': att['file_size'],
                                'type': att['file_type'],
                                'isImage': att['is_image'],
                                'mimeType': att['mime_type'],
                                'fileId': att['id']
                            }
                            if att['is_image'] and att.get('file_path'):
                                from file_storage import FileStorage
                                import base64
                                file_content = FileStorage.get_file(att['file_path'])
                                if file_content:
                                    attachment['imageData'] = base64.b64encode(file_content).decode('utf-8')
                            attachments.append(attachment)
                    else:
                        attachment = {
                            'filename': att['original_filename'],
                            'text': '',
                            'size': att['file_size'],
                            'type': att['file_type'],
                            'isImage': att['is_image'],
                            'mimeType': att['mime_type'],
                            'fileId': att['id']
                        }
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
                        UPDATE conversations SET title = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s AND user_id = %s
                    ''', (encrypt_db_text(title), conversation_id, user_id))
                else:
                    cursor.execute('''
                        UPDATE conversations SET updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s AND user_id = %s
                    ''', (conversation_id, user_id))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating conversation: {e}")
            return False

    @staticmethod
    def delete_conversation(conversation_id: str, user_id: int) -> bool:
        """Delete a conversation and all its messages."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM conversations WHERE id = %s AND user_id = %s',
                             (conversation_id, user_id))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting conversation: {e}")
            return False

    @staticmethod
    def save_message(conversation_id: str, message_id: str, role: str,
                     content: str, timestamp: int, display_content: str = None,
                     thinking: str = None, prompt_tokens: int = 0,
                     completion_tokens: int = 0, total_tokens: int = 0) -> bool:
        """Save a message to a conversation. Uses ON CONFLICT to handle duplicates."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                encrypted_content = encrypt_db_text(content)
                encrypted_display = encrypt_db_text(display_content)
                encrypted_thinking = encrypt_db_text(thinking)
                cursor.execute('''
                    INSERT INTO messages (id, conversation_id, role, content, display_content, thinking, 
                                        prompt_tokens, completion_tokens, total_tokens)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        content = EXCLUDED.content,
                        display_content = EXCLUDED.display_content,
                        thinking = EXCLUDED.thinking,
                        prompt_tokens = EXCLUDED.prompt_tokens,
                        completion_tokens = EXCLUDED.completion_tokens,
                        total_tokens = EXCLUDED.total_tokens
                ''', (message_id, conversation_id, role, encrypted_content, encrypted_display, encrypted_thinking,
                      prompt_tokens, completion_tokens, total_tokens))
                return True
        except Exception as e:
            print(f"Error saving message: {e}")
            return False


class FileDatabase:
    """Database operations for file management."""

    @staticmethod
    def save_file(user_id: int, filename: str, original_filename: str, file_path: str,
                  file_size: int, file_type: str, mime_type: str = None, is_image: bool = False,
                  conversation_id: str = None, message_id: str = None, image_description: str = None,
                  file_hash: str = None, is_encrypted: bool = False,
                  encryption_algorithm: str = None) -> Optional[int]:
        """Save file metadata to database."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO files (user_id, filename, original_filename, file_path, file_size, mime_type)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id
                ''', (user_id, filename, original_filename, file_path, file_size, mime_type))
                result = cursor.fetchone()
                return result['id'] if result else None
        except Exception as e:
            print(f"Error saving file: {e}")
            return None

    @staticmethod
    def get_user_files(user_id: int, conversation_id: str = None) -> List[Dict[str, Any]]:
        """Get all files for a user."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, filename, original_filename, file_path, file_size, mime_type, created_at
                FROM files WHERE user_id = %s ORDER BY created_at DESC
            ''', (user_id,))
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def get_file(file_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific file's metadata."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM files WHERE id = %s AND user_id = %s', (file_id, user_id))
            row = cursor.fetchone()
            return dict(row) if row else None

    @staticmethod
    def delete_file(file_id: int, user_id: int) -> Optional[str]:
        """Delete a file from database and return its file path."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT file_path FROM files WHERE id = %s AND user_id = %s', (file_id, user_id))
                row = cursor.fetchone()
                if not row:
                    return None
                file_path = row['file_path']
                cursor.execute('DELETE FROM files WHERE id = %s AND user_id = %s', (file_id, user_id))
                return file_path if cursor.rowcount > 0 else None
        except Exception as e:
            print(f"Error deleting file: {e}")
            return None

    @staticmethod
    def attach_file_to_message(message_id: str, file_id: int, attachment_data: str = None) -> bool:
        """Attach a file to a message."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO message_attachments (message_id, file_id, attachment_data)
                    VALUES (%s, %s, %s)
                ''', (message_id, file_id, attachment_data))
                return True
        except Exception as e:
            print(f"Error attaching file to message: {e}")
            return False

    @staticmethod
    def get_file_by_hash(user_id: int, file_hash: str) -> Optional[Dict[str, Any]]:
        """Check if a file with the same hash already exists for this user."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM files WHERE user_id = %s AND file_hash = %s LIMIT 1
            ''', (user_id, file_hash))
            row = cursor.fetchone()
            return dict(row) if row else None


class SharedConversationDatabase:
    """Database operations for sharing conversations."""

    @staticmethod
    def create_share(conversation_id: str, user_id: int, expires_in_days: int = None) -> Optional[str]:
        """Create a share link for a conversation."""
        share_token = secrets.token_urlsafe(32)
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if expires_in_days:
                    cursor.execute('''
                        INSERT INTO shared_conversations (share_token, conversation_id, user_id, expires_at)
                        VALUES (%s, %s, %s, CURRENT_TIMESTAMP + INTERVAL '%s days')
                    ''', (share_token, conversation_id, user_id, expires_in_days))
                else:
                    cursor.execute('''
                        INSERT INTO shared_conversations (share_token, conversation_id, user_id)
                        VALUES (%s, %s, %s)
                    ''', (share_token, conversation_id, user_id))
                return share_token
        except Exception as e:
            print(f"Error creating share: {e}")
            return None

    @staticmethod
    def get_shared_conversation(share_token: str) -> Optional[Dict[str, Any]]:
        """Get a shared conversation by its token. Returns the conversation with messages."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()

                # 1. Try regular shared conversations
                cursor.execute('''
                    SELECT sc.*, c.title, c.id as conversation_id, u.username, u.email
                    FROM shared_conversations sc
                    JOIN conversations c ON sc.conversation_id = c.id
                    JOIN users u ON sc.user_id = u.id
                    WHERE sc.share_token = %s AND sc.is_active = TRUE
                    AND (sc.expires_at IS NULL OR sc.expires_at > CURRENT_TIMESTAMP)
                ''', (share_token,))

                share = cursor.fetchone()
                
                if share:
                    share = dict(share)
                    # Get regular messages
                    cursor.execute('''
                        SELECT id, role, content, created_at as timestamp, display_content, thinking
                        FROM messages
                        WHERE conversation_id = %s
                        ORDER BY created_at ASC
                    ''', (share['conversation_id'],))

                    messages = []
                    for row in cursor.fetchall():
                        msg = dict(row)
                        if msg.get('content'):
                            msg['content'] = decrypt_db_text(msg['content'])
                        if msg.get('thinking'):
                            msg['thinking'] = decrypt_db_text(msg['thinking'])
                        # Only include displayContent if it has a value
                        display_content = msg.pop('display_content', None)
                        if display_content:
                            msg['displayContent'] = decrypt_db_text(display_content)
                        messages.append(msg)

                    return {
                        'id': share['conversation_id'],
                        'title': decrypt_db_text(share['title']),
                        'sharedBy': share.get('email') or share['username'],
                        'messages': messages,
                        'createdAt': str(share['created_at']) if share.get('created_at') else None,
                        'isMiniVerse': False
                    }

                # 2. Try Mini Verse shared conversations
                cursor.execute('''
                    SELECT msc.*, mc.title, mc.id as conversation_id, u.username, u.email, mc.mini_verse_id
                    FROM mini_verse_shared_conversations msc
                    JOIN mini_verse_conversations mc ON msc.conversation_id = mc.id
                    JOIN users u ON msc.user_id = u.id
                    WHERE msc.share_token = %s AND msc.is_active = TRUE
                    AND (msc.expires_at IS NULL OR msc.expires_at > CURRENT_TIMESTAMP)
                ''', (share_token,))
                
                share = cursor.fetchone()
                if share:
                    share = dict(share)
                    # Get Mini Verse messages
                    cursor.execute('''
                        SELECT id, role, content, timestamp, display_content, thinking
                        FROM mini_verse_messages
                        WHERE conversation_id = %s
                        ORDER BY timestamp ASC
                    ''', (share['conversation_id'],))
                    
                    messages = []
                    for row in cursor.fetchall():
                        msg = dict(row)
                        if msg.get('content'):
                            msg['content'] = decrypt_db_text(msg['content'])
                        if msg.get('thinking'):
                            msg['thinking'] = decrypt_db_text(msg['thinking'])
                        # Convert column names if needed (display_content -> displayContent)
                        dc = msg.pop('display_content', None)
                        if dc:
                            msg['displayContent'] = decrypt_db_text(dc)
                        messages.append(msg)
                    
                    # Get Mini Verse details for context
                    cursor.execute('SELECT name, icon, color FROM mini_verses WHERE id = %s', (share['mini_verse_id'],))
                    mv = cursor.fetchone()
                    
                    return {
                        'id': share['conversation_id'],
                        'title': decrypt_db_text(share['title']),
                        'sharedBy': share.get('email') or share['username'],
                        'messages': messages,
                        'createdAt': str(share['created_at']) if share.get('created_at') else None,
                        'isMiniVerse': True,
                        'miniVerse': dict(mv) if mv else None
                    }

                return None

        except Exception as e:
            print(f"Error getting shared conversation: {e}")
            import traceback
            traceback.print_exc()
            return None

    @staticmethod
    def revoke_share(share_token: str, user_id: int) -> bool:
        """Revoke a share link."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE shared_conversations SET is_active = FALSE
                    WHERE share_token = %s AND user_id = %s
                ''', (share_token, user_id))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error revoking share: {e}")
            return False

    @staticmethod
    def get_share_token(conversation_id: str, user_id: int) -> Optional[str]:
        """Get existing share token for a conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT share_token FROM shared_conversations
                    WHERE conversation_id = %s AND user_id = %s AND is_active = TRUE
                    AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)
                ''', (conversation_id, user_id))
                row = cursor.fetchone()
                return row['share_token'] if row else None
        except Exception as e:
            print(f"Error getting share token: {e}")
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
                    INSERT INTO rag_documents (id, user_id, file_id, conversation_id, filename, content_length, chunk_count)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        content_length = EXCLUDED.content_length,
                        chunk_count = EXCLUDED.chunk_count,
                        updated_at = CURRENT_TIMESTAMP
                ''', (doc_id, user_id, file_id, conversation_id, filename, content_length, chunk_count))
                return True
        except Exception as e:
            print(f"Error saving RAG document: {e}")
            return False

    @staticmethod
    def get_user_rag_documents(user_id: int) -> List[Dict[str, Any]]:
        """Get all RAG documents for a user."""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM rag_documents WHERE user_id = %s ORDER BY created_at DESC
            ''', (user_id,))
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def delete_rag_document(doc_id: str, user_id: int) -> bool:
        """Delete a RAG document."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM rag_documents WHERE id = %s AND user_id = %s', (doc_id, user_id))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting RAG document: {e}")
            return False

    @staticmethod
    def get_rag_document(doc_id: str, user_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific RAG document."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM rag_documents WHERE id = %s AND user_id = %s', (doc_id, user_id))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            print(f"Error getting RAG document: {e}")
            return None

    @staticmethod
    def get_conversation_rag_documents(conversation_id: str, user_id: int) -> List[Dict[str, Any]]:
        """Get all RAG documents for a specific conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM rag_documents
                    WHERE conversation_id = %s AND user_id = %s
                    ORDER BY created_at DESC
                ''', (conversation_id, user_id))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting conversation RAG documents: {e}")
            return []

    @staticmethod
    def is_document_indexed(doc_id: str, user_id: int) -> bool:
        """Check if a document is already indexed."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM rag_documents WHERE id = %s AND user_id = %s', (doc_id, user_id))
                return cursor.fetchone() is not None
        except Exception as e:
            print(f"Error checking if document indexed: {e}")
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
            print(f"[DEBUG] Creating Mini Verse: id={mini_verse_id}, user={user_id}, name={name}, is_draft={is_draft}")
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO mini_verses (id, user_id, name, description, domain, system_prompt,
                                            icon, color, enable_web_search, enable_agentic, is_shared, is_draft)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ''', (mini_verse_id, user_id, name, encrypt_db_text(description), domain, encrypt_db_text(system_prompt),
                      icon, color, enable_web_search, enable_agentic, is_shared, is_draft))
                print(f"[DEBUG] Mini Verse created successfully: {mini_verse_id}")
                return True
        except Exception as e:
            print(f"Error creating Mini Verse: {e}")
            return False

    @staticmethod
    def get_mini_verse(mini_verse_id: str, user_id: int = None) -> Optional[Dict]:
        """Get a Mini Verse by ID."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if user_id is not None:
                    # Accessible if:
                    # 1. User is the owner
                    # 2. Mini Verse is shared with ALL (is_shared = TRUE)
                    # 3. Mini Verse is shared with this specific user
                    cursor.execute('''
                        SELECT mv.* FROM mini_verses mv
                        LEFT JOIN mini_verse_user_shares mus ON mv.id = mus.mini_verse_id AND mus.user_id = %s
                        WHERE mv.id = %s AND (mv.user_id = %s OR mv.is_shared = TRUE OR mus.user_id IS NOT NULL)
                        AND mv.is_active = TRUE
                    ''', (user_id, mini_verse_id, user_id))
                else:
                    cursor.execute('SELECT * FROM mini_verses WHERE id = %s AND is_active = TRUE', (mini_verse_id,))
                row = cursor.fetchone()
                if row:
                    mv_dict = dict(row)
                    if mv_dict.get('system_prompt'):
                        mv_dict['system_prompt'] = decrypt_db_text(mv_dict['system_prompt'])
                    if mv_dict.get('description'):
                        mv_dict['description'] = decrypt_db_text(mv_dict['description'])
                    return mv_dict
                return None
        except Exception as e:
            print(f"Error getting Mini Verse: {e}")
            return None

    @staticmethod
    def get_user_mini_verses(user_id: int, include_shared: bool = True) -> List[Dict]:
        """Get all Mini Verses for a user."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if include_shared:
                    # Include owned, shared with all, and shared specifically with this user
                    cursor.execute('''
                        SELECT DISTINCT mv.*,
                                CASE WHEN mv.user_id = %s THEN TRUE ELSE FALSE END as is_owner,
                                u.username as owner_username, u.email as owner_email
                        FROM mini_verses mv
                        LEFT JOIN users u ON mv.user_id = u.id
                        LEFT JOIN mini_verse_user_shares mus ON mv.id = mus.mini_verse_id AND mus.user_id = %s
                        WHERE (mv.user_id = %s OR mv.is_shared = TRUE OR mus.user_id IS NOT NULL)
                        AND mv.is_active = TRUE
                        ORDER BY is_owner DESC, mv.updated_at DESC
                    ''', (user_id, user_id, user_id))
                else:
                    cursor.execute('''
                        SELECT mv.*, TRUE as is_owner, u.username as owner_username, u.email as owner_email
                        FROM mini_verses mv
                        LEFT JOIN users u ON mv.user_id = u.id
                        WHERE mv.user_id = %s AND mv.is_active = TRUE
                        ORDER BY mv.updated_at DESC
                    ''', (user_id,))
                results = []
                for row in cursor.fetchall():
                    mv_dict = dict(row)
                    if mv_dict.get('system_prompt'):
                        mv_dict['system_prompt'] = decrypt_db_text(mv_dict['system_prompt'])
                    if mv_dict.get('description'):
                        mv_dict['description'] = decrypt_db_text(mv_dict['description'])
                    results.append(mv_dict)
                return results
        except Exception as e:
            print(f"Error getting user Mini Verses: {e}")
            return []

    @staticmethod
    def update_mini_verse(mini_verse_id: str, user_id: int, **kwargs) -> bool:
        """Update a Mini Verse."""
        allowed = ['name', 'description', 'domain', 'system_prompt', 'icon', 'color',
                   'enable_web_search', 'enable_agentic', 'is_shared', 'is_draft']
        updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if not updates:
            return True
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if 'system_prompt' in updates:
                    updates['system_prompt'] = encrypt_db_text(updates['system_prompt'])
                if 'description' in updates:
                    updates['description'] = encrypt_db_text(updates['description'])
                set_clause = ', '.join([f"{k} = %s" for k in updates.keys()])
                values = list(updates.values()) + [mini_verse_id, user_id]
                cursor.execute(f'''
                    UPDATE mini_verses SET {set_clause}, updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s AND user_id = %s
                ''', values)
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating Mini Verse: {e}")
            return False

    @staticmethod
    def delete_mini_verse(mini_verse_id: str, user_id: int) -> bool:
        """Soft delete a Mini Verse and all associated data (documents, URLs, conversations)."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()

                print(f"[DEBUG] Deleting Mini Verse: {mini_verse_id} for user: {user_id}")

                # Soft delete the Mini Verse itself
                cursor.execute('''
                    UPDATE mini_verses SET is_active = FALSE, updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s AND user_id = %s
                ''', (mini_verse_id, user_id))

                print(f"[DEBUG] Mini Verse soft-delete affected rows: {cursor.rowcount}")

                if cursor.rowcount == 0:
                    return False

                # Cascade soft delete to all associated documents
                cursor.execute('''
                    UPDATE mini_verse_documents SET is_active = FALSE
                    WHERE mini_verse_id = %s
                ''', (mini_verse_id,))
                print(f"[DEBUG] Documents soft-delete affected rows: {cursor.rowcount}")

                # Cascade soft delete to all associated URLs
                cursor.execute('''
                    UPDATE mini_verse_urls SET is_active = FALSE
                    WHERE mini_verse_id = %s
                ''', (mini_verse_id,))
                print(f"[DEBUG] URLs soft-delete affected rows: {cursor.rowcount}")

                # Delete all conversations and messages for this Mini Verse
                cursor.execute('''
                    DELETE FROM mini_verse_messages
                    WHERE conversation_id IN (
                        SELECT id FROM mini_verse_conversations WHERE mini_verse_id = %s
                    )
                ''', (mini_verse_id,))

                cursor.execute('''
                    DELETE FROM mini_verse_shared_conversations
                    WHERE conversation_id IN (
                        SELECT id FROM mini_verse_conversations WHERE mini_verse_id = %s
                    )
                ''', (mini_verse_id,))

                cursor.execute('''
                    DELETE FROM mini_verse_conversations WHERE mini_verse_id = %s
                ''', (mini_verse_id,))

                print(f"[DEBUG] Mini Verse deletion complete: {mini_verse_id}")
                return True
        except Exception as e:
            print(f"Error deleting Mini Verse: {e}")
            return False

    @staticmethod
    def update_mini_verse_shares(mini_verse_id: str, owner_id: int, user_ids: List[int]) -> bool:
        """Update the list of users a Mini Verse is explicitly shared with."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                # Verify ownership
                cursor.execute('SELECT id FROM mini_verses WHERE id = %s AND user_id = %s', (mini_verse_id, owner_id))
                if not cursor.fetchone():
                    return False
                
                # Remove all existing shares
                cursor.execute('DELETE FROM mini_verse_user_shares WHERE mini_verse_id = %s', (mini_verse_id,))
                
                # Add new shares
                if user_ids:
                    # filter out the owner themselves - redundant but safe
                    user_ids = [uid for uid in user_ids if uid != owner_id]
                    for uid in user_ids:
                        cursor.execute('''
                            INSERT INTO mini_verse_user_shares (mini_verse_id, user_id)
                            VALUES (%s, %s)
                            ON CONFLICT DO NOTHING
                        ''', (mini_verse_id, uid))
                
                return True
        except Exception as e:
            print(f"Error updating Mini Verse shares: {e}")
            return False

    @staticmethod
    def get_mini_verse_shared_users(mini_verse_id: str, owner_id: int) -> List[Dict]:
        """Get the list of users a Mini Verse is explicitly shared with."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                # Verify ownership
                cursor.execute('SELECT id FROM mini_verses WHERE id = %s AND user_id = %s', (mini_verse_id, owner_id))
                if not cursor.fetchone():
                    return []
                
                cursor.execute('''
                    SELECT u.id, u.username, u.email
                    FROM users u
                    JOIN mini_verse_user_shares mus ON u.id = mus.user_id
                    WHERE mus.mini_verse_id = %s
                ''', (mini_verse_id,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting Mini Verse shared users: {e}")
            return []

    @staticmethod
    def get_shared_mini_verses() -> List[Dict]:
        """Get all shared Mini Verses."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT mv.*, u.username as owner_username, u.email as owner_email
                    FROM mini_verses mv
                    JOIN users u ON mv.user_id = u.id
                    WHERE mv.is_shared = TRUE AND mv.is_active = TRUE
                    ORDER BY mv.updated_at DESC
                ''')
                results = []
                for row in cursor.fetchall():
                    mv_dict = dict(row)
                    if mv_dict.get('system_prompt'):
                        mv_dict['system_prompt'] = decrypt_db_text(mv_dict['system_prompt'])
                    if mv_dict.get('description'):
                        mv_dict['description'] = decrypt_db_text(mv_dict['description'])
                    results.append(mv_dict)
                return results
        except Exception as e:
            print(f"Error getting shared Mini Verses: {e}")
            return []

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
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ''', (mini_verse_id, doc_id, user_id, filename, file_path, file_size, content_length, chunk_count, has_images, image_descriptions))
                return True
        except Exception as e:
            print(f"Error adding document to Mini Verse: {e}")
            return False

    @staticmethod
    def get_mini_verse_documents(mini_verse_id: str, user_id: int) -> List[Dict]:
        """Get all documents in a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM mini_verse_documents
                    WHERE mini_verse_id = %s AND user_id = %s AND is_active = TRUE
                    ORDER BY created_at DESC
                ''', (mini_verse_id, user_id))
                docs = [dict(row) for row in cursor.fetchall()]
                print(f"[DEBUG] get_mini_verse_documents(mv={mini_verse_id}, user={user_id}): found {len(docs)} docs")
                return docs
        except Exception as e:
            print(f"Error getting Mini Verse documents: {e}")
            return []

    @staticmethod
    def delete_document(doc_id: str, mini_verse_id: str, user_id: int) -> bool:
        """Soft delete a document from a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE mini_verse_documents SET is_active = FALSE
                    WHERE doc_id = %s AND mini_verse_id = %s AND user_id = %s
                ''', (doc_id, mini_verse_id, user_id))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting document from Mini Verse: {e}")
            return False

    @staticmethod
    def create_conversation(conversation_id: str, mini_verse_id: str, user_id: int, title: str) -> bool:
        """Create a conversation in a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO mini_verse_conversations (id, mini_verse_id, user_id, title)
                    VALUES (%s, %s, %s, %s)
                ''', (conversation_id, mini_verse_id, user_id, encrypt_db_text(title)))
                return True
        except Exception as e:
            print(f"Error creating Mini Verse conversation: {e}")
            return False

    @staticmethod
    def get_conversation(conversation_id: str, user_id: int = None) -> Optional[Dict]:
        """Get a Mini Verse conversation by ID."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if user_id:
                    cursor.execute('SELECT * FROM mini_verse_conversations WHERE id = %s AND user_id = %s', (conversation_id, user_id))
                else:
                    cursor.execute('SELECT * FROM mini_verse_conversations WHERE id = %s', (conversation_id,))
                row = cursor.fetchone()
                if row:
                    conv_dict = dict(row)
                    if conv_dict.get('title'):
                        conv_dict['title'] = decrypt_db_text(conv_dict['title'])
                    return conv_dict
                return None
        except Exception as e:
            print(f"Error getting Mini Verse conversation: {e}")
            return None

    @staticmethod
    def get_mini_verse_conversations(mini_verse_id: str, user_id: int) -> List[Dict]:
        """Get all conversations in a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM mini_verse_conversations
                    WHERE mini_verse_id = %s AND user_id = %s
                    ORDER BY updated_at DESC
                ''', (mini_verse_id, user_id))
                conversations = []
                for row in cursor.fetchall():
                    conv = dict(row)
                    if conv.get('title'):
                        conv['title'] = decrypt_db_text(conv['title'])
                    if conv.get('created_at'):
                        conv['createdAt'] = int(conv['created_at'].timestamp() * 1000)
                    if conv.get('updated_at'):
                        conv['updatedAt'] = int(conv['updated_at'].timestamp() * 1000)
                    conversations.append(conv)
                return conversations
        except Exception as e:
            print(f"Error getting Mini Verse conversations: {e}")
            return []

    @staticmethod
    def save_message(conversation_id: str, message_id: str, role: str, content: str,
                     timestamp: int, display_content: str = None, thinking: str = None,
                     enhanced_prompt: str = None, prompt_tokens: int = 0,
                     completion_tokens: int = 0, total_tokens: int = 0) -> bool:
        """Save a message to a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                encrypted_content = encrypt_db_text(content)
                encrypted_display = encrypt_db_text(display_content)
                encrypted_thinking = encrypt_db_text(thinking)
                encrypted_enhanced = encrypt_db_text(enhanced_prompt)
                cursor.execute('''
                    INSERT INTO mini_verse_messages
                    (id, conversation_id, role, content, timestamp, display_content, thinking, enhanced_prompt,
                     prompt_tokens, completion_tokens, total_tokens)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        content = EXCLUDED.content,
                        display_content = EXCLUDED.display_content,
                        thinking = EXCLUDED.thinking,
                        enhanced_prompt = EXCLUDED.enhanced_prompt,
                        prompt_tokens = EXCLUDED.prompt_tokens,
                        completion_tokens = EXCLUDED.completion_tokens,
                        total_tokens = EXCLUDED.total_tokens
                ''', (message_id, conversation_id, role, encrypted_content, timestamp, encrypted_display, encrypted_thinking,
                      encrypted_enhanced, prompt_tokens, completion_tokens, total_tokens))
                cursor.execute('''
                    UPDATE mini_verse_conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = %s
                ''', (conversation_id,))
                return True
        except Exception as e:
            print(f"Error saving Mini Verse message: {e}")
            return False

    @staticmethod
    def get_conversation_messages(conversation_id: str) -> List[Dict]:
        """Get all messages in a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM mini_verse_messages WHERE conversation_id = %s ORDER BY timestamp ASC
                ''', (conversation_id,))
                results = []
                for row in cursor.fetchall():
                    msg = dict(row)
                    if msg.get('content'):
                        msg['content'] = decrypt_db_text(msg['content'])
                    if msg.get('display_content'):
                        msg['display_content'] = decrypt_db_text(msg['display_content'])
                    if msg.get('thinking'):
                        msg['thinking'] = decrypt_db_text(msg['thinking'])
                    if msg.get('enhanced_prompt'):
                        msg['enhanced_prompt'] = decrypt_db_text(msg['enhanced_prompt'])
                    results.append(msg)
                return results
        except Exception as e:
            print(f"Error getting Mini Verse messages: {e}")
            return []

    @staticmethod
    def delete_conversation(conversation_id: str, user_id: int) -> bool:
        """Delete a Mini Verse conversation and all its messages."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM mini_verse_messages WHERE conversation_id = %s', (conversation_id,))
                cursor.execute('DELETE FROM mini_verse_shared_conversations WHERE conversation_id = %s', (conversation_id,))
                cursor.execute('DELETE FROM mini_verse_conversations WHERE id = %s AND user_id = %s', (conversation_id, user_id))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting Mini Verse conversation: {e}")
            return False

    @staticmethod
    def share_conversation(conversation_id: str, user_id: int) -> Optional[str]:
        """Create a share link for a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM mini_verse_conversations WHERE id = %s AND user_id = %s', (conversation_id, user_id))
                if not cursor.fetchone():
                    return None
                cursor.execute('''
                    SELECT share_token FROM mini_verse_shared_conversations
                    WHERE conversation_id = %s AND user_id = %s AND is_active = TRUE
                ''', (conversation_id, user_id))
                existing = cursor.fetchone()
                if existing:
                    return existing['share_token']
                share_token = secrets.token_urlsafe(16)
                cursor.execute('''
                    INSERT INTO mini_verse_shared_conversations (share_token, conversation_id, user_id)
                    VALUES (%s, %s, %s)
                ''', (share_token, conversation_id, user_id))
                return share_token
        except Exception as e:
            print(f"Error sharing Mini Verse conversation: {e}")
            return None

    @staticmethod
    def revoke_conversation_share(conversation_id: str, user_id: int) -> bool:
        """Revoke sharing for a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE mini_verse_shared_conversations SET is_active = FALSE
                    WHERE conversation_id = %s AND user_id = %s
                ''', (conversation_id, user_id))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error revoking Mini Verse conversation share: {e}")
            return False

    @staticmethod
    def get_conversation_share_info(conversation_id: str, user_id: int) -> Optional[Dict]:
        """Get share info for a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT share_token, created_at FROM mini_verse_shared_conversations
                    WHERE conversation_id = %s AND user_id = %s AND is_active = TRUE
                ''', (conversation_id, user_id))
                row = cursor.fetchone()
                if row:
                    return {'share_token': row['share_token'], 'created_at': row['created_at']}
                return None
        except Exception as e:
            print(f"Error getting Mini Verse conversation share info: {e}")
            return None

    @staticmethod
    def update_conversation(conversation_id: str, user_id: int, title: str) -> bool:
        """Update a Mini Verse conversation's title."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE mini_verse_conversations
                    SET title = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s AND user_id = %s
                ''', (title, conversation_id, user_id))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating Mini Verse conversation: {e}")
            return False

    @staticmethod
    def add_url(mini_verse_id: str, user_id: int, url: str, title: str = None) -> Optional[int]:
        """Add a URL to a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO mini_verse_urls (mini_verse_id, user_id, url, title, status)
                    VALUES (%s, %s, %s, %s, 'pending')
                    RETURNING id
                ''', (mini_verse_id, user_id, url, title))
                result = cursor.fetchone()
                return result['id'] if result else None
        except Exception as e:
            print(f"Error adding URL to Mini Verse: {e}")
            return None

    @staticmethod
    def get_mini_verse_urls(mini_verse_id: str, user_id: int) -> List[Dict]:
        """Get all URLs in a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM mini_verse_urls
                    WHERE mini_verse_id = %s AND user_id = %s AND is_active = TRUE
                    ORDER BY created_at DESC
                ''', (mini_verse_id, user_id))
                urls = [dict(row) for row in cursor.fetchall()]
                print(f"[DEBUG] get_mini_verse_urls(mv={mini_verse_id}, user={user_id}): found {len(urls)} urls")
                return urls
        except Exception as e:
            print(f"Error getting Mini Verse URLs: {e}")
            return []

    @staticmethod
    def update_url_status(url_id: int, status: str, title: str = None,
                          content_length: int = None, chunk_count: int = None,
                          error_message: str = None) -> bool:
        """Update a URL's indexing status."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                updates = ['status = %s', 'last_fetched = CURRENT_TIMESTAMP']
                values = [status]
                if title is not None:
                    updates.append('title = %s')
                    values.append(title)
                if content_length is not None:
                    updates.append('content_length = %s')
                    values.append(content_length)
                if chunk_count is not None:
                    updates.append('chunk_count = %s')
                    values.append(chunk_count)
                if error_message is not None:
                    updates.append('error_message = %s')
                    values.append(error_message)
                values.append(url_id)
                cursor.execute(f'''
                    UPDATE mini_verse_urls SET {', '.join(updates)} WHERE id = %s
                ''', values)
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating URL status: {e}")
            return False

    @staticmethod
    def delete_url(url_id: int, mini_verse_id: str, user_id: int) -> bool:
        """Soft delete a URL from a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE mini_verse_urls SET is_active = FALSE
                    WHERE id = %s AND mini_verse_id = %s AND user_id = %s
                ''', (url_id, mini_verse_id, user_id))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting URL from Mini Verse: {e}")
            return False

    @staticmethod
    def get_url_by_id(url_id: int) -> Optional[Dict]:
        """Get a URL by its ID."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM mini_verse_urls WHERE id = %s AND is_active = TRUE', (url_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            print(f"Error getting URL: {e}")
            return None

    @staticmethod
    def toggle_favorite(mini_verse_id: str, user_id: int) -> bool:
        """Toggle favorite status for a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT id FROM mini_verse_favorites WHERE mini_verse_id = %s AND user_id = %s
                ''', (mini_verse_id, user_id))
                existing = cursor.fetchone()
                if existing:
                    cursor.execute('DELETE FROM mini_verse_favorites WHERE mini_verse_id = %s AND user_id = %s',
                                 (mini_verse_id, user_id))
                    return False
                else:
                    cursor.execute('INSERT INTO mini_verse_favorites (mini_verse_id, user_id) VALUES (%s, %s)',
                                 (mini_verse_id, user_id))
                    return True
        except Exception as e:
            print(f"Error toggling Mini Verse favorite: {e}")
            return False

    @staticmethod
    def is_favorited(mini_verse_id: str, user_id: int) -> bool:
        """Check if a Mini Verse is favorited by a user."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM mini_verse_favorites WHERE mini_verse_id = %s AND user_id = %s',
                             (mini_verse_id, user_id))
                return cursor.fetchone() is not None
        except Exception as e:
            print(f"Error checking Mini Verse favorite: {e}")
            return False

    @staticmethod
    def get_user_favorites(user_id: int) -> List[str]:
        """Get list of Mini Verse IDs that user has favorited."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT mini_verse_id FROM mini_verse_favorites WHERE user_id = %s', (user_id,))
                return [row['mini_verse_id'] for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting user favorites: {e}")
            return []


class SystemSettingsDatabase:
    """Database operations for system settings management."""

    @staticmethod
    def get_setting(setting_key: str) -> Optional[str]:
        """Get a system setting value by key."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT setting_value FROM system_settings WHERE setting_key = %s', (setting_key,))
                row = cursor.fetchone()
                return row['setting_value'] if row else None
        except Exception as e:
            print(f"Error getting system setting: {e}")
            return None

    @staticmethod
    def get_all_settings() -> Dict[str, Any]:
        """Get all system settings as a dictionary."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT setting_key, setting_value, description, updated_at FROM system_settings')
                rows = cursor.fetchall()
                return {
                    row['setting_key']: {
                        'value': row['setting_value'],
                        'description': row['description'],
                        'updated_at': row['updated_at'].isoformat() if row['updated_at'] else None
                    }
                    for row in rows
                }
        except Exception as e:
            print(f"Error getting all system settings: {e}")
            return {}

    @staticmethod
    def update_setting(setting_key: str, setting_value: str, updated_by_user_id: int = None,
                       description: str = None) -> bool:
        """Update or create a system setting."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                    VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (setting_key) DO UPDATE SET
                        setting_value = EXCLUDED.setting_value,
                        description = COALESCE(EXCLUDED.description, system_settings.description),
                        updated_by = EXCLUDED.updated_by,
                        updated_at = CURRENT_TIMESTAMP
                ''', (setting_key, setting_value, description, updated_by_user_id))
                return True
        except Exception as e:
            print(f"Error updating system setting: {e}")
            return False

    @staticmethod
    def get_vision_settings() -> Dict[str, str]:
        """Get vision model and server settings.

        Now using LLMVerse (llama-cpp) for vision - same endpoint as inference.
        Priority: LLMVERSE env vars > OLLAMA_VISION env vars > Database > Default
        """
        import os
        # Prefer LLMVerse env vars (primary backend)
        llmverse_url = os.getenv("LLMVERSE_BASE_URL", "http://10.5.13.4:10103")
        llmverse_key = os.getenv("LLMVERSE_API_KEY", "")
        llmverse_vision_model = os.getenv("LLMVERSE_VISION_MODEL", "qwen3.6-35b")
        llmverse_pdf_model = os.getenv("LLMVERSE_PDF_IMAGE_MODEL", "qwen3.6-35b")

        settings = {
            'vision_base_url': os.getenv("LLMVERSE_VISION_BASE_URL", llmverse_url),
            'vision_api_key': os.getenv("LLMVERSE_VISION_API_KEY", llmverse_key),
            'vision_model': os.getenv("LLMVERSE_VISION_MODEL", llmverse_vision_model),
            'pdf_image_model': os.getenv("LLMVERSE_PDF_IMAGE_MODEL", llmverse_pdf_model)
        }

        # Merge with database settings (only if not already set by env var)
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT setting_key, setting_value FROM system_settings
                    WHERE setting_key IN ('vision_base_url', 'vision_api_key', 'vision_model', 'pdf_image_model')
                ''')
                for row in cursor.fetchall():
                    key = row['setting_key']
                    env_key = f"OLLAMA_{key.upper()}" if key != 'pdf_image_model' else "LLMVERSE_PDF_IMAGE_MODEL"
                    # Only override with DB value if no env var is set
                    if not os.getenv(env_key) and not os.getenv("LLMVERSE_BASE_URL"):
                        settings[key] = row['setting_value']
        except Exception as e:
            print(f"Error getting vision settings from DB: {e}")
        return settings

    @staticmethod
    def update_vision_settings(vision_base_url: str = None, vision_api_key: str = None,
                               vision_model: str = None, pdf_image_model: str = None,
                               updated_by_user_id: int = None) -> bool:
        """Update vision model and server settings."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if vision_base_url is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES ('vision_base_url', %s, 'Ollama server URL for vision models', %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', (vision_base_url, updated_by_user_id))
                if vision_api_key is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES ('vision_api_key', %s, 'API key for vision Ollama server', %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', (vision_api_key, updated_by_user_id))
                if vision_model is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES ('vision_model', %s, 'Vision model for chat image processing', %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', (vision_model, updated_by_user_id))
                if pdf_image_model is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES ('pdf_image_model', %s, 'Model for PDF image description generation', %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', (pdf_image_model, updated_by_user_id))
                return True
        except Exception as e:
            print(f"Error updating vision settings: {e}")
            return False

    @staticmethod
    def get_llm_settings() -> Dict[str, Any]:
        """Get global LLM settings (Ollama - fixed model, only temperature configurable)."""
        # Default settings - Ollama with fixed qwen3.5:35b model
        defaults = {
            'temperature': '0.7',
            'frequency_penalty': '0.1',
            'presence_penalty': '0.1',
            'max_tokens': '4096'
        }
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT setting_key, setting_value FROM system_settings
                    WHERE setting_key IN ('temperature', 'frequency_penalty', 'presence_penalty', 'max_tokens')
                ''')
                for row in cursor.fetchall():
                    defaults[row['setting_key']] = row['setting_value']
        except Exception as e:
            print(f"Error getting LLM settings: {e}")
        return defaults

    @staticmethod
    def update_llm_settings(temperature: float = None, frequency_penalty: float = None, 
                             presence_penalty: float = None, max_tokens: int = None,
                             updated_by_user_id: int = None) -> bool:
        """Update global LLM settings (admin only)."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if temperature is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            description = EXCLUDED.description,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', ('temperature', str(temperature), 'Response temperature/creativity', updated_by_user_id))
                
                if frequency_penalty is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            description = EXCLUDED.description,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', ('frequency_penalty', str(frequency_penalty), 'Discourages word repetition', updated_by_user_id))

                if presence_penalty is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            description = EXCLUDED.description,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', ('presence_penalty', str(presence_penalty), 'Encourages new topics', updated_by_user_id))

                if max_tokens is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            description = EXCLUDED.description,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', ('max_tokens', str(max_tokens), 'Maximum generation tokens', updated_by_user_id))
                return True
        except Exception as e:
            print(f"Error updating LLM settings: {e}")
            return False

    @staticmethod
    def get_embedding_settings() -> Dict[str, Any]:
        """Get embedding configuration settings.

        Now using LLMVerse (llama-cpp) for embeddings.
        Priority: LLMVERSE env vars > OLLAMA env vars > Database > Default
        """
        import os
        # Prefer LLMVerse env vars (primary backend)
        llmverse_url = os.getenv("LLMVERSE_BASE_URL", "http://10.5.13.4:10103")
        llmverse_model = os.getenv("LLMVERSE_EMBEDDING_MODEL", "qwen3-embedding")

        defaults = {
            'embedding_base_url': os.getenv("LLMVERSE_BASE_URL", llmverse_url),
            'embedding_model': os.getenv("LLMVERSE_EMBEDDING_MODEL", llmverse_model),
            'embedding_dimension': os.getenv("LLMVERSE_EMBEDDING_DIMENSION", "4096")
        }

        # Merge with database settings (only if no LLMVerse env var is set)
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT setting_key, setting_value FROM system_settings
                    WHERE setting_key IN ('embedding_base_url', 'embedding_model', 'embedding_dimension')
                ''')
                for row in cursor.fetchall():
                    key = row['setting_key']
                    env_map = {
                        'embedding_base_url': 'LLMVERSE_BASE_URL',
                        'embedding_model': 'LLMVERSE_EMBEDDING_MODEL',
                        'embedding_dimension': 'LLMVERSE_EMBEDDING_DIMENSION'
                    }
                    env_key = env_map.get(key)
                    # Only use DB value if neither LLMVerse nor OLLAMA env vars are set
                    if env_key and not os.getenv(env_key) and not os.getenv("LLMVERSE_BASE_URL"):
                        defaults[key] = row['setting_value']
        except Exception as e:
            print(f"Error getting embedding settings from DB: {e}")
        return defaults

    @staticmethod
    def update_embedding_settings(embedding_base_url: str = None, embedding_model: str = None,
                                  embedding_dimension: int = None, updated_by_user_id: int = None) -> bool:
        """Update embedding configuration settings (admin only)."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                if embedding_base_url is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            description = EXCLUDED.description,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', ('embedding_base_url', embedding_base_url, 'Ollama base URL for embeddings', updated_by_user_id))
                if embedding_model is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            description = EXCLUDED.description,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', ('embedding_model', embedding_model, 'Ollama embedding model name', updated_by_user_id))
                if embedding_dimension is not None:
                    cursor.execute('''
                        INSERT INTO system_settings (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                        ON CONFLICT (setting_key) DO UPDATE SET
                            setting_value = EXCLUDED.setting_value,
                            description = EXCLUDED.description,
                            updated_by = EXCLUDED.updated_by,
                            updated_at = CURRENT_TIMESTAMP
                    ''', ('embedding_dimension', str(embedding_dimension), 'Embedding vector dimension', updated_by_user_id))
                return True
        except Exception as e:
            print(f"Error updating embedding settings: {e}")
            return False

