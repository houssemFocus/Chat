"""
MiniVerse RAG Service for ChatABT — Milvus Edition
Uses LlamaIndex with Milvus vector database (replaces Qdrant).
Each MiniVerse has its own isolated collection.

Collection namespace:
  chatapp_mv_<safe_miniverse_id>    ← all MiniVerse collections
  chatapp_user_*                    ← normal RAG (rag_service.py)
  lightrag_*                        ← RAG Juridique (hybrid_rag_system — untouched)
"""

import os
import hashlib
import re
import uuid
import json
import logging
import threading
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse
from datetime import datetime

import requests

from llm_config import (
    get_ollama_base_url,
    get_embedding_model_name,
    get_embedding_dimension,
    get_ollama_request_headers,
    get_ollama_client_kwargs,
    MILVUS_URI,
    MILVUS_USER,
    MILVUS_PASSWORD,
    MILVUS_TOKEN,
    MINIVERSE_CHUNK_SIZE,
    MINIVERSE_CHUNK_OVERLAP,
    MINIVERSE_TOP_K,
    MINIVERSE_SIMILARITY_THRESHOLD,
    MAX_RETRIES,
    CONNECTION_TIMEOUT,
    BATCH_SIZE,
)

# LlamaIndex
from llama_index.core import (
    VectorStoreIndex,
    Document as LlamaDocument,
    Settings,
    StorageContext,
)
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import TextNode, NodeWithScore
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.vector_stores.milvus import MilvusVectorStore

# Milvus direct client (management ops)
from pymilvus import MilvusClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Collection prefix — chatapp_mv_ guarantees no collision with:
#   rag_service.py   → chatapp_user_*
#   RAG Juridique    → lightrag_*
# ---------------------------------------------------------------------------
_MV_PREFIX = "chatapp_mv"


class MiniVerseRAGError(Exception):
    pass

class MiniVerseIndexingError(MiniVerseRAGError):
    pass

class MiniVerseRetrievalError(MiniVerseRAGError):
    pass


