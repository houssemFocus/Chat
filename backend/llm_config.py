"""
Centralized LLM Configuration Module
Handles LLMVerse API and Ollama configuration.
LLMVerse is used for inference (fixed model: Qwen3.6-35B-A3B-UD-Q4_K_M.gguf).
Ollama is used for embeddings and vision models.
Embedding settings are fetched from database (admin configurable).
"""

import os
from typing import Optional, Dict, Any

# ==================== LLMVERSE API CONFIGURATION ====================
# Primary inference backend - Fixed model: Qwen3.6-35B-A3B-UD-Q4_K_M.gguf (not changeable)

LLMVERSE_API_HOST = os.getenv("LLMVERSE_API_HOST", "172.21.29.3")
LLMVERSE_API_PORT = int(os.getenv("LLMVERSE_API_PORT", "8000"))
LLMVERSE_API_KEY = os.getenv("LLMVERSE_API_KEY", "")
LLMVERSE_MODEL = "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"  # Fixed model
LLMVERSE_BASE_URL = f"http://{LLMVERSE_API_HOST}:{LLMVERSE_API_PORT}"

# ==================== OLLAMA CONFIGURATION ====================
# Used for embeddings and inference via OpenAI-compatible API
# Both VMs use the same API key

OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY", "ATJ-OLLAMA-0d28d0acdf159a00b22ed8b28ffef456-wE4HtBADSkZhJSGa-PROD-2026")
OLLAMA_VERIFY_SSL = os.getenv("OLLAMA_VERIFY_SSL", "false").lower() == "true"

# ============================================================================
# VISION MODEL CONFIGURATION
# ============================================================================
# Vision models use Ollama instance on 172.21.29.2:11434 (same as embeddings)
# Settings are fetched from database (admin configurable)

# Fallback defaults for vision settings (if database not available)
# Direct Ollama port 11434 on VM1 (.2)
_VISION_DEFAULTS = {
    'vision_base_url': os.getenv("OLLAMA_VISION_BASE_URL", "http://172.21.29.2:11434"),
    'vision_api_key': os.getenv("OLLAMA_VISION_API_KEY", ""),
    'vision_model': os.getenv("OLLAMA_VISION_MODEL", "qwen3-vl:4b"),
    'pdf_image_model': os.getenv("OLLAMA_PDF_IMAGE_MODEL", "qwen3-vl:4b")
}

# SSL verification for vision Ollama (disabled by default for self-signed certs)
OLLAMA_VISION_VERIFY_SSL = os.getenv("OLLAMA_VISION_VERIFY_SSL", "false").lower() == "true"

# Enable/Disable thinking/reasoning for vision models (default: false for speed)
OLLAMA_VISION_ENABLE_THINKING = os.getenv("OLLAMA_VISION_ENABLE_THINKING", "true").lower() == "true"

# Cache for vision settings (cleared when admin updates settings)
_vision_settings_cache: Optional[Dict[str, Any]] = None

# Cache for LLM settings (cleared when admin updates settings)
_llm_settings_cache: Optional[Dict[str, Any]] = None

# ==================== EMBEDDING CONFIGURATION ====================
# Embeddings use OpenAI-compatible llama.cpp server - settings fetched from database
# Direct llama.cpp port 10101 for embeddings

_EMBEDDING_DEFAULTS = {
    'embedding_base_url': os.getenv("OLLAMA_BASE_URL", "http://172.21.29.2:10101/v1"),
    'embedding_model': os.getenv("OLLAMA_EMBEDDING_MODEL", "qwen3-embedding:8b"),
    'embedding_dimension': os.getenv("OLLAMA_EMBEDDING_DIMENSION", "4096")
}

# Cache for embedding settings (cleared when admin updates settings)
_embedding_settings_cache: Optional[Dict[str, Any]] = None



# ==================== MILVUS CONFIGURATION ====================
# ChatApp normal RAG and MiniVerse RAG use Milvus (replacing Qdrant).
# RAG Juridique (LightRAG) uses its own separate Milvus collections — no conflict
# because collection names are prefixed:
#   ChatApp RAG     → chatapp_user_<id>_conv_<cid>   or  chatapp_user_<id>_default
#   ChatApp MiniVerse → chatapp_mv_<miniverse_id>
#   RAG Juridique   → lightrag_* (managed entirely by the hybrid_rag_system backend)

