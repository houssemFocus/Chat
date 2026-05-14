
import sys
import os
import json
from unittest.mock import MagicMock, patch

# Add backend to path
sys.path.append(os.path.abspath('e:/FOCUS/Chatapp (2)/Chatapp/backend'))

# Mock llm_config before importing ollama_service
sys.modules['llm_config'] = MagicMock()
import llm_config

# Setup mock return values
llm_config.get_ollama_vision_base_url.return_value = "http://mock-url"
llm_config.get_ollama_vision_request_headers.return_value = {}
llm_config.get_ollama_vision_verify_ssl.return_value = False
llm_config.get_ollama_vision_enable_thinking.return_value = True # Default from config

import ollama_service

def verify_payload_construction():
    print("Verifying payload construction...")
    
    # Mock httpx to capture the request
    with patch('httpx.Client') as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.__enter__.return_value = mock_client
        mock_stream = MagicMock()
        mock_client.stream.return_value = mock_stream
        mock_stream.__enter__.return_value = mock_stream
        mock_stream.iter_lines.return_value = [] # Return empty iterator to stream nothing

        # Case 1: enable_thinking explicitly True
        print("\nTest Case 1: enable_thinking=True")
        list(ollama_service.ollama_vision_chat_stream(
            messages=[{'role': 'user', 'content': 'test'}],
            model='test-model',
            enable_thinking=True
        ))
        
        # Verify call args
        call_args = mock_client.stream.call_args
        if call_args:
            _, kwargs = call_args
            payload = kwargs.get('json', {})
            print(f"Payload 'think' value: {payload.get('think')}")
            if payload.get('think') is True:
                print("PASS: think is True")
            else:
                print(f"FAIL: think is {payload.get('think')}, expected True")
        else:
            print("FAIL: No call made")

        # Case 2: enable_thinking explicitly False
        print("\nTest Case 2: enable_thinking=False")
        list(ollama_service.ollama_vision_chat_stream(
            messages=[{'role': 'user', 'content': 'test'}],
            model='test-model',
            enable_thinking=False
        ))
        
        # Verify call args
        call_args = mock_client.stream.call_args
        if call_args:
            _, kwargs = call_args
            payload = kwargs.get('json', {})
            print(f"Payload 'think' value: {payload.get('think')}")
            if payload.get('think') is False:
                print("PASS: think is False")
            else:
                print(f"FAIL: think is {payload.get('think')}, expected False")
        else:
            print("FAIL: No call made")
            
        # Case 3: enable_thinking None (should use default True)
        print("\nTest Case 3: enable_thinking=None (Default)")
        list(ollama_service.ollama_vision_chat_stream(
            messages=[{'role': 'user', 'content': 'test'}],
            model='test-model',
            enable_thinking=None
        ))
        
        # Verify call args
        call_args = mock_client.stream.call_args
        if call_args:
            _, kwargs = call_args
            payload = kwargs.get('json', {})
            print(f"Payload 'think' value: {payload.get('think')}")
            if payload.get('think') is True:
                print("PASS: think is True (Default)")
            else:
                print(f"FAIL: think is {payload.get('think')}, expected True")
        else:
            print("FAIL: No call made")

if __name__ == "__main__":
    verify_payload_construction()
