"""
Ollama Service Module - Chat inference using Ollama API via OpenAI library.
All Ollama services run on localhost:11434.
"""

import json
import httpx
from typing import List, Dict, Any, Iterator, Optional
from openai import OpenAI

from llm_config import (
    get_llmverse_base_url, get_llmverse_api_key, get_llmverse_verify_ssl,
    get_llmverse_vision_base_url, get_llmverse_vision_api_key, get_llmverse_vision_verify_ssl,
    get_llmverse_vision_request_headers
)

# Cached OpenAI clients
_ollama_client: Optional[OpenAI] = None
_ollama_vision_client: Optional[OpenAI] = None


def get_llmverse_client() -> OpenAI:
    """Get the OpenAI client for LLMVerse (inference/embeddings)."""
    global _ollama_client
    if _ollama_client is None:
        base_url = get_llmverse_base_url()
        api_key = get_llmverse_api_key()
        verify_ssl = get_llmverse_verify_ssl()
        http_client = httpx.Client(verify=verify_ssl, trust_env=False)
        _ollama_client = OpenAI(
            base_url=f"{base_url}/v1",
            api_key=api_key,
            http_client=http_client
        )
        print(f"[LLMVerse Client] Created for {base_url}")
    return _ollama_client


def get_llmverse_vision_client() -> OpenAI:
    """Get the OpenAI client for LLMVerse vision (always re-reads config)."""
    global _ollama_vision_client
    # Always recreate to pick up latest env/config
    base_url = get_llmverse_vision_base_url()
    api_key = get_llmverse_vision_api_key()
    verify_ssl = get_llmverse_vision_verify_ssl()
    http_client = httpx.Client(verify=verify_ssl, trust_env=False)
    _ollama_vision_client = OpenAI(
        base_url=f"{base_url}/v1",
        api_key=api_key,
        http_client=http_client
    )
    print(f"[Vision Client] Using {base_url}")
    return _ollama_vision_client


def clear_llmverse_clients():
    """Clear cached clients (call when settings change)."""
    global _ollama_client, _ollama_vision_client
    _ollama_client = None
    _ollama_vision_client = None


