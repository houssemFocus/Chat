"""
Mini Verse RAG Service for isolated, specialized RAG environments.
Uses LlamaIndex with Qdrant vector database for production-grade performance.
Each Mini Verse has its own isolated Qdrant collection.

Features:
- Complete isolation between Mini Verses
- Banking-grade security and error handling
- URL content fetching with image extraction
- Production-ready logging and monitoring
- Uses Ollama for embeddings
"""

import os
import hashlib
import re
import uuid
import logging
import threading
import shutil
from typing import List, Dict, Any, Optional
from pathlib import Path
from urllib.parse import urlparse, urljoin
from datetime import datetime

import requests
from llm_config import (
    get_ollama_base_url,
    get_embedding_model_name,
    get_embedding_dimension,
    get_ollama_request_headers,
    get_ollama_client_kwargs,
    QDRANT_HOST,
    QDRANT_PORT,
    MINIVERSE_CHUNK_SIZE,
    MINIVERSE_CHUNK_OVERLAP,
    MINIVERSE_TOP_K,
    MINIVERSE_SIMILARITY_THRESHOLD,
    MAX_RETRIES,
    CONNECTION_TIMEOUT,
    BATCH_SIZE,
)

# LlamaIndex imports
from llama_index.core import (
    VectorStoreIndex,
    Document as LlamaDocument,
    Settings,
    StorageContext,
)
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import TextNode, NodeWithScore
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore

# Qdrant client
from qdrant_client import QdrantClient
from qdrant_client.http import models as qdrant_models
from qdrant_client.http.exceptions import UnexpectedResponse

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
MINIVERSE_QDRANT_DIR = os.path.join(os.path.dirname(__file__), "miniverse_qdrant")


class MiniVerseRAGError(Exception):
    """Base exception for Mini Verse RAG errors."""
    pass


class MiniVerseIndexingError(MiniVerseRAGError):
    """Exception for document indexing failures."""
    pass


class MiniVerseRetrievalError(MiniVerseRAGError):
    """Exception for retrieval failures."""
    pass


