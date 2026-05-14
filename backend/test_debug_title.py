import sys
import os
import re

# Set environment variables BEFORE importing ollama_service
os.environ["OLLAMA_API_HOST"] = "localhost"
os.environ["OLLAMA_API_PORT"] = "11434"

sys.path.append(os.getcwd())

from ollama_service import ollama_chat

def test_debug(user_msg):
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
            raw_content = response.get('content', '')
            print(f"Raw: '{raw_content}'")
            
            title = raw_content.strip().strip('"').strip("'")
            title = re.sub(r'<think>.*?</think>', '', title, flags=re.DOTALL).strip()
            
            if title.lower().startswith("title:"):
                title = title[6:].strip()

            is_echo = title.lower().startswith(user_msg[:20].lower())
            print(f"Is Echo: {is_echo}")
            
            if title and not is_echo:
                final = title.title()
            else:
                final = user_msg[:30].strip().title()
                if len(user_msg) > 30:
                    final += "..."
            
            print(f"Final: '{final}'")
        else:
            print(f"Failed: {response}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_cases = [
        "je veux une blague",
        "Peux-tu m'aider avec mon code?"
    ]
    for case in test_cases:
        test_debug(case)
