"""
Ollama Service Module - Chat inference using Ollama API via OpenAI library.
Both Ollama servers use OpenAI-compatible API on direct port 11434.

VM1 (Embeddings/Inference/Vision): http://172.21.29.2:11434 - General inference, embeddings, and vision (including MiniVerse)
VM2 (Main Qwen Model): http://172.21.29.3 (vLLM) - Dedicated to main chat inference
"""

import json
import httpx
from typing import List, Dict, Any, Iterator, Optional
from openai import OpenAI

from llm_config import (
    get_ollama_base_url, get_ollama_api_key, get_ollama_verify_ssl,
    get_ollama_vision_base_url, get_ollama_vision_api_key, get_ollama_vision_verify_ssl,
    get_ollama_vision_request_headers
)

# Cached OpenAI clients
_ollama_client: Optional[OpenAI] = None
_ollama_vision_client: Optional[OpenAI] = None


def get_ollama_client() -> OpenAI:
    """Get or create the OpenAI client for Ollama (VM1 - Embeddings/Inference)."""
    global _ollama_client
    if _ollama_client is None:
        base_url = get_ollama_base_url()
        api_key = get_ollama_api_key()
        verify_ssl = get_ollama_verify_ssl()

        # Create a custom httpx client to handle SSL verification
        http_client = httpx.Client(verify=verify_ssl, trust_env=False)

        _ollama_client = OpenAI(
            base_url=f"{base_url}/v1",
            api_key=api_key,
            http_client=http_client
        )
    return _ollama_client


def get_ollama_vision_client() -> OpenAI:
    """Get or create the OpenAI client for Ollama Vision (VM1 - 172.21.29.2)."""
    global _ollama_vision_client
    if _ollama_vision_client is None:
        base_url = get_ollama_vision_base_url()
        api_key = get_ollama_vision_api_key()
        verify_ssl = get_ollama_vision_verify_ssl()

        # Create a custom httpx client to handle SSL verification
        http_client = httpx.Client(verify=verify_ssl, trust_env=False)

        _ollama_vision_client = OpenAI(
            base_url=f"{base_url}/v1",
            api_key=api_key,
            http_client=http_client
        )
    return _ollama_vision_client


def clear_ollama_clients():
    """Clear cached clients (call when settings change)."""
    global _ollama_client, _ollama_vision_client
    _ollama_client = None
    _ollama_vision_client = None


def ollama_chat_stream(
    messages: List[Dict[str, Any]],
    model: str,
    temperature: Optional[float] = None,
    max_tokens: int = 4096,
    use_vision: bool = False,
) -> Iterator[Dict[str, Any]]:
    """
    Stream chat completions from Ollama server using OpenAI library.

    Args:
        messages: List of message dicts with 'role' and 'content'
        model: Model name to use
        temperature: Sampling temperature (0.0 to 1.0)
        max_tokens: Maximum tokens to generate
        use_vision: If True, use vision server (VM2), else use embeddings server (VM1)

    Yields:
        Dictionaries containing response chunks or completion info
    """
    # Use global temperature if not provided
    if temperature is None:
        try:
            from llm_config import get_llm_temperature
            temperature = get_llm_temperature()
        except ImportError:
            temperature = 0.7 # Fallback
            
    client = get_ollama_vision_client() if use_vision else get_ollama_client()

    try:
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )

        for chunk in stream:
            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta
            content = delta.content or ''

            if content:
                yield {"type": "content", "content": content, "done": False}

            # Check for finish reason
            if chunk.choices[0].finish_reason:
                yield {"type": "done", "done": True, "finish_reason": chunk.choices[0].finish_reason}

    except Exception as e:
        error_msg = str(e)
        if "Connection" in error_msg:
            server = "Vision" if use_vision else "Embeddings"
            yield {"type": "error", "error": f"Connection error to Ollama {server} server.", "done": True}
        else:
            yield {"type": "error", "error": error_msg, "done": True}


def ollama_chat(
    messages: List[Dict[str, Any]],
    model: str,
    temperature: Optional[float] = None,
    max_tokens: int = 4096,
    use_vision: bool = False,
) -> Dict[str, Any]:
    """
    Non-streaming chat completion from Ollama server.
    """
    full_content = ""
    error = None

    for chunk in ollama_chat_stream(messages, model, temperature, max_tokens, use_vision):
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


