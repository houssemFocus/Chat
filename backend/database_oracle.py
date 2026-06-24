"""
Oracle Database module for ChatApp.
Production-ready with connection pooling and audit logging.
Uses AD username as primary identifier.
Supports both AD authentication and local password-based authentication.
"""

import os
import json
import time
import uuid
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from contextlib import contextmanager
import oracledb
from dotenv import load_dotenv

# CRITICAL: Return CLOB/BLOB columns as plain Python str/bytes instead of LOB objects.
# Without this, Oracle thin driver returns LOB locators which cause ORA-00932
# ("inconsistent datatypes: expected - got CLOB") when those values are later
# used as bind parameters or compared in WHERE clauses.
oracledb.defaults.fetch_lobs = False

# Load environment variables from .env if it exists
load_dotenv()


# =============================================================================
# EMOJI / UNICODE FIX — Application-Layer Encoding
# =============================================================================
# Problem: Oracle's database character set (often WE8MSWIN1252) cannot store
# supplementary Unicode characters (U+10000+) like emojis. They get silently
# replaced with '?' or '¿' when stored in CLOB/VARCHAR2 columns.
#
# Previous attempts (NCLOB columns, NVARCHAR binds, NLS_LANG) did NOT work
# because:
#   1. ALTER TABLE MODIFY CLOB → NCLOB fails (ORA-22858) on existing tables
#   2. python-oracledb thin mode ignores NLS_LANG
#   3. Even NVARCHAR binds get converted to DB charset for CLOB columns
#
# SOLUTION: Encode supplementary Unicode chars to {{U+XXXXX}} ASCII-safe
# format BEFORE saving, decode AFTER reading. This is done transparently
# inside the OracleDictCursorWrapper so ALL database operations are covered.
# =============================================================================

import re as _re

# Pre-compile regex patterns for performance
# EMOJI/SYMBOL FIX: Encode anything outside standard alphabet/numeric ranges.
# This strictly allows Latin, Greek, Hebrew, Arabic, and their supplements to 
# remain unencoded, but encodes ALL emojis, symbols, and dingbats safely.
_EMOJI_ENCODE_RE = _re.compile(r'[^\u0000-\u05FF\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]')
_EMOJI_DECODE_RE = _re.compile(r'\{\{U\+([0-9A-Fa-f]{1,6})\}\}')


def _encode_emoji(text):
    """Encode supplementary Unicode characters (emojis etc.) for safe Oracle storage.

    Characters outside basic multilingual alphabets are replaced with
    {{U+XXXXX}} escape sequences. Standard BMP characters including
    Arabic, French, etc. are left untouched.

    Example: "Hello 😀👍" → "Hello {{U+1F600}}{{U+1F44D}}"
    """
    if not isinstance(text, str):
        return text
    return _EMOJI_ENCODE_RE.sub(
        lambda m: '{{{{U+{:X}}}}}'.format(ord(m.group(0))),
        text
    )


def _decode_emoji(text):
    """Decode {{U+XXXXX}} escape sequences back to actual Unicode characters.

    Example: "Hello {{U+1F600}}{{U+1F44D}}" → "Hello 😀👍"
    """
    if not isinstance(text, str):
        return text
    return _EMOJI_DECODE_RE.sub(
        lambda m: chr(int(m.group(1), 16)),
        text
    )


def _decode_dict_values(d):
    """Decode emoji escapes in all string values of a dict."""
    if not isinstance(d, dict):
        return d
    return {k: _decode_emoji(v) if isinstance(v, str) else v for k, v in d.items()}


# Helper to automatically replace %s with :1, :2, etc. and map booleans
class OracleDictCursorWrapper:
    def __init__(self, cursor):
        self._cursor = cursor
        self.last_returned_id: Optional[int] = None

        def row_to_dict(*args):
            if not self._cursor.description:
                return None
            columns = [d[0].lower() for d in self._cursor.description]
            processed_args = []
            for val in args:
                if hasattr(val, 'read'):
                    # Handle LOB (CLOB/BLOB) by reading it into memory
                    # This fixes "Object of type LOB is not JSON serializable"
                    try:
                        processed_args.append(val.read())
                    except Exception:
                        processed_args.append(None)
                else:
                    processed_args.append(val)
            return dict(zip(columns, processed_args))

        self._cursor.rowfactory = row_to_dict
        self._row_to_dict = row_to_dict  # Keep reference to re-apply after execute

    def execute(self, statement, parameters=None):
        if parameters is None:
            parameters = []
        elif isinstance(parameters, tuple):
            parameters = list(parameters)
        elif not isinstance(parameters, list):
            parameters = [parameters]
            
        # Convert True/False to 1/0 for NUMBER(1) mapping and handle dicts as JSON
        new_params = []
        for p in parameters:
            if isinstance(p, bool):
                new_params.append(1 if p else 0)
            elif isinstance(p, dict) or isinstance(p, list):
                new_params.append(json.dumps(p))
            else:
                new_params.append(p)
        
        # EMOJI FIX: Encode supplementary Unicode chars in string params
        # so they survive Oracle's WE8MSWIN1252 charset conversion
        new_params = [_encode_emoji(p) if isinstance(p, str) else p for p in new_params]
                
        # Handle RETURNING id
        is_returning = False
        out_id = None
        if "RETURNING id" in statement:
            statement = statement.replace("RETURNING id", "RETURNING id INTO :out_id")
            # Create an out variable
            out_id = self._cursor.var(oracledb.NUMBER)
            new_params.append(out_id)
            is_returning = True

        # Convert %s to :1, :2, etc.
        parts = statement.split('%s')
        new_stmt = ""
        for i, part in enumerate(parts[:-1]):
            new_stmt += part + f":{i+1}"
        new_stmt += parts[-1]
        
        # Oracle MERGE workaround for ON CONFLICT DO NOTHING
        if "ON CONFLICT" in new_stmt:
            # For system_settings initializer, we can just ignore if it fails or use a merge
            # But for simplicity in this migration, we skip the failing part if it's the exact same
            if "system_settings" in new_stmt:
                return
            
        try:
            self._cursor.execute(new_stmt, new_params)
            # Re-apply rowfactory after each execute as Oracle driver may reset it
            self._cursor.rowfactory = self._row_to_dict
            
            # If returning, emulate fetchone returning id
            if is_returning and out_id is not None:
                try:
                    val = out_id.getvalue()
                    if val and isinstance(val, (list, tuple)):
                        self.last_returned_id = int(val[0])
                    else:
                        self.last_returned_id = int(val)
                except (ValueError, TypeError, IndexError):
                    self.last_returned_id = None
        except oracledb.DatabaseError:
            raise

    def fetchone(self):
        if hasattr(self, 'last_returned_id') and self.last_returned_id is not None:
            val = {'id': self.last_returned_id}
            self.last_returned_id = None
            return val
            
        row = self._cursor.fetchone()
        if row is None: return None
        # rowfactory converts to dict; if not a dict (shouldn't happen but guard anyway)
        if isinstance(row, dict):
            return _decode_dict_values(row)
        # Fallback: manually convert with LOB handling
        columns = [col[0].lower() for col in self._cursor.description]
        processed = []
        for val in row:
            if hasattr(val, 'read'):
                try: processed.append(val.read())
                except Exception: processed.append(None)
            else:
                processed.append(val)
        return _decode_dict_values(dict(zip(columns, processed)))

    def fetchall(self):
        rows = self._cursor.fetchall()
        if not rows: return []
        # rowfactory converts to dict; if not a dict (shouldn't happen but guard anyway)
        if isinstance(rows[0], dict):
            return [_decode_dict_values(row) for row in rows]
        # Fallback: manually convert with LOB handling
        columns = [col[0].lower() for col in self._cursor.description]
        result = []
        for row in rows:
            processed = []
            for val in row:
                if hasattr(val, 'read'):
                    try: processed.append(val.read())
                    except Exception: processed.append(None)
                else:
                    processed.append(val)
            result.append(_decode_dict_values(dict(zip(columns, processed))))
        return result

    def __getattr__(self, name):
        return getattr(self._cursor, name)
        
    def close(self):
        self._cursor.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()





# Oracle Configuration (Company Environment: DBDEPT-scan.bank-sud.tn/DEPTABT)
DB_HOST = os.environ.get('CHATAPP_ORACLE_DB_HOST', 'DBDEPT-scan.bank-sud.tn')
DB_PORT = os.environ.get('CHATAPP_ORACLE_DB_PORT', '1521')
DB_NAME = os.environ.get('CHATAPP_ORACLE_DB_NAME', 'DEPTABT')
DB_USER = os.environ.get('CHATAPP_ORACLE_DB_USER', 'CHATABT')
DB_PASSWORD = os.environ.get('CHATAPP_ORACLE_DB_PASSWORD', 'N8d2siG6jgdfFpa4h16')

# Connection pool
_connection_pool = None

# Hardcoded authentication token - REMOVED



def get_connection_pool():
    global _connection_pool
    if _connection_pool is None:
        # Intelligent host resolution:
        # If running from host and DB_HOST is host.docker.internal, use localhost
        host = DB_HOST
        if host == 'host.docker.internal' and not os.path.exists('/.dockerenv'):
            print("[DB] Running on host, redirecting host.docker.internal to localhost")
            host = 'localhost'
        
        print(f"[DB] Connecting to Oracle: {host}:{DB_PORT}/{DB_NAME} as {DB_USER}")
            
        dsn = oracledb.makedsn(host, DB_PORT, service_name=DB_NAME)
        
        # Connection parameters
        params = {
            "user": DB_USER,
            "password": DB_PASSWORD,
            "dsn": dsn,
            "min": 2,
            "max": 10
        }
        
        # SYS user must connect as SYSDBA (not needed for CHATABT but kept for flexibility)
        if DB_USER.upper() == 'SYS':
            params["mode"] = oracledb.AUTH_MODE_SYSDBA
            
        _connection_pool = oracledb.create_pool(**params)
        print(f"[DB] Oracle connection pool created successfully ({host}:{DB_PORT}/{DB_NAME})")
    return _connection_pool

