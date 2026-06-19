"""
Centralized LLM Configuration Module
Handles Ollama configuration for inference, embeddings, and vision models.
Embedding settings are fetched from database (admin configurable).
"""

import os
from typing import Optional, Dict, Any, List
import httpx
from openai import OpenAI
from llama_index.core.embeddings import BaseEmbedding

# ==================== LLMVERSE CONFIGURATION ====================
# Used for core inference via OpenAI-compatible API
LLMVERSE_DEFAULT_MODEL = os.getenv("LLMVERSE_MODEL", "qwen3.6-35b")
LLMVERSE_BASE_URL = os.getenv("LLMVERSE_BASE_URL", "http://10.5.13.4:10103")
LLMVERSE_API_KEY = os.getenv("LLMVERSE_API_KEY", "sk-18c9a909b5aa47728cabebde8670f13a")
LLMVERSE_VERIFY_SSL = os.getenv("LLMVERSE_VERIFY_SSL", "false").lower() == "true"

# ============================================================================
# VISION MODEL CONFIGURATION
# ============================================================================
# Vision uses separate Ollama instance on localhost:11434 (HTTP, no auth).
# Settings are fetched from database (admin configurable)

# Fallback defaults for vision settings (if database not available)
_VISION_DEFAULTS = {
    'vision_base_url': os.getenv("LLMVERSE_BASE_URL", "http://10.5.13.4:10103"),
    'vision_api_key': os.getenv("LLMVERSE_API_KEY", "sk-18c9a909b5aa47728cabebde8670f13a"),
    'vision_model': os.getenv("LLMVERSE_VISION_MODEL", "qwen3.6-35b"),
    'pdf_image_model': os.getenv("LLMVERSE_PDF_IMAGE_MODEL", "qwen3.6-35b")
}

# SSL verification for vision Ollama (disabled by default for self-signed certs)
LLMVERSE_VISION_VERIFY_SSL = os.getenv("LLMVERSE_VISION_VERIFY_SSL", "false").lower() == "true"

# Enable/Disable thinking/reasoning for vision models (default: false for speed)
LLMVERSE_VISION_ENABLE_THINKING = os.getenv("LLMVERSE_VISION_ENABLE_THINKING", "true").lower() == "true"

# Cache for vision settings (cleared when admin updates settings)
_vision_settings_cache: Optional[Dict[str, Any]] = None

# Cache for LLM settings (cleared when admin updates settings)
_llm_settings_cache: Optional[Dict[str, Any]] = None

# ==================== EMBEDDING CONFIGURATION ====================
# Embeddings use Ollama - settings fetched from database (admin configurable)
# Direct Ollama port 11434 for embeddings

_EMBEDDING_DEFAULTS = {
    'embedding_base_url': os.getenv("LLMVERSE_BASE_URL", "http://10.5.13.4:10103"),
    'embedding_model': os.getenv("LLMVERSE_EMBEDDING_MODEL", "qwen3-embedding"),
    'embedding_dimension': os.getenv("LLMVERSE_EMBEDDING_DIMENSION", "4096")
}

# Cache for embedding settings (cleared when admin updates settings)
_embedding_settings_cache: Optional[Dict[str, Any]] = None

# ==================== QDRANT CONFIGURATION ====================

QDRANT_HOST = os.getenv('QDRANT_HOST', None)  # None = use local file storage
QDRANT_PORT = int(os.getenv('QDRANT_PORT', '6333'))

# ==================== RAG CONFIGURATION ====================
# Token budget breakdown per request:
#   ~2000 tokens: system prompt + instructions
#   ~4000 tokens: chat history (recent messages)
#   ~2000 tokens: RAG context (6 chunks × ~330 tokens each)
#   ~6000 tokens: generation output (max_tokens)

RAG_SIZE_THRESHOLD = int(os.getenv("RAG_SIZE_THRESHOLD", "60000"))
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
MINIVERSE_INFERENCE_MODEL = os.getenv("MINIVERSE_INFERENCE_MODEL", "qwen3.6-35b")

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
        from database_pg import SystemSettingsDatabase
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


def get_llmverse_base_url() -> str:
    """Get LLM base URL (now using LLMVerse).
    
    Priority: Environment variable > Default
    """
    return LLMVERSE_BASE_URL


def get_llmverse_api_key() -> str:
    """Get Ollama API key for authentication."""
    env_key = os.getenv("LLMVERSE_API_KEY") or os.getenv("LLMVERSE_API_KEY")
    if env_key:
        return env_key
    return LLMVERSE_API_KEY


