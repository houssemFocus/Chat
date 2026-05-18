"""
LLMVerse Service Module - Chat inference using LLMVerse API via OpenAI library.
Provides streaming chat completions with thinking tokens support.
Fixed model: Qwen3.6-35B-A3B-UD-Q4_K_M.gguf (not changeable)
"""

import os
import requests
from typing import List, Dict, Any, Iterator, Optional
from openai import OpenAI

# LLMVerse API Configuration
LLMVERSE_API_HOST = os.getenv("LLMVERSE_API_HOST", "172.21.29.3")
LLMVERSE_API_PORT = int(os.getenv("LLMVERSE_API_PORT", "8000"))
LLMVERSE_API_KEY = os.getenv("LLMVERSE_API_KEY", "sk-llmverse-900c94c99bb3b78eee785257ac59ee4b606e4857ea3a676c03787767791472b6")
LLMVERSE_MODEL = "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"  # Fixed model, not changeable
LLMVERSE_BASE_URL = f"http://{LLMVERSE_API_HOST}:{LLMVERSE_API_PORT}"

# Initialize OpenAI client for LLMVerse
_llmverse_client: Optional[OpenAI] = None


def get_llmverse_client() -> OpenAI:
    """Get or create the OpenAI client for LLMVerse."""
    global _llmverse_client
    if _llmverse_client is None:
        import httpx
        http_client = httpx.Client(trust_env=False, timeout=300.0)
        _llmverse_client = OpenAI(
            base_url=f"{LLMVERSE_BASE_URL}/v1",
            api_key=LLMVERSE_API_KEY,
            http_client=http_client
        )
    return _llmverse_client


def check_llmverse_health() -> Dict[str, Any]:
    """Check if LLMVerse server is running and healthy."""
    try:
        # Use session with trust_env=False to bypass environment proxies
        with requests.Session() as session:
            session.trust_env = False
            resp = session.get(f"{LLMVERSE_BASE_URL}/health", timeout=5)
        if resp.status_code == 200:
            return {
                "healthy": True,
                "model": LLMVERSE_MODEL,
                "base_url": LLMVERSE_BASE_URL,
            }
        return {
            "healthy": False,
            "error": f"Health check failed: {resp.status_code}",
            "model": LLMVERSE_MODEL,
        }
    except Exception as e:
        return {
            "healthy": False,
            "error": str(e),
            "model": LLMVERSE_MODEL,
        }


