import sys
import os
import json
from unittest.mock import MagicMock, patch

# Add current dir to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Mock complex dependencies
sys.modules['flask'] = MagicMock()
sys.modules['flask_cors'] = MagicMock()
sys.modules['file_processors'] = MagicMock()
sys.modules['langchain_ollama'] = MagicMock()
sys.modules['langchain_core'] = MagicMock()
sys.modules['langchain_core.messages'] = MagicMock()
sys.modules['auth_middleware'] = MagicMock()
sys.modules['ad_auth'] = MagicMock()
sys.modules['file_storage'] = MagicMock()
sys.modules['web_search'] = MagicMock()
sys.modules['rag_service'] = MagicMock()
sys.modules['miniverse_rag_service'] = MagicMock()
sys.modules['document_generator'] = MagicMock()
sys.modules['ollama_service'] = MagicMock()
sys.modules['llm_config'] = MagicMock()
sys.modules['psycopg2'] = MagicMock()
sys.modules['psycopg2.extras'] = MagicMock()

# Force environment variables for database_pg
os.environ['DATABASE_URL'] = 'postgresql://user:pass@localhost:5432/dbname'

import database_pg

def test_db_methods():
    print("Verifying MiniVerseDatabase methods in database_pg.py...")
    mv_db = database_pg.MiniVerseDatabase
    
    # Check if get_conversation exists
    assert hasattr(mv_db, 'get_conversation'), "get_conversation missing!"
    
    # Mock connection
    with patch('database_pg.get_db_connection') as mock_conn_ctx:
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn_ctx.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        # Test get_conversation
        mock_cursor.fetchone.return_value = {'id': 'c1', 'title': 'T1'}
        res = mv_db.get_conversation('c1', 1)
        assert res['id'] == 'c1'
        # The actual SQL uses %s which is fine for PG
        print("✓ get_conversation verified")
        
        # Test create_conversation
        res = mv_db.create_conversation('c1', 'mv1', 1, 'Title')
        assert res is True
        print("✓ create_conversation verified")
        
        # Test save_message
        res = mv_db.save_message('c1', 'm1', 'user', 'content', 123456789)
        assert res is True
        print("✓ save_message verified")
        
    print("✓ MiniVerseDatabase verification successful.")

if __name__ == "__main__":
    try:
        test_db_methods()
    except Exception as e:
        print(f"✗ Verification failed: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
