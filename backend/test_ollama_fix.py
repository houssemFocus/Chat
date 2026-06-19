
import os
import sys
import json

# Add current directory to path so we can import llmverse_service
sys.path.append(os.getcwd())

# Force environment variables for local test
os.environ['LLMVERSE_BASE_URL'] = 'http://127.0.0.1:11434'
os.environ['LLMVERSE_VISION_BASE_URL'] = 'http://127.0.0.1:11434'
os.environ['LLMVERSE_DEFAULT_MODEL'] = 'qwen3.5:35b'
os.environ['LLMVERSE_VISION_MODEL'] = 'qwen3-vl:8b'

from llmverse_service import llmverse_chat_stream, llmverse_vision_chat_stream

def test_chat_stream():
    print("\n--- Testing llmverse_chat_stream (Native Ollama API) ---")
    messages = [{"role": "user", "content": "Say hello in one word."}]
    system_prompt = "You are a helpful assistant."
    
    try:
        found_content = False
        for chunk in llmverse_chat_stream(
            messages=messages,
            model="qwen3.5:35b",
            system_prompt=system_prompt,
            enable_thinking=False
        ):
            if chunk.get('type') == 'content':
                print(f"Content chunk: {chunk.get('content')}")
                found_content = True
            elif chunk.get('type') == 'error':
                print(f"Error: {chunk.get('error')}")
                return False
        
        if found_content:
            print("âœ“ Success: Received content from chat stream.")
            return True
        else:
            print("âœ— Failure: No content received.")
            return False
    except Exception as e:
        print(f"âœ— Exception: {str(e)}")
        return False

def test_vision_stream():
    print("\n--- Testing llmverse_vision_chat_stream (Native Ollama API) ---")
    # Using a simple text message to test the signature and connectivity
    messages = [{"role": "user", "content": "What is in this image? (Test without actual image)"}]
    system_prompt = "You are a vision expert."
    
    try:
        found_content = False
        for chunk in llmverse_vision_chat_stream(
            messages=messages,
            model="qwen3-vl:8b",
            system_prompt=system_prompt,
            enable_thinking=False
        ):
            if chunk.get('type') == 'content':
                print(f"Content chunk: {chunk.get('content')}")
                found_content = True
            elif chunk.get('type') == 'error':
                print(f"Error: {chunk.get('error')}")
                return False
        
        if found_content:
            print("âœ“ Success: Received content from vision stream.")
            return True
        else:
            print("âœ— Failure: No content received.")
            return False
    except Exception as e:
        print(f"âœ— Exception: {str(e)}")
        return False

if __name__ == "__main__":
    chat_ok = test_chat_stream()
    vision_ok = test_vision_stream()
    
    if chat_ok and vision_ok:
        print("\n=== ALL TESTS PASSED ===")
        sys.exit(0)
    else:
        print("\n=== SOME TESTS FAILED ===")
        sys.exit(1)