def llmverse_chat_stream(
    messages: List[Dict[str, Any]],
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    context_length: Optional[int] = None,
    use_vision: bool = False,
    system_prompt: Optional[str] = None,
    enable_thinking: Optional[bool] = None,
    frequency_penalty: Optional[float] = None,
    presence_penalty: Optional[float] = None,
) -> Iterator[Dict[str, Any]]:
    """
    Stream chat completions from LLM provider (now using OpenAI-compatible LLMVerse).
    """
    from llm_config import get_default_model, get_llm_temperature, get_llm_max_tokens

    # Defaults
    if model is None:
        model = get_default_model()
    
    if temperature is None:
        temperature = get_llm_temperature()
    
    if max_tokens is None:
        max_tokens = get_llm_max_tokens()
        
    if frequency_penalty is None:
        from llm_config import get_llm_frequency_penalty
        frequency_penalty = get_llm_frequency_penalty()

    if presence_penalty is None:
        from llm_config import get_llm_presence_penalty
        presence_penalty = get_llm_presence_penalty()
        
    client = get_llmverse_client() if not use_vision else get_llmverse_vision_client()

    # Prepare messages
    formatted_messages = []
    if system_prompt:
        formatted_messages.append({"role": "system", "content": system_prompt})
    
    for msg in messages:
        formatted_messages.append({
            "role": msg.get("role", "user"),
            "content": msg.get("content", "")
        })

    try:
        # Prepare extra body for custom Ollama parameters like num_ctx
        extra_body = {}
        if context_length:
            extra_body["num_ctx"] = context_length
            
        # Handle unlimited generation
        if max_tokens == -1:
            extra_body["num_predict"] = -1
            max_tokens = None # Don't pass max_tokens to OpenAI client if we want unlimited

        # Use OpenAI client for streaming
        # Note: model name might need adjustment if provider expects different format
        # but we use what's configured in LLMVERSE_DEFAULT_MODEL (now LLMVERSE_MODEL)
        stream = client.chat.completions.create(
            model=model,
            messages=formatted_messages,
            temperature=temperature,
            max_tokens=max_tokens,
            frequency_penalty=frequency_penalty,
            presence_penalty=presence_penalty,
            stream=True,
            stream_options={"include_usage": True},
            extra_body=extra_body
        )

        for chunk in stream:
            if hasattr(chunk, 'usage') and chunk.usage:
                yield {
                    "type": "usage",
                    "prompt_tokens": getattr(chunk.usage, 'prompt_tokens', 0),
                    "completion_tokens": getattr(chunk.usage, 'completion_tokens', 0),
                    "total_tokens": getattr(chunk.usage, 'total_tokens', 0),
                    "done": False
                }

            if not chunk.choices:
                continue
            
            delta = chunk.choices[0].delta
            
            # Handle regular content
            content = delta.content
            if content:
                yield {"type": "content", "content": content, "done": False}
            
            # Handle reasoning/thinking if supported by provider (e.g. DeepSeek OpenAI-compat)
            reasoning = getattr(delta, 'reasoning_content', None)
            if reasoning and (enable_thinking is not False):
                yield {"type": "thinking", "thinking": reasoning, "done": False}

        yield {"type": "done", "done": True, "finish_reason": "stop"}

    except Exception as e:
        error_msg = str(e).lower()
        is_context_error = (
            ("context" in error_msg and ("exceed" in error_msg or "length" in error_msg or "size" in error_msg)) or
            "too many tokens" in error_msg or 
            "maximum context length" in error_msg or
            "reduce the length of the messages" in error_msg or
            "prompt is too long" in error_msg or
            "token limit" in error_msg or
            "maximum input length" in error_msg or
            "context_length_exceeded" in error_msg
        )
        
        if is_context_error:
            yield {"type": "error", "error": "Conversation context exceeded. Please open a new conversation to continue.", "done": True}
        else:
            server = "Vision" if use_vision else "Main"
            yield {"type": "error", "error": f"Error calling {server} LLM API: {str(e)}", "done": True}