class MiniVerseRAGService:
    """
    Production-grade RAG Service for MiniVerses using LlamaIndex + Milvus.
    Each MiniVerse gets its own isolated collection (chatapp_mv_<id>).
    """

    _instance = None
    _embeddings = None
    _milvus_client: Optional[MilvusClient] = None
    _initialized = False
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not self._initialized:
            with self._lock:
                if not self._initialized:
                    self._initialize()

    @classmethod
    def reset_embeddings(cls):
        with cls._lock:
            cls._embeddings = None
            cls._initialized = False
            logger.info("MiniVerse RAG Service embeddings reset")

    # ── Initialization ───────────────────────────────────────────────────────

    def _initialize(self):
        for attempt in range(MAX_RETRIES):
            try:
                # OpenAI-compatible embeddings via llama.cpp
                self._embeddings = OpenAIEmbedding(
                    model_name=get_embedding_model_name(),
                    api_base=get_ollama_base_url(),
                    api_key="sk-no-key-required",
                    embed_batch_size=BATCH_SIZE,
                    timeout=float(CONNECTION_TIMEOUT),
                )
                logger.info(f"✓ Embeddings: {get_embedding_model_name()} at {get_ollama_base_url()}")

                Settings.embed_model = self._embeddings
                Settings.chunk_size = MINIVERSE_CHUNK_SIZE
                Settings.chunk_overlap = MINIVERSE_CHUNK_OVERLAP

                self._milvus_client = self._build_milvus_client()
                logger.info(f"✓ MiniVerse RAG Service initialized with Milvus at {MILVUS_URI}")

                self._initialized = True
                return

            except Exception as e:
                logger.error(f"Init attempt {attempt + 1}/{MAX_RETRIES} failed: {e}")
                if attempt == MAX_RETRIES - 1:
                    raise MiniVerseRAGError(f"Failed to initialize after {MAX_RETRIES} attempts: {e}")

    @staticmethod
    def _build_milvus_client() -> MilvusClient:
        if MILVUS_TOKEN:
            return MilvusClient(uri=MILVUS_URI, token=MILVUS_TOKEN)
        if MILVUS_USER and MILVUS_PASSWORD:
            return MilvusClient(uri=MILVUS_URI, user=MILVUS_USER, password=MILVUS_PASSWORD)
        return MilvusClient(uri=MILVUS_URI)

    # ── Collection naming ────────────────────────────────────────────────────

    def _get_collection_name(self, mini_verse_id: str) -> str:
        """
        Generate a prefixed MiniVerse collection name.
        Pattern: chatapp_mv_<safe_id>
        """
        safe_id = re.sub(r'[^a-zA-Z0-9_]', '_', str(mini_verse_id))[:48]
        name = f"{_MV_PREFIX}_{safe_id}"
        logger.debug(f"[MV] Collection for '{mini_verse_id}': {name}")
        return name

    # ── Vector store factory ─────────────────────────────────────────────────

    def _get_vector_store(self, collection_name: str) -> MilvusVectorStore:
        kwargs: Dict[str, Any] = {
            "uri": MILVUS_URI,
            "collection_name": collection_name,
            "dim": get_embedding_dimension(),
            "overwrite": False,
        }
        if MILVUS_TOKEN:
            kwargs["token"] = MILVUS_TOKEN
        elif MILVUS_USER and MILVUS_PASSWORD:
            kwargs["user"] = MILVUS_USER
            kwargs["password"] = MILVUS_PASSWORD
        return MilvusVectorStore(**kwargs)

    # ── Helpers ──────────────────────────────────────────────────────────────

    @staticmethod
    def generate_document_id(content: str, filename: str) -> str:
        content_hash = hashlib.md5(content.encode()).hexdigest()[:12]
        return f"mv_{filename}_{content_hash}"

    @staticmethod
    def generate_url_id(url: str) -> str:
        url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
        domain = urlparse(url).netloc.replace('.', '_')
        return f"url_{domain}_{url_hash}"

    def chunk_document(self, content: str, metadata: Dict[str, Any]) -> List[TextNode]:
        splitter = SentenceSplitter(chunk_size=MINIVERSE_CHUNK_SIZE, chunk_overlap=MINIVERSE_CHUNK_OVERLAP)
        doc = LlamaDocument(text=content, metadata=metadata or {})
        base_nodes = splitter.get_nodes_from_documents([doc])

        nodes = []
        for i, node in enumerate(base_nodes):
            enhanced_metadata = {
                **node.metadata,
                "chunk_index": i,
                "total_chunks": len(base_nodes),
            }
            nodes.append(TextNode(
                text=node.get_content(),
                metadata=enhanced_metadata,
                id_=str(uuid.uuid4()),
            ))
        return nodes

    # ── Document existence check ─────────────────────────────────────────────

    def _check_document_exists(self, collection_name: str, doc_id: str) -> tuple:
        try:
            if not self._milvus_client.has_collection(collection_name):
                return False, 0

            safe_doc_id = doc_id.replace('"', '\\"')
            results = self._milvus_client.query(
                collection_name=collection_name,
                filter=f'metadata["doc_id"] == "{safe_doc_id}"',
                output_fields=["id"],
                limit=16384,
            )
            count = len(results)
            return count > 0, count

        except Exception as e:
            logger.warning(f"Error checking doc existence: {e}")
            return False, 0

    # ── Indexing ─────────────────────────────────────────────────────────────

    def index_document(
        self,
        mini_verse_id: str,
        content: str,
        filename: str,
        user_id: int,
        image_descriptions: str = None,
    ) -> Dict[str, Any]:
        """Index a document into a MiniVerse's Milvus collection."""
        start_time = datetime.now()
        try:
            collection_name = self._get_collection_name(mini_verse_id)
            doc_id = self.generate_document_id(content, filename)
            logger.info(f"Indexing '{filename}' → '{collection_name}'")

            exists, chunk_count = self._check_document_exists(collection_name, doc_id)
            if exists:
                logger.info(f"'{filename}' already indexed: {chunk_count} chunks")
                return {"success": True, "already_indexed": True, "doc_id": doc_id, "chunks": chunk_count}

            full_content = content
            if image_descriptions:
                full_content += f"\n\n[IMAGE DESCRIPTIONS]\n{image_descriptions}"

            metadata = {
                "doc_id": doc_id,
                "filename": filename,
                "user_id": str(user_id),
                "mini_verse_id": mini_verse_id,
                "content_length": len(content),
                "has_images": "true" if image_descriptions else "false",
                "indexed_at": datetime.now().isoformat(),
            }

            nodes = self.chunk_document(full_content, metadata)
            if not nodes:
                raise MiniVerseIndexingError("Document produced no chunks")

            vector_store = self._get_vector_store(collection_name)
            storage_context = StorageContext.from_defaults(vector_store=vector_store)
            VectorStoreIndex(nodes=nodes, storage_context=storage_context, embed_model=self._embeddings)

            duration = (datetime.now() - start_time).total_seconds()
            logger.info(f"✓ Indexed '{filename}' in MiniVerse {mini_verse_id}: {len(nodes)} chunks in {duration:.2f}s")

            return {
                "success": True, "already_indexed": False,
                "doc_id": doc_id, "chunks": len(nodes),
                "content_length": len(full_content), "duration_seconds": duration,
            }

        except Exception as e:
            logger.error(f"✗ Failed to index in MiniVerse: {e}")
            import traceback; traceback.print_exc()
            return {"success": False, "error": str(e)}

    # ── Retrieval ────────────────────────────────────────────────────────────

    def retrieve_relevant_chunks(
        self,
        mini_verse_id: str,
        query: str,
        user_id: int = None,
        top_k: int = MINIVERSE_TOP_K,
    ) -> List[Dict[str, Any]]:
        try:
            collection_name = self._get_collection_name(mini_verse_id)
            logger.info(f"[MV RAG] Searching '{collection_name}': {query[:80]}…")

            if not self._milvus_client.has_collection(collection_name):
                logger.warning(f"[MV RAG] Collection '{collection_name}' does not exist")
                return []

            stats = self._milvus_client.get_collection_stats(collection_name)
            row_count = int(stats.get("row_count", 0))
            logger.info(f"[MV RAG] Collection has {row_count} vectors (Note: stats may be delayed)")

            vector_store = self._get_vector_store(collection_name)
            index = VectorStoreIndex.from_vector_store(vector_store, embed_model=self._embeddings)
            retriever = index.as_retriever(similarity_top_k=top_k)
            nodes_with_scores: List[NodeWithScore] = retriever.retrieve(query)

            logger.info(f"[MV RAG] Found {len(nodes_with_scores)} matches")

            chunks = []
            for nws in nodes_with_scores:
                score = float(nws.score or 0.0)
                if score < MINIVERSE_SIMILARITY_THRESHOLD:
                    fname = nws.node.metadata.get("filename", "unknown")
                    logger.debug(f"[MV RAG] Skipping '{fname}' score={score:.4f} (below threshold)")
                    continue
                chunks.append({
                    "content": nws.node.get_content(),
                    "metadata": nws.node.metadata,
                    "relevance_score": score,
                })
            return chunks

        except Exception as e:
            logger.error(f"✗ Failed to retrieve from MiniVerse: {e}")
            import traceback; traceback.print_exc()
            return []

    def build_rag_context(
        self,
        mini_verse_id: str,
        query: str,
        user_id: int = None,
        include_sources: bool = True,
    ) -> str:
        logger.info(f"[MV RAG] build_rag_context for '{mini_verse_id}': {query[:100]}…")
        chunks = self.retrieve_relevant_chunks(mini_verse_id, query, user_id)

        if not chunks:
            logger.warning("[MV RAG] No chunks found — empty context")
            return ""

        logger.info(f"[MV RAG] Retrieved {len(chunks)} chunks")

        seen = set()
        unique_chunks = []
        for chunk in chunks:
            h = hashlib.md5(chunk["content"].encode()).hexdigest()
            if h not in seen:
                seen.add(h)
                unique_chunks.append(chunk)

        logger.info(f"[MV RAG] {len(unique_chunks)} unique chunks after dedup")

        context_parts = ["### Mini Verse Knowledge Base Context\n"]
        for i, chunk in enumerate(unique_chunks, 1):
            metadata = chunk["metadata"]
            source_type = metadata.get("source_type", "document")
            source = (metadata.get("title") or metadata.get("url", "Unknown URL")
                      if source_type == "url" else metadata.get("filename", "Unknown"))
            if include_sources:
                context_parts.append(f"**[Source: {source}]**\n{chunk['content']}\n")
            else:
                context_parts.append(f"{chunk['content']}\n")

        context = "\n".join(context_parts)
        logger.info(f"[MV RAG] Built context: {len(context)} chars")
        return context

    # ── Management ───────────────────────────────────────────────────────────

    def delete_document(self, mini_verse_id: str, doc_id: str) -> bool:
        try:
            collection_name = self._get_collection_name(mini_verse_id)
            if not self._milvus_client.has_collection(collection_name):
                return True

            safe_doc_id = doc_id.replace('"', '\\"')
            self._milvus_client.delete(
                collection_name=collection_name,
                filter=f'metadata["doc_id"] == "{safe_doc_id}"',
            )
            logger.info(f"✓ Deleted {doc_id} from MiniVerse {mini_verse_id}")
            return True
        except Exception as e:
            logger.error(f"✗ Failed to delete from MiniVerse: {e}")
            return False

    def delete_collection(self, mini_verse_id: str) -> bool:
        try:
            collection_name = self._get_collection_name(mini_verse_id)
            logger.debug(f"Dropping Milvus collection: {collection_name}")
            if self._milvus_client.has_collection(collection_name):
                self._milvus_client.drop_collection(collection_name)
                logger.info(f"✓ Dropped MiniVerse collection: {collection_name}")
            else:
                logger.info(f"Collection '{collection_name}' does not exist — nothing to drop")

            still_exists = self._milvus_client.has_collection(collection_name)
            logger.debug(f"Collection still exists after drop: {still_exists}")
            return True

        except Exception as e:
            logger.error(f"✗ Failed to drop MiniVerse collection: {e}")
            return False

    def get_collection_stats(self, mini_verse_id: str) -> Dict[str, Any]:
        try:
            collection_name = self._get_collection_name(mini_verse_id)
            if not self._milvus_client.has_collection(collection_name):
                return {"document_count": 0, "chunk_count": 0, "documents": []}

            stats = self._milvus_client.get_collection_stats(collection_name)
            chunk_count = int(stats.get("row_count", 0))

            # Get unique doc_ids via metadata query
            results = self._milvus_client.query(
                collection_name=collection_name,
                filter="id != ''",
                output_fields=["metadata"],
                limit=16384,
            )
            doc_ids = set()
            for row in results:
                meta = row.get("metadata", {})
                if isinstance(meta, str):
                    try:
                        meta = json.loads(meta)
                    except Exception:
                        meta = {}
                doc_id = meta.get("doc_id")
                if doc_id:
                    doc_ids.add(doc_id)

            return {
                "document_count": len(doc_ids),
                "chunk_count": chunk_count,
                "documents": list(doc_ids),
            }

        except Exception as e:
            logger.error(f"✗ Failed to get stats: {e}")
            return {"document_count": 0, "chunk_count": 0, "documents": []}

    # ── URL indexing ─────────────────────────────────────────────────────────

    @staticmethod
    def fetch_url_content(url: str, timeout: int = 30, extract_images: bool = False, verify_ssl: bool = True) -> Dict[str, Any]:
        try:
            from web_search import WebSearchTool
            result = WebSearchTool.scrape_url(url, extract_images=extract_images)
            if not result.get('success'):
                return {"success": False, "error": result.get('error', 'Unknown error')}
            return {
                "success": True,
                "title": result.get('title'),
                "content": result.get('content'),
                "content_length": result.get('content_length'),
                "url": result.get('url'),
                "image_count": result.get('image_count', 0),
            }
        except Exception as e:
            logger.error(f"Failed to fetch URL: {e}")
            return {"success": False, "error": f"Failed to fetch URL: {str(e)}"}

    def index_url(
        self,
        mini_verse_id: str,
        url: str,
        user_id: int,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        start_time = datetime.now()
        try:
            collection_name = self._get_collection_name(mini_verse_id)
            doc_id = self.generate_url_id(url)
            logger.info(f"Indexing URL '{url}' → '{collection_name}'")

            if not force_refresh:
                exists, chunk_count = self._check_document_exists(collection_name, doc_id)
                if exists:
                    logger.info(f"URL already indexed: {chunk_count} chunks")
                    return {"success": True, "already_indexed": True, "doc_id": doc_id, "chunks": chunk_count}
            else:
                self.delete_document(mini_verse_id, doc_id)

            fetch_result = self.fetch_url_content(url)
            if not fetch_result.get("success"):
                return fetch_result

            content = fetch_result["content"]
            title = fetch_result["title"]
            image_count = fetch_result.get("image_count", 0)

            logger.info(f"=== URL CONTENT ({url}) ===\n{content[:1000]}\n===")

            if not content or len(content) < 50:
                return {"success": False, "error": "URL content too short or empty"}

            metadata = {
                "doc_id": doc_id,
                "url": url,
                "title": title or "",
                "user_id": str(user_id),
                "mini_verse_id": mini_verse_id,
                "content_length": len(content),
                "source_type": "url",
                "has_images": "true" if image_count > 0 else "false",
                "indexed_at": datetime.now().isoformat(),
            }

            nodes = self.chunk_document(content, metadata)
            if not nodes:
                raise MiniVerseIndexingError("URL content produced no chunks")

            vector_store = self._get_vector_store(collection_name)
            storage_context = StorageContext.from_defaults(vector_store=vector_store)
            VectorStoreIndex(nodes=nodes, storage_context=storage_context, embed_model=self._embeddings)

            duration = (datetime.now() - start_time).total_seconds()
            logger.info(f"✓ Indexed URL '{url}': {len(nodes)} chunks, {image_count} images in {duration:.2f}s")

            return {
                "success": True, "already_indexed": False,
                "doc_id": doc_id, "title": title, "chunks": len(nodes),
                "content_length": len(content), "image_count": image_count,
                "duration_seconds": duration,
            }

        except Exception as e:
            logger.error(f"✗ Failed to index URL in MiniVerse: {e}")
            import traceback; traceback.print_exc()
            return {"success": False, "error": str(e)}

    def delete_url(self, mini_verse_id: str, url_doc_id: str) -> bool:
        return self.delete_document(mini_verse_id, url_doc_id)


# ---------------------------------------------------------------------------
# Singleton factory
# ---------------------------------------------------------------------------
_miniverse_rag_service = None


def get_miniverse_rag_service() -> MiniVerseRAGService:
    global _miniverse_rag_service
    if _miniverse_rag_service is None:
        _miniverse_rag_service = MiniVerseRAGService()
    return _miniverse_rag_service
