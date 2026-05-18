import os
import json
from database_oracle import get_db_connection, OracleDictCursorWrapper, init_database

def check():
    print("---------------------------------------------------------")
    print("[Check] Port Note: 1521 is the Database Listener (Correct for this script)")
    print("[Check] Port Note: 5500 is the EM Express Web UI (Logged in as SYS)")
    print("---------------------------------------------------------")
    
    print("[Check] Initializing Oracle Database Schema...")
    if init_database():
        print("[Check] Database initialization successful")
    else:
        print("[Check] Database initialization FAILED")
        return

    print("[Check] Verifying tables...")
    try:
        with get_db_connection() as conn:
            cursor = OracleDictCursorWrapper(conn.cursor())
            # Check if messages table exists now
            cursor.execute("SELECT COUNT(*) as cnt FROM messages")
            row = cursor.fetchone()
            print(f"[Check] Found {row['cnt']} messages in table")
            
            cursor.execute("SELECT table_name FROM user_tables FETCH FIRST 5 ROWS ONLY")
            tables = cursor.fetchall()
            print("[Check] Sample tables found:")
            for t in tables:
                print(f" - {t['table_name']}")
    except Exception as e:
        print(f"[Check] Error during verification: {e}")

if __name__ == '__main__':
    check()
