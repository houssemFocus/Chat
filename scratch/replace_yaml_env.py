import os
import glob

replacements = {
    "OLLAMA_VISION_BASE_URL": "LLMVERSE_VISION_BASE_URL",
    "OLLAMA_VISION_API_KEY": "LLMVERSE_VISION_API_KEY",
    "OLLAMA_VISION_MODEL": "LLMVERSE_VISION_MODEL",
    "OLLAMA_PDF_IMAGE_MODEL": "LLMVERSE_PDF_IMAGE_MODEL",
    "OLLAMA_EMBEDDING_MODEL": "LLMVERSE_EMBEDDING_MODEL",
    "OLLAMA_EMBEDDING_DIMENSION": "LLMVERSE_EMBEDDING_DIMENSION",
    "OLLAMA_VERIFY_SSL": "LLMVERSE_VERIFY_SSL",
    "OLLAMA_BASE_URL": "LLMVERSE_BASE_URL",
    "OLLAMA_API_KEY": "LLMVERSE_API_KEY",
    "OLLAMA_VISION_VERIFY_SSL": "LLMVERSE_VISION_VERIFY_SSL",
    "OLLAMA_VISION_ENABLE_THINKING": "LLMVERSE_VISION_ENABLE_THINKING",
    "OLLAMA_DEFAULT_MODEL": "LLMVERSE_DEFAULT_MODEL",
    "OLLAMA_CONTEXT_LENGTH": "LLMVERSE_CONTEXT_LENGTH",
    "OLLAMA_GENERATION_TOKENS": "LLMVERSE_GENERATION_TOKENS",
    "INFERENCE_BACKEND=${INFERENCE_BACKEND:-ollama}": "INFERENCE_BACKEND=${INFERENCE_BACKEND:-llmverse}",
    "EMBEDDING_BACKEND=${EMBEDDING_BACKEND:-ollama}": "EMBEDDING_BACKEND=${EMBEDDING_BACKEND:-llmverse}",
    "INFERENCE_BACKEND: \"ollama\"": "INFERENCE_BACKEND: \"llmverse\"",
    "EMBEDDING_BACKEND: \"ollama\"": "EMBEDDING_BACKEND: \"llmverse\""
}

files_to_check = (
    glob.glob("**/*.yml", recursive=True) +
    glob.glob("**/*.yaml", recursive=True) +
    glob.glob("**/Dockerfile", recursive=True) +
    glob.glob(".env*")
)

for filepath in files_to_check:
    if "venv" in filepath or "scratch" in filepath or "__pycache__" in filepath:
        continue
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception:
        continue
    
    new_content = content
    for old, new in replacements.items():
        new_content = new_content.replace(old, new)
        
    if new_content != content:
        print(f"Updating {filepath}")
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)

