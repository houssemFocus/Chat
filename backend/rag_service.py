"""
RAG Service for ChatABT — Milvus Edition
Uses LlamaIndex with Milvus vector database (replaces Qdrant).
Implements per-conversation isolation with fully prefixed collection names.

Collection namespace (no conflict with RAG Juridique / LightRAG):
  chatapp_user_<id>_conv_<safe_conv_id>    ← conversation-scoped
  chatapp_user_<id>_default                 ← user-level fallback
  chatapp_mv_*                              ← MiniVerse (miniverse_rag_service.py)
  lightrag_*                                ← RAG Juridique (hybrid_rag_system — untouched)
"""

import os
import re
import hashlib
import logging
import uuid
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import threading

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

# Milvus client (for management ops)
from pymilvus import MilvusClient

# Centralized config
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
    RAG_SIZE_THRESHOLD,
    RAG_CHUNK_SIZE,
    RAG_CHUNK_OVERLAP,
    RAG_TOP_K,
    RAG_SIMILARITY_THRESHOLD,
    MAX_RETRIES,
    CONNECTION_TIMEOUT,
    BATCH_SIZE,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Collection prefix — ALL ChatApp RAG collections start with this prefix
# so they NEVER collide with LightRAG collections (lightrag_*)
# ---------------------------------------------------------------------------
_CHATAPP_PREFIX = "chatapp"


class RAGServiceError(Exception):
    pass

class IndexingError(RAGServiceError):
    pass

class RetrievalError(RAGServiceError):
    pass

class ConnectionError(RAGServiceError):
    pass