def ollama_vision_chat_stream(
    messages: List[Dict[str, Any]],
    model: str,
    temperature: Optional[float] = None,
    max_tokens: int = 4096,
    enable_thinking: Optional[bool] = None,
) -> Iterator[Dict[str, Any]]:
    """
    Stream vision chat completions from Ollama Vision server using native Ollama API.
    Uses /api/chat endpoint with 'images' field for reliable vision model support.

    This function converts OpenAI-format messages to native Ollama format with images.
    The native Ollama API handles vision models more reliably than the OpenAI-compat endpoint.

    Args:
        messages: List of message dicts in OpenAI format with image_url content
        model: Vision model name (e.g., 'qwen3-vl:8b')
        temperature: Sampling temperature
        max_tokens: Maximum tokens to generate
        enable_thinking: Optional flag to enable/disable thinking tokens. If None, uses config default.

    Yields:
        Dictionaries containing response chunks or completion info
    """
    # Use global temperature if not provided
    if temperature is None:
        try:
            from llm_config import get_llm_temperature
            temperature = get_llm_temperature()
        except ImportError:
            temperature = 0.7 # Fallback
            
    # Get vision server configuration
    ollama_url = get_ollama_vision_base_url()
    headers = get_ollama_vision_request_headers()
    headers['Content-Type'] = 'application/json'
    verify_ssl = get_ollama_vision_verify_ssl()

    # Convert OpenAI-format messages to native Ollama format
    ollama_messages = []
    for msg in messages:
        role = msg.get('role', 'user')
        content = msg.get('content', '')

        # Handle multimodal content (OpenAI format)
        if isinstance(content, list):
            text_parts = []
            images = []

            for item in content:
                if isinstance(item, dict):
                    if item.get('type') == 'text':
                        text_parts.append(item.get('text', ''))
                    elif item.get('type') == 'image_url':
                        # Extract base64 data from the image_url
                        image_url_data = item.get('image_url', {})
                        if isinstance(image_url_data, dict):
                            url = image_url_data.get('url', '')
                        else:
                            url = image_url_data  # Direct string format

                        # Extract base64 from data URL: data:image/jpeg;base64,<data>
                        if url and url.startswith('data:') and ';base64,' in url:
                            base64_data = url.split(';base64,', 1)[1]
                            images.append(base64_data)

            # Build native Ollama message format
            ollama_msg = {
                'role': role,
                'content': ' '.join(text_parts) if text_parts else ''
            }
            if images:
                ollama_msg['images'] = images

            ollama_messages.append(ollama_msg)
        else:
            # Simple text message
            ollama_messages.append({
                'role': role,
                'content': content
            })

    # If thinking is explicitly disabled, inject a system message to reinforce it
    if enable_thinking is False:
        # Check if there's already a system message
        has_system = False
        for msg in ollama_messages:
            if msg.get('role') == 'system':
                msg['content'] += " Do not output thinking process or internal monologue. Answer directly."
                has_system = True
                break
        
        if not has_system:
            ollama_messages.insert(0, {
                'role': 'system',
                'content': "Do not output thinking process. Answer directly."
            })

    # Limits TOTAL output (thinking + content)
    # When thinking is disabled, we can allow more tokens for the actual response.
    # When thinking is enabled, the model might use many tokens for thinking.
        
    # Get thinking setting from config (default: True) if not provided explicitly
    if enable_thinking is None:
        from llm_config import get_ollama_vision_enable_thinking
        enable_thinking = get_ollama_vision_enable_thinking()

    # Decrease context window as requested by user
    context_window = 8192  

    chat_payload = {
        'model': model,
        'messages': ollama_messages,
        'stream': True,
        'think': enable_thinking,  # Enable/disable thinking/reasoning mode dynamically
        'options': {
            'temperature': temperature,
            'num_predict': max_tokens,  # Use requested max tokens, don't artificially cap it
            'num_ctx': context_window,  # Larger context window size for images
        }
    }

    # Extended timeout for vision processing (but reduced since we limit tokens)
    vision_timeout = httpx.Timeout(connect=30.0, read=120.0, write=30.0, pool=30.0)

    try:
        with httpx.Client(verify=verify_ssl, timeout=vision_timeout, trust_env=False) as client:
            with client.stream('POST', f"{ollama_url}/api/chat", json=chat_payload, headers=headers) as response:
                response.raise_for_status()

                for line in response.iter_lines():
                    if not line:
                        continue

                    try:
                        data = json.loads(line)
                        message = data.get('message', {})

                        # Ollama returns thinking as a separate field when think=True
                        thinking_content = message.get('thinking', '')
                        content = message.get('content', '')

                        # Yield thinking content
                        if thinking_content:
                            # STRICT CHECK: Only yield thinking if enabled
                            # This filters it out if the model ignored the 'think' parameter
                            if enable_thinking:
                                yield {"type": "thinking", "thinking": thinking_content, "done": False}

                        # Yield regular content
                        if content:
                            yield {"type": "content", "content": content, "done": False}

                        if data.get('done', False):
                            yield {"type": "done", "done": True, "finish_reason": "stop"}
                            break

                    except json.JSONDecodeError:
                        continue

    except httpx.ConnectError as e:
        yield {"type": "error", "error": f"Connection error to Ollama Vision server: {str(e)}", "done": True}
    except httpx.TimeoutException as e:
        yield {"type": "error", "error": f"Timeout connecting to Ollama Vision server: {str(e)}", "done": True}
    except httpx.HTTPStatusError as e:
        yield {"type": "error", "error": f"HTTP error from Ollama Vision server: {e.response.status_code}", "done": True}
    except Exception as e:
        yield {"type": "error", "error": f"Error calling Ollama Vision API: {str(e)}", "done": True}


def ollama_vision_chat(
    messages: List[Dict[str, Any]],
    model: str,
    temperature: Optional[float] = None,
    max_tokens: int = 4096,
) -> Dict[str, Any]:
    """Non-streaming vision chat completion using native Ollama API."""
    full_content = ""
    error = None

    for chunk in ollama_vision_chat_stream(messages, model, temperature, max_tokens):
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