def llmverse_chat(
    messages: List[Dict[str, Any]],
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: int = 4096,
    context_length: Optional[int] = None,
    use_vision: bool = False,
    system_prompt: Optional[str] = None,
    enable_thinking: Optional[bool] = None,
    frequency_penalty: Optional[float] = None,
    presence_penalty: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Non-streaming chat completion from Ollama server.
    """
    full_content = ""
    error = None

    for chunk in llmverse_chat_stream(
        messages=messages, 
        model=model, 
        temperature=temperature, 
        max_tokens=max_tokens, 
        context_length=context_length,
        use_vision=use_vision,
        system_prompt=system_prompt,
        enable_thinking=enable_thinking,
        frequency_penalty=frequency_penalty,
        presence_penalty=presence_penalty
    ):
        if chunk.get('type') == 'content':
            full_content += chunk.get('content', '')
        elif chunk.get('type') == 'error':
            error = chunk.get('error')
            break

    if error:
        return {"success": False, "error": error}

    return {
        "success": True,
        "content": full_content,
        "role": "assistant",
        "model": model or "ollama",
    }


def llmverse_vision_chat_stream(
    messages: List[Dict[str, Any]],
    model: str,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    context_length: Optional[int] = None,
    enable_thinking: Optional[bool] = None,
    system_prompt: Optional[str] = None,
    frequency_penalty: Optional[float] = None,
    presence_penalty: Optional[float] = None,
) -> Iterator[Dict[str, Any]]:
    """
    Stream vision chat completions from LLM provider using OpenAI-compatible API.
    """
    # Use global temperature if not provided
    if temperature is None:
        try:
            from llm_config import get_llm_temperature
            temperature = get_llm_temperature()
        except ImportError:
            temperature = 0.7 # Fallback
            
    if max_tokens is None:
        try:
            from llm_config import get_llm_max_tokens
            max_tokens = get_llm_max_tokens()
        except ImportError:
            max_tokens = 4096 # Fallback
            
    if frequency_penalty is None:
        try:
            from llm_config import get_llm_frequency_penalty
            frequency_penalty = get_llm_frequency_penalty()
        except ImportError:
            frequency_penalty = 0.0

    if presence_penalty is None:
        try:
            from llm_config import get_llm_presence_penalty
            presence_penalty = get_llm_presence_penalty()
        except ImportError:
            presence_penalty = 0.0
            
    client = get_llmverse_vision_client()

    # Prepare messages
    formatted_messages = []
    if system_prompt:
        formatted_messages.append({"role": "system", "content": system_prompt})
    
    # messages are already in OpenAI format from app.py
    formatted_messages.extend(messages)

    try:
        # Prepare extra body for custom Ollama parameters like num_ctx
        extra_body = {}
        if context_length:
            extra_body["num_ctx"] = context_length

        stream = client.chat.completions.create(
            model=model,
            messages=formatted_messages,
            temperature=temperature,
            max_tokens=max_tokens,
            frequency_penalty=frequency_penalty,
            presence_penalty=presence_penalty,
            stream=True,
            stream_options={"include_usage": True},
            extra_body=extra_body
        )

        for chunk in stream:
            if hasattr(chunk, 'usage') and chunk.usage:
                yield {
                    "type": "usage",
                    "prompt_tokens": getattr(chunk.usage, 'prompt_tokens', 0),
                    "completion_tokens": getattr(chunk.usage, 'completion_tokens', 0),
                    "total_tokens": getattr(chunk.usage, 'total_tokens', 0),
                    "done": False
                }

            if not chunk.choices:
                continue
            
            delta = chunk.choices[0].delta
            
            # Handle regular content
            content = delta.content
            if content:
                yield {"type": "content", "content": content, "done": False}
            
            # Handle reasoning/thinking if supported
            reasoning = getattr(delta, 'reasoning_content', None)
            if reasoning and (enable_thinking is not False):
                yield {"type": "thinking", "thinking": reasoning, "done": False}

        yield {"type": "done", "done": True, "finish_reason": "stop"}

    except Exception as e:
        error_msg = str(e).lower()
        is_context_error = (
            ("context" in error_msg and ("exceed" in error_msg or "length" in error_msg or "size" in error_msg)) or
            "too many tokens" in error_msg or 
            "maximum context length" in error_msg or
            "reduce the length of the messages" in error_msg or
            "prompt is too long" in error_msg or
            "token limit" in error_msg or
            "maximum input length" in error_msg or
            "context_length_exceeded" in error_msg
        )
        
        if is_context_error:
            yield {"type": "error", "error": "Conversation context exceeded. Please open a new conversation to continue.", "done": True}
        else:
            yield {"type": "error", "error": f"Error calling Vision LLM API: {str(e)}", "done": True}


def llmverse_vision_chat(
    messages: List[Dict[str, Any]],
    model: str,
    temperature: Optional[float] = None,
    max_tokens: int = 4096,
    context_length: Optional[int] = None,
    system_prompt: Optional[str] = None,
) -> Dict[str, Any]:
    """Non-streaming vision chat completion using native Ollama API."""
    full_content = ""
    error = None

    for chunk in llmverse_vision_chat_stream(
        messages=messages, 
        model=model, 
        temperature=temperature, 
        max_tokens=max_tokens,
        context_length=context_length,
        system_prompt=system_prompt
    ):
        if chunk.get('type') == 'content':
            full_content += chunk.get('content', '')
        elif chunk.get('type') == 'error':
            error = chunk.get('error')
            break

    if error:
        return {"success": False, "error": error}

    return {
        "success": True,
        "content": full_content,
        "role": "assistant",
        "model": model,
    }
