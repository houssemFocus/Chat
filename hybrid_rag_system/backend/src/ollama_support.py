import numpy as np
import ollama
import base64
import io
import json
from pathlib import Path

from typing import AsyncIterator

# Configuration for Ollama
# You can change these defaults via config.py or env vars later
DEFAULT_OLLAMA_HOST = "http://localhost:11434"

async def ollama_model_complete(
    prompt, system_prompt=None, history_messages=[], keyword_extraction=False, **kwargs
) -> str | AsyncIterator[str]:
    from . import config
    
    model_name = kwargs.get("model", "mistral") # Default to mistral if not passed
    host = kwargs.get("host", DEFAULT_OLLAMA_HOST)

    client_kwargs = {"host": host}
    if config.OLLAMA_API_KEY:
        client_kwargs["headers"] = {"Authorization": f"Bearer {config.OLLAMA_API_KEY}"}
    if not config.OLLAMA_VERIFY_SSL:
        client_kwargs["verify"] = False

    # Prioritize values from .env (config.py)
    context_size = config.OLLAMA_LLM_CONTEXT
    max_tokens = config.OLLAMA_MAX_NEW_TOKENS
    
    # Construct messages for Ollama
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
        print(f"🔒 SYSTEM PROMPT ACTIVE: {system_prompt[:100]}...")
    if history_messages:
        messages.extend(history_messages)
    messages.append({"role": "user", "content": prompt})

    print("-" * 50)
    print(f"🚀 CALLING OLLAMA LLM ({model_name})")
    print(f"PROMPT LENGTH: {len(prompt)} | MAX TOKENS: {max_tokens} | CONTEXT: {context_size}")
    
    # Extract and log context chunks if present in prompt
    if "---Context---" in prompt and "---User Question---" in prompt:
        try:
            context_part = prompt.split("---Context---")[1].split("---User Question---")[0].strip()
            print(f"📦 RETRIEVED CONTEXT CHUNKS:\n{context_part}\n")
        except Exception:
            pass
            
    # Always log full prompt if it's not too giant, or just a sample
    # if len(prompt) < 2000:
    #     print(f"📝 FULL PROMPT:\n{prompt}")
    # else:
    #     print(f"📝 PROMPT PREVIEW:\n{prompt[:1000]}...")
    print("-" * 50)
    
    # NEW: Save final prompt to a dedicated log file for user inspection
    try:
        from datetime import datetime
        from . import config
        log_dir = config.LOGS_DIR
        print(f"📁 Ensuring log directory exists: {log_dir}")
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "last_ollama_prompt.txt"
        
        with open(log_file, "w", encoding="utf-8") as f:
            # We want the log to be as clean as possible
            # But keep a header for timing context
            f.write(f"# INFERENCE AT {datetime.now().isoformat()} | MODEL: {model_name}\n")
            if system_prompt:
                f.write(f"SYSTEM PROMPT:\n{system_prompt}\n")
                f.write("=" * 50 + "\n")
            f.write(prompt)
            f.write("\n" + "=" * 50 + "\n")
            
        # Also append to a historical log
        with open(log_dir / "ollama_history.log", "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now().isoformat()}] Model: {model_name} | Length: {len(prompt)}\n")
            
        print(f"💾 Full prompt saved to: {log_file}")
    except Exception as log_err:
        import traceback
        print(f"⚠️  Failed to save prompt log: {log_err}")
        traceback.print_exc()
    
    try:
        client = ollama.AsyncClient(**client_kwargs)
        if kwargs.get("stream", False):
            # Streaming mode - Define inner generator
            async def generate_response():
                stream = await client.chat(
                    model=model_name, 
                    messages=messages,
                    options={
                        "num_ctx": context_size,
                        "num_predict": max_tokens
                    },
                    stream=True
                )
                
                async for chunk in stream:
                    if 'message' in chunk and 'content' in chunk['message']:
                         yield chunk['message']['content']
                         
            return generate_response()
                     
        else:
            # Non-streaming mode (original)
            response = await client.chat(
                model=model_name, 
                messages=messages,
                options={
                    "num_ctx": context_size,
                    "num_predict": max_tokens
                }
            )
            content = response["message"]["content"]
            
            print(f"Ollama LLM responded with {len(content)} characters.")
            
            # Post-processing to handle models that wrap output in markdown blocks
            # 1. Try to find content between ```json and ``` or just ``` and ```
            import re
            json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', content)
            if json_match:
                content = json_match.group(1).strip()
            else:
                # 2. If no code block, but content starts with ``` (handled by old logic)
                if content.startswith("```"):
                    lines = content.split("\n")
                    if lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].startswith("```"):
                        lines = lines[:-1]
                    content = "\n".join(lines).strip()
                
            return content.strip()
    except Exception as e:
        print(f"Error calling Ollama LLM: {e}")
        return ""

