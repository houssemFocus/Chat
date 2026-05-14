
import json
import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# Add the backend directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app

class TestMiniVerseStreamingOptions(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.miniverse_id = "test_miniverse"

    @patch('app.db_get_miniverse')
    @patch('app.db_save_conversation')
    @patch('app.db_get_conversation_messages')
    @patch('app.ollama_chat_stream')
    @patch('app.save_message')
    def test_streaming_with_reasoning_toggle(self, mock_save_message, mock_llm_stream, mock_get_messages, mock_save_conv, mock_get_mv):
        # Mock database calls
        mock_get_mv.return_value = {
            "id": self.miniverse_id,
            "name": "Test Mini Verse",
            "system_prompt": "You are a test assistant.",
            "enable_web_search": False,
            "domain": "general"
        }
        mock_get_messages.return_value = []
        
        # Mock LLM stream
        mock_llm_stream.return_value = iter([
            {'type': 'thinking', 'thinking': 'I am thinking...'},
            {'type': 'content', 'content': 'Hello world!'}
        ])

        # Test with enableReasoning: True
        payload = {
            "messages": [{"role": "user", "content": "Hi"}],
            "enableReasoning": True,
            "conversationId": "test_conv"
        }
        
        response = self.app.post(f'/api/miniverses/{self.miniverse_id}/chat/stream', 
                                 data=json.dumps(payload),
                                 content_type='application/json')
        
        self.assertEqual(response.status_code, 200)
        
        # Verify ollama_chat_stream was called with enable_thinking=True
        mock_llm_stream.assert_called_with(
            messages=[{"role": "user", "content": "Hi"}],
            temperature=0.3,
            max_tokens=unittest.mock.ANY,
            system_prompt=unittest.mock.ANY,
            enable_thinking=True
        )

        # Test with enableReasoning: False
        payload["enableReasoning"] = False
        response = self.app.post(f'/api/miniverses/{self.miniverse_id}/chat/stream', 
                                 data=json.dumps(payload),
                                 content_type='application/json')
        
        # Verify ollama_chat_stream was called with enable_thinking=False
        mock_llm_stream.assert_called_with(
            messages=[{"role": "user", "content": "Hi"}],
            temperature=0.3,
            max_tokens=unittest.mock.ANY,
            system_prompt=unittest.mock.ANY,
            enable_thinking=False
        )

if __name__ == '__main__':
    unittest.main()