MILVUS_URI = os.getenv('CHATAPP_MILVUS_URI', 'http://localhost:19530')
MILVUS_USER = os.getenv('CHATAPP_MILVUS_USER', '')
MILVUS_PASSWORD = os.getenv('CHATAPP_MILVUS_PASSWORD', '')
MILVUS_TOKEN = os.getenv('CHATAPP_MILVUS_TOKEN', '')

# Prefixes used for ChatApp collections — keep fully separated from LightRAG collections
MILVUS_CHATAPP_PREFIX = 'chatapp'         # → chatapp_user_* and chatapp_mv_*
MILVUS_MINIVERSE_PREFIX = 'chatapp_mv'    # → chatapp_mv_<id>

# ==================== RAG CONFIGURATION ====================
# Optimized for 14K token context budget per LLMVerse slot (350K / 25 parallel)
# Token budget breakdown per request:
#   ~2000 tokens: system prompt + instructions
#   ~4000 tokens: chat history (recent messages)
#   ~2000 tokens: RAG context (6 chunks × ~330 tokens each)
#   ~6000 tokens: generation output (max_tokens)
#   ────────────
#   ~14000 tokens total (fits perfectly in one slot)

RAG_SIZE_THRESHOLD = int(os.getenv("RAG_SIZE_THRESHOLD", "3000"))
RAG_CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "1000"))
RAG_CHUNK_OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "250"))
RAG_TOP_K = int(os.getenv("RAG_TOP_K", "6"))
RAG_SIMILARITY_THRESHOLD = float(os.getenv("RAG_SIMILARITY_THRESHOLD", "0.35"))

# Mini Verse specific RAG settings
# Slightly smaller chunks to leave room for the custom system prompt
MINIVERSE_CHUNK_SIZE = int(os.getenv("MINIVERSE_CHUNK_SIZE", "800"))
MINIVERSE_CHUNK_OVERLAP = int(os.getenv("MINIVERSE_CHUNK_OVERLAP", "200"))
MINIVERSE_TOP_K = int(os.getenv("MINIVERSE_TOP_K", "6"))
MINIVERSE_SIMILARITY_THRESHOLD = float(os.getenv("MINIVERSE_SIMILARITY_THRESHOLD", "0.35"))

# Mini Verse specific inference model
# All inference should go via LLMVerse VM .3
MINIVERSE_INFERENCE_MODEL = os.getenv("MINIVERSE_INFERENCE_MODEL", "llmverse")

# ==================== GPU MONITOR CONFIGURATION ====================
# Socket-based GPU monitoring (nvidia-smi output)
# Connects to a TCP socket server running on the GPU machine

GPU_MONITOR_HOST = os.getenv("GPU_MONITOR_HOST", "172.21.29.2")
GPU_MONITOR_PORT = int(os.getenv("GPU_MONITOR_PORT", "7600"))

# Legacy HTTP monitor config (kept for backward compatibility if needed, but not used)
GPU_MONITOR_CONFIG = {
    'vm1': {
        'url': os.getenv("VM1_GPU_MONITOR_URL", "http://172.21.29.2:9876"),
    },
    'vm2': {
        'url': os.getenv("VM2_GPU_MONITOR_URL", "http://172.21.29.3:9876"),
    }
}

def get_gpu_monitor_host_port() -> tuple[str, int]:
    """Get GPU monitor socket host and port."""
    return GPU_MONITOR_HOST, GPU_MONITOR_PORT


# ==================== GENERAL SETTINGS ====================

MAX_RETRIES = int(os.getenv("MAX_RETRIES", "5"))
CONNECTION_TIMEOUT = int(os.getenv("CONNECTION_TIMEOUT", "60"))
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "100"))

# ==================== HELPER FUNCTIONS ====================


def _get_embedding_settings_from_db() -> Dict[str, Any]:
    """Fetch embedding settings from database with caching."""
    global _embedding_settings_cache

    if _embedding_settings_cache is not None:
        return _embedding_settings_cache

    try:
        # Import here to avoid circular imports
        from database_oracle import SystemSettingsDatabase
        settings = SystemSettingsDatabase.get_embedding_settings()
        _embedding_settings_cache = settings
        return settings
    except Exception as e:
        print(f"Warning: Could not fetch embedding settings from database: {e}")
        # Return defaults if database is not available
        return _EMBEDDING_DEFAULTS


