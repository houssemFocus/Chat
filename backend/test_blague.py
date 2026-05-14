import sys
import os
import re

os.environ["OLLAMA_API_HOST"] = "localhost"
os.environ["OLLAMA_API_PORT"] = "11434"

sys.path.append(os.getcwd())
from ollama_service import ollama_chat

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

cases = ["je veux une blague", "raconte moi une blague"]

for case in cases:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Input: '{case}'\nTitle:"}
    ]
    print(f"\n--- Case: '{case}' ---")
    response = ollama_chat(messages, model=model, temperature=0.1, max_tokens=20)
    if response and response.get('success'):
        print(f"Content: '{response.get('content')}'")
    else:
        print(f"Failed: {response}")