class MiniVerseRAGService:
    """
    Production-grade RAG Service for Mini Verses using LlamaIndex with Qdrant.
    Each Mini Verse gets its own isolated Qdrant collection.

    Features:
    - Complete collection isolation per Mini Verse
    - Thread-safe operations
    - Comprehensive error handling and logging
    - URL content fetching with image description
    """

    _instance = None
    _embeddings = None
    _qdrant_client = None
    _initialized = False
    _lock = threading.Lock()

    def __new__(cls):
        """Singleton pattern for shared resources."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize Mini Verse RAG service with centralized config."""
        if not self._initialized:
            with self._lock:
                if not self._initialized:
                    self._initialize()

    @classmethod
    def reset_embeddings(cls):
        """Reset embeddings to force reinitialization with new settings."""
        with cls._lock:
            cls._embeddings = None
            cls._initialized = False
            logger.info("Mini Verse RAG Service embeddings reset - will reinitialize on next use")

    def _initialize(self):
        """Initialize Ollama embeddings and Qdrant client."""
        for attempt in range(MAX_RETRIES):
            try:
                os.makedirs(MINIVERSE_QDRANT_DIR, exist_ok=True)

                # Initialize Ollama embeddings with API key authentication and SSL config
                ollama_headers = get_ollama_request_headers()
                ollama_client_kwargs = get_ollama_client_kwargs()
                self._embeddings = OllamaEmbedding(
                    model_name=get_embedding_model_name(),
                    base_url=get_ollama_base_url(),
                    embed_batch_size=BATCH_SIZE,
                    request_timeout=float(CONNECTION_TIMEOUT),
                    ollama_additional_kwargs={
                        "headers": ollama_headers,
                    },
                    client_kwargs=ollama_client_kwargs,
                )
                logger.info(f"✓ Using Ollama embeddings: {get_embedding_model_name()} at {get_ollama_base_url()}")

                # Set global settings
                Settings.embed_model = self._embeddings
                Settings.chunk_size = MINIVERSE_CHUNK_SIZE
                Settings.chunk_overlap = MINIVERSE_CHUNK_OVERLAP

                # Initialize Qdrant client - use Docker container if host is set, otherwise local file
                if QDRANT_HOST:
                    self._qdrant_client = QdrantClient(
                        host=QDRANT_HOST,
                        port=QDRANT_PORT,
                        timeout=CONNECTION_TIMEOUT,
                    )
                    logger.info(f"✓ Mini Verse RAG Service initialized with Qdrant at {QDRANT_HOST}:{QDRANT_PORT}")
                else:
                    self._qdrant_client = QdrantClient(
                        path=MINIVERSE_QDRANT_DIR,
                        timeout=CONNECTION_TIMEOUT,
                    )
                    logger.info(f"✓ Mini Verse RAG Service initialized with Qdrant at {MINIVERSE_QDRANT_DIR}")

                self._initialized = True
                return

            except Exception as e:
                logger.error(f"Initialization attempt {attempt + 1}/{MAX_RETRIES} failed: {e}")
                if attempt == MAX_RETRIES - 1:
                    raise MiniVerseRAGError(f"Failed to initialize after {MAX_RETRIES} attempts: {e}")

    def _get_collection_name(self, mini_verse_id: str) -> str:
        """Generate collection name for a Mini Verse."""
        # Sanitize ID for Qdrant (alphanumeric, underscore, dash only)
        safe_id = re.sub(r'[^a-zA-Z0-9_-]', '_', mini_verse_id)
        collection_name = f"miniverse_{safe_id}"
        logger.debug(f"[DEBUG] Collection name for Mini Verse '{mini_verse_id}': {collection_name}")
        return collection_name

    def _ensure_collection_exists(self, collection_name: str) -> None:
        """Ensure a Qdrant collection exists with correct dimensions."""
        try:
            expected_dim = get_embedding_dimension()

            if self._qdrant_client.collection_exists(collection_name):
                # Check if existing collection has correct dimension
                collection_info = self._qdrant_client.get_collection(collection_name)
                existing_dim = collection_info.config.params.vectors.size

                if existing_dim != expected_dim:
                    logger.warning(f"Collection '{collection_name}' has wrong dimension {existing_dim}, expected {expected_dim}. Recreating...")
                    self._qdrant_client.delete_collection(collection_name=collection_name)
                    self._qdrant_client.create_collection(
                        collection_name=collection_name,
                        vectors_config=qdrant_models.VectorParams(
                            size=expected_dim,
                            distance=qdrant_models.Distance.COSINE,
                        ),
                    )
                    logger.info(f"✓ Recreated Qdrant collection: {collection_name} (dim={expected_dim})")
                else:
                    logger.debug(f"Collection '{collection_name}' exists with correct dimension {existing_dim}")
            else:
                # Create new collection
                self._qdrant_client.create_collection(
                    collection_name=collection_name,
                    vectors_config=qdrant_models.VectorParams(
                        size=expected_dim,
                        distance=qdrant_models.Distance.COSINE,
                    ),
                )
                logger.info(f"✓ Created Qdrant collection: {collection_name} (dim={expected_dim})")
        except Exception as e:
            logger.error(f"Failed to ensure collection {collection_name}: {e}")
            raise MiniVerseRAGError(f"Failed to create collection: {e}")

    def _get_vector_store(self, collection_name: str) -> QdrantVectorStore:
        """Get QdrantVectorStore for a collection."""
        self._ensure_collection_exists(collection_name)
        return QdrantVectorStore(
            client=self._qdrant_client,
            collection_name=collection_name,
        )

    @staticmethod
    def generate_document_id(content: str, filename: str) -> str:
        """Generate unique document ID from content hash."""
        content_hash = hashlib.md5(content.encode()).hexdigest()[:12]
        return f"mv_{filename}_{content_hash}"

    def chunk_document(self, content: str, metadata: Dict[str, Any]) -> List[TextNode]:
        """Chunk a document with metadata for each chunk using LlamaIndex."""
        splitter = SentenceSplitter(
            chunk_size=MINIVERSE_CHUNK_SIZE,
            chunk_overlap=MINIVERSE_CHUNK_OVERLAP,
        )

        # Create LlamaIndex document
        doc = LlamaDocument(text=content, metadata=metadata or {})

        # Split into nodes
        base_nodes = splitter.get_nodes_from_documents([doc])

        # Enhance with chunk metadata
        nodes = []
        for i, node in enumerate(base_nodes):
            enhanced_metadata = {
                **node.metadata,
                "chunk_index": i,
                "total_chunks": len(base_nodes),
            }
            enhanced_node = TextNode(
                text=node.get_content(),
                metadata=enhanced_metadata,
                id_=str(uuid.uuid4()),
            )
            nodes.append(enhanced_node)

        return nodes

    def _check_document_exists(self, collection_name: str, doc_id: str) -> tuple:
        """Check if a document exists in a collection."""
        try:
            result = self._qdrant_client.scroll(
                collection_name=collection_name,
                scroll_filter=qdrant_models.Filter(
                    must=[
                        qdrant_models.FieldCondition(
                            key="doc_id",
                            match=qdrant_models.MatchValue(value=doc_id),
                        )
                    ]
                ),
                limit=1,
            )
            points = result[0] if result else []
            if points:
                count_result = self._qdrant_client.count(
                    collection_name=collection_name,
                    count_filter=qdrant_models.Filter(
                        must=[
                            qdrant_models.FieldCondition(
                                key="doc_id",
                                match=qdrant_models.MatchValue(value=doc_id),
                            )
                        ]
                    ),
                )
                return True, count_result.count
            return False, 0
        except UnexpectedResponse:
            return False, 0
        except Exception as e:
            logger.warning(f"Error checking document existence: {e}")
            return False, 0

    def index_document(
        self,
        mini_verse_id: str,
        content: str,
        filename: str,
        user_id: int,
        image_descriptions: str = None,
    ) -> Dict[str, Any]:
        """
        Index a document into a Mini Verse's Qdrant collection.
        Includes image descriptions for searchable image content.
        """
        start_time = datetime.now()

        try:
            collection_name = self._get_collection_name(mini_verse_id)
            doc_id = self.generate_document_id(content, filename)

            logger.info(f"Indexing '{filename}' to Mini Verse collection '{collection_name}'")

            # Ensure collection exists
            self._ensure_collection_exists(collection_name)

            # Check if already indexed
            exists, chunk_count = self._check_document_exists(collection_name, doc_id)
            if exists:
                logger.info(f"Document '{filename}' already indexed with {chunk_count} chunks")
                return {
                    "success": True,
                    "already_indexed": True,
                    "doc_id": doc_id,
                    "chunks": chunk_count,
                }

            # Combine content with image descriptions
            full_content = content
            if image_descriptions:
                full_content += f"\n\n[IMAGE DESCRIPTIONS]\n{image_descriptions}"

            metadata = {
                "doc_id": doc_id,
                "filename": filename,
                "user_id": user_id,
                "mini_verse_id": mini_verse_id,
                "content_length": len(content),
                "has_images": bool(image_descriptions),
                "indexed_at": datetime.now().isoformat(),
            }

            # Chunk the document
            nodes = self.chunk_document(full_content, metadata)

            if not nodes:
                raise MiniVerseIndexingError("Document produced no chunks")

            # Get vector store and index
            vector_store = self._get_vector_store(collection_name)
            storage_context = StorageContext.from_defaults(vector_store=vector_store)

            index = VectorStoreIndex(
                nodes=nodes,
                storage_context=storage_context,
                embed_model=self._embeddings,
            )

            duration = (datetime.now() - start_time).total_seconds()
            logger.info(f"✓ Indexed '{filename}' in Mini Verse {mini_verse_id}: {len(nodes)} chunks in {duration:.2f}s")

            return {
                "success": True,
                "already_indexed": False,
                "doc_id": doc_id,
                "chunks": len(nodes),
                "content_length": len(full_content),
                "duration_seconds": duration,
            }

        except Exception as e:
            logger.error(f"✗ Failed to index in Mini Verse: {e}")
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}

    def retrieve_relevant_chunks(
        self,
        mini_verse_id: str,
        query: str,
        user_id: int = None,
        top_k: int = MINIVERSE_TOP_K,
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant chunks from a Mini Verse's Qdrant collection."""
        try:
            collection_name = self._get_collection_name(mini_verse_id)

            logger.info(f"[MiniVerse RAG] Searching '{collection_name}' for: {query[:80]}...")

            # Check if collection exists and has data
            if not self._qdrant_client.collection_exists(collection_name):
                logger.warning(f"[MiniVerse RAG] Collection '{collection_name}' does not exist")
                return []

            # Check if collection has any points
            collection_info = self._qdrant_client.get_collection(collection_name)
            points_count = collection_info.points_count
            logger.info(f"[MiniVerse RAG] Collection '{collection_name}' has {points_count} points")

            if points_count == 0:
                logger.warning(f"[MiniVerse RAG] Collection '{collection_name}' is empty - no documents indexed")
                return []

            # Get vector store
            vector_store = self._get_vector_store(collection_name)

            # Build index for querying
            index = VectorStoreIndex.from_vector_store(
                vector_store,
                embed_model=self._embeddings,
            )

            # Note: user_id filtering is disabled because:
            # 1. Mini Verses are already isolated by collection name (miniverse_{id})
            # 2. LlamaIndex stores metadata in nested _node_content, making filtering unreliable
            # The semantic search will naturally return the most relevant chunks.

            # Create retriever without user_id filter
            retriever = index.as_retriever(
                similarity_top_k=top_k,
            )

            # Retrieve nodes
            logger.info(f"[MiniVerse RAG] Retrieving from collection: {collection_name}")
            nodes_with_scores: List[NodeWithScore] = retriever.retrieve(query)

            logger.info(f"[MiniVerse RAG] Found {len(nodes_with_scores)} matches in '{collection_name}'")

            # Format results with detailed metadata
            chunks = []
            for node_with_score in nodes_with_scores:
                node = node_with_score.node
                score = node_with_score.score or 0.0

                if float(score) < MINIVERSE_SIMILARITY_THRESHOLD:
                    filename = node.metadata.get("filename", "unknown")
                    logger.debug(f"[MiniVerse RAG] Skipping chunk from '{filename}' score={score:.4f} (below threshold)")
                    continue

                chunk_data = {
                    "content": node.get_content(),
                    "metadata": node.metadata,
                    "relevance_score": float(score),
                }
                chunks.append(chunk_data)

                # Log chunk details for debugging
                filename = node.metadata.get("filename", "unknown")
                logger.debug(f"[MiniVerse RAG] Chunk from '{filename}' score={score:.4f}")

            return chunks

        except Exception as e:
            logger.error(f"✗ Failed to retrieve from Mini Verse: {e}")
            import traceback
            traceback.print_exc()
            return []

    def build_rag_context(
        self,
        mini_verse_id: str,
        query: str,
        user_id: int = None,
        include_sources: bool = True,
    ) -> str:
        """Build RAG context from Mini Verse documents."""
        logger.info(f"[MiniVerse RAG] build_rag_context called for '{mini_verse_id}'")
        logger.info(f"[MiniVerse RAG] Query: {query[:100]}...")

        chunks = self.retrieve_relevant_chunks(mini_verse_id, query, user_id)

        if not chunks:
            logger.warning(f"[MiniVerse RAG] No chunks found for query - returning empty context")
            return ""

        logger.info(f"[MiniVerse RAG] Retrieved {len(chunks)} chunks")

        # Deduplicate by content
        seen = set()
        unique_chunks = []
        for chunk in chunks:
            content_hash = hashlib.md5(chunk["content"].encode()).hexdigest()
            if content_hash not in seen:
                seen.add(content_hash)
                unique_chunks.append(chunk)

        logger.info(f"[MiniVerse RAG] {len(unique_chunks)} unique chunks after deduplication")

        # Build context string
        context_parts = ["### Mini Verse Knowledge Base Context\n"]

        for i, chunk in enumerate(unique_chunks, 1):
            metadata = chunk["metadata"]
            source_type = metadata.get("source_type", "document")

            # Determine source label based on type
            if source_type == "url":
                source = metadata.get("title") or metadata.get("url", "Unknown URL")
            else:
                source = metadata.get("filename", "Unknown")

            if include_sources:
                context_parts.append(f"**[Source: {source}]**\n{chunk['content']}\n")
            else:
                context_parts.append(f"{chunk['content']}\n")

        context = "\n".join(context_parts)
        logger.info(f"[MiniVerse RAG] Built context with {len(context)} chars")
        return context

    def delete_document(self, mini_verse_id: str, doc_id: str) -> bool:
        """Delete a document from a Mini Verse Qdrant collection."""
        try:
            collection_name = self._get_collection_name(mini_verse_id)

            # Delete all points with matching doc_id
            self._qdrant_client.delete(
                collection_name=collection_name,
                points_selector=qdrant_models.FilterSelector(
                    filter=qdrant_models.Filter(
                        must=[
                            qdrant_models.FieldCondition(
                                key="doc_id",
                                match=qdrant_models.MatchValue(value=doc_id),
                            )
                        ]
                    )
                ),
            )

            logger.info(f"✓ Deleted {doc_id} from Mini Verse {mini_verse_id}")
            return True

        except Exception as e:
            logger.error(f"✗ Failed to delete from Mini Verse: {e}")
            return False

    def delete_collection(self, mini_verse_id: str) -> bool:
        """Delete entire Mini Verse Qdrant collection."""
        try:
            collection_name = self._get_collection_name(mini_verse_id)
            logger.info(f"[DEBUG] Attempting to delete Qdrant collection: {collection_name} for Mini Verse: {mini_verse_id}")

            if self._qdrant_client.collection_exists(collection_name):
                self._qdrant_client.delete_collection(collection_name=collection_name)
                logger.info(f"✓ Deleted Mini Verse collection: {collection_name}")
            else:
                logger.info(f"[DEBUG] Collection does not exist: {collection_name}")

            # Verify deletion
            still_exists = self._qdrant_client.collection_exists(collection_name)
            logger.info(f"[DEBUG] Collection still exists after deletion: {still_exists}")

            return True

        except Exception as e:
            logger.error(f"✗ Failed to delete Mini Verse collection: {e}")
            return False

    def get_collection_stats(self, mini_verse_id: str) -> Dict[str, Any]:
        """Get statistics for a Mini Verse Qdrant collection."""
        try:
            collection_name = self._get_collection_name(mini_verse_id)

            if not self._qdrant_client.collection_exists(collection_name):
                return {"document_count": 0, "chunk_count": 0, "documents": []}

            info = self._qdrant_client.get_collection(collection_name)

            # Get unique document IDs
            doc_ids = set()
            offset = None

            while True:
                result = self._qdrant_client.scroll(
                    collection_name=collection_name,
                    limit=100,
                    offset=offset,
                    with_payload=True,
                )

                points, next_offset = result

                for point in points:
                    payload = point.payload or {}
                    doc_id = payload.get("doc_id")
                    if doc_id:
                        doc_ids.add(doc_id)

                if next_offset is None:
                    break
                offset = next_offset

            return {
                "document_count": len(doc_ids),
                "chunk_count": info.points_count,
                "documents": list(doc_ids),
            }

        except Exception as e:
            logger.error(f"✗ Failed to get collection stats: {e}")
            return {"document_count": 0, "chunk_count": 0, "documents": []}

    # URL Fetching and Indexing
    @staticmethod
    def fetch_url_content(url: str, timeout: int = 30, extract_images: bool = False, verify_ssl: bool = True) -> Dict[str, Any]:
        """
        Fetch content from a URL via WebSearch service.
        """
        try:
            from web_search import WebSearchTool
            
            # Call WebSearch service
            result = WebSearchTool.scrape_url(url, extract_images=extract_images)
            
            if not result.get('success'):
                return {"success": False, "error": result.get('error', 'Unknown error decoding response')}
                
            return {
                "success": True,
                "title": result.get('title'),
                "content": result.get('content'),
                "content_length": result.get('content_length'),
                "url": result.get('url'),
                "image_count": result.get('image_count', 0),
            }
        except Exception as e:
            logger.error(f"Failed to fetch URL via WebSearch: {e}")
            return {"success": False, "error": f"Failed to fetch URL: {str(e)}"}

    @staticmethod
    def generate_url_id(url: str) -> str:
        """Generate unique document ID for a URL."""
        url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
        domain = urlparse(url).netloc.replace('.', '_')
        return f"url_{domain}_{url_hash}"

    def index_url(
        self,
        mini_verse_id: str,
        url: str,
        user_id: int,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        """
        Fetch and index content from a URL into a Mini Verse's Qdrant collection.
        """
        start_time = datetime.now()

        try:
            collection_name = self._get_collection_name(mini_verse_id)
            doc_id = self.generate_url_id(url)

            logger.info(f"Indexing URL '{url}' to Mini Verse collection '{collection_name}'")

            # Ensure collection exists
            self._ensure_collection_exists(collection_name)

            # Check if already indexed (unless force refresh)
            if not force_refresh:
                exists, chunk_count = self._check_document_exists(collection_name, doc_id)
                if exists:
                    logger.info(f"URL '{url}' already indexed with {chunk_count} chunks")
                    return {
                        "success": True,
                        "already_indexed": True,
                        "doc_id": doc_id,
                        "chunks": chunk_count,
                    }
            else:
                # Delete existing if force refresh
                self.delete_document(mini_verse_id, doc_id)

            # Fetch URL content (includes image extraction and description)
            logger.info(f"Fetching URL content: {url}")
            fetch_result = self.fetch_url_content(url)
            if not fetch_result.get("success"):
                return fetch_result

            content = fetch_result["content"]
            title = fetch_result["title"]
            
            # DEBUG LOG
            logger.info(f"\n====================== MINIVERSE RECEIVED CONTENT ({url}) ======================\n{content[:1000]}\n=================================================================================\n")
            
            image_count = fetch_result.get("image_count", 0)

            if not content or len(content) < 50:
                return {"success": False, "error": "URL content too short or empty"}

            metadata = {
                "doc_id": doc_id,
                "url": url,
                "title": title,
                "user_id": user_id,
                "mini_verse_id": mini_verse_id,
                "content_length": len(content),
                "source_type": "url",
                "has_images": image_count > 0,
                "indexed_at": datetime.now().isoformat(),
            }

            # Chunk the document
            nodes = self.chunk_document(content, metadata)

            if not nodes:
                raise MiniVerseIndexingError("URL content produced no chunks")

            # Get vector store and index
            vector_store = self._get_vector_store(collection_name)
            storage_context = StorageContext.from_defaults(vector_store=vector_store)

            index = VectorStoreIndex(
                nodes=nodes,
                storage_context=storage_context,
                embed_model=self._embeddings,
            )

            duration = (datetime.now() - start_time).total_seconds()
            logger.info(f"✓ Indexed URL '{url}' in Mini Verse {mini_verse_id}: {len(nodes)} chunks, {image_count} images in {duration:.2f}s")

            return {
                "success": True,
                "already_indexed": False,
                "doc_id": doc_id,
                "title": title,
                "chunks": len(nodes),
                "content_length": len(content),
                "image_count": image_count,
                "duration_seconds": duration,
            }

        except Exception as e:
            logger.error(f"✗ Failed to index URL in Mini Verse: {e}")
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}

    def delete_url(self, mini_verse_id: str, url_doc_id: str) -> bool:
        """Delete a URL's content from a Mini Verse collection."""
        return self.delete_document(mini_verse_id, url_doc_id)


# Global singleton instance
_miniverse_rag_service = None


def get_miniverse_rag_service() -> MiniVerseRAGService:
    """Get or create the Mini Verse RAG service singleton."""
    global _miniverse_rag_service
    if _miniverse_rag_service is None:
        _miniverse_rag_service = MiniVerseRAGService()
    return _miniverse_rag_service