def clear_embedding_cache():
    """Clear the embedding settings cache. Called when admin updates settings."""
    global _embedding_settings_cache
    _embedding_settings_cache = None
    print("✓ Embedding settings cache cleared")


def get_embedding_settings() -> Dict[str, Any]:
    """Get all embedding settings (from database or defaults)."""
    return _get_embedding_settings_from_db()


def get_ollama_base_url() -> str:
    """Get Ollama base URL for embeddings.
    
    Priority: Environment variable > Database > Default
    """
    env_url = os.getenv("OLLAMA_BASE_URL")
    if env_url:
        return env_url
        
    settings = _get_embedding_settings_from_db()
    return settings.get('embedding_base_url', _EMBEDDING_DEFAULTS['embedding_base_url'])


def get_ollama_api_key() -> str:
    """Get Ollama API key for authentication."""
    return OLLAMA_API_KEY


def get_ollama_verify_ssl() -> bool:
    """Get whether to verify SSL for Ollama connections."""
    return OLLAMA_VERIFY_SSL


def get_ollama_request_headers() -> dict:
    """Get request headers for Ollama API calls including authorization."""
    headers = {}
    if OLLAMA_API_KEY:
        headers["Authorization"] = f"Bearer {OLLAMA_API_KEY}"
    return headers


def get_ollama_client_kwargs() -> dict:
    """
    Get client kwargs for Ollama Python client (used by OllamaEmbedding).
    Configures SSL verification, authentication headers, and proxy bypass.
    """
    kwargs = {}
    # Configure SSL verification (False to disable for self-signed certs)
    kwargs["verify"] = OLLAMA_VERIFY_SSL
    # Ensure we bypass environmental proxies for internal service-to-service calls
    kwargs["trust_env"] = False
    # Add authorization headers if API key is set
    if OLLAMA_API_KEY:
        kwargs["headers"] = {"Authorization": f"Bearer {OLLAMA_API_KEY}"}
    return kwargs


# ==================== LLM SETTINGS HELPER FUNCTIONS ====================


def _get_llm_settings_from_db() -> Dict[str, Any]:
    """Fetch global LLM settings from database with caching."""
    global _llm_settings_cache

    if _llm_settings_cache is not None:
        return _llm_settings_cache

    try:
        # Import here to avoid circular imports
        from database_oracle import SystemSettingsDatabase
        settings = SystemSettingsDatabase.get_llm_settings()
        _llm_settings_cache = settings
        return settings
    except Exception as e:
        print(f"Warning: Could not fetch LLM settings from database: {e}")
        return {}


def clear_llm_cache():
    """Clear the LLM settings cache. Called when admin updates settings."""
    global _llm_settings_cache
    _llm_settings_cache = None
    print("✓ LLM settings cache cleared")


def get_llm_settings() -> Dict[str, Any]:
    """Get all LLM settings (from database or defaults)."""
    return _get_llm_settings_from_db()


def get_llm_temperature() -> float:
    """Get the global LLM temperature setting from the database.
    
    Priority: Database > Default (0.3)
    """
    settings = _get_llm_settings_from_db()
    try:
        return float(settings.get('temperature', 0.3))
    except (ValueError, TypeError):
        return 0.3


# ==================== VISION MODEL HELPER FUNCTIONS ====================


def _get_vision_settings_from_db() -> Dict[str, Any]:
    """Fetch vision settings from database with caching."""
    global _vision_settings_cache

    if _vision_settings_cache is not None:
        return _vision_settings_cache

    try:
        # Import here to avoid circular imports
        from database_oracle import SystemSettingsDatabase
        settings = SystemSettingsDatabase.get_vision_settings()
        _vision_settings_cache = settings
        return settings
    except Exception as e:
        print(f"Warning: Could not fetch vision settings from database: {e}")
        # Return defaults if database is not available
        return _VISION_DEFAULTS


def clear_vision_cache():
    """Clear the vision settings cache. Called when admin updates settings."""
    global _vision_settings_cache
    _vision_settings_cache = None
    print("✓ Vision settings cache cleared")


def get_vision_settings() -> Dict[str, Any]:
    """Get all vision settings (from database or defaults)."""
    return _get_vision_settings_from_db()


def get_ollama_vision_base_url() -> str:
    """Get Ollama base URL for vision models.

    Priority: Environment variable > Database > Default
    """
    # Environment variable takes priority
    env_url = os.getenv("OLLAMA_VISION_BASE_URL")
    if env_url:
        return env_url

    settings = _get_vision_settings_from_db()
    return settings.get('vision_base_url', _VISION_DEFAULTS['vision_base_url'])


