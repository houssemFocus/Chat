import sys
import os
import json
import uuid
import time
from unittest.mock import MagicMock, patch

# Add the backend directory to sys.path so we can import app and database
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Mock environment variables and dependencies before importing app
os.environ['DATABASE_URL'] = 'postgresql://user:pass@localhost:5432/dbname' # Dummy URL

with patch('database_pg.get_db_connection'), \
     patch('database_pg.init_database'), \
     patch('flask.session', {}), \
     patch('auth_middleware.get_current_user') as mock_get_user:
    
    # Configure mock user
    mock_get_user.return_value = {'id': 1, 'username': 'testuser'}
    
    from app import app
    from database_pg import MiniVerseDatabase

    def test_miniverse_chat_persistence():
        print("Testing Mini Verse chat persistence fix...")
        
        miniverse_id = "test_mv_1"
        conversation_id = "pending_conv_123"
        user_message_id = "user_msg_456"
        user_content = "Hello Mini Verse!"
        
        # Mock MiniVerseDatabase methods
        with patch.object(MiniVerseDatabase, 'get_mini_verse') as mock_get_mv, \
             patch.object(MiniVerseDatabase, 'get_conversation') as mock_get_conv, \
             patch.object(MiniVerseDatabase, 'create_conversation') as mock_create_conv, \
             patch.object(MiniVerseDatabase, 'save_message') as mock_save_msg, \
             patch('app.get_miniverse_rag_service'), \
             patch('app.WebSearchRAG.search_with_rag'), \
             patch('httpx.Client') as mock_httpx:
            
            # Setup mocks
            mock_get_mv.return_value = {
                'id': miniverse_id, 
                'name': 'Test MV', 
                'domain': 'test',
                'enable_web_search': False
            }
            mock_get_conv.return_value = None # Simulate new conversation
            mock_save_msg.return_value = True
            mock_create_conv.return_value = True
            
            # Mock the streaming response from Ollama
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.iter_lines.return_value = [
                json.dumps({'message': {'role': 'assistant', 'content': 'Hello back!'}}).encode('utf-8'),
                json.dumps({'done': True, 'prompt_eval_count': 10, 'eval_count': 20}).encode('utf-8')
            ]
            
            mock_client = MagicMock()
            mock_client.stream.return_value.__enter__.return_value = mock_response
            mock_httpx.return_value.__enter__.return_value = mock_client

            # Create test client
            with app.test_client() as client:
                # Simulate the POST request from frontend
                response = client.post(
                    f'/api/miniverses/{miniverse_id}/chat/stream',
                    json={
                        'messages': [{'role': 'user', 'content': user_content}],
                        'conversationId': conversation_id,
                        'userMessageId': user_message_id,
                        'useRag': False
                    }
                )
                
                # Consume the stream to trigger the logic
                for chunk in response.response:
                    pass
                
                # Verify Logic
                
                # 1. Check if it tried to get the conversation
                mock_get_conv.assert_called()
                
                # 2. Check if it tried to create the conversation (since it didn't exist)
                mock_create_conv.assert_called_with(conversation_id, miniverse_id, 1, user_content[:50])
                
                # 3. Check if it saved the USER message
                # It should be called twice: once for user, once for assistant
                save_calls = mock_save_msg.call_args_list
                user_save_call = [call for call in save_calls if call.args[2] == 'user']
                assistant_save_call = [call for call in save_calls if call.args[2] == 'assistant']
                
                assert len(user_save_call) > 0, "User message was not saved!"
                assert user_save_call[0].args[0] == conversation_id
                assert user_save_call[0].args[1] == user_message_id
                assert user_save_call[0].args[3] == user_content
                
                assert len(assistant_save_call) > 0, "Assistant message was not saved!"
                assert assistant_save_call[0].args[0] == conversation_id
                assert assistant_save_call[0].args[3] == "Hello back!"
                
                print("✓ Verification successful: All persistence logic triggered correctly.")

    if __name__ == "__main__":
        try:
            test_miniverse_chat_persistence()
        except Exception as e:
            print(f"✗ Verification failed: {str(e)}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