def get_llmverse_verify_ssl() -> bool:
    """Get whether to verify SSL for Ollama connections."""
    return LLMVERSE_VERIFY_SSL


def get_llmverse_request_headers() -> dict:
    """Get request headers for Ollama API calls including authorization."""
    headers = {}
    if LLMVERSE_API_KEY:
        headers["Authorization"] = f"Bearer {LLMVERSE_API_KEY}"
    return headers


def get_llmverse_client_kwargs() -> dict:
    """
    Get client kwargs for Ollama Python client (used by OllamaEmbedding).
    Configures SSL verification, authentication headers, and proxy bypass.
    """
    kwargs: Dict[str, Any] = {}
    # Configure SSL verification (False to disable for self-signed certs)
    kwargs["verify"] = LLMVERSE_VERIFY_SSL
    # Ensure we bypass environmental proxies for internal service-to-service calls
    kwargs["trust_env"] = False
    # Add authorization headers if API key is set
    if LLMVERSE_API_KEY:
        kwargs["headers"] = {"Authorization": f"Bearer {LLMVERSE_API_KEY}"}
    return kwargs


# ==================== LLM SETTINGS HELPER FUNCTIONS ====================


def _get_llm_settings_from_db() -> Dict[str, Any]:
    """Fetch global LLM settings from database with caching."""
    global _llm_settings_cache

    if _llm_settings_cache is not None:
        return _llm_settings_cache

    try:
        # Import here to avoid circular imports
        from database_pg import SystemSettingsDatabase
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
    
    Priority: Database > Default (0.7)
    """
    settings = _get_llm_settings_from_db()
    try:
        return float(settings.get('temperature', 0.7))
    except (ValueError, TypeError):
        return 0.7


def get_llm_frequency_penalty() -> float:
    """Get the global LLM frequency penalty setting from the database.
    
    Priority: Database > Default (0.1)
    """
    settings = _get_llm_settings_from_db()
    try:
        return float(settings.get('frequency_penalty', 0.1))
    except (ValueError, TypeError):
        return 0.1


def get_llm_presence_penalty() -> float:
    """Get the global LLM presence penalty setting from the database.
    
    Priority: Database > Default (0.1)
    """
    settings = _get_llm_settings_from_db()
    try:
        return float(settings.get('presence_penalty', 0.1))
    except (ValueError, TypeError):
        return 0.1


def get_llm_max_tokens() -> int:
    """Get the global LLM max tokens setting from the database.
    
    Priority: Database > Default (4096)
    """
    settings = _get_llm_settings_from_db()
    try:
        return int(settings.get('max_tokens', 4096))
    except (ValueError, TypeError):
        return 4096


# ==================== VISION MODEL HELPER FUNCTIONS ====================


def _get_vision_settings_from_db() -> Dict[str, Any]:
    """Fetch vision settings from database with caching."""
    global _vision_settings_cache

    if _vision_settings_cache is not None:
        return _vision_settings_cache

    try:
        # Import here to avoid circular imports
        from database_pg import SystemSettingsDatabase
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


def get_llmverse_vision_base_url() -> str:
    """Get base URL for vision models (LLMVerse).

    Priority: LLMVERSE_BASE_URL > LLMVERSE_VISION_BASE_URL > Database > Default
    """
    # LLMVerse env var takes highest priority (primary backend)
    llmverse_url = os.getenv("LLMVERSE_BASE_URL")
    if llmverse_url:
        return llmverse_url

    # Legacy LLMVERSE_VISION_BASE_URL fallback
    env_url = os.getenv("LLMVERSE_VISION_BASE_URL")
    if env_url:
        return env_url

    settings = _get_vision_settings_from_db()
    return settings.get('vision_base_url', _VISION_DEFAULTS['vision_base_url'])


def get_llmverse_vision_api_key() -> str:
    """Get Ollama API key for vision model authentication.

    Priority: Environment variable > Database > Default
    """
    # Environment variable takes priority
    env_key = os.getenv("LLMVERSE_API_KEY") or os.getenv("LLMVERSE_VISION_API_KEY")
    if env_key:
        return env_key

    settings = _get_vision_settings_from_db()
    return settings.get('vision_api_key', _VISION_DEFAULTS['vision_api_key'])


def get_llmverse_vision_verify_ssl() -> bool:
    """Get whether to verify SSL for vision Ollama connections."""
    return LLMVERSE_VISION_VERIFY_SSL


def get_llmverse_vision_request_headers() -> dict:
    """Get request headers for vision Ollama API calls including authorization."""
    headers = {}
    api_key = get_llmverse_vision_api_key()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def get_llmverse_vision_enable_thinking() -> bool:
    """Get whether to enable thinking/reasoning for vision models.
    
    Default is False to prioritize speed.
    """
    return LLMVERSE_VISION_ENABLE_THINKING


def get_vision_model() -> str:
    """Get the vision model for chat image processing.

    Priority: Environment variable > Default (database ignored for safety)
    """
    # Always use environment variable or default - ignore database to prevent wrong model
    env_model = os.getenv("LLMVERSE_VISION_MODEL")
    if env_model:
        print(f"[Vision Model] Using env var: {env_model}")
        return env_model

    default_model = _VISION_DEFAULTS['vision_model']
    print(f"[Vision Model] Using default: {default_model}")
    return default_model


def get_pdf_image_model() -> str:
    """Get the model for PDF image description generation.
    
    Priority: Environment variable > Database > Default
    """
    env_model = os.getenv("LLMVERSE_PDF_IMAGE_MODEL")
    if env_model:
        return env_model
        
    settings = _get_vision_settings_from_db()
    return settings.get('pdf_image_model', _VISION_DEFAULTS['pdf_image_model'])


def get_embedding_model_name() -> str:
    """Get the embedding model name.
    
    Priority: Environment variable > Database > Default
    """
    env_model = os.getenv("LLMVERSE_EMBEDDING_MODEL")
    if env_model:
        return env_model
        
    settings = _get_embedding_settings_from_db()
    return settings.get('embedding_model', _EMBEDDING_DEFAULTS['embedding_model'])


def get_embedding_dimension() -> int:
    """Get the embedding dimension.
    
    Priority: Environment variable > Database > Default
    """
    env_dim = os.getenv("LLMVERSE_EMBEDDING_DIMENSION")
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
    """Get the default model."""
    return LLMVERSE_DEFAULT_MODEL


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
        "inference_model": get_default_model(),
        "inference_url": get_llmverse_base_url(),
        "embedding_model": get_embedding_model_name(),
        "embedding_dimension": get_embedding_dimension(),
        "embedding_url": get_llmverse_base_url(),
        "vision_model": get_vision_model(),
        "vision_url": get_llmverse_vision_base_url(),
        "pdf_image_model": get_pdf_image_model(),
        "miniverse_inference_model": MINIVERSE_INFERENCE_MODEL,
        "qdrant_host": QDRANT_HOST,
        "qdrant_port": QDRANT_PORT,
        "rag_chunk_size": RAG_CHUNK_SIZE,
        "rag_top_k": RAG_TOP_K,
    }


# ==================== CUSTOM LLMVERSE EMBEDDING CLASS ====================

class LLMVerseEmbedding(BaseEmbedding):
    """
    Custom LlamaIndex Embedding class for LLMVerse (llama-cpp).
    Bypasses OpenAIEmbedding model name validation to support custom local models.
    """
    model_name: str
    base_url: str
    api_key: str
    verify_ssl: bool
    _client: OpenAI = None

    def __init__(
        self,
        model_name: str,
        base_url: str,
        api_key: str,
        verify_ssl: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            model_name=model_name,
            base_url=base_url,
            api_key=api_key,
            verify_ssl=verify_ssl,
            **kwargs,
        )
        self._client = OpenAI(
            base_url=f"{base_url}/v1" if not base_url.endswith("/v1") else base_url,
            api_key=api_key,
            http_client=httpx.Client(verify=verify_ssl, trust_env=False)
        )

    @classmethod
    def class_name(cls) -> str:
        return "LLMVerseEmbedding"

    def _get_query_embedding(self, query: str) -> List[float]:
        """Get embedding for a single query string."""
        response = self._client.embeddings.create(
            model=self.model_name,
            input=query,
            encoding_format="float"
        )
        return response.data[0].embedding

    def _get_text_embedding(self, text: str) -> List[float]:
        """Get embedding for a single text string."""
        response = self._client.embeddings.create(
            model=self.model_name,
            input=text,
            encoding_format="float"
        )
        return response.data[0].embedding

    def _get_text_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Get embeddings for a list of text strings."""
        response = self._client.embeddings.create(
            model=self.model_name,
            input=texts,
            encoding_format="float"
        )
        return [d.embedding for d in response.data]

    async def _aget_query_embedding(self, query: str) -> List[float]:
        """Asynchronously get embedding for a single query string."""
        return self._get_query_embedding(query)

    async def _aget_text_embedding(self, text: str) -> List[float]:
        """Asynchronously get embedding for a single text string."""
        return self._get_text_embedding(text)