def get_ollama_vision_api_key() -> str:
    """Get Ollama API key for vision model authentication.

    Priority: Environment variable > Database > Default
    """
    # Environment variable takes priority
    env_key = os.getenv("OLLAMA_VISION_API_KEY")
    if env_key:
        return env_key

    settings = _get_vision_settings_from_db()
    return settings.get('vision_api_key', _VISION_DEFAULTS['vision_api_key'])


def get_ollama_vision_verify_ssl() -> bool:
    """Get whether to verify SSL for vision Ollama connections."""
    return OLLAMA_VISION_VERIFY_SSL


def get_ollama_vision_request_headers() -> dict:
    """Get request headers for vision Ollama API calls including authorization."""
    headers = {}
    api_key = get_ollama_vision_api_key()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def get_ollama_vision_enable_thinking() -> bool:
    """Get whether to enable thinking/reasoning for vision models.
    
    Default is False to prioritize speed.
    """
    return OLLAMA_VISION_ENABLE_THINKING


def get_vision_model() -> str:
    """Get the vision model for chat image processing.

    Priority: Environment variable > Default (database ignored for safety)
    """
    # Always use environment variable or default - ignore database to prevent wrong model
    env_model = os.getenv("OLLAMA_VISION_MODEL")
    if env_model:
        return env_model

    default_model = _VISION_DEFAULTS['vision_model']
    return default_model


def get_pdf_image_model() -> str:
    """Get the model for PDF image description generation.
    
    Priority: Environment variable > Database > Default
    """
    env_model = os.getenv("OLLAMA_PDF_IMAGE_MODEL")
    if env_model:
        return env_model
        
    settings = _get_vision_settings_from_db()
    return settings.get('pdf_image_model', _VISION_DEFAULTS['pdf_image_model'])


def get_embedding_model_name() -> str:
    """Get the embedding model name.
    
    Priority: Environment variable > Database > Default
    """
    env_model = os.getenv("OLLAMA_EMBEDDING_MODEL")
    if env_model:
        return env_model
        
    settings = _get_embedding_settings_from_db()
    return settings.get('embedding_model', _EMBEDDING_DEFAULTS['embedding_model'])


def get_embedding_dimension() -> int:
    """Get the embedding dimension.
    
    Priority: Environment variable > Database > Default
    """
    env_dim = os.getenv("OLLAMA_EMBEDDING_DIMENSION")
    if env_dim:
        try:
            return int(env_dim)
        except (ValueError, TypeError):
            pass

    settings = _get_embedding_settings_from_db()
    try:
        return int(settings.get('embedding_dimension', _EMBEDDING_DEFAULTS['embedding_dimension']))
    except (ValueError, TypeError):
        return int(_EMBEDDING_DEFAULTS['embedding_dimension'])


def get_default_model() -> str:
    """Get the default model (LLMVerse fixed model)."""
    return LLMVERSE_MODEL


def get_llmverse_base_url() -> str:
    """Get the LLMVerse API base URL."""
    return LLMVERSE_BASE_URL


def get_llmverse_api_key() -> str:
    """Get the LLMVerse API key."""
    return LLMVERSE_API_KEY


def get_miniverse_inference_model() -> str:
    """Get the inference model for Mini Verse chat conversations.

    Mini Verses always use Ollama as the inference backend with a dedicated model.
    This is separate from the main chat inference backend configuration.
    """
    return MINIVERSE_INFERENCE_MODEL


def get_config_summary() -> dict:
    """Get a summary of the current LLM configuration."""
    return {
        "inference_backend": "llmverse",
        "inference_model": LLMVERSE_MODEL,
        "inference_url": LLMVERSE_BASE_URL,
        "embedding_model": get_embedding_model_name(),
        "embedding_dimension": get_embedding_dimension(),
        "embedding_url": get_ollama_base_url(),
        "vision_model": get_vision_model(),
        "vision_url": get_ollama_vision_base_url(),
        "pdf_image_model": get_pdf_image_model(),
        "miniverse_inference_model": MINIVERSE_INFERENCE_MODEL,
        "milvus_uri": MILVUS_URI,
        "rag_chunk_size": RAG_CHUNK_SIZE,
        "rag_top_k": RAG_TOP_K,
    }

