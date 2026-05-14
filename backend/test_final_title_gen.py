import sys
import os
import re

# Set environment variables BEFORE importing ollama_service
os.environ["OLLAMA_API_HOST"] = "localhost"
os.environ["OLLAMA_API_PORT"] = "11434"

sys.path.append(os.getcwd())

from ollama_service import ollama_chat

def test_final_implementation(user_msg):
    model = "qwen3:0.6b"
    system_prompt = (
        "You are a professional editor. Summarize the user message into a short, creative, title-cased summary (3-5 words). "
        "Return ONLY the title. Do not repeat the input exactly.\n\n"
        "Examples:\n"
        "Input: 'Hello'\nTitle: Friendly Greeting\n"
        "Input: 'Why is the sky blue?'\nTitle: Atmosphere Physics\n"
        "Input: 'Write a python script to sort a list'\nTitle: Python List Sorting\n"
        "Input: 'je veux une blague'\nTitle: Blague Souhaitée"
    )
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Input: '{user_msg[:500]}'\nTitle:"}
    ]
    
    print(f"\n--- Testing: '{user_msg}' ---")
    try:
        response = ollama_chat(messages, model=model, temperature=0.3, max_tokens=20)
        if response and response.get('success'):
            title = response.get('content', '').strip().strip('"').strip("'")
            
            # Remove <think> tags if present
            title = re.sub(r'<think>.*?</think>', '', title, flags=re.DOTALL).strip()
            
            # Clean up the output - remove "Title:" prefix if model included it
            if title.lower().startswith("title:"):
                title = title[6:].strip()

            # Ensure the title is not just an echo
            is_echo = title.lower().startswith(user_msg[:20].lower())
            
            if title and not is_echo:
                title = title.title()
            else:
                title = user_msg[:30].strip().title()
                if len(user_msg) > 30:
                    title += "..."
            
            print(f"Result: {title}")
        else:
            print(f"Failed: {response}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_cases = [
        "Why is the sky blue?",
        "write a python script to sort a list",
        "je veux une blague",
        "Hello there",
        "What is the capital of France?",
        "Peux-tu m'aider avec mon code?"
    ]
    
    print("=== TESTING FINAL IMPLEMENTATION LOGIC ===")
    for case in test_cases:
        test_final_implementation(case)