def llmverse_chat_stream(
    messages: List[Dict[str, str]],
    temperature: Optional[float] = None,
    max_tokens: int = 6000,
    system_prompt: Optional[str] = None,
    enable_thinking: bool = True,
    tools: Optional[List[Dict[str, Any]]] = None,
) -> Iterator[Dict[str, Any]]:
    """
    Stream chat completions from LLMVerse server using OpenAI library.

    Args:
        messages: List of message dicts with 'role' and 'content'
        temperature: Sampling temperature (0.0 to 1.0)
        max_tokens: Maximum tokens to generate
        system_prompt: Optional system prompt to prepend
        enable_thinking: Whether to enable thinking/reasoning mode (default: True)

    Yields:
        Dictionaries containing response chunks, thinking content, or completion info
    """
    # Use global temperature if not provided
    if temperature is None:
        try:
            from llm_config import get_llm_temperature
            temperature = get_llm_temperature()
        except ImportError:
            temperature = 0.7 # Fallback if circular import or other issue
    
    client = get_llmverse_client()

    # Prepare messages with optional system prompt
    formatted_messages = []
    
    # Combine all system prompts into one exactly at the beginning
    system_messages = []
    if system_prompt:
        system_messages.append(system_prompt)
        
    for msg in messages:
        if msg.get("role") == "system" and msg.get("content"):
            system_messages.append(msg.get("content").strip())
            
    if system_messages:
        formatted_messages.append({
            "role": "system",
            "content": "\n\n".join(system_messages)
        })

    # Append the rest of the messages
    for msg in messages:
        if msg.get("role") != "system":
            formatted_msg = {
                "role": msg.get("role", "user"),
                "content": msg.get("content", ""),
            }
            # Preserve tool calling fields if they exist
            if "tool_calls" in msg:
                formatted_msg["tool_calls"] = msg["tool_calls"]
            if "tool_call_id" in msg:
                formatted_msg["tool_call_id"] = msg["tool_call_id"]
                
            formatted_messages.append(formatted_msg)

    print(f"DEBUG LLMVERSE PAYLOAD: {formatted_messages}")

    try:
        stream = client.chat.completions.create(
            model=LLMVERSE_MODEL,
            messages=formatted_messages,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=True,
            stream_options={"include_usage": True},
            extra_body={"chat_template_kwargs": {"enable_thinking": enable_thinking}},
            tools=tools
        )

        in_thinking = False
        # Accumulators for tool calls
        tool_calls_buffer = {}

        for chunk in stream:
            # Check for usage info before processing choices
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

            # Check for thinking/reasoning content
            reasoning = getattr(delta, 'reasoning_content', None) or ''
            content = delta.content or ''

            if reasoning:
                if not in_thinking:
                    in_thinking = True
                if enable_thinking:
                    yield {"type": "thinking", "thinking": reasoning, "done": False}

            if content:
                if in_thinking:
                    in_thinking = False
                yield {"type": "content", "content": content, "done": False}

            # Check for tool calls (accumulate across chunks)
            if delta.tool_calls:
                for tool_call in delta.tool_calls:
                    index = tool_call.index
                    if index not in tool_calls_buffer:
                        tool_calls_buffer[index] = {
                            "id": tool_call.id,
                            "name": tool_call.function.name or "",
                            "arguments": tool_call.function.arguments or ""
                        }
                    else:
                        if tool_call.id:
                            tool_calls_buffer[index]["id"] = tool_call.id
                        if tool_call.function.name:
                            tool_calls_buffer[index]["name"] += tool_call.function.name
                        if tool_call.function.arguments:
                            tool_calls_buffer[index]["arguments"] += tool_call.function.arguments

            # Check for finish reason
            finish_reason = chunk.choices[0].finish_reason
            if finish_reason:
                # If we finished with tool calls, yield them all
                if finish_reason == 'tool_calls' or tool_calls_buffer:
                    for index in sorted(tool_calls_buffer.keys()):
                        tc = tool_calls_buffer[index]
                        yield {
                            "type": "tool_call",
                            "id": tc["id"],
                            "name": tc["name"],
                            "arguments": tc["arguments"],
                            "done": False
                        }
                
                yield {"type": "done", "done": True, "finish_reason": finish_reason}

    except Exception as e:
        error_msg = str(e)
        if "Connection" in error_msg:
            yield {"type": "error", "error": "Connection error. Is the LLMVerse server running?", "done": True}
        else:
            yield {"type": "error", "error": error_msg, "done": True}


def llmverse_chat(
    messages: List[Dict[str, str]],
    temperature: Optional[float] = None,
    max_tokens: int = 6000,
    system_prompt: Optional[str] = None,
    enable_thinking: bool = True,
    tools: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Non-streaming chat completion from LLMVerse server.
    
    Args:
        messages: List of message dicts with 'role' and 'content'
        temperature: Sampling temperature
        max_tokens: Maximum tokens to generate
        system_prompt: Optional system prompt
        enable_thinking: Whether to enable thinking/reasoning mode (default: True)
        
    Returns:
        Dictionary with response content and metadata
    """
    full_content = ""
    full_thinking = ""
    error = None
    token_usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}

    for chunk in llmverse_chat_stream(messages, temperature, max_tokens, system_prompt, enable_thinking):
        if chunk.get('type') == 'content':
            full_content += chunk.get('content', '')
        elif chunk.get('type') == 'thinking':
            full_thinking += chunk.get('thinking', '')
        elif chunk.get('type') == 'tool_call':
            if 'tool_calls' not in locals():
                tool_calls = []
            tool_calls.append({
                "id": chunk.get('id'),
                "function": {
                    "name": chunk.get('name'),
                    "arguments": chunk.get('arguments')
                },
                "type": "function"
            })
        elif chunk.get('type') == 'error':
            error = chunk.get('error')
            break
        elif chunk.get('type') == 'usage':
            token_usage['prompt_tokens'] = chunk.get('prompt_tokens', 0)
            token_usage['completion_tokens'] = chunk.get('completion_tokens', 0)
            token_usage['total_tokens'] = chunk.get('total_tokens', 0)

    if error:
        return {"success": False, "error": error}

    return {
        "success": True,
        "content": full_content,
        "thinking": full_thinking,
        "tool_calls": locals().get('tool_calls'),
        "role": "assistant",
        "model": LLMVERSE_MODEL,
        "usage": token_usage,
    }


def get_llmverse_model() -> str:
    """Get the fixed LLMVerse model name."""
    return LLMVERSE_MODEL


def get_llmverse_base_url() -> str:
    """Get the LLMVerse API base URL."""
    return LLMVERSE_BASE_URL

