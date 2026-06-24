import numpy as np
import json
import io
from pathlib import Path
from typing import AsyncIterator
from openai import AsyncOpenAI
import httpx

async def openai_model_complete(
    prompt, system_prompt=None, history_messages=[], **kwargs
) -> str | AsyncIterator[str]:
    from . import config
    
    model_name = kwargs.get("model", config.LLM_MODEL)
    base_url = getattr(config, "OPENAI_BASE_URL", "http://localhost:8000/v1")
    api_key = getattr(config, "OPENAI_API_KEY", "EMPTY")

    # Construct messages
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
        print(f"🔒 SYSTEM PROMPT ACTIVE: {system_prompt[:100]}...")
    if history_messages:
        messages.extend(history_messages)
    messages.append({"role": "user", "content": prompt})

    context_size = getattr(config, "OLLAMA_LLM_CONTEXT", 8192)
    max_tokens = getattr(config, "OLLAMA_MAX_NEW_TOKENS", 1024)

    print("-" * 50)
    print(f"🚀 CALLING OPENAI LLM ({model_name})")
    print(f"PROMPT LENGTH: {len(prompt)} | MAX TOKENS: {max_tokens} | CONTEXT: {context_size}")

    if "---Context---" in prompt and "---User Question---" in prompt:
        try:
            context_part = prompt.split("---Context---")[1].split("---User Question---")[0].strip()
            print(f"📦 RETRIEVED CONTEXT CHUNKS:\n{context_part}\n")
        except Exception:
            pass

    print("-" * 50)
    
    # Save final prompt to a dedicated log file
    try:
        from datetime import datetime
        log_dir = config.LOGS_DIR
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "last_openai_prompt.txt"
        
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(f"# INFERENCE AT {datetime.now().isoformat()} | MODEL: {model_name}\n")
            if system_prompt:
                f.write(f"SYSTEM PROMPT:\n{system_prompt}\n")
                f.write("=" * 50 + "\n")
            f.write(prompt)
            f.write("\n" + "=" * 50 + "\n")
            
        with open(log_dir / "openai_history.log", "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now().isoformat()}] Model: {model_name} | Length: {len(prompt)}\n")
            
        print(f"💾 Full prompt saved to: {log_file}")
    except Exception as log_err:
        print(f"⚠️  Failed to save prompt log: {log_err}")

    verify_ssl = getattr(config, "OLLAMA_VERIFY_SSL", False)
    http_client = httpx.AsyncClient(verify=verify_ssl)
    client = AsyncOpenAI(api_key=api_key, base_url=base_url, http_client=http_client)
    stream_req = kwargs.get("stream", False)

    try:
        if stream_req:
            async def generate_response():
                stream = await client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    max_tokens=max_tokens,
                    stream=True,
                    extra_body={"n_ctx": context_size, "num_ctx": context_size}
                )
                accumulated_response = ""
                has_emitted_think_start = False
                has_emitted_think_end = False
                
                async for chunk in stream:
                    if chunk.choices and len(chunk.choices) > 0:
                        delta = chunk.choices[0].delta
                        reasoning = getattr(delta, "reasoning_content", None)
                        content = delta.content
                        
                        if reasoning:
                            if not has_emitted_think_start:
                                yield "<think>"
                                accumulated_response += "<think>"
                                has_emitted_think_start = True
                            
                            accumulated_response += reasoning
                            yield reasoning
                            
                        if content:
                            if has_emitted_think_start and not has_emitted_think_end:
                                yield "</think>\n"
                                accumulated_response += "</think>\n"
                                has_emitted_think_end = True
                                
                            accumulated_response += content
                            yield content
                
                if has_emitted_think_start and not has_emitted_think_end:
                    yield "</think>\n"
                    accumulated_response += "</think>\n"
                
                try:
                    from datetime import datetime
                    log_dir = config.LOGS_DIR
                    log_dir.mkdir(parents=True, exist_ok=True)
                    response_log = log_dir / "last_openai_response.txt"
                    with open(response_log, "w", encoding="utf-8") as f:
                        f.write(f"# STREAMED RESPONSE AT {datetime.now().isoformat()} | MODEL: {model_name}\n")
                        f.write("=" * 50 + "\n")
                        f.write(accumulated_response)
                        f.write("\n" + "=" * 50 + "\n")
                    print(f"💾 Full streamed response saved to: {response_log}")
                except Exception as log_err:
                    print(f"⚠️  Failed to save streamed response log: {log_err}")

            return generate_response()
        else:
            response = await client.chat.completions.create(
                model=model_name,
                messages=messages,
                max_tokens=max_tokens,
                stream=False,
                extra_body={"n_ctx": context_size, "num_ctx": context_size}
            )
            msg_dump = response.choices[0].message.model_dump()
            content = msg_dump.get("content") or ""
            reasoning = msg_dump.get("reasoning_content") or ""
            
            # Combine reasoning and content to handle cases where the model 
            # forgets to close <think> tags or gets truncated.
            full_content = f"{reasoning}\n{content}".strip()
            
            print(f"OpenAI LLM responded with {len(full_content)} characters (including reasoning).")
            
            if not full_content:
                print(f"⚠️ EMPTY RESPONSE RECEIVED. RAW DUMP: {response.model_dump_json()}")
            
            import re
            json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', full_content)
            if json_match:
                extracted = json_match.group(1).strip()
            else:
                extracted = full_content
                if extracted.startswith("```"):
                    lines = extracted.split("\n")
                    if lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].startswith("```"):
                        lines = lines[:-1]
                    extracted = "\n".join(lines).strip()
                
            try:
                from datetime import datetime
                log_dir = config.LOGS_DIR
                log_dir.mkdir(parents=True, exist_ok=True)
                response_log = log_dir / "last_openai_response.txt"
                with open(response_log, "w", encoding="utf-8") as f:
                    f.write(f"# RESPONSE AT {datetime.now().isoformat()} | MODEL: {model_name}\n")
                    f.write("=" * 50 + "\n")
                    f.write(full_content)
                    f.write("\n" + "=" * 50 + "\n")
                print(f"💾 Full response saved to: {response_log}")
            except Exception as log_err:
                print(f"⚠️  Failed to save response log: {log_err}")

            return extracted.strip()
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Error calling OpenAI LLM: {e}")
        return ""

