import sys
import os

# Set environment variables BEFORE importing ollama_service
os.environ["OLLAMA_API_HOST"] = "localhost"
os.environ["OLLAMA_API_PORT"] = "11434"

sys.path.append(os.getcwd())

from ollama_service import ollama_chat, get_ollama_base_url

def test_prompt(user_msg):
    model = "qwen3:0.6b"
    prompt = f"Generate a very short, concise title (3-5 words) for this chat based on the following user message. Do not use quotes. Return ONLY the title.\n\nUser message: {user_msg[:500]}"
    
    messages = [
        {
            "role": "system", 
            "content": "You are a helpful assistant. Generate a short, concise title (max 5 words) for the user's input. Do not use quotes. Return ONLY the title."
        },
        {"role": "user", "content": prompt}
    ]
    
    print(f"\n--- Testing: '{user_msg}' ---")
    try:
        response = ollama_chat(messages, model=model)
        if response and response.get('success'):
            print(f"Content: {response.get('content')}")
        else:
            print(f"Failed: {response}")
    except Exception as e:
        print(f"Error: {e}")

def test_forceful_prompt(user_msg):
    model = "qwen3:0.6b"
    messages = [
        {
            "role": "system", 
            "content": "You are a creative editor. Rephrase the user's message into a professional, title-cased summary (3-5 words). Do not repeat the user's words exactly if possible. Return ONLY the title. No quotes."
        },
        {"role": "user", "content": user_msg[:500]}
    ]
    
    print(f"\n--- Forceful Testing: '{user_msg}' ---")
    try:
        response = ollama_chat(messages, model=model)
        if response and response.get('success'):
            print(f"Forceful Content: {response.get('content')}")
        else:
            print(f"Forceful Failed: {response}")
    except Exception as e:
        print(f"Forceful Error: {e}")

def test_direct_summary_prompt(user_msg):
    model = "qwen3:0.6b"
    messages = [
        {
            "role": "system", 
            "content": "You are a summary bot. Give a 3 word title for the user's message. Do not repeat the message. Return ONLY the title."
        },
        {"role": "user", "content": f"Message: \"{user_msg}\"\nTitle:"}
    ]
    
    print(f"\n--- Direct Testing: '{user_msg}' ---")
    try:
        response = ollama_chat(messages, model=model, temperature=0.7)
        if response and response.get('success'):
            print(f"Direct Content: {response.get('content')}")
        else:
            print(f"Direct Failed: {response}")
    except Exception as e:
        print(f"Direct Error: {e}")

def test_few_shot_prompt(user_msg):
    model = "qwen3:0.6b"
    messages = [
        {
            "role": "system", 
            "content": "You are a professional editor. Summarize the user message into a short, creative, title-cased summary (3-5 words). Return ONLY the title. Do not repeat the input exactly.\n\nExamples:\nInput: 'Hello'\nTitle: Friendly Greeting\nInput: 'Why is the sky blue?'\nTitle: Atmosphere Physics\nInput: 'Write a python script to sort a list'\nTitle: Python List Sorting\nInput: 'je veux une blague'\nTitle: Blague Souhaitée"
        },
        {"role": "user", "content": f"Input: '{user_msg}'\nTitle:"}
    ]
    
    print(f"\n--- Few-Shot Testing: '{user_msg}' ---")
    try:
        response = ollama_chat(messages, model=model)
        if response and response.get('success'):
            print(f"Few-Shot Content: {response.get('content')}")
        else:
            print(f"Few-Shot Failed: {response}")
    except Exception as e:
        print(f"Few-Shot Error: {e}")

if __name__ == "__main__":
    test_cases = [
        "Why is the sky blue?",
        "write a python script to sort a list",
        "je veux une blague",
        "Hello there",
        "What is the capital of France?",
        "Peux-tu m'aider avec mon code?"
    ]
    
    print("=== TESTING CURRENT IMPLEMENTATION ===")
    for case in test_cases:
        test_prompt(case)

    print("\n=== TESTING FORCEFUL PROMPT ===")
    for case in test_cases:
        test_forceful_prompt(case)

    print("\n=== TESTING FEW-SHOT PROMPT ===")
    for case in test_cases:
        test_few_shot_prompt(case)

    print("\n=== TESTING DIRECT SUMMARY PROMPT ===")
    for case in test_cases:
        test_direct_summary_prompt(case)
