import json
import httpx
import re

# Direct Ollama call to avoid import issues
OLLAMA_URL = "http://172.21.29.2:11434/v1"
MODEL = "qwen3:32b"
API_KEY = "ATJ-OLLAMA-0d28d0acdf159a00b22ed8b28ffef456-wE4HtBADSkZhJSGa-PROD-2026"

def direct_ollama_chat(messages, temperature=0.3):
    try:
        payload = {
            "model": MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 20,
            "stream": False
        }
        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }
        response = httpx.post(f"{OLLAMA_URL}/chat/completions", json=payload, headers=headers, timeout=30.0)
        response.raise_for_status()
        data = response.json()
        return data['choices'][0]['message']['content']
    except Exception as e:
        return f"ERROR: {e}"

def test_prompt(name, system, user_msg):
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_msg}
    ]
    print(f"\n--- Strategy: {name} | Input: '{user_msg}' ---")
    result = direct_ollama_chat(messages)
    print(f"Result: '{result}'")

test_cases = ["je veux une blague", "Peux-tu m'aider avec mon code?", "Hi"]

strategies = [
    {
        "name": "Super Simple",
        "system": "Summarize into 3 words. Do not repeat the input.",
        "user": lambda m: f"'{m}'"
    },
    {
        "name": "Topic Style",
        "system": "Give a short topic name for this message.",
        "user": lambda m: f"Message: {m}\nTopic:"
    },
    {
        "name": "Intent Based",
        "system": "Rephrase the user intent into a 3-word title. Example: 'I want a joke' -> 'Joke Request'.",
        "user": lambda m: f"Intent: {m}\nTitle:"
    }
]

for strategy in strategies:
    print(f"\n=== Testing Strategy: {strategy['name']} ===")
    for case in test_cases:
        test_prompt(strategy['name'], strategy['system'], strategy['user'](case))