@contextmanager
def get_db_connection():
    conn = None
    try:
        pool = get_connection_pool()
        conn = pool.acquire()
        # Oracle defaults to False for autocommit, which acts like PG
        yield conn
        conn.commit()
    except Exception:
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            pool.release(conn)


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
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute("SELECT 1 FROM dual")
            print("[DB] Oracle connection successful")

            print("[DB] Initializing database schema...")
            _create_schema(cursor)
            conn.commit()
            print("[DB] ✅ Database schema initialization completed")

            # Ensure default admin exists
            print("[DB] Ensuring default admin...")
            _ensure_default_admin()
            
            # Run migrations for existing tables
            print("[DB] Checking for migrations...")
            _run_migrations(cursor)
            conn.commit()
            print("[DB] ✅ Migrations check completed")

            return True
    except Exception as e:
        print(f"[DB] Oracle connection/init failed: {e}")
        return False


def _run_migrations(cursor):
    """
    Run migrations to update existing tables with new columns.
    This is critical for AKS deployments where the database persists
    but the code changes.
    """
    try:
        def run_ddl(sql, ignore_codes=None):
            if ignore_codes is None: ignore_codes = []
            sql = sql.strip().rstrip(';')
            if not sql: return
            try:
                cursor.execute(sql)
            except oracledb.DatabaseError as e:
                error_obj, = e.args
                if error_obj.code not in ignore_codes:
                    print(f"[DB] Migration warning: {e}")

        # Mini Verses migrations
        run_ddl("ALTER TABLE mini_verses ADD is_draft NUMBER(1) DEFAULT 0", [1430])
        run_ddl("ALTER TABLE mini_verses ADD enable_agentic NUMBER(1) DEFAULT 0", [1430])
        run_ddl("ALTER TABLE mini_verses ADD is_shared NUMBER(1) DEFAULT 0", [1430])
        run_ddl("ALTER TABLE mini_verses ADD enable_web_search NUMBER(1) DEFAULT 0", [1430])
        run_ddl("ALTER TABLE mini_verses ADD icon VARCHAR2(50) DEFAULT '🌐'", [1430])
        run_ddl("ALTER TABLE mini_verses ADD color VARCHAR2(50) DEFAULT '#10a37f'", [1430])

        # ---------------------------------------------------------
        # Missing Tables Migration (Fix for existing deployments)
        # ---------------------------------------------------------

        # Create mini_verse_user_shares if not exists
        run_ddl('''
            CREATE TABLE mini_verse_user_shares (
                id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                mini_verse_id CLOB NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
                user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(mini_verse_id, user_id)
            )
        ''', [955])

        # Create mini_verse_shared_conversations if not exists
        run_ddl('''
            CREATE TABLE mini_verse_shared_conversations (
                id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                share_token VARCHAR2(255) UNIQUE NOT NULL,
                conversation_id CLOB NOT NULL REFERENCES mini_verse_conversations(id) ON DELETE CASCADE,
                user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                is_active NUMBER(1) DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP
            )
        ''', [955])

        # Create mini_verse_favorites if not exists
        run_ddl('''
            CREATE TABLE mini_verse_favorites (
                id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                mini_verse_id CLOB NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
                user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(mini_verse_id, user_id)
            )
        ''', [955])

        # Create generated_files if not exists
        run_ddl('''
            CREATE TABLE generated_files (
                id VARCHAR2(255) PRIMARY KEY,
                file_path CLOB NOT NULL,
                filename VARCHAR2(500) NOT NULL,
                file_format VARCHAR2(50) NOT NULL,
                file_size NUMBER(19) DEFAULT 0,
                file_content BLOB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''', [955])

        # Migration for existing table
        run_ddl("ALTER TABLE generated_files ADD file_content BLOB", [1430])

        # Mini Verse Messages migrations
        # Add token usage columns
        run_ddl("ALTER TABLE mini_verse_messages ADD prompt_tokens NUMBER(10) DEFAULT 0", [1430])
        run_ddl("ALTER TABLE mini_verse_messages ADD completion_tokens NUMBER(10) DEFAULT 0", [1430])
        
        # Add tool_usages columns
        run_ddl("ALTER TABLE messages ADD tool_usages CLOB DEFAULT '[]'", [1430])
        run_ddl("ALTER TABLE mini_verse_messages ADD tool_usages CLOB DEFAULT '[]'", [1430])

        # ---------------------------------------------------------
        # CLOB → NCLOB Migration for Emoji/Unicode Support
        # Oracle CLOB uses the database character set (often WE8MSWIN1252)
        # which cannot store emojis (4-byte UTF-8 chars). NCLOB uses the
        # national character set (AL16UTF16) which fully supports all Unicode.
        # ---------------------------------------------------------
        print("[DB] Running CLOB→NCLOB migration for emoji support...")
        
        # messages table
        run_ddl("ALTER TABLE messages MODIFY content NCLOB", [22858, 1441])
        run_ddl("ALTER TABLE messages MODIFY display_content NCLOB", [22858, 1441])
        run_ddl("ALTER TABLE messages MODIFY thinking NCLOB", [22858, 1441])
        run_ddl("ALTER TABLE messages MODIFY tool_usages NCLOB", [22858, 1441])
        
        # mini_verse_messages table
        run_ddl("ALTER TABLE mini_verse_messages MODIFY content NCLOB", [22858, 1441])
        run_ddl("ALTER TABLE mini_verse_messages MODIFY display_content NCLOB", [22858, 1441])
        run_ddl("ALTER TABLE mini_verse_messages MODIFY thinking NCLOB", [22858, 1441])
        run_ddl("ALTER TABLE mini_verse_messages MODIFY enhanced_prompt NCLOB", [22858, 1441])
        run_ddl("ALTER TABLE mini_verse_messages MODIFY tool_usages NCLOB", [22858, 1441])
        
        print("[DB] CLOB→NCLOB migration completed")

    except Exception as e:
        print(f"[DB] Migration error: {e}")



# Default admin credentials - ALWAYS present in the application
DEFAULT_ADMIN_USERNAME = os.environ.get('CHATAAPP_DEFAULT_ADMIN_USER', 'AdminChatABT')
DEFAULT_ADMIN_PASSWORD = os.environ.get('CHATAAPP_DEFAULT_ADMIN_PASSWORD', 'Ch@tABT_Adm1n#2026!Secure')


def _ensure_default_admin():
    """
    Ensure the default admin account always exists and has the correct password.
    This account is built-in and cannot be deleted.
    Username: From CHATAAPP_DEFAULT_ADMIN_USER or AdminChatABT
    Password: From CHATAAPP_DEFAULT_ADMIN_PASSWORD or Ch@tABT_Adm1n#2026!Secure
    """
    try:
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())

            # Check if default admin exists
            cursor.execute(
                'SELECT id, is_admin, password_hash FROM users WHERE username = %s',
                (DEFAULT_ADMIN_USERNAME,)
            )
            existing = cursor.fetchone()

            if existing:
                # Ensure it's always an admin
                is_admin = existing['is_admin'] if isinstance(existing, dict) else existing[1]
                user_id = existing['id'] if isinstance(existing, dict) else existing[0]
                current_hash = existing['password_hash'] if isinstance(existing, dict) else existing[2]
                
                needs_update = False
                
                if not is_admin:
                    print(f"[DB] Restoring admin status for default admin: {DEFAULT_ADMIN_USERNAME}")
                    needs_update = True
                
                # Check if password needs updating (if we can verify it doesn't match)
                if not verify_password(DEFAULT_ADMIN_PASSWORD, current_hash):
                    print(f"[DB] Updating password for default admin: {DEFAULT_ADMIN_USERNAME}")
                    new_password_hash = hash_password(DEFAULT_ADMIN_PASSWORD)
                    cursor.execute(
                        'UPDATE users SET password_hash = %s, is_admin = 1 WHERE id = %s',
                        (new_password_hash, user_id)
                    )
                    conn.commit()
                elif needs_update:
                    cursor.execute(
                        'UPDATE users SET is_admin = 1 WHERE id = %s',
                        (user_id,)
                    )
                    conn.commit()
                else:
                    print(f"[DB] Default admin already exists with correct status: {DEFAULT_ADMIN_USERNAME}")
            else:
                # Create the default admin
                password_hash = hash_password(DEFAULT_ADMIN_PASSWORD)
                cursor.execute('''
                    INSERT INTO users (username, password_hash, is_admin, last_login)
                    VALUES (%s, %s, 1, CURRENT_TIMESTAMP)
                ''', (DEFAULT_ADMIN_USERNAME, password_hash))
                conn.commit()
                print(f"[DB] Created default admin: {DEFAULT_ADMIN_USERNAME}")

    except Exception as e:
        print(f"[DB] Error ensuring default admin: {e}")


