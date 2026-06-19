import os
import glob

replacements = {
    "ollama_service": "llmverse_service",
    "ollama_chat_stream": "llmverse_chat_stream",
    "ollama_chat": "llmverse_chat",
    "ollama_vision_chat_stream": "llmverse_vision_chat_stream",
    "ollama_vision_chat": "llmverse_vision_chat",
    "get_ollama_base_url": "get_llmverse_base_url",
    "get_ollama_api_key": "get_llmverse_api_key",
    "get_ollama_verify_ssl": "get_llmverse_verify_ssl",
    "get_ollama_request_headers": "get_llmverse_request_headers",
    "get_ollama_client_kwargs": "get_llmverse_client_kwargs",
    "get_ollama_vision_base_url": "get_llmverse_vision_base_url",
    "get_ollama_vision_api_key": "get_llmverse_vision_api_key",
    "get_ollama_vision_verify_ssl": "get_llmverse_vision_verify_ssl",
    "get_ollama_vision_request_headers": "get_llmverse_vision_request_headers",
    "get_ollama_vision_enable_thinking": "get_llmverse_vision_enable_thinking",
    "OLLAMA_DEFAULT_MODEL": "LLMVERSE_DEFAULT_MODEL",
    "OLLAMA_BASE_URL": "LLMVERSE_BASE_URL",
    "OLLAMA_API_KEY": "LLMVERSE_API_KEY",
    "OLLAMA_VERIFY_SSL": "LLMVERSE_VERIFY_SSL",
    "OLLAMA_VISION_VERIFY_SSL": "LLMVERSE_VISION_VERIFY_SSL",
    "OLLAMA_VISION_ENABLE_THINKING": "LLMVERSE_VISION_ENABLE_THINKING",
    "get_ollama_client": "get_llmverse_client",
    "get_ollama_vision_client": "get_llmverse_vision_client",
    "clear_ollama_clients": "clear_llmverse_clients",
}

for filepath in glob.glob("**/*.py", recursive=True):
    if "venv" in filepath or "scratch" in filepath:
        continue
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    new_content = content
    for old, new in replacements.items():
        new_content = new_content.replace(old, new)
        
    if new_content != content:
        print(f"Updating {filepath}")
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)

if os.path.exists("ollama_service.py"):
    print("Renaming ollama_service.py to llmverse_service.py")
    os.rename("ollama_service.py", "llmverse_service.py")