class RAGService:
    """
    Production-grade RAG Service using LlamaIndex + Milvus.
    Per-conversation isolation via collection namespacing.

    All ChatApp collections are prefixed `chatapp_` to avoid any collision with
    RAG Juridique / LightRAG collections which use the `lightrag_` prefix.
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
        """Reset embeddings to force reinitialization."""
        with cls._lock:
            cls._embeddings = None
            cls._initialized = False
            logger.info("RAG Service embeddings reset — will reinitialize on next use")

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
                Settings.chunk_size = RAG_CHUNK_SIZE
                Settings.chunk_overlap = RAG_CHUNK_OVERLAP

                # Milvus management client
                self._milvus_client = self._build_milvus_client()
                logger.info(f"✓ RAG Service initialized with Milvus at {MILVUS_URI}")

                self._initialized = True
                return

            except Exception as e:
                logger.error(f"Init attempt {attempt + 1}/{MAX_RETRIES} failed: {e}")
                if attempt == MAX_RETRIES - 1:
                    raise ConnectionError(f"Failed to initialize RAG Service: {e}")

    @staticmethod
    def _build_milvus_client() -> MilvusClient:
        """Build a MilvusClient with the correct auth method."""
        if MILVUS_TOKEN:
            return MilvusClient(uri=MILVUS_URI, token=MILVUS_TOKEN)
        if MILVUS_USER and MILVUS_PASSWORD:
            return MilvusClient(uri=MILVUS_URI, user=MILVUS_USER, password=MILVUS_PASSWORD)
        return MilvusClient(uri=MILVUS_URI)

    # ── Collection naming ────────────────────────────────────────────────────

    def _get_collection_name(self, user_id: int, conversation_id: str = None) -> str:
        """
        Generate a prefixed, isolated collection name.
        Pattern: chatapp_user_{id}_conv_{safe_cid}  or  chatapp_user_{id}_default
        """
        if conversation_id:
            safe_cid = re.sub(r'[^a-zA-Z0-9_]', '_', str(conversation_id))[:40]
            return f"{_CHATAPP_PREFIX}_user_{user_id}_conv_{safe_cid}"
        return f"{_CHATAPP_PREFIX}_user_{user_id}_default"

    # ── Vector store factory ─────────────────────────────────────────────────

    def _get_vector_store(self, collection_name: str) -> MilvusVectorStore:
        """Get a MilvusVectorStore for the given collection (creates it if needed)."""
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

    # ── Static helpers ───────────────────────────────────────────────────────

    @staticmethod
    def should_use_rag(content: str) -> bool:
        return len(content) > RAG_SIZE_THRESHOLD

    @staticmethod
    def generate_document_id(content: str, filename: str) -> str:
        content_hash = hashlib.md5(content.encode()).hexdigest()[:12]
        return f"{filename}_{content_hash}"

    @staticmethod
    def _extract_page_info(content: str) -> List[Dict[str, Any]]:
        page_pattern = re.compile(r'---\s*Page\s+(\d+)\s*---')
        pages = []
        for match in page_pattern.finditer(content):
            pages.append({
                "page_number": int(match.group(1)),
                "start_pos": match.start(),
                "marker_end": match.end(),
            })
        for i, page in enumerate(pages):
            page["end_pos"] = pages[i + 1]["start_pos"] if i + 1 < len(pages) else len(content)
        return pages

    @staticmethod
    def _find_pages_for_chunk(chunk_start, chunk_end, pages):
        if not pages:
            return [], ""
        chunk_pages = [p["page_number"] for p in pages
                       if chunk_start < p["end_pos"] and chunk_end > p["start_pos"]]
        if not chunk_pages:
            return [pages[0]["page_number"]], str(pages[0]["page_number"])
        page_range = str(chunk_pages[0]) if len(chunk_pages) == 1 else f"{min(chunk_pages)}-{max(chunk_pages)}"
        return chunk_pages, page_range

    @staticmethod
    def _detect_section_header(chunk: str) -> Optional[str]:
        patterns = [
            r'^(?:#+\s*)?(?:Chapter|CHAPTER)\s+[\dIVXivx]+[:\.\s]*(.+?)(?:\n|$)',
            r'^(?:#+\s*)?(?:Section|SECTION)\s+[\d\.]+[:\.\s]*(.+?)(?:\n|$)',
            r'^(?:#+\s*)?(\d+(?:\.\d+)+)\s+(.+?)(?:\n|$)',
            r'^(#{1,6})\s+(.+?)(?:\n|$)',
            r'^([A-Z][A-Z\s]{5,50})(?:\n|$)',
        ]
        for pattern in patterns:
            match = re.search(pattern, chunk[:500], re.MULTILINE)
            if match:
                groups = match.groups()
                return (f"{groups[0]} {groups[1]}" if len(groups) >= 2 else groups[0]).strip()
        return None

    # ── Document chunking ────────────────────────────────────────────────────

    def chunk_document(self, content: str, metadata: Dict[str, Any] = None) -> List[TextNode]:
        splitter = SentenceSplitter(chunk_size=RAG_CHUNK_SIZE, chunk_overlap=RAG_CHUNK_OVERLAP)
        pages = self._extract_page_info(content)
        total_pages = max((p["page_number"] for p in pages), default=0)

        doc = LlamaDocument(text=content, metadata=metadata or {})
        base_nodes = splitter.get_nodes_from_documents([doc])

        nodes = []
        current_pos = 0
        for i, node in enumerate(base_nodes):
            chunk_text = node.get_content()
            chunk_start = content.find(chunk_text, current_pos)
            if chunk_start == -1:
                chunk_start = content.find(chunk_text)
            chunk_end = chunk_start + len(chunk_text) if chunk_start >= 0 else current_pos + len(chunk_text)

            page_numbers, page_range = self._find_pages_for_chunk(chunk_start, chunk_end, pages)
            section_header = self._detect_section_header(chunk_text)

            enhanced_metadata = {
                **node.metadata,
                "chunk_index": i,
                "total_chunks": len(base_nodes),
                "char_offset_start": max(chunk_start, 0),
                "char_offset_end": chunk_end,
                "page_numbers": ",".join(map(str, page_numbers)) if page_numbers else "",
                "page_range": page_range,
                "total_pages": total_pages,
                "section_header": section_header or "",
            }
            nodes.append(TextNode(
                text=chunk_text,
                metadata=enhanced_metadata,
                id_=str(uuid.uuid4()),
            ))
            current_pos = max(current_pos, chunk_start + len(chunk_text) - RAG_CHUNK_OVERLAP)

        return nodes

    # ── Document existence check ─────────────────────────────────────────────

    def _check_document_exists(self, collection_name: str, doc_id: str) -> Tuple[bool, int]:
        """
        Check if a document is indexed in a collection.
        Uses Milvus JSON field path to query our custom doc_id stored in metadata.
        """
        try:
            if not self._milvus_client.has_collection(collection_name):
                return False, 0

            # Query via JSON path — metadata["doc_id"] is stored inside the metadata JSON field
            safe_doc_id = doc_id.replace('"', '\\"')
            results = self._milvus_client.query(
                collection_name=collection_name,
                filter=f'metadata["doc_id"] == "{safe_doc_id}"',
                output_fields=["id"],
                limit=16384,  # max scan
            )
            count = len(results)
            return count > 0, count

        except Exception as e:
            logger.warning(f"Error checking doc existence: {e}")
            return False, 0

    # ── Indexing ─────────────────────────────────────────────────────────────

    def index_document(
        self,
        content: str,
        filename: str,
        user_id: int,
        conversation_id: str = None,
        file_id: int = None,
    ) -> Dict[str, Any]:
        """Index a document into a user/conversation-specific Milvus collection."""
        start_time = datetime.now()
        try:
            doc_id = self.generate_document_id(content, filename)
            collection_name = self._get_collection_name(user_id, conversation_id)
            logger.info(f"Indexing '{filename}' → collection '{collection_name}'")

            exists, chunk_count = self._check_document_exists(collection_name, doc_id)
            if exists:
                logger.info(f"'{filename}' already indexed with {chunk_count} chunks")
                return {"success": True, "already_indexed": True, "doc_id": doc_id,
                        "chunks": chunk_count, "collection": collection_name}

            metadata = {
                "doc_id": doc_id,
                "filename": filename,
                "user_id": str(user_id),
                "conversation_id": conversation_id or "",
                "file_id": str(file_id or 0),
                "content_length": len(content),
                "indexed_at": datetime.now().isoformat(),
            }

            nodes = self.chunk_document(content, metadata)
            if not nodes:
                raise IndexingError("Document produced no chunks")

            vector_store = self._get_vector_store(collection_name)
            storage_context = StorageContext.from_defaults(vector_store=vector_store)
            VectorStoreIndex(nodes=nodes, storage_context=storage_context, embed_model=self._embeddings)

            duration = (datetime.now() - start_time).total_seconds()
            logger.info(f"✓ Indexed '{filename}': {len(nodes)} chunks in {duration:.2f}s")

            return {
                "success": True, "already_indexed": False,
                "doc_id": doc_id, "chunks": len(nodes),
                "content_length": len(content), "collection": collection_name,
                "duration_seconds": duration,
            }

        except Exception as e:
            logger.error(f"✗ Failed to index '{filename}': {e}")
            import traceback; traceback.print_exc()
            return {"success": False, "error": str(e)}

    # ── Retrieval ────────────────────────────────────────────────────────────

    def _search_collection(
        self,
        collection_name: str,
        query: str,
        doc_id: str = None,
        top_k: int = RAG_TOP_K,
    ) -> List[Dict[str, Any]]:
        try:
            if not self._milvus_client.has_collection(collection_name):
                return []

            stats = self._milvus_client.get_collection_stats(collection_name)
            row_count = int(stats.get("row_count", 0))
            logger.info(f"[RAG] Collection has {row_count} vectors (Note: stats may be delayed)")

            vector_store = self._get_vector_store(collection_name)
            index = VectorStoreIndex.from_vector_store(vector_store, embed_model=self._embeddings)
            retriever = index.as_retriever(similarity_top_k=top_k)
            nodes_with_scores: List[NodeWithScore] = retriever.retrieve(query)

            return [{
                "content": nws.node.get_content(),
                "metadata": nws.node.metadata,
                "relevance_score": float(nws.score or 0.0),
                "collection": collection_name,
            } for nws in nodes_with_scores]

        except Exception as e:
            logger.debug(f"[RAG] Error searching '{collection_name}': {e}")
            return []

    def retrieve_relevant_chunks(
        self,
        query: str,
        user_id: int = None,
        conversation_id: str = None,
        doc_id: str = None,
        top_k: int = RAG_TOP_K,
    ) -> List[Dict[str, Any]]:
        try:
            collection_name = self._get_collection_name(user_id, conversation_id)
            logger.info(f"[RAG] Searching '{collection_name}': {query[:80]}…")

            all_chunks = self._search_collection(collection_name, query, doc_id, top_k)
            all_chunks.sort(key=lambda x: x["relevance_score"], reverse=True)
            all_chunks = [c for c in all_chunks if c["relevance_score"] >= RAG_SIMILARITY_THRESHOLD]
            final = all_chunks[:top_k]
            logger.info(f"[RAG] Returning {len(final)} chunks")
            return final

        except Exception as e:
            logger.error(f"✗ Failed to retrieve chunks: {e}")
            import traceback; traceback.print_exc()
            return []

    # ── Context building ─────────────────────────────────────────────────────

    @staticmethod
    def _format_source_reference(metadata: Dict[str, Any], chunk_num: int) -> str:
        parts = [f"Source: {metadata.get('filename', 'Unknown')}"]
        page_range = metadata.get("page_range", "")
        if page_range:
            parts.append(f"Page {page_range}")
        section = metadata.get("section_header", "")
        if section:
            parts.append(f"Section: {section[:47]}…" if len(section) > 50 else f"Section: {section}")
        chunk_index = metadata.get("chunk_index", chunk_num - 1)
        total_chunks = metadata.get("total_chunks", 0)
        parts.append(f"Chunk {chunk_index + 1}/{total_chunks}" if total_chunks else f"Chunk {chunk_num}")
        return " | ".join(parts)

    def build_rag_context(
        self,
        query: str,
        user_id: int = None,
        conversation_id: str = None,
        doc_ids: List[str] = None,
    ) -> str:
        logger.info(f"=== build_rag_context: user={user_id}, conv={conversation_id} ===")
        all_chunks = []
        if doc_ids:
            for doc_id in doc_ids:
                all_chunks.extend(self.retrieve_relevant_chunks(query, user_id, conversation_id, doc_id))
        else:
            all_chunks = self.retrieve_relevant_chunks(query, user_id, conversation_id)

        if not all_chunks:
            logger.warning("⚠️ No chunks found — empty context")
            return ""

        seen = set()
        unique_chunks = []
        for chunk in sorted(all_chunks, key=lambda x: x["relevance_score"], reverse=True):
            h = hashlib.md5(chunk["content"].encode()).hexdigest()
            if h not in seen:
                seen.add(h)
                unique_chunks.append(chunk)

        chunks_by_source: Dict[str, list] = {}
        for chunk in unique_chunks[:RAG_TOP_K]:
            src = chunk["metadata"].get("filename", "Unknown")
            chunks_by_source.setdefault(src, []).append(chunk)

        context_parts = [
            "### Relevant Document Context",
            f"*Retrieved from {len(chunks_by_source)} source document(s)*\n"
        ]
        chunk_num = 1
        for source_file, source_chunks in chunks_by_source.items():
            context_parts.append(f"---\n**📄 From: {source_file}**\n")
            for chunk in source_chunks:
                ref = self._format_source_reference(chunk["metadata"], chunk_num)
                rel = chunk.get("relevance_score", 0)
                context_parts.append(f"**[{ref}]** _(relevance: {rel:.3f})_\n{chunk['content']}\n")
                chunk_num += 1

        final_context = "\n".join(context_parts)
        logger.info(f"✓ Built context: {len(final_context)} chars from {len(chunks_by_source)} sources")
        return final_context

    # ── Management ───────────────────────────────────────────────────────────

    def delete_document(self, doc_id: str, user_id: int = None, conversation_id: str = None) -> bool:
        try:
            collection_name = self._get_collection_name(user_id, conversation_id)
            if not self._milvus_client.has_collection(collection_name):
                return True

            safe_doc_id = doc_id.replace('"', '\\"')
            self._milvus_client.delete(
                collection_name=collection_name,
                filter=f'metadata["doc_id"] == "{safe_doc_id}"',
            )
            logger.info(f"✓ Deleted doc {doc_id} from {collection_name}")
            return True

        except Exception as e:
            logger.error(f"✗ Failed to delete doc {doc_id}: {e}")
            return False

    def delete_collection(self, user_id: int, conversation_id: str = None) -> bool:
        try:
            collection_name = self._get_collection_name(user_id, conversation_id)
            if self._milvus_client.has_collection(collection_name):
                self._milvus_client.drop_collection(collection_name)
                logger.info(f"✓ Dropped collection: {collection_name}")
            return True
        except Exception as e:
            logger.error(f"✗ Failed to drop collection: {e}")
            return False

    def get_indexed_documents(self, user_id: int = None, conversation_id: str = None) -> List[Dict[str, Any]]:
        try:
            collection_name = self._get_collection_name(user_id, conversation_id)
            if not self._milvus_client.has_collection(collection_name):
                return []

            results = self._milvus_client.query(
                collection_name=collection_name,
                filter="id != ''",
                output_fields=["metadata"],
                limit=16384,
            )

            docs: Dict[str, Dict] = {}
            for row in results:
                meta = row.get("metadata", {})
                if isinstance(meta, str):
                    import json
                    try:
                        meta = json.loads(meta)
                    except Exception:
                        meta = {}
                doc_id = meta.get("doc_id")
                if doc_id and doc_id not in docs:
                    docs[doc_id] = {
                        "doc_id": doc_id,
                        "filename": meta.get("filename"),
                        "user_id": meta.get("user_id"),
                        "conversation_id": meta.get("conversation_id"),
                        "content_length": meta.get("content_length"),
                        "indexed_at": meta.get("indexed_at"),
                    }
            return list(docs.values())

        except Exception as e:
            logger.error(f"✗ Failed to get indexed documents: {e}")
            return []

    def get_collection_stats(self, user_id: int, conversation_id: str = None) -> Dict[str, Any]:
        try:
            collection_name = self._get_collection_name(user_id, conversation_id)
            if not self._milvus_client.has_collection(collection_name):
                return {"document_count": 0, "chunk_count": 0, "exists": False}

            stats = self._milvus_client.get_collection_stats(collection_name)
            chunk_count = int(stats.get("row_count", 0))
            docs = self.get_indexed_documents(user_id, conversation_id)

            return {
                "document_count": len(docs),
                "chunk_count": chunk_count,
                "exists": True,
                "collection_name": collection_name,
            }
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {"document_count": 0, "chunk_count": 0, "exists": False}


# ---------------------------------------------------------------------------
# Singleton factory
# ---------------------------------------------------------------------------
_rag_service = None


def get_rag_service() -> RAGService:
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service