def _create_schema(cursor):
    """Create all required database tables."""
    # Enable required extensions

    # Users table
    def run_ddl(sql, ignore_codes=None):
        if ignore_codes is None: ignore_codes = []
        sql_stripped = sql.strip().rstrip(';')
        if not sql_stripped: return
        try:
            # print(f"[DB] Executing: {sql_stripped[:50]}...")
            cursor.execute(sql_stripped)
        except oracledb.DatabaseError as e:
            error_obj, = e.args
            if error_obj.code not in ignore_codes:
                print(f"[DB] ❌ Schema Error ({error_obj.code}): {e}")
                print(f"[DB] Failed SQL: {sql_stripped}")
                # Critical check: if we can't create 'users', the app will fail
                if "CREATE TABLE users" in sql:
                    print("[DB] CRITICAL: Failed to create 'users' table. Check permissions!")
                raise
            else:
                # print(f"[DB] Schema notice: Error {error_obj.code} ignored (expected)")
                pass

    # Users table
    run_ddl('''
        CREATE TABLE users (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            username VARCHAR2(255) UNIQUE NOT NULL,
            password_hash VARCHAR2(255),
            email VARCHAR2(255),
            keycloak_id VARCHAR2(255) UNIQUE,
            is_admin NUMBER(1) DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            total_prompt_tokens NUMBER(10) DEFAULT 0,
            total_completion_tokens NUMBER(10) DEFAULT 0,
            total_tokens NUMBER(10) DEFAULT 0
        )
    ''', [955])
    cursor.execute("BEGIN EXECUTE IMMEDIATE 'CREATE INDEX idx_users_username ON users(username)'; EXCEPTION WHEN OTHERS THEN NULL; END;")
    cursor.execute("BEGIN EXECUTE IMMEDIATE 'CREATE INDEX idx_users_keycloak_id ON users(keycloak_id)'; EXCEPTION WHEN OTHERS THEN NULL; END;")

    # Registration tokens table
    run_ddl('''
        CREATE TABLE registration_tokens (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            token VARCHAR2(255) UNIQUE NOT NULL,
            created_by NUMBER(10) REFERENCES users(id) ON DELETE SET NULL,
            used_by NUMBER(10) REFERENCES users(id) ON DELETE SET NULL,
            is_active NUMBER(1) DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            used_at TIMESTAMP
        )
    ''', [955])

    # Conversations table
    run_ddl('''
        CREATE TABLE conversations (
            id VARCHAR2(255) PRIMARY KEY,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title VARCHAR2(500) DEFAULT 'New Conversation',
            model VARCHAR2(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_temporary NUMBER(1) DEFAULT 0
        )
    ''', [955])
    cursor.execute("BEGIN EXECUTE IMMEDIATE 'CREATE INDEX idx_conversations_user ON conversations(user_id)'; EXCEPTION WHEN OTHERS THEN NULL; END;")
    cursor.execute("BEGIN EXECUTE IMMEDIATE 'CREATE INDEX idx_conversations_updated ON conversations(updated_at DESC)'; EXCEPTION WHEN OTHERS THEN NULL; END;")

    # Messages table — NCLOB for content columns to support emojis & full Unicode
    run_ddl('''
        CREATE TABLE messages (
            id VARCHAR2(255) PRIMARY KEY,
            conversation_id VARCHAR2(255) NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            role VARCHAR2(50) NOT NULL,
            content NCLOB NOT NULL,
            display_content NCLOB,
            thinking NCLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            prompt_tokens NUMBER(10) DEFAULT 0,
            completion_tokens NUMBER(10) DEFAULT 0,
            total_tokens NUMBER(10) DEFAULT 0,
            tool_usages NCLOB DEFAULT '[]'
        )
    ''', [955])
    cursor.execute("BEGIN EXECUTE IMMEDIATE 'CREATE INDEX idx_messages_conversation ON messages(conversation_id)'; EXCEPTION WHEN OTHERS THEN NULL; END;")

    # Files table
    run_ddl('''
        CREATE TABLE files (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            conversation_id VARCHAR2(255) REFERENCES conversations(id) ON DELETE SET NULL,
            message_id VARCHAR2(255),
            filename VARCHAR2(500) NOT NULL,
            original_filename VARCHAR2(500) NOT NULL,
            file_path CLOB NOT NULL,
            file_size NUMBER(19) DEFAULT 0,
            file_type VARCHAR2(100),
            mime_type VARCHAR2(255),
            is_image NUMBER(1) DEFAULT 0,
            image_description CLOB,
            file_hash VARCHAR2(128),
            is_encrypted NUMBER(1) DEFAULT 0,
            encryption_algorithm VARCHAR2(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])
    cursor.execute("BEGIN EXECUTE IMMEDIATE 'CREATE INDEX idx_files_user ON files(user_id)'; EXCEPTION WHEN OTHERS THEN NULL; END;")
    cursor.execute("BEGIN EXECUTE IMMEDIATE 'CREATE INDEX idx_files_conversation ON files(conversation_id)'; EXCEPTION WHEN OTHERS THEN NULL; END;")

    # Message attachments table
    run_ddl('''
        CREATE TABLE message_attachments (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            message_id VARCHAR2(255) NOT NULL,
            file_id NUMBER(10) NOT NULL REFERENCES files(id) ON DELETE CASCADE,
            attachment_data CLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

    # RAG Documents table
    run_ddl('''
        CREATE TABLE rag_documents (
            id VARCHAR2(255) PRIMARY KEY,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            file_id NUMBER(10) REFERENCES files(id) ON DELETE SET NULL,
            conversation_id VARCHAR2(255) REFERENCES conversations(id) ON DELETE SET NULL,
            filename VARCHAR2(500) NOT NULL,
            content_length NUMBER(10) DEFAULT 0,
            chunk_count NUMBER(10) DEFAULT 0,
            is_active NUMBER(1) DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

    # Shared conversations table
    run_ddl('''
        CREATE TABLE shared_conversations (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            share_token VARCHAR2(255) UNIQUE NOT NULL,
            conversation_id VARCHAR2(255) NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            is_active NUMBER(1) DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP
        )
    ''', [955])

    # Mini Verses table
    run_ddl('''
        CREATE TABLE mini_verses (
            id VARCHAR2(255) PRIMARY KEY,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name VARCHAR2(255) NOT NULL,
            description CLOB,
            domain VARCHAR2(255) NOT NULL,
            system_prompt CLOB,
            icon VARCHAR2(50) DEFAULT '🌐',
            color VARCHAR2(50) DEFAULT '#10a37f',
            enable_web_search NUMBER(1) DEFAULT 0,
            enable_agentic NUMBER(1) DEFAULT 0,
            is_shared NUMBER(1) DEFAULT 0,
            is_draft NUMBER(1) DEFAULT 0,
            is_active NUMBER(1) DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

    # Mini Verse Documents table
    run_ddl('''
        CREATE TABLE mini_verse_documents (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            mini_verse_id VARCHAR2(255) NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            doc_id VARCHAR2(255) NOT NULL,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            filename VARCHAR2(500) NOT NULL,
            file_path CLOB,
            file_size NUMBER(19) DEFAULT 0,
            content_length NUMBER(10) DEFAULT 0,
            chunk_count NUMBER(10) DEFAULT 0,
            has_images NUMBER(1) DEFAULT 0,
            image_descriptions CLOB,
            is_active NUMBER(1) DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

    # Mini Verse URLs table
    run_ddl('''
        CREATE TABLE mini_verse_urls (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            mini_verse_id VARCHAR2(255) NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            url CLOB NOT NULL,
            title VARCHAR2(500),
            status VARCHAR2(50) DEFAULT 'pending',
            content_length NUMBER(10) DEFAULT 0,
            chunk_count NUMBER(10) DEFAULT 0,
            error_message CLOB,
            last_fetched TIMESTAMP,
            is_active NUMBER(1) DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

    # Mini Verse Conversations table
    run_ddl('''
        CREATE TABLE mini_verse_conversations (
            id VARCHAR2(255) PRIMARY KEY,
            mini_verse_id VARCHAR2(255) NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title VARCHAR2(500) DEFAULT 'New Conversation',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

    # Mini Verse Messages table — NCLOB for content columns to support emojis & full Unicode
    run_ddl('''
        CREATE TABLE mini_verse_messages (
            id VARCHAR2(255) PRIMARY KEY,
            conversation_id VARCHAR2(255) NOT NULL REFERENCES mini_verse_conversations(id) ON DELETE CASCADE,
            role VARCHAR2(50) NOT NULL,
            content NCLOB NOT NULL,
            timestamp NUMBER(19) NOT NULL,
            display_content NCLOB,
            thinking NCLOB,
            enhanced_prompt NCLOB,
            prompt_tokens NUMBER(10) DEFAULT 0,
            completion_tokens NUMBER(10) DEFAULT 0,
            total_tokens NUMBER(10) DEFAULT 0,
            tool_usages NCLOB DEFAULT '[]',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

    # Mini Verse Favorites table
    run_ddl('''
        CREATE TABLE mini_verse_favorites (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            mini_verse_id VARCHAR2(255) NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(mini_verse_id, user_id)
        )
    ''', [955])

    # Mini Verse Shared Conversations table
    run_ddl('''
        CREATE TABLE mini_verse_shared_conversations (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            share_token VARCHAR2(255) UNIQUE NOT NULL,
            conversation_id VARCHAR2(255) NOT NULL REFERENCES mini_verse_conversations(id) ON DELETE CASCADE,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            is_active NUMBER(1) DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP
        )
    ''', [955])

    # Mini Verse Granular User Shares table
    run_ddl('''
        CREATE TABLE mini_verse_user_shares (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            mini_verse_id VARCHAR2(255) NOT NULL REFERENCES mini_verses(id) ON DELETE CASCADE,
            user_id NUMBER(10) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(mini_verse_id, user_id)
        )
    ''', [955])

    # Audit log table
    run_ddl('''
        CREATE TABLE audit_log (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            user_id NUMBER(10) REFERENCES users(id) ON DELETE SET NULL,
            action VARCHAR2(100) NOT NULL,
            entity_type VARCHAR2(100),
            entity_id VARCHAR2(255),
            details CLOB,
            ip_address VARCHAR2(45),
            user_agent CLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

    # System Settings table
    run_ddl('''
        CREATE TABLE system_settings (
            id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            setting_key VARCHAR2(255) UNIQUE NOT NULL,
            setting_value CLOB,
            description CLOB,
            updated_by NUMBER(10) REFERENCES users(id) ON DELETE SET NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

    # Insert default settings using MERGE to avoid duplicates
    cursor.execute('''
        MERGE INTO system_settings t
        USING (
            SELECT 'vision_model' as setting_key, 'qwen3-vl:32b' as setting_value, 'Vision model for chat image processing' as description FROM dual
            UNION ALL
            SELECT 'pdf_image_model', 'qwen3-vl:4b', 'Model for PDF image description generation' FROM dual
        ) s
        ON (t.setting_key = s.setting_key)
        WHEN NOT MATCHED THEN
            INSERT (setting_key, setting_value, description)
            VALUES (s.setting_key, s.setting_value, s.description)
    ''')

    # Generated Files table
    run_ddl('''
        CREATE TABLE generated_files (
            id VARCHAR2(255) PRIMARY KEY,
            file_path CLOB NOT NULL,
            filename VARCHAR2(500) NOT NULL,
            file_format VARCHAR2(50) NOT NULL,
            file_size NUMBER(19) DEFAULT 0,
            file_content BLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''', [955])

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
                cursor = OracleDictCursorWrapper(conn.cursor())
                # Using MERGE or simple INSERT? Audit log usually doesn't need conflict handling, 
                # but if it were needed, we'd use MERGE.
                cursor.execute('''
                    INSERT INTO audit_log (user_id, action, entity_type, entity_id, details, ip_address, user_agent)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                ''', (user_id, action, entity_type, entity_id, 
                      json.dumps(details) if details else None,
                      ip_address, user_agent))
        except Exception as e:
            print(f"[AUDIT] Failed to log: {e}")


class UserDatabase:
    """Database operations for user management."""
    
    @staticmethod
    def get_or_create_ad_user(username: str, email: str = None, is_admin_from_keycloak: bool = False) -> Optional[Dict[str, Any]]:
        """
        Get or create a user based on AD username.
        Admin status is determined by Keycloak group membership (Admins group).
        """
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())

            # Check if user exists
            cursor.execute('SELECT * FROM users WHERE username = %s', (username,))
            user = cursor.fetchone()

            if user:
                # Update last login and sync admin status from Keycloak
                cursor.execute('''
                    UPDATE users SET last_login = CURRENT_TIMESTAMP, is_admin = %s WHERE id = %s
                ''', (is_admin_from_keycloak, user['id']))
                conn.commit()

                return {
                    'id': user['id'],
                    'username': user['username'],
                    'email': user['email'],
                    'is_admin': is_admin_from_keycloak
                }

            # Create new user - admin status from Keycloak group
            cursor.execute('''
                INSERT INTO users (username, email, is_admin, last_login)
                VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
                RETURNING id
            ''', (username, email, is_admin_from_keycloak))
            
            new_id = cursor.fetchone()['id']
            conn.commit()
            
            print(f"[DB] Created new user: {username} (admin={is_admin_from_keycloak})")
            
            # Fetch the new user to get all fields accurately
            cursor.execute('SELECT id, username, email, is_admin FROM users WHERE id = %s', (new_id,))
            new_user = cursor.fetchone()
            
            return {
                'id': new_user['id'],
                'username': new_user['username'],
                'email': new_user['email'],
                'is_admin': bool(new_user['is_admin'])
            }
    
    @staticmethod
    def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))
            user = cursor.fetchone()
            return dict(user) if user else None

    @staticmethod
    def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
        """Get user by username."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('SELECT * FROM users WHERE username = %s', (username,))
            user = cursor.fetchone()
            if user:
                return {
                    'id': user['id'],
                    'username': user['username'],
                    'email': user['email'],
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
            cursor = OracleDictCursorWrapper(conn.cursor())

            cursor.execute('''
                SELECT id, username, password_hash, email, is_admin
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
                'is_admin': bool(user['is_admin'])
            }

    @staticmethod
    def create_local_user(username: str, password: str, email: str = None, is_admin: bool = False) -> Optional[Dict[str, Any]]:
        """
        Create a local user with password authentication.
        Used for default Demo user and other local accounts.
        """
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())

            password_hash = hash_password(password)

            try:
                cursor.execute('''
                    INSERT INTO users (username, password_hash, email, is_admin, last_login)
                    VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                    RETURNING id
                ''', (username, password_hash, email, is_admin))

                new_id = cursor.fetchone()['id']
                conn.commit()

                print(f"[DB] Created local user: {username} (admin={is_admin})")

                # Fetch full user
                cursor.execute('SELECT id, username, email, is_admin FROM users WHERE id = %s', (new_id,))
                new_user = cursor.fetchone()

                return {
                    'id': new_user['id'],
                    'username': new_user['username'],
                    'email': new_user['email'],
                    'is_admin': bool(new_user['is_admin'])
                }
            except oracledb.IntegrityError:
                print(f"[DB] User {username} already exists")
                return None

    @staticmethod
    def get_all_users() -> List[Dict[str, Any]]:
        """Get all users with their information including token usage."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('''
                SELECT id, username, email, is_admin, created_at, last_login,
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
            cursor = OracleDictCursorWrapper(conn.cursor())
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
            cursor = OracleDictCursorWrapper(conn.cursor())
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
            cursor = OracleDictCursorWrapper(conn.cursor())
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
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('''
                SELECT total_prompt_tokens, total_completion_tokens, total_tokens
                FROM users WHERE id = %s
            ''', (user_id,))
    @staticmethod
    def check_admin_exists() -> bool:
        """Check if any admin user exists."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('SELECT COUNT(*) as count FROM users WHERE is_admin = 1')
            result = cursor.fetchone()
            return result['count'] > 0

    @staticmethod
    def create_admin_user(username: str, password: str) -> Optional[Dict[str, Any]]:
        """Create the first admin user (only if no admin exists)."""
        if UserDatabase.check_admin_exists():
            return None
        return UserDatabase.create_local_user(username, password, is_admin=True)

class GeneratedFileDatabase:
    """Database operations for managing assistant-generated files."""
    
    @staticmethod
    def save_file(file_id: str, file_path: str, filename: str, file_format: str, file_size: int = 0, file_content: bytes = None) -> bool:
        """Save a generated file record and its content to the database."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    MERGE INTO generated_files t
                    USING (SELECT %s as id, %s as file_path, %s as filename, %s as file_format, %s as file_size, %s as file_content FROM dual) s
                    ON (t.id = s.id)
                    WHEN MATCHED THEN
                        UPDATE SET t.file_path = s.file_path, t.filename = s.filename, t.file_format = s.file_format, t.file_size = s.file_size, t.file_content = NVL(s.file_content, t.file_content)
                    WHEN NOT MATCHED THEN
                        INSERT (id, file_path, filename, file_format, file_size, file_content)
                        VALUES (s.id, s.file_path, s.filename, s.file_format, s.file_size, s.file_content)
                ''', (file_id, file_path, filename, file_format, file_size, file_content))
                return True
        except Exception as e:
            print(f"[DB] Error saving generated file: {e}")
            return False

    @staticmethod
    def get_file(file_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a generated file record and content by ID."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('SELECT * FROM generated_files WHERE id = %s', (file_id,))
                row = cursor.fetchone()
                if row:
                    content_len = len(row['file_content']) if row['file_content'] else 0
                    print(f"[DB] Found file {file_id} in registry. Content length: {content_len}")
                    created_at = row['created_at']
                    ts = created_at.timestamp() if isinstance(created_at, datetime) else time.time()
                        
                    return {
                        'path': row['file_path'],
                        'filename': row['filename'],
                        'format': row['file_format'],
                        'created_at': ts,
                        'size': row['file_size'],
                        'content': row['file_content'] # This is the binary data
                    }
                return None
        except Exception as e:
            print(f"[DB] Error getting generated file: {e}")
            return None

    @staticmethod
    def delete_file(file_id: str):
        """Delete a generated file record from the database."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('DELETE FROM generated_files WHERE id = %s', (file_id,))
        except Exception as e:
            print(f"[DB] Error deleting generated file record: {e}")

    @staticmethod
    def cleanup_expired_files(expiration_seconds: int) -> List[str]:
        """
        Delete expired file records and return their paths for disk cleanup.
        """
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                expiry_time = datetime.now() - timedelta(seconds=expiration_seconds)
                
                # Get paths first to return them for physical deletion
                cursor.execute('SELECT file_path FROM generated_files WHERE created_at < %s', (expiry_time,))
                expired_paths = [row['file_path'] for row in cursor.fetchall()]
                
                # Delete records
                cursor.execute('DELETE FROM generated_files WHERE created_at < %s', (expiry_time,))
                
                return expired_paths
        except Exception as e:
            print(f"[DB] Error cleaning up expired files: {e}")
            return []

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
            cursor = OracleDictCursorWrapper(conn.cursor())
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
            cursor = OracleDictCursorWrapper(conn.cursor())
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
                    'keycloak_id': user['keycloak_id']
                }
            return None

    @staticmethod
    def create_user_from_keycloak(keycloak_id: str, username: str, email: str = None) -> Optional[Dict[str, Any]]:
        """Create a new user from Keycloak OIDC authentication."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            placeholder_hash = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
            cursor.execute('SELECT COUNT(*) as count FROM users WHERE is_admin = 1')
            admin_count = cursor.fetchone()['count']
            is_admin = admin_count == 0
            try:
                cursor.execute('''
                    INSERT INTO users (username, password_hash, is_admin, keycloak_id, email)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id
                ''', (username, placeholder_hash, is_admin, keycloak_id, email))
                new_id = cursor.fetchone()['id']
                
                # Fetch full user
                cursor.execute('SELECT id, username, is_admin, email, keycloak_id FROM users WHERE id = %s', (new_id,))
                new_user = cursor.fetchone()
                
                print(f"[Keycloak] Created new user: {username} (ID: {new_user['id']}, Admin: {is_admin})")
                return {
                    'id': new_user['id'],
                    'username': new_user['username'],
                    'is_admin': bool(new_user['is_admin']),
                    'email': new_user['email'],
                    'keycloak_id': new_user['keycloak_id']
                }
            except oracledb.IntegrityError as e:
                print(f"[Keycloak] Failed to create user: {e}")
                conn.rollback()
                try:
                    modified_username = f"{username}_{keycloak_id[:8]}"
                    cursor.execute('''
                        INSERT INTO users (username, password_hash, is_admin, keycloak_id, email)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING id
                    ''', (modified_username, placeholder_hash, is_admin, keycloak_id, email))
                    new_id = cursor.fetchone()['id']
                    
                    # Fetch full user
                    cursor.execute('SELECT id, username, is_admin, email, keycloak_id FROM users WHERE id = %s', (new_id,))
                    new_user = cursor.fetchone()
                    
                    return {
                        'id': new_user['id'],
                        'username': new_user['username'],
                        'is_admin': bool(new_user['is_admin']),
                        'email': new_user['email'],
                        'keycloak_id': new_user['keycloak_id']
                    }
                except oracledb.IntegrityError:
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
            cursor = OracleDictCursorWrapper(conn.cursor())
            token = generate_registration_token()
            try:
                cursor.execute('''
                    INSERT INTO registration_tokens (token, created_by)
                    VALUES (%s, %s)
                ''', (token, created_by_user_id))
                return token
            except oracledb.IntegrityError:
                return None

    @staticmethod
    def get_all_tokens(include_used: bool = False) -> List[Dict[str, Any]]:
        """Get all registration tokens with user statistics."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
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
            cursor = OracleDictCursorWrapper(conn.cursor())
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
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('''
                SELECT id FROM registration_tokens
                WHERE token = %s AND is_active = 1 AND used_by IS NULL
            ''', (token,))
            return cursor.fetchone() is not None

    @staticmethod
    def use_token(token: str, user_id: int) -> bool:
        """Mark a registration token as used by a user."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('''
                UPDATE registration_tokens
                SET used_by = %s, used_at = CURRENT_TIMESTAMP, is_active = 0
                WHERE token = %s AND is_active = 1 AND used_by IS NULL
            ''', (user_id, token))
            return cursor.rowcount > 0


class ConversationDatabase:
    """Database operations for conversation management."""

    @staticmethod
    def create_conversation(user_id: int, conversation_id: str, title: str, model: str = None) -> bool:
        """Create a new conversation for a user."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    INSERT INTO conversations (id, user_id, title, model)
                    VALUES (%s, %s, %s, %s)
                ''', (conversation_id, user_id, title, model))
                return True
        except Exception as e:
            print(f"Error creating conversation: {e}")
            return False

    @staticmethod
    def get_user_conversations(user_id: int) -> List[Dict[str, Any]]:
        """Get all conversations for a user."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('''
                SELECT id, title, model, created_at, updated_at
                FROM conversations
                WHERE user_id = %s
                ORDER BY updated_at DESC
            ''', (user_id,))
            rows = cursor.fetchall()
            conversations = []
            for row in rows:
                conv = dict(row)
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
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('''
                SELECT id, title, created_at, updated_at
                FROM conversations WHERE id = %s AND user_id = %s
            ''', (conversation_id, user_id))
            conv_row = cursor.fetchone()
            if not conv_row:
                return None
            conversation = dict(conv_row)
            if conversation.get('created_at'):
                conversation['createdAt'] = int(conversation['created_at'].timestamp() * 1000)
            if conversation.get('updated_at'):
                conversation['updatedAt'] = int(conversation['updated_at'].timestamp() * 1000)
            conversation.pop('created_at', None)
            conversation.pop('updated_at', None)
            # Get messages
            cursor.execute('''
                SELECT id, role, content, created_at as timestamp, display_content, thinking, tool_usages
                FROM messages WHERE conversation_id = %s ORDER BY created_at ASC
            ''', (conversation_id,))
            messages = []
            for row in cursor.fetchall():
                msg = dict(row)
                if msg.get('timestamp'):
                    msg['timestamp'] = int(msg['timestamp'].timestamp() * 1000)
                # Convert display_content to displayContent for frontend
                display_content = msg.pop('display_content', None)
                if display_content is not None:
                    msg['displayContent'] = display_content
                
                # Format tool_usages for frontend
                tool_usages = msg.pop('tool_usages', [])
                if tool_usages:
                    if isinstance(tool_usages, str):
                        try:
                            import json
                            tool_usages = json.loads(tool_usages)
                        except Exception:
                            tool_usages = []
                    msg['toolUsages'] = tool_usages
                
                messages.append(msg)

            # Get attachments for each message
            for message in messages:
                try:
                    cursor.execute('''
                        SELECT f.id, f.filename, f.original_filename, f.file_size,
                               f.file_type, f.mime_type, f.is_image, f.file_path, ma.attachment_data
                        FROM message_attachments ma
                        JOIN files f ON ma.file_id = f.id
                        WHERE TO_CHAR(ma.message_id) = %s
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
                except Exception as att_err:
                    print(f"[WARN] Failed to load attachments for message {message.get('id')}: {att_err}")
                    message['attachments'] = []

            conversation['messages'] = messages
            return conversation

    @staticmethod
    def update_conversation(conversation_id: str, user_id: int, title: str = None) -> bool:
        """Update a conversation's title."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                if title:
                    cursor.execute('''
                        UPDATE conversations SET title = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s AND user_id = %s
                    ''', (title, conversation_id, user_id))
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                     completion_tokens: int = 0, total_tokens: int = 0,
                     tool_usages: list = None) -> bool:
        """Save a message to a conversation.
        Uses INSERT + UPDATE fallback to handle CLOB columns correctly.
        Oracle MERGE with CLOB in USING SELECT FROM dual raises ORA-00932.
        """
        try:
            tool_usages_json = json.dumps(tool_usages) if tool_usages else '[]'
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                try:
                    # Attempt INSERT
                    cursor.execute('''
                        INSERT INTO messages (id, conversation_id, role, content, display_content, thinking,
                                             prompt_tokens, completion_tokens, total_tokens, tool_usages)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ''', (message_id, conversation_id, role, content, display_content, thinking,
                          prompt_tokens or 0, completion_tokens or 0, total_tokens or 0,
                          tool_usages_json))
                    # Update conversation updated_at
                    cursor.execute('''
                        UPDATE conversations SET updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                    ''', (conversation_id,))
                    conn.commit()
                except oracledb.IntegrityError:
                    # Message already exists — UPDATE it (idempotent upsert)
                    # NOTE: Do NOT use CLOB = '[]' comparisons (ORA-00932).
                    # Always overwrite tool_usages; caller passes '[]' if no tools.
                    cursor.execute('''
                        UPDATE messages SET
                            content = %s,
                            display_content = %s,
                            thinking = %s,
                            prompt_tokens = %s,
                            completion_tokens = %s,
                            total_tokens = %s,
                            tool_usages = %s
                        WHERE id = %s
                    ''', (content, display_content, thinking,
                          prompt_tokens or 0, completion_tokens or 0, total_tokens or 0,
                          tool_usages_json, message_id))
                    # Update conversation updated_at
                    cursor.execute('''
                        UPDATE conversations SET updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                    ''', (conversation_id,))
                    conn.commit()
                return True
        except Exception as e:
            print(f"Error saving message: {e}")
            import traceback
            traceback.print_exc()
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('''
                SELECT id, filename, original_filename, file_path, file_size, mime_type, created_at
                FROM files WHERE user_id = %s ORDER BY created_at DESC
            ''', (user_id,))
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def get_file(file_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific file's metadata."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('SELECT * FROM files WHERE id = %s AND user_id = %s', (file_id, user_id))
            row = cursor.fetchone()
            return dict(row) if row else None

    @staticmethod
    def delete_file(file_id: int, user_id: int) -> Optional[str]:
        """Delete a file from database and return its file path."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('''
                SELECT * FROM files WHERE user_id = :1 AND file_hash = :2 FETCH FIRST 1 ROWS ONLY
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                if expires_in_days:
                    cursor.execute('''
                        INSERT INTO shared_conversations (share_token, conversation_id, user_id, expires_at)
                        VALUES (%s, %s, %s, CURRENT_TIMESTAMP + NUMTODSINTERVAL(%s, 'DAY'))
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
                cursor = OracleDictCursorWrapper(conn.cursor())

                # 1. Try regular shared conversations
                cursor.execute('''
                    SELECT sc.*, c.title, c.id as conversation_id, u.username
                    FROM shared_conversations sc
                    JOIN conversations c ON sc.conversation_id = c.id
                    JOIN users u ON sc.user_id = u.id
                    WHERE sc.share_token = %s AND sc.is_active = 1
                    AND (sc.expires_at IS NULL OR sc.expires_at > CURRENT_TIMESTAMP)
                ''', (share_token,))

                share = cursor.fetchone()
                
                if share:
                    share = dict(share)
                    # Get regular messages
                    cursor.execute('''
                        SELECT id, role, content, created_at as timestamp, display_content, thinking, tool_usages
                        FROM messages
                        WHERE conversation_id = %s
                        ORDER BY created_at ASC
                    ''', (share['conversation_id'],))

                    messages = []
                    for row in cursor.fetchall():
                        msg = dict(row)
                        # Only include displayContent if it has a value
                        display_content = msg.pop('display_content', None)
                        if display_content:
                            msg['displayContent'] = display_content
                        
                        # Format tool_usages for frontend
                        tool_usages = msg.pop('tool_usages', [])
                        if tool_usages:
                            if isinstance(tool_usages, str):
                                try:
                                    import json
                                    tool_usages = json.loads(tool_usages)
                                except Exception:
                                    tool_usages = []
                            msg['toolUsages'] = tool_usages
                        
                        messages.append(msg)

                    return {
                        'id': share['conversation_id'],
                        'title': share['title'],
                        'sharedBy': share['username'],
                        'messages': messages,
                        'createdAt': str(share['created_at']) if share.get('created_at') else None,
                        'isMiniVerse': False
                    }

                # 2. Try Mini Verse shared conversations
                cursor.execute('''
                    SELECT msc.*, mc.title, mc.id as conversation_id, u.username, mc.mini_verse_id
                    FROM mini_verse_shared_conversations msc
                    JOIN mini_verse_conversations mc ON msc.conversation_id = mc.id
                    JOIN users u ON msc.user_id = u.id
                    WHERE msc.share_token = %s AND msc.is_active = 1
                    AND (msc.expires_at IS NULL OR msc.expires_at > CURRENT_TIMESTAMP)
                ''', (share_token,))
                
                share = cursor.fetchone()
                if share:
                    share = dict(share)
                    # Get Mini Verse messages
                    cursor.execute('''
                        SELECT id, role, content, timestamp, display_content, thinking, tool_usages
                        FROM mini_verse_messages
                        WHERE conversation_id = %s
                        ORDER BY timestamp ASC
                    ''', (share['conversation_id'],))
                    
                    messages = []
                    for row in cursor.fetchall():
                        msg = dict(row)
                        # Convert column names if needed (display_content -> displayContent)
                        dc = msg.pop('display_content', None)
                        if dc:
                            msg['displayContent'] = dc
                            
                        # Format tool_usages for frontend
                        tool_usages = msg.pop('tool_usages', [])
                        if tool_usages:
                            if isinstance(tool_usages, str):
                                try:
                                    import json
                                    tool_usages = json.loads(tool_usages)
                                except Exception:
                                    tool_usages = []
                            msg['toolUsages'] = tool_usages
                            
                        messages.append(msg)
                    
                    # Get Mini Verse details for context
                    cursor.execute('SELECT name, icon, color FROM mini_verses WHERE id = %s', (share['mini_verse_id'],))
                    mv = cursor.fetchone()
                    
                    return {
                        'id': share['conversation_id'],
                        'title': share['title'],
                        'sharedBy': share['username'],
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    UPDATE shared_conversations SET is_active = 0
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    SELECT share_token FROM shared_conversations
                    WHERE conversation_id = %s AND user_id = %s AND is_active = 1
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
        # Temporary conversations are not saved in the conversations table, so we must not use their ID as a foreign key
        if conversation_id and conversation_id.startswith('temp_'):
            conversation_id = None
            
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    MERGE INTO rag_documents t
                    USING (SELECT %s as id, %s as user_id, %s as file_id, %s as conversation_id, %s as filename, %s as content_length, %s as chunk_count FROM dual) s
                    ON (t.id = s.id)
                    WHEN MATCHED THEN
                        UPDATE SET t.content_length = s.content_length, t.chunk_count = s.chunk_count, t.user_id = s.user_id, t.conversation_id = s.conversation_id, t.updated_at = CURRENT_TIMESTAMP
                    WHEN NOT MATCHED THEN
                        INSERT (id, user_id, file_id, conversation_id, filename, content_length, chunk_count)
                        VALUES (s.id, s.user_id, s.file_id, s.conversation_id, s.filename, s.content_length, s.chunk_count)
                ''', (doc_id, user_id, file_id, conversation_id, filename, content_length, chunk_count))
                return True
        except Exception as e:
            print(f"Error saving RAG document: {e}")
            return False

    @staticmethod
    def get_user_rag_documents(user_id: int) -> List[Dict[str, Any]]:
        """Get all RAG documents for a user."""
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            cursor.execute('''
                SELECT * FROM rag_documents WHERE user_id = %s ORDER BY created_at DESC
            ''', (user_id,))
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def delete_rag_document(doc_id: str, user_id: int) -> bool:
        """Delete a RAG document."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    INSERT INTO mini_verses (id, user_id, name, description, domain, system_prompt,
                                            icon, color, enable_web_search, enable_agentic, is_shared, is_draft)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ''', (mini_verse_id, user_id, name, description, domain, system_prompt,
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                if user_id is not None:
                    # Accessible if:
                    # 1. User is the owner
                    # 2. Mini Verse is shared with ALL (is_shared = TRUE)
                    # 3. Mini Verse is shared with this specific user
                    cursor.execute('''
                        SELECT mv.* FROM mini_verses mv
                        LEFT JOIN mini_verse_user_shares mus ON mv.id = mus.mini_verse_id AND mus.user_id = %s
                        WHERE mv.id = %s AND (mv.user_id = %s OR mv.is_shared = 1 OR mus.user_id IS NOT NULL)
                        AND mv.is_active = 1
                    ''', (user_id, mini_verse_id, user_id))
                else:
                    cursor.execute('SELECT * FROM mini_verses WHERE id = %s AND is_active = 1', (mini_verse_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            print(f"Error getting Mini Verse: {e}")
            return None

    @staticmethod
    def get_user_mini_verses(user_id: int, include_shared: bool = True) -> List[Dict]:
        """Get all Mini Verses for a user."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                if include_shared:
                    # Include owned, shared with all, and shared specifically with this user
                    # Use EXISTS instead of LEFT JOIN to avoid duplicate rows and DISTINCT on CLOB columns
                    cursor.execute('''
                        SELECT mv.*,
                               CASE WHEN mv.user_id = %s THEN 1 ELSE 0 END as is_owner,
                               u.username as owner_username
                        FROM mini_verses mv
                        LEFT JOIN users u ON mv.user_id = u.id
                        WHERE (mv.user_id = %s OR mv.is_shared = 1 OR EXISTS (
                            SELECT 1 FROM mini_verse_user_shares mus 
                            WHERE mus.mini_verse_id = mv.id AND mus.user_id = %s
                        ))
                        AND mv.is_active = 1
                        ORDER BY is_owner DESC, mv.updated_at DESC
                    ''', (user_id, user_id, user_id))
                else:
                    cursor.execute('''
                        SELECT mv.*, 1 as is_owner, u.username as owner_username
                        FROM mini_verses mv
                        LEFT JOIN users u ON mv.user_id = u.id
                        WHERE mv.user_id = %s AND mv.is_active = 1
                        ORDER BY mv.updated_at DESC
                    ''', (user_id,))
                return [dict(row) for row in cursor.fetchall()]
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())

                print(f"[DEBUG] Deleting Mini Verse: {mini_verse_id} for user: {user_id}")

                # Soft delete the Mini Verse itself
                cursor.execute('''
                    UPDATE mini_verses SET is_active = 0, updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s AND user_id = %s
                ''', (mini_verse_id, user_id))

                print(f"[DEBUG] Mini Verse soft-delete affected rows: {cursor.rowcount}")

                if cursor.rowcount == 0:
                    return False

                # Cascade soft delete to all associated documents
                cursor.execute('''
                    UPDATE mini_verse_documents SET is_active = 0
                    WHERE mini_verse_id = %s
                ''', (mini_verse_id,))
                print(f"[DEBUG] Documents soft-delete affected rows: {cursor.rowcount}")

                # Cascade soft delete to all associated URLs
                cursor.execute('''
                    UPDATE mini_verse_urls SET is_active = 0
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                            MERGE INTO mini_verse_user_shares t
                            USING (SELECT %s as mini_verse_id, %s as user_id FROM dual) s
                            ON (t.mini_verse_id = s.mini_verse_id AND t.user_id = s.user_id)
                            WHEN NOT MATCHED THEN
                                INSERT (mini_verse_id, user_id)
                                VALUES (s.mini_verse_id, s.user_id)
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    SELECT mv.*, u.username as owner_username
                    FROM mini_verses mv
                    JOIN users u ON mv.user_id = u.id
                    WHERE mv.is_shared = 1 AND mv.is_active = 1
                    ORDER BY mv.updated_at DESC
                ''')
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting shared Mini Verses: {e}")
            return []

    @staticmethod
    def add_document(mini_verse_id: str, doc_id: str, user_id: int, filename: str,
                     file_size: int, content_length: int, chunk_count: int,
                     file_path: str = None, has_images: bool = False,
                     image_descriptions: str = None) -> bool:
        """Add a document to a Mini Verse.
        Uses INSERT + UPDATE fallback instead of MERGE to avoid ORA-00932
        when CLOB columns (file_path, image_descriptions) are used in
        MERGE...USING (SELECT ... FROM dual) — Oracle materializes them as
        VARCHAR2(4000) which causes a datatype mismatch.
        """
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                try:
                    cursor.execute('''
                        INSERT INTO mini_verse_documents
                            (mini_verse_id, doc_id, user_id, filename, file_path,
                             file_size, content_length, chunk_count, has_images, image_descriptions)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ''', (mini_verse_id, doc_id, user_id, filename, file_path,
                          file_size, content_length, chunk_count,
                          1 if has_images else 0, image_descriptions))
                except oracledb.IntegrityError:
                    # Document already exists for this mini_verse_id + doc_id — update it
                    cursor.execute('''
                        UPDATE mini_verse_documents
                        SET filename = %s, file_size = %s, content_length = %s,
                            chunk_count = %s, is_active = 1
                        WHERE mini_verse_id = %s AND doc_id = %s
                    ''', (filename, file_size, content_length, chunk_count,
                          mini_verse_id, doc_id))
                return True
        except Exception as e:
            print(f"Error adding document to Mini Verse: {e}")
            import traceback; traceback.print_exc()
            return False

    @staticmethod
    def get_mini_verse_documents(mini_verse_id: str, user_id: int = None) -> List[Dict]:
        """Get all documents in a Mini Verse.
        If user_id is provided, it's used for additional access verification,
        but retrieval is based on mini_verse_id to support shared Mini Verses.
        """
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                # If user_id is provided, verify access to the Mini Verse first
                if user_id is not None:
                    cursor.execute('SELECT id FROM mini_verses WHERE id = %s AND (user_id = %s OR is_shared = 1 OR id IN (SELECT mini_verse_id FROM mini_verse_user_shares WHERE user_id = %s))', (mini_verse_id, user_id, user_id))
                    if not cursor.fetchone():
                        return []

                cursor.execute('''
                    SELECT * FROM mini_verse_documents
                    WHERE mini_verse_id = %s AND is_active = 1
                    ORDER BY created_at DESC
                ''', (mini_verse_id,))
                docs = [dict(row) for row in cursor.fetchall()]
                print(f"[DEBUG] get_mini_verse_documents(mv={mini_verse_id}): found {len(docs)} docs")
                return docs
        except Exception as e:
            print(f"Error getting Mini Verse documents: {e}")
            return []

    @staticmethod
    def delete_document(doc_id: str, mini_verse_id: str, user_id: int) -> bool:
        """Soft delete a document from a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    UPDATE mini_verse_documents SET is_active = 0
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    INSERT INTO mini_verse_conversations (id, mini_verse_id, user_id, title)
                    VALUES (%s, %s, %s, %s)
                ''', (conversation_id, mini_verse_id, user_id, title))
                return True
        except Exception as e:
            print(f"Error creating Mini Verse conversation: {e}")
            return False

    @staticmethod
    def get_conversation(conversation_id: str, user_id: int = None) -> Optional[Dict]:
        """Get a Mini Verse conversation by ID."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                if user_id:
                    cursor.execute('SELECT * FROM mini_verse_conversations WHERE id = %s AND user_id = %s', (conversation_id, user_id))
                else:
                    cursor.execute('SELECT * FROM mini_verse_conversations WHERE id = %s', (conversation_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            print(f"Error getting Mini Verse conversation: {e}")
            return None

    @staticmethod
    def get_mini_verse_conversations(mini_verse_id: str, user_id: int) -> List[Dict]:
        """Get all conversations in a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    SELECT * FROM mini_verse_conversations
                    WHERE mini_verse_id = %s AND user_id = %s
                    ORDER BY updated_at DESC
                ''', (mini_verse_id, user_id))
                conversations = []
                for row in cursor.fetchall():
                    conv = dict(row)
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
                     completion_tokens: int = 0, total_tokens: int = 0,
                     tool_usages: list = None) -> bool:
        """Save a message to a Mini Verse conversation.
        Uses INSERT + UPDATE fallback to correctly handle CLOB columns.
        Oracle MERGE with CLOB in USING SELECT FROM dual raises ORA-00932.
        """
        try:
            tool_usages_json = json.dumps(tool_usages) if tool_usages else '[]'
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                try:
                    # Attempt INSERT
                    cursor.execute('''
                        INSERT INTO mini_verse_messages (id, conversation_id, role, content, timestamp,
                                                        display_content, thinking, enhanced_prompt,
                                                        prompt_tokens, completion_tokens, total_tokens, tool_usages)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ''', (message_id, conversation_id, role, content, timestamp, display_content,
                          thinking, enhanced_prompt,
                          prompt_tokens or 0, completion_tokens or 0, total_tokens or 0,
                          tool_usages_json))
                except oracledb.IntegrityError:
                    # Message already exists — UPDATE it (idempotent upsert)
                    # NOTE: Do NOT use CLOB = '[]' comparisons (ORA-00932).
                    cursor.execute('''
                        UPDATE mini_verse_messages SET
                            content = %s,
                            display_content = %s,
                            thinking = %s,
                            enhanced_prompt = %s,
                            prompt_tokens = %s,
                            completion_tokens = %s,
                            total_tokens = %s,
                            tool_usages = %s
                        WHERE id = %s
                    ''', (content, display_content, thinking, enhanced_prompt,
                          prompt_tokens or 0, completion_tokens or 0, total_tokens or 0,
                          tool_usages_json, message_id))
                # Always update the conversation's updated_at
                cursor.execute('''
                    UPDATE mini_verse_conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = %s
                ''', (conversation_id,))
                return True
        except Exception as e:
            print(f"Error saving Mini Verse message: {e}")
            import traceback
            traceback.print_exc()
            return False

    @staticmethod
    def get_conversation_messages(conversation_id: str) -> List[Dict]:
        """Get all messages in a Mini Verse conversation."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    SELECT * FROM mini_verse_messages WHERE conversation_id = %s ORDER BY timestamp ASC
                ''', (conversation_id,))
                messages = []
                for row in cursor.fetchall():
                    msg = dict(row)
                    
                    # Rename display_content to displayContent
                    display_content = msg.pop('display_content', None)
                    if display_content is not None:
                        msg['displayContent'] = display_content
                        
                    # Format tool_usages for frontend
                    tool_usages = msg.pop('tool_usages', [])
                    if tool_usages:
                        if isinstance(tool_usages, str):
                            try:
                                tool_usages = json.loads(tool_usages)
                            except Exception:
                                tool_usages = []
                        msg['toolUsages'] = tool_usages
                        
                    messages.append(msg)
                return messages
        except Exception as e:
            print(f"Error getting Mini Verse messages: {e}")
            return []

    @staticmethod
    def delete_conversation(conversation_id: str, user_id: int) -> bool:
        """Delete a Mini Verse conversation and all its messages."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('SELECT id FROM mini_verse_conversations WHERE id = %s AND user_id = %s', (conversation_id, user_id))
                if not cursor.fetchone():
                    return None
                cursor.execute('''
                    SELECT share_token FROM mini_verse_shared_conversations
                    WHERE conversation_id = %s AND user_id = %s AND is_active = 1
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    UPDATE mini_verse_shared_conversations SET is_active = 0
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    SELECT share_token, created_at FROM mini_verse_shared_conversations
                    WHERE conversation_id = %s AND user_id = %s AND is_active = 1
                ''', (conversation_id, user_id))
                row = cursor.fetchone()
                if row:
                    return {'share_token': row['share_token'], 'created_at': row['created_at']}
                return None
        except Exception as e:
            print(f"Error getting Mini Verse conversation share info: {e}")
            return None

    @staticmethod
    def add_url(mini_verse_id: str, user_id: int, url: str, title: str = None) -> Optional[int]:
        """Add a URL to a Mini Verse."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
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
    def get_mini_verse_urls(mini_verse_id: str, user_id: int = None) -> List[Dict]:
        """Get all URLs in a Mini Verse.
        If user_id is provided, it's used for additional access verification,
        but retrieval is based on mini_verse_id to support shared Mini Verses.
        """
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                # If user_id is provided, verify access to the Mini Verse first
                if user_id is not None:
                    cursor.execute('SELECT id FROM mini_verses WHERE id = %s AND (user_id = %s OR is_shared = 1 OR id IN (SELECT mini_verse_id FROM mini_verse_user_shares WHERE user_id = %s))', (mini_verse_id, user_id, user_id))
                    if not cursor.fetchone():
                        return []

                cursor.execute('''
                    SELECT * FROM mini_verse_urls
                    WHERE mini_verse_id = %s AND is_active = 1
                    ORDER BY created_at DESC
                ''', (mini_verse_id,))
                urls = [dict(row) for row in cursor.fetchall()]
                print(f"[DEBUG] get_mini_verse_urls(mv={mini_verse_id}): found {len(urls)} urls")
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    UPDATE mini_verse_urls SET is_active = 0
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('SELECT * FROM mini_verse_urls WHERE id = %s AND is_active = 1', (url_id,))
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    MERGE INTO system_settings t
                    USING (SELECT %s as setting_key, %s as setting_value, %s as description, %s as updated_by FROM dual) s
                    ON (t.setting_key = s.setting_key)
                    WHEN MATCHED THEN
                        UPDATE SET t.setting_value = s.setting_value, t.description = NVL(s.description, t.description), t.updated_by = s.updated_by, t.updated_at = CURRENT_TIMESTAMP
                    WHEN NOT MATCHED THEN
                        INSERT (setting_key, setting_value, description, updated_by, updated_at)
                        VALUES (s.setting_key, s.setting_value, s.description, s.updated_by, CURRENT_TIMESTAMP)
                ''', (setting_key, setting_value, description, updated_by_user_id))
                return True
        except Exception as e:
            print(f"Error updating system setting: {e}")
            return False

    @staticmethod
    def get_vision_settings() -> Dict[str, str]:
        """Get vision model and server settings.

        Vision uses separate Ollama instance on 172.21.29.2:11434 (HTTP, no auth).
        Priority: Environment variable > Database > Default
        """
        import os
        # Get defaults from environment
        settings = {
            'vision_base_url': os.getenv("OLLAMA_VISION_BASE_URL", "http://172.21.29.2:11434"),
            'vision_api_key': os.getenv("OLLAMA_VISION_API_KEY", ""),
            'vision_model': os.getenv("OLLAMA_VISION_MODEL", "qwen3-vl:32b"),
            'pdf_image_model': os.getenv("OLLAMA_PDF_IMAGE_MODEL", "qwen3-vl:4b")
        }
        
        # Merge with database settings (only if not already set by env var)
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    SELECT setting_key, setting_value FROM system_settings
                    WHERE setting_key IN ('vision_base_url', 'vision_api_key', 'vision_model', 'pdf_image_model')
                ''')
                for row in cursor.fetchall():
                    key = row['setting_key']
                    # Use uppercase for env var check
                    env_key = f"OLLAMA_{key.upper()}" if key != 'pdf_image_model' else "OLLAMA_PDF_IMAGE_MODEL"
                    if not os.getenv(env_key):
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                if vision_base_url is not None:
                    cursor.execute('''
                        MERGE INTO system_settings t
                        USING (SELECT 'vision_base_url' as setting_key, %s as setting_value, 'Ollama server URL for vision models' as description, %s as updated_by FROM dual) s
                        ON (t.setting_key = s.setting_key)
                        WHEN MATCHED THEN
                            UPDATE SET t.setting_value = s.setting_value, t.updated_by = s.updated_by, t.updated_at = CURRENT_TIMESTAMP
                        WHEN NOT MATCHED THEN
                            INSERT (setting_key, setting_value, description, updated_by, updated_at)
                            VALUES (s.setting_key, s.setting_value, s.description, s.updated_by, CURRENT_TIMESTAMP)
                    ''', (vision_base_url, updated_by_user_id))
                if vision_api_key is not None:
                    cursor.execute('''
                        MERGE INTO system_settings t
                        USING (SELECT 'vision_api_key' as setting_key, %s as setting_value, 'API key for vision Ollama server' as description, %s as updated_by FROM dual) s
                        ON (t.setting_key = s.setting_key)
                        WHEN MATCHED THEN
                            UPDATE SET t.setting_value = s.setting_value, t.updated_by = s.updated_by, t.updated_at = CURRENT_TIMESTAMP
                        WHEN NOT MATCHED THEN
                            INSERT (setting_key, setting_value, description, updated_by, updated_at)
                            VALUES (s.setting_key, s.setting_value, s.description, s.updated_by, CURRENT_TIMESTAMP)
                    ''', (vision_api_key, updated_by_user_id))
                if vision_model is not None:
                    cursor.execute('''
                        MERGE INTO system_settings t
                        USING (SELECT 'vision_model' as setting_key, %s as setting_value, 'Vision model for chat image processing' as description, %s as updated_by FROM dual) s
                        ON (t.setting_key = s.setting_key)
                        WHEN MATCHED THEN
                            UPDATE SET t.setting_value = s.setting_value, t.updated_by = s.updated_by, t.updated_at = CURRENT_TIMESTAMP
                        WHEN NOT MATCHED THEN
                            INSERT (setting_key, setting_value, description, updated_by, updated_at)
                            VALUES (s.setting_key, s.setting_value, s.description, s.updated_by, CURRENT_TIMESTAMP)
                    ''', (vision_model, updated_by_user_id))
                if pdf_image_model is not None:
                    cursor.execute('''
                        MERGE INTO system_settings t
                        USING (SELECT 'pdf_image_model' as setting_key, %s as setting_value, 'Model for PDF image description generation' as description, %s as updated_by FROM dual) s
                        ON (t.setting_key = s.setting_key)
                        WHEN MATCHED THEN
                            UPDATE SET t.setting_value = s.setting_value, t.updated_by = s.updated_by, t.updated_at = CURRENT_TIMESTAMP
                        WHEN NOT MATCHED THEN
                            INSERT (setting_key, setting_value, description, updated_by, updated_at)
                            VALUES (s.setting_key, s.setting_value, s.description, s.updated_by, CURRENT_TIMESTAMP)
                    ''', (pdf_image_model, updated_by_user_id))
                return True
        except Exception as e:
            print(f"Error updating vision settings: {e}")
            return False

    @staticmethod
    def get_llm_settings() -> Dict[str, Any]:
        """Get global LLM settings (LLMVerse - fixed model, only temperature configurable)."""
        # Default settings - LLMVerse with fixed Qwen3-32B model
        defaults = {
            'temperature': '0.3'
        }
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    SELECT setting_key, setting_value FROM system_settings
                    WHERE setting_key IN ('temperature')
                ''')
                for row in cursor.fetchall():
                    defaults[row['setting_key']] = row['setting_value']
        except Exception as e:
            print(f"Error getting LLM settings: {e}")
        return defaults

    @staticmethod
    def update_llm_settings(temperature: float = None, updated_by_user_id: int = None) -> bool:
        """Update global LLM settings (admin only - only temperature can be changed, model is fixed)."""
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                if temperature is not None:
                    cursor.execute('''
                        MERGE INTO system_settings t
                        USING (SELECT 'temperature' as setting_key, %s as setting_value, 'Response temperature/creativity' as description, %s as updated_by FROM dual) s
                        ON (t.setting_key = s.setting_key)
                        WHEN MATCHED THEN
                            UPDATE SET t.setting_value = s.setting_value, t.description = s.description, t.updated_by = s.updated_by, t.updated_at = CURRENT_TIMESTAMP
                        WHEN NOT MATCHED THEN
                            INSERT (setting_key, setting_value, description, updated_by, updated_at)
                            VALUES (s.setting_key, s.setting_value, s.description, s.updated_by, CURRENT_TIMESTAMP)
                    ''', (str(temperature), updated_by_user_id))
                return True
        except Exception as e:
            print(f"Error updating LLM settings: {e}")
            return False

    @staticmethod
    def get_embedding_settings() -> Dict[str, Any]:
        """Get embedding configuration settings.

        Priority: Environment variable > Database > Default
        """
        import os
        # Get defaults from environment
        defaults = {
            'embedding_base_url': os.getenv("OLLAMA_BASE_URL", "http://172.21.29.2:11434"),
            'embedding_model': os.getenv("OLLAMA_EMBEDDING_MODEL", "qwen3-embedding:8b"),
            'embedding_dimension': os.getenv("OLLAMA_EMBEDDING_DIMENSION", "4096")
        }
        
        # Merge with database settings (only if not already set by env var)
        try:
            with get_db_connection() as conn:
                cursor = OracleDictCursorWrapper(conn.cursor())
                cursor.execute('''
                    SELECT setting_key, setting_value FROM system_settings
                    WHERE setting_key IN ('embedding_base_url', 'embedding_model', 'embedding_dimension')
                ''')
                for row in cursor.fetchall():
                    key = row['setting_key']
                    # Map key to env var name
                    env_map = {
                        'embedding_base_url': 'OLLAMA_BASE_URL',
                        'embedding_model': 'OLLAMA_EMBEDDING_MODEL',
                        'embedding_dimension': 'OLLAMA_EMBEDDING_DIMENSION'
                    }
                    env_key = env_map.get(key)
                    if env_key and not os.getenv(env_key):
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
                cursor = OracleDictCursorWrapper(conn.cursor())
                if embedding_base_url is not None:
                    cursor.execute('''
                        MERGE INTO system_settings t
                        USING (SELECT 'embedding_base_url' as setting_key, %s as setting_value, 'Ollama base URL for embeddings' as description, %s as updated_by FROM dual) s
                        ON (t.setting_key = s.setting_key)
                        WHEN MATCHED THEN
                            UPDATE SET setting_value = s.setting_value, description = s.description, updated_by = s.updated_by, updated_at = CURRENT_TIMESTAMP
                        WHEN NOT MATCHED THEN
                            INSERT (setting_key, setting_value, description, updated_by, updated_at)
                            VALUES (s.setting_key, s.setting_value, s.description, s.updated_by, CURRENT_TIMESTAMP)
                    ''', (embedding_base_url, updated_by_user_id))
                if embedding_model is not None:
                    cursor.execute('''
                        MERGE INTO system_settings t
                        USING (SELECT 'embedding_model' as setting_key, %s as setting_value, 'Ollama embedding model name' as description, %s as updated_by FROM dual) s
                        ON (t.setting_key = s.setting_key)
                        WHEN MATCHED THEN
                            UPDATE SET setting_value = s.setting_value, description = s.description, updated_by = s.updated_by, updated_at = CURRENT_TIMESTAMP
                        WHEN NOT MATCHED THEN
                            INSERT (setting_key, setting_value, description, updated_by, updated_at)
                            VALUES (s.setting_key, s.setting_value, s.description, s.updated_by, CURRENT_TIMESTAMP)
                    ''', (embedding_model, updated_by_user_id))
                if embedding_dimension is not None:
                    cursor.execute('''
                        MERGE INTO system_settings t
                        USING (SELECT 'embedding_dimension' as setting_key, %s as setting_value, 'Embedding vector dimension' as description, %s as updated_by FROM dual) s
                        ON (t.setting_key = s.setting_key)
                        WHEN MATCHED THEN
                            UPDATE SET setting_value = s.setting_value, description = s.description, updated_by = s.updated_by, updated_at = CURRENT_TIMESTAMP
                        WHEN NOT MATCHED THEN
                            INSERT (setting_key, setting_value, description, updated_by, updated_at)
                            VALUES (s.setting_key, s.setting_value, s.description, s.updated_by, CURRENT_TIMESTAMP)
                    ''', (str(embedding_dimension), updated_by_user_id))
                return True
        except Exception as e:
            print(f"Error updating embedding settings: {e}")
            return False

