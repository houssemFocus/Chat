import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent / "src"))
from src import config

print(f"EMBEDDING_MODEL: {config.EMBEDDING_MODEL}")
print(f"EMBEDDING_DIMENSION: {config.EMBEDDING_DIMENSION}")
print(f"CHUNK_TOKEN_SIZE: {config.CHUNK_TOKEN_SIZE}")
print(f"CHUNK_OVERLAP_TOKEN_SIZE: {config.CHUNK_OVERLAP_TOKEN_SIZE}")
print(f"RETRIEVAL_TOP_K: {config.RETRIEVAL_TOP_K}")
print(f"RERANK_TOP_K: {config.RERANK_TOP_K}")
print(f"OLLAMA_LLM_CONTEXT: {config.OLLAMA_LLM_CONTEXT}")

if config.EMBEDDING_DIMENSION == 4096:
    print("✅ Dimension check passed.")
else:
    print("❌ Dimension check FAILED.")