async def openai_embedding(texts: list[str], **kwargs) -> np.ndarray:
    from . import config
    
    model_name = kwargs.get("model", config.EMBEDDING_MODEL)
    base_url = getattr(config, "OPENAI_EMBEDDING_BASE_URL", getattr(config, "OPENAI_BASE_URL", "http://localhost:8000/v1"))
    api_key = getattr(config, "OPENAI_EMBEDDING_API_KEY", getattr(config, "OPENAI_API_KEY", "EMPTY"))
    verify_ssl = getattr(config, "OLLAMA_VERIFY_SSL", False)
    http_client = httpx.AsyncClient(verify=verify_ssl)
    client = AsyncOpenAI(api_key=api_key, base_url=base_url, http_client=http_client)
    
    context_size = getattr(config, "OLLAMA_EMBED_CONTEXT", 1024)
    safety_margin = 100
    max_length = max(50, context_size - safety_margin)
    
    processed_texts = []
    for text in texts:
        estimated_tokens = len(text) // 3
        if estimated_tokens > max_length:
            truncated_text = text[:max_length * 3]
            processed_texts.append(truncated_text)
            print(f"⚠️  Truncated text from ~{estimated_tokens} to ~{max_length} tokens")
        else:
            processed_texts.append(text)
            
    print(f"Embedding {len(processed_texts)} texts using {model_name}...")
    
    try:
        response = await client.embeddings.create(
            input=processed_texts,
            model=model_name
        )
        embeddings = [data.embedding for data in response.data]
        print(f"✅ Done embedding {len(processed_texts)} texts.")
        return np.array(embeddings)
    except Exception as e:
        print(f"⚠️  Batch embedding failed: {e}. Trying individually...")
        
        embeddings = []
        for text in processed_texts:
            try:
                res = await client.embeddings.create(
                    input=[text],
                    model=model_name
                )
                embeddings.append(res.data[0].embedding)
            except Exception as single_error:
                print(f"❌ Failed to embed text: {single_error}")
                fallback_dim = config.get_embedding_dimension(model_name)
                embeddings.append([0.0] * fallback_dim)
        
        return np.array(embeddings)