async def ollama_embedding(texts: list[str], **kwargs) -> np.ndarray:
    from . import config
    
    model_name = kwargs.get("model", "nomic-embed-text") # Default embedding
    host = kwargs.get("host", DEFAULT_OLLAMA_HOST)
    
    client_kwargs = {"host": host}
    if config.OLLAMA_API_KEY:
        client_kwargs["headers"] = {"Authorization": f"Bearer {config.OLLAMA_API_KEY}"}
    if not config.OLLAMA_VERIFY_SSL:
        client_kwargs["verify"] = False
    context_size = kwargs.get("num_ctx", config.OLLAMA_EMBED_CONTEXT)
    
    # Truncate texts that are too long
    # For mxbai-embed-large: context_size = 512 tokens
    # Use aggressive safety margin because:
    # 1. Token estimation is approximate
    # 2. Ollama may add special tokens
    # 3. Better to truncate than to fail
    safety_margin = 200  # Increased from 100 for extra safety
    max_length = max(50, context_size - safety_margin)  # Ensure at least 50 tokens
    
    processed_texts = []
    for text in texts:
        # Conservative token estimation: 1 token ≈ 3 characters (was 4)
        # This accounts for longer words and special characters
        estimated_tokens = len(text) // 3
        if estimated_tokens > max_length:
            # Truncate to max_length tokens (conservative estimate)
            truncated_text = text[:max_length * 3]
            processed_texts.append(truncated_text)
            print(f"⚠️  Truncated text from ~{estimated_tokens} to ~{max_length} tokens (chars: {len(text)} → {len(truncated_text)})")
        else:
            processed_texts.append(text)
    
    embeddings = []
    print(f"Embedding {len(processed_texts)} texts using {model_name}...")
    
    try:
        # Try batch embedding first (most efficient)
        client = ollama.AsyncClient(**client_kwargs)
        response = await client.embed(
            model=model_name, 
            input=processed_texts,
            options={"num_ctx": context_size}
        )
        embeddings = response["embeddings"]
        print(f"✅ Done embedding {len(processed_texts)} texts (batch mode).")
        
    except Exception as e:
        print(f"⚠️  Batch embedding failed: {e}. Trying smaller batches...")
        
        # Fallback 1: Process in smaller batches of 5
        client = ollama.AsyncClient(**client_kwargs)
        batch_size = 5
        for i in range(0, len(processed_texts), batch_size):
            batch = processed_texts[i:i+batch_size]
            try:
                response = await client.embed(
                    model=model_name,
                    input=batch,
                    options={"num_ctx": context_size}
                )
                embeddings.extend(response["embeddings"])
                print(f"📦 Embedded batch {i//batch_size + 1}/{(len(processed_texts)-1)//batch_size + 1}")
                
            except Exception as batch_error:
                print(f"⚠️  Batch {i//batch_size + 1} failed: {batch_error}. Processing individually...")
                
                # Fallback 2: Process one by one
                for text in batch:
                    try:
                        response = await client.embeddings(
                            model=model_name,
                            prompt=text,
                            options={"num_ctx": context_size}
                        )
                        embeddings.append(response["embedding"])
                        
                    except Exception as single_error:
                        print(f"❌ Failed to embed text (length: {len(text)} chars): {single_error}")
                        # Use zero vector as fallback to prevent pipeline crash
                        # Dimension: 1024 for mxbai-embed-large, 768 for nomic-embed-text
                        fallback_dim = 1024 if "mxbai" in model_name else 768
                        embeddings.append([0.0] * fallback_dim)
                        print(f"⚠️  Using zero vector fallback (dim: {fallback_dim})")
        
        print(f"✅ Done embedding {len(processed_texts)} texts (fallback mode).")
            
    return np.array(embeddings)

async def ollama_image_caption(image_bytes: bytes, model: str = "gemma:4b") -> str:
    """
    Generates a caption for an image using a VLM model via Ollama.
    """
    from . import config
    client_kwargs = {"host": config.OLLAMA_HOST}
    if config.OLLAMA_API_KEY:
        client_kwargs["headers"] = {"Authorization": f"Bearer {config.OLLAMA_API_KEY}"}
    if not config.OLLAMA_VERIFY_SSL:
        client_kwargs["verify"] = False
        
    try:
        client = ollama.AsyncClient(**client_kwargs)
        response = await client.chat(
            model=model,
            messages=[
                {
                    'role': 'user',
                    'content': 'Describe this image in detail. Identify if it is a figure, diagram, or photo. Provide a caption starting with "Figure:" or "Image:" followed by the description.',
                    'images': [image_bytes]
                }
            ]
        )
        return response['message']['content']
    except Exception as e:
        print(f"Error describing image with Ollama ({model}): {e}")
        return "[Error generating image description]"
