import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ============================================
# Base Paths
# ============================================
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
# Using user specified directory for French BCT documents
INPUT_DIR = Path(r"C:\Users\pc\Desktop\RAG\bct_documents\bct_documents\french")
NEO4J_DATA_DIR = DATA_DIR / "neo4j"
LOGS_DIR = BASE_DIR / "logs"
LIGHTRAG_LOG_FILE = BASE_DIR / "lightrag.log"

# Ensure directories exist
INPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================
# Neo4j Configuration
# ============================================
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")

# ============================================
# Milvus Configuration
# ============================================
# Use a local file for Milvus Lite, or a URI for a standalone server
# Docker-based standalone server
MILVUS_URI = os.getenv("MILVUS_URI", "http://localhost:19530")
MILVUS_USER = os.getenv("MILVUS_USER", "")
MILVUS_PASSWORD = os.getenv("MILVUS_PASSWORD", "")
MILVUS_DB_NAME = os.getenv("MILVUS_DB_NAME", "default")
# Collection name for LightRAG
MILVUS_COLLECTION = os.getenv("MILVUS_COLLECTION", "lightrag_collection")

# Set environment variables for LightRAG's internal checks
os.environ["MILVUS_URI"] = MILVUS_URI
os.environ["MILVUS_USER"] = MILVUS_USER
os.environ["MILVUS_PASSWORD"] = MILVUS_PASSWORD
os.environ["MILVUS_DB_NAME"] = MILVUS_DB_NAME


# ============================================
# LLM Configuration
# ============================================
# 'ollama' or 'vllm'
LLM_BINDING = os.getenv("LLM_BINDING", "vllm") 
LLM_MODEL = os.getenv("LLM_MODEL", "gemma3:4b")

# vLLM Only Settings
VLLM_API_KEY = os.getenv("VLLM_API_KEY", "EMPTY")
VLLM_API_BASE = os.getenv("VLLM_API_BASE", "http://localhost:8000/v1")
VISION_MODEL = os.getenv("VISION_MODEL", "qwen3-vl:4b")

# ============================================
# OpenAI (Llama.cpp) Configuration
# ============================================
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "http://172.21.29.2:10101/v1")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "sk-no-key-required")
OPENAI_EMBEDDING_BASE_URL = os.getenv("OPENAI_EMBEDDING_BASE_URL", "http://172.21.29.2:11434/v1")
OPENAI_EMBEDDING_API_KEY = os.getenv("OPENAI_EMBEDDING_API_KEY", "EMPTY")

# ============================================
# Re-ranker Configuration
# ============================================
ENABLE_RERANK = os.getenv("ENABLE_RERANK", "True").lower() == "true"
# 'cohere', 'vllm', or 'transformers' (local)
RERANK_BINDING = os.getenv("RERANK_BINDING", "cohere")
RERANK_BINDING_HOST = os.getenv("RERANK_BINDING_HOST", "http://localhost:15003/v1/rerank")
RERANK_MODEL = os.getenv("RERANK_MODEL", "Qwen/Qwen3-Reranker-0.6B")
RERANK_TOP_K = int(os.getenv("RERANK_TOP_K", "5"))
RETRIEVAL_TOP_K = int(os.getenv("RETRIEVAL_TOP_K", "1000"))
COHERE_API_KEY = os.getenv("COHERE_API_KEY", "")

# ============================================
# Embedding Configuration
# ============================================
EMBEDDING_BINDING = os.getenv("EMBEDDING_BINDING", "ollama")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "mxbai-embed-large")

# ============================================
# Ollama Configuration
# ============================================
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY", "")
OLLAMA_VERIFY_SSL = os.getenv("OLLAMA_VERIFY_SSL", "true").lower() == "true"
OLLAMA_LLM_CONTEXT = int(os.getenv("OLLAMA_LLM_CONTEXT", "8192"))
OLLAMA_MAX_NEW_TOKENS = int(os.getenv("OLLAMA_MAX_NEW_TOKENS", "1024"))
OLLAMA_EMBED_CONTEXT = int(os.getenv("OLLAMA_EMBED_CONTEXT", "512"))

# ============================================
# LightRAG Chunking Configuration
# ============================================
# Increased chunk size for legal documents (articles are often lengthy)
CHUNK_TOKEN_SIZE = int(os.getenv("CHUNK_TOKEN_SIZE", "1024"))
CHUNK_OVERLAP_TOKEN_SIZE = int(os.getenv("CHUNK_OVERLAP_TOKEN_SIZE", "100"))
MAX_EXTRACTION_TOKENS = int(os.getenv("MAX_EXTRACTION_TOKENS", "6000"))

# ============================================
# LightRAG Processing Configuration
# ============================================
EMBEDDING_WORKERS = int(os.getenv("EMBEDDING_WORKERS", "8"))
LLM_WORKERS = int(os.getenv("LLM_WORKERS", "4"))
EMBEDDING_TIMEOUT = int(os.getenv("EMBEDDING_TIMEOUT", "300"))
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "300"))

# ============================================
# Application Configuration
# ============================================
LIGHTRAG_WORK_DIR = Path(os.getenv("LIGHTRAG_WORK_DIR", str(DATA_DIR / "lightrag_store")))
LIGHTRAG_WORK_DIR.mkdir(parents=True, exist_ok=True)

DEBUG_MODE = os.getenv("DEBUG_MODE", "false").lower() == "true"

# ============================================
# Multi-Source Configuration
# ============================================
SOURCES_DIR = DATA_DIR / "sources"
SOURCES_DIR.mkdir(parents=True, exist_ok=True)

def get_source_paths(source_id: str) -> dict:
    """Get paths for a specific source.
    
    Returns dict with:
        - input_dir: Path for uploaded files
        - lightrag_dir: Path for LightRAG working directory
        - milvus_collection: Milvus collection name
    """
    source_dir = SOURCES_DIR / source_id
    input_dir = source_dir / "input"
    lightrag_dir = source_dir / "lightrag_store"
    
    # Create directories
    input_dir.mkdir(parents=True, exist_ok=True)
    lightrag_dir.mkdir(parents=True, exist_ok=True)
    
    # Collection name: prefix with src_ and sanitize
    milvus_collection = f"src_{source_id.replace('-', '_')}"
    
    return {
        "input_dir": input_dir,
        "lightrag_dir": lightrag_dir,
        "milvus_collection": milvus_collection,
    }

# ============================================
# Embedding Dimension Detection
# ============================================
def get_embedding_dimension(model_name: str) -> int:
    """Auto-detect embedding dimension based on model name."""
    model_lower = model_name.lower()
    
    if "nomic" in model_lower:
        return 768
    elif "bge-m3" in model_lower or "mxbai" in model_lower:
        return 1024
    elif "qwen3-embedding:0.6b" in model_lower or "qwen3-embedding-0.6b" in model_lower:
        return 1024
    elif "qwen3-embedding:4b" in model_lower or "qwen3-embedding-4b" in model_lower:
        return 2560
    elif "qwen3-embedding:8b" in model_lower or "qwen3-embedding-8b" in model_lower:
        return 4096
    elif "qwen" in model_lower:
        if "embedding" in model_lower:
            if "0.6b" in model_lower:
                return 1024
            elif "4b" in model_lower:
                return 2560
            elif "8b" in model_lower:
                return 4096
            else:
                return 1024  # Default fallback for other Qwen embedding models
        return 4096
    else:
        # Default to 1024 for unknown models
        return 1024

EMBEDDING_DIMENSION = get_embedding_dimension(EMBEDDING_MODEL)
