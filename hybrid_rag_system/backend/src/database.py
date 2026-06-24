import sqlite3
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional
import uuid
import os

from . import config

DB_PATH = config.DATA_DIR / "conversations.db"

def init_db():
    """Initialize the SQLite database with necessary tables."""
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        
        # Sources table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        
        # Conversations table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                source_id TEXT DEFAULT NULL,
                FOREIGN KEY(source_id) REFERENCES sources(id) ON DELETE SET NULL
            )
        """)
        
        # Messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            )
        """)
        
        # Make searches faster
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_id ON conversations(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversation_id ON messages(conversation_id)")
        
        # Add source_id column to existing conversations table if missing
        try:
            cursor.execute("ALTER TABLE conversations ADD COLUMN source_id TEXT DEFAULT NULL")
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        conn.commit()
    
    # Create default source if none exist
    _ensure_default_source()

def _ensure_default_source():
    """Create the default source if no sources exist, or update its name."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM sources")
        count = cursor.fetchone()[0]
        if count == 0:
            now_iso = datetime.now().isoformat()
            cursor.execute("""
                INSERT INTO sources (id, name, description, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
            """, ("default", "Circulaire V1", "Circulaires réglementaires V1", now_iso, now_iso))
            conn.commit()
        else:
            # Update name if still "Default"
            cursor.execute("""
                UPDATE sources SET name = ?, description = ?
                WHERE id = 'default' AND name = 'Default'
            """, ("Circulaire V1", "Circulaires réglementaires V1"))
            conn.commit()

# Call init immediately when imported
init_db()


# ============ Conversation Functions ============

def get_conversations_for_user(user_id: str) -> List[Dict]:
    """Retrieve all conversations for a specific user, without messages."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT c.id, c.title, c.created_at as createdAt, c.updated_at as updatedAt,
                   (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) as messageCount
            FROM conversations c
            WHERE c.user_id = ?
            ORDER BY c.updated_at DESC
        """, (user_id,))
        
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

def create_conversation(user_id: str, title: str) -> Dict:
    """Create a new conversation for a user."""
    conv_id = f"conv_{int(datetime.now().timestamp()*1000)}_{uuid.uuid4().hex[:8]}"
    now_iso = datetime.now().isoformat()
    
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO conversations (id, user_id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
        """, (conv_id, user_id, title, now_iso, now_iso))
        conn.commit()
        
    return {
        "id": conv_id,
        "title": title,
        "createdAt": now_iso,
        "updatedAt": now_iso,
        "messages": []
    }

def get_conversation_full(conv_id: str, user_id: str) -> Optional[Dict]:
    """Retrieve full conversation along with messages, ensuring it belongs to user_id."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get conversation metadata
        cursor.execute("""
            SELECT id, title, created_at as createdAt, updated_at as updatedAt 
            FROM conversations 
            WHERE id = ? AND user_id = ?
        """, (conv_id, user_id))
        
        conv_row = cursor.fetchone()
        if not conv_row:
            return None
            
        conv = dict(conv_row)
        
        # Get messages
        cursor.execute("""
            SELECT id, role, content, timestamp 
            FROM messages 
            WHERE conversation_id = ? 
            ORDER BY timestamp ASC
        """, (conv_id,))
        
        msg_rows = cursor.fetchall()
        conv["messages"] = [dict(row) for row in msg_rows]
        
        return conv

def delete_conversation(conv_id: str, user_id: str) -> bool:
    """Delete a conversation completely if it belongs to the user."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        # Enforce foreign keys so cascaded delete works
        cursor.execute("PRAGMA foreign_keys = ON")
        
        cursor.execute("""
            DELETE FROM conversations 
            WHERE id = ? AND user_id = ?
        """, (conv_id, user_id))
        
        return cursor.rowcount > 0

def rename_conversation(conv_id: str, user_id: str, new_title: str) -> Optional[Dict]:
    """Rename a conversation."""
    now_iso = datetime.now().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE conversations 
            SET title = ?, updated_at = ? 
            WHERE id = ? AND user_id = ?
        """, (new_title, now_iso, conv_id, user_id))
        
        if cursor.rowcount == 0:
            return None
            
        return get_conversation_full(conv_id, user_id)

def add_message(conv_id: str, role: str, content: str):
    """Add a message to a conversation and update its timestamp."""
    msg_id = str(uuid.uuid4())
    now_iso = datetime.now().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO messages (id, conversation_id, role, content, timestamp)
            VALUES (?, ?, ?, ?, ?)
        """, (msg_id, conv_id, role, content, now_iso))
        
        cursor.execute("""
            UPDATE conversations 
            SET updated_at = ? 
            WHERE id = ?
        """, (now_iso, conv_id))
        
        conn.commit()


def clear_all_data():
    """Delete all conversations and messages from the database."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        # Enforce foreign keys
        cursor.execute("PRAGMA foreign_keys = ON")
        # Delete from conversations (messages will cascade delete)
        cursor.execute("DELETE FROM conversations")
        conn.commit()

