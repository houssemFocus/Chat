"""
vLLM Service Module - High-performance inference using vLLM with OpenAI-compatible API.
Provides streaming chat completions using a locally-running vLLM server.
"""

import os
from typing import List, Dict, Any, Iterator, Optional
from openai import OpenAI

# vLLM server configuration
VLLM_BASE_URL = os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1")
VLLM_API_KEY = os.getenv("VLLM_API_KEY", "dummy-key")  # vLLM doesn't require real API key
VLLM_DEFAULT_MODEL = os.getenv("VLLM_MODEL", "Qwen/Qwen3-32B-AWQ")

# Create OpenAI client configured for vLLM
_vllm_client: Optional[OpenAI] = None


def get_vllm_client() -> OpenAI:
    """Get or create the vLLM OpenAI-compatible client."""
    global _vllm_client
    if _vllm_client is None:
        _vllm_client = OpenAI(
            base_url=VLLM_BASE_URL,
            api_key=VLLM_API_KEY,
        )
    return _vllm_client


def check_vllm_health() -> Dict[str, Any]:
    """Check if vLLM server is running and healthy."""
    try:
        client = get_vllm_client()
        models = client.models.list()
        model_list = [m.id for m in models.data]
        return {
            "healthy": True,
            "available_models": model_list,
            "default_model": VLLM_DEFAULT_MODEL,
        }
    except Exception as e:
        return {
            "healthy": False,
            "error": str(e),
            "default_model": VLLM_DEFAULT_MODEL,
        }


def is_vllm_vision_model(model_name: str) -> bool:
    """Check if a vLLM model supports vision/images based on model name."""
    vision_indicators = [
        'vl', 'VL',  # Vision-Language (e.g., Qwen2.5-VL)
        'vision', 'Vision',
        'llava', 'LLaVA',
        'cogvlm', 'CogVLM',
        'internvl', 'InternVL',
        'minicpm-v', 'MiniCPM-V',
    ]
    return any(indicator in model_name for indicator in vision_indicators)


def vllm_chat_stream(
    messages: List[Dict[str, str]],
    model: str = VLLM_DEFAULT_MODEL,
    temperature: float = 0.7,
    max_tokens: int = 2048,
    system_prompt: Optional[str] = None,
) -> Iterator[Dict[str, Any]]:
    """
    Stream chat completions from vLLM server.

    Args:
        messages: List of message dicts with 'role', 'content', and optionally 'images'
        model: Model name (must be loaded in vLLM server)
        temperature: Sampling temperature (0.0 to 1.0)
        max_tokens: Maximum tokens to generate
        system_prompt: Optional system prompt to prepend

    Yields:
        Dictionaries containing response chunks or completion info
    """
    try:
        client = get_vllm_client()

        # Prepare messages with optional system prompt
        formatted_messages = []
        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            images = msg.get("images", [])

            # Check if this is a multimodal message with images
            if images and role == "user":
                # Build OpenAI-style multimodal content for vision models
                multimodal_content = []

                # Add text content first
                if content:
                    multimodal_content.append({
                        "type": "text",
                        "text": content
                    })

                # Add images (base64 encoded)
                for img_base64 in images:
                    multimodal_content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{img_base64}"
                        }
                    })

                formatted_messages.append({
                    "role": role,
                    "content": multimodal_content
                })
            else:
                formatted_messages.append({
                    "role": role,
                    "content": content,
                })
        
        # Create streaming completion
        stream = client.chat.completions.create(
            model=model,
            messages=formatted_messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        
        for chunk in stream:
            if chunk.choices and len(chunk.choices) > 0:
                delta = chunk.choices[0].delta
                if delta.content:
                    yield {
                        "type": "content",
                        "content": delta.content,
                        "done": False,
                    }
                
                # Check for finish reason
                if chunk.choices[0].finish_reason:
                    yield {
                        "type": "done",
                        "done": True,
                        "finish_reason": chunk.choices[0].finish_reason,
                    }
                    
    except Exception as e:
        yield {
            "type": "error",
            "error": str(e),
            "done": True,
        }


def vllm_chat(
    messages: List[Dict[str, str]],
    model: str = VLLM_DEFAULT_MODEL,
    temperature: float = 0.7,
    max_tokens: int = 2048,
    system_prompt: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Non-streaming chat completion from vLLM server.
    
    Args:
        messages: List of message dicts with 'role' and 'content'
        model: Model name (must be loaded in vLLM server)
        temperature: Sampling temperature
        max_tokens: Maximum tokens to generate
        system_prompt: Optional system prompt
        
    Returns:
        Dictionary with response content and metadata
    """
    try:
        client = get_vllm_client()
        
        # Prepare messages
        formatted_messages = []
        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})
        
        for msg in messages:
            formatted_messages.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", ""),
            })
        
        response = client.chat.completions.create(
            model=model,
            messages=formatted_messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        return {
            "success": True,
            "content": response.choices[0].message.content,
            "role": "assistant",
            "model": model,
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                "total_tokens": response.usage.total_tokens if response.usage else 0,
            },
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
        }

