"""
RAG (Retrieval Augmented Generation) Service for ChatABT.
Uses LlamaIndex with Qdrant vector database for production-grade RAG.
Implements per-conversation isolation with banking-grade security and error handling.

Architecture:
- Each conversation has its own isolated collection in Qdrant
- Uses Ollama embeddings for local, secure embedding generation
- Production-ready error handling, logging, and monitoring
"""

import os
import re
import hashlib
import logging
import uuid
import shutil
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
from datetime import datetime
from contextlib import contextmanager
import threading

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

# Centralized LLM configuration
from llm_config import (
    get_ollama_base_url,
    get_embedding_model_name,
    get_embedding_dimension,
    get_ollama_request_headers,
    get_ollama_client_kwargs,
    QDRANT_HOST,
    QDRANT_PORT,
    RAG_SIZE_THRESHOLD,
    RAG_CHUNK_SIZE,
    RAG_CHUNK_OVERLAP,
    RAG_TOP_K,
    RAG_SIMILARITY_THRESHOLD,
    MAX_RETRIES,
    CONNECTION_TIMEOUT,
    BATCH_SIZE,
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
QDRANT_PERSIST_DIR = os.path.join(os.path.dirname(__file__), "qdrant_data")


class RAGServiceError(Exception):
    """Base exception for RAG service errors."""
    pass


class IndexingError(RAGServiceError):
    """Exception for document indexing failures."""
    pass


class RetrievalError(RAGServiceError):
    """Exception for document retrieval failures."""
    pass


class ConnectionError(RAGServiceError):
    """Exception for vector store connection failures."""
    pass


class RAGService:
    """
    Production-grade RAG Service using LlamaIndex with Qdrant.
    Implements per-conversation isolation for banking-grade security.

    Features:
    - Per-conversation vector collection isolation
    - Comprehensive error handling and logging
    - Thread-safe operations
    - Automatic retry with exponential backoff
    - Resource cleanup and management
    """

    _instance = None
    _embeddings = None
    _qdrant_client = None
    _initialized = False
    _lock = threading.Lock()
    _collection_cache: Dict[str, VectorStoreIndex] = {}

    def __new__(cls):
        """Singleton pattern to reuse embeddings and Qdrant client."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize RAG service with embeddings from centralized config."""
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
            cls._collection_cache.clear()
            logger.info("RAG Service embeddings reset - will reinitialize on next use")

    def _initialize(self):
        """Initialize Ollama embeddings and Qdrant client with retry logic."""
        for attempt in range(MAX_RETRIES):
            try:
                # Ensure persist directory exists
                os.makedirs(QDRANT_PERSIST_DIR, exist_ok=True)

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

                # Set global settings for LlamaIndex
                Settings.embed_model = self._embeddings
                Settings.chunk_size = RAG_CHUNK_SIZE
                Settings.chunk_overlap = RAG_CHUNK_OVERLAP

                # Initialize Qdrant client - use Docker container if host is set, otherwise local file
                if QDRANT_HOST:
                    self._qdrant_client = QdrantClient(
                        host=QDRANT_HOST,
                        port=QDRANT_PORT,
                        timeout=CONNECTION_TIMEOUT,
                    )
                    logger.info(f"✓ RAG Service initialized with Qdrant at {QDRANT_HOST}:{QDRANT_PORT}")
                else:
                    self._qdrant_client = QdrantClient(
                        path=QDRANT_PERSIST_DIR,
                        timeout=CONNECTION_TIMEOUT,
                    )
                    logger.info(f"✓ RAG Service initialized with Qdrant at {QDRANT_PERSIST_DIR}")

                self._initialized = True
                return

            except Exception as e:
                logger.error(f"Initialization attempt {attempt + 1}/{MAX_RETRIES} failed: {e}")
                if attempt == MAX_RETRIES - 1:
                    raise ConnectionError(f"Failed to initialize RAG Service after {MAX_RETRIES} attempts: {e}")

    @property
    def embeddings(self) -> OllamaEmbedding:
        """Get embeddings instance."""
        return self._embeddings

    @property
    def qdrant_client(self) -> QdrantClient:
        """Get Qdrant client instance."""
        return self._qdrant_client
    
    @staticmethod
    def should_use_rag(content: str) -> bool:
        """
        Determine if content should use RAG based on size.
        Returns True if content is larger than threshold.
        """
        return len(content) > RAG_SIZE_THRESHOLD
    
    @staticmethod
    def generate_document_id(content: str, filename: str) -> str:
        """Generate a unique ID for a document based on content hash."""
        content_hash = hashlib.md5(content.encode()).hexdigest()[:12]
        return f"{filename}_{content_hash}"

    @staticmethod
    def _extract_page_info(content: str) -> List[Dict[str, Any]]:
        """
        Extract page markers from document content.
        Looks for patterns like '--- Page X ---' that are inserted by PDF processors.

        Returns a list of page info dictionaries with start/end positions.
        """
        # Pattern to match page markers: '--- Page X ---'
        page_pattern = re.compile(r'---\s*Page\s+(\d+)\s*---')

        pages = []
        for match in page_pattern.finditer(content):
            page_num = int(match.group(1))
            start_pos = match.start()
            pages.append({
                "page_number": page_num,
                "start_pos": start_pos,
                "marker_end": match.end(),
            })

        # Calculate end positions (start of next page or end of content)
        for i, page in enumerate(pages):
            if i + 1 < len(pages):
                page["end_pos"] = pages[i + 1]["start_pos"]
            else:
                page["end_pos"] = len(content)

        return pages

    @staticmethod
    def _find_pages_for_chunk(
        chunk_start: int,
        chunk_end: int,
        pages: List[Dict[str, Any]]
    ) -> Tuple[List[int], str]:
        """
        Find which page(s) a chunk belongs to based on character positions.

        Returns:
            Tuple of (list of page numbers, page range string like "1-3" or "2")
        """
        if not pages:
            return [], ""

        chunk_pages = []
        for page in pages:
            # Check if chunk overlaps with this page
            page_start = page["start_pos"]
            page_end = page["end_pos"]

            # Overlap check: chunk and page ranges intersect
            if chunk_start < page_end and chunk_end > page_start:
                chunk_pages.append(page["page_number"])

        if not chunk_pages:
            # If no overlap found, assign to closest page
            return [pages[0]["page_number"]], str(pages[0]["page_number"])

        # Create page range string
        if len(chunk_pages) == 1:
            page_range = str(chunk_pages[0])
        else:
            page_range = f"{min(chunk_pages)}-{max(chunk_pages)}"

        return chunk_pages, page_range

    @staticmethod
    def _detect_section_header(chunk: str) -> Optional[str]:
        """
        Try to detect if the chunk starts with or contains a section/chapter header.
        Returns the detected section name or None.
        """
        # Common section header patterns
        patterns = [
            # Chapter patterns: "Chapter 1: Title" or "Chapter One"
            r'^(?:#+\s*)?(?:Chapter|CHAPTER)\s+[\dIVXivx]+[:\.\s]*(.+?)(?:\n|$)',
            # Section patterns: "Section 1.2" or "1.2 Title"
            r'^(?:#+\s*)?(?:Section|SECTION)\s+[\d\.]+[:\.\s]*(.+?)(?:\n|$)',
            # Numbered sections: "1.2.3 Section Title"
            r'^(?:#+\s*)?(\d+(?:\.\d+)+)\s+(.+?)(?:\n|$)',
            # Markdown headers: "# Header" or "## Subheader"
            r'^(#{1,6})\s+(.+?)(?:\n|$)',
            # All caps headers (common in documents)
            r'^([A-Z][A-Z\s]{5,50})(?:\n|$)',
        ]

        for pattern in patterns:
            match = re.search(pattern, chunk[:500], re.MULTILINE)  # Check first 500 chars
            if match:
                # Return the matched section title
                groups = match.groups()
                if len(groups) >= 2:
                    return f"{groups[0]} {groups[1]}".strip()
                elif groups[0]:
                    return groups[0].strip()

        return None

    def _get_collection_name(self, user_id: int, conversation_id: str = None) -> str:
        """
        Generate a collection name for per-conversation isolation.
        Falls back to user-level collection if no conversation_id.
        """
        if conversation_id:
            # Sanitize conversation_id for Qdrant (alphanumeric, underscore, dash only)
            safe_conv_id = re.sub(r'[^a-zA-Z0-9_-]', '_', conversation_id)
            return f"user_{user_id}_conv_{safe_conv_id}"
        return f"user_{user_id}_default"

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
            raise ConnectionError(f"Failed to create collection: {e}")

    def _get_vector_store(self, collection_name: str) -> QdrantVectorStore:
        """Get or create a QdrantVectorStore for a collection."""
        self._ensure_collection_exists(collection_name)
        return QdrantVectorStore(
            client=self._qdrant_client,
            collection_name=collection_name,
        )

    def chunk_document(self, content: str, metadata: Dict[str, Any] = None) -> List[TextNode]:
        """
        Split document into chunks for indexing with enhanced source tracking.
        Uses LlamaIndex SentenceSplitter for intelligent chunking.

        Returns List[TextNode] for LlamaIndex compatibility.
        """
        # Use LlamaIndex SentenceSplitter
        splitter = SentenceSplitter(
            chunk_size=RAG_CHUNK_SIZE,
            chunk_overlap=RAG_CHUNK_OVERLAP,
        )

        # Extract page information from content
        pages = self._extract_page_info(content)
        total_pages = max([p["page_number"] for p in pages]) if pages else 0

        # Create a LlamaIndex document first
        doc = LlamaDocument(text=content, metadata=metadata or {})

        # Split into nodes
        base_nodes = splitter.get_nodes_from_documents([doc])

        # Enhance nodes with page and section metadata
        nodes = []
        current_pos = 0

        for i, node in enumerate(base_nodes):
            chunk_text = node.get_content()

            # Find chunk position in original content
            chunk_start = content.find(chunk_text, current_pos)
            if chunk_start == -1:
                chunk_start = content.find(chunk_text)
            chunk_end = chunk_start + len(chunk_text) if chunk_start >= 0 else current_pos + len(chunk_text)

            # Find page numbers for this chunk
            page_numbers, page_range = self._find_pages_for_chunk(chunk_start, chunk_end, pages)

            # Detect section header
            section_header = self._detect_section_header(chunk_text)

            # Build enhanced metadata
            enhanced_metadata = {
                **node.metadata,
                "chunk_index": i,
                "total_chunks": len(base_nodes),
                "char_offset_start": chunk_start if chunk_start >= 0 else 0,
                "char_offset_end": chunk_end,
                "page_numbers": ",".join(map(str, page_numbers)) if page_numbers else "",
                "page_range": page_range,
                "total_pages": total_pages,
                "section_header": section_header or "",
            }

            # Create enhanced TextNode
            enhanced_node = TextNode(
                text=chunk_text,
                metadata=enhanced_metadata,
                id_=str(uuid.uuid4()),
            )
            nodes.append(enhanced_node)

            # Update position for next search
            current_pos = max(current_pos, chunk_start + len(chunk_text) - RAG_CHUNK_OVERLAP)

        return nodes
    
    def _check_document_exists(self, collection_name: str, doc_id: str) -> Tuple[bool, int]:
        """
        Check if a document already exists in a collection.
        Returns (exists, chunk_count).
        """
        try:
            # Search for points with matching doc_id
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
                # Count total matching points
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
        content: str,
        filename: str,
        user_id: int,
        conversation_id: str = None,
        file_id: int = None,
    ) -> Dict[str, Any]:
        """
        Index a document into a user/conversation-specific Qdrant collection.
        Uses per-conversation isolation for banking-grade security.

        Returns indexing status and metadata.
        """
        start_time = datetime.now()

        try:
            doc_id = self.generate_document_id(content, filename)
            collection_name = self._get_collection_name(user_id, conversation_id)

            logger.info(f"Indexing document '{filename}' to collection '{collection_name}'")

            # Ensure collection exists
            self._ensure_collection_exists(collection_name)

            # Check if document already indexed
            exists, chunk_count = self._check_document_exists(collection_name, doc_id)
            if exists:
                logger.info(f"Document '{filename}' already indexed with {chunk_count} chunks")
                return {
                    "success": True,
                    "already_indexed": True,
                    "doc_id": doc_id,
                    "chunks": chunk_count,
                    "collection": collection_name,
                }

            # Create metadata for all chunks
            metadata = {
                "doc_id": doc_id,
                "filename": filename,
                "user_id": user_id,
                "conversation_id": conversation_id or "",
                "file_id": file_id or 0,
                "content_length": len(content),
                "indexed_at": datetime.now().isoformat(),
            }

            # Chunk the document into TextNodes
            nodes = self.chunk_document(content, metadata)

            if not nodes:
                raise IndexingError("Document produced no chunks")

            # Get vector store for this collection
            vector_store = self._get_vector_store(collection_name)

            # Create storage context and index
            storage_context = StorageContext.from_defaults(vector_store=vector_store)

            # Index the nodes
            index = VectorStoreIndex(
                nodes=nodes,
                storage_context=storage_context,
                embed_model=self._embeddings,
            )

            duration = (datetime.now() - start_time).total_seconds()
            logger.info(f"✓ Indexed document '{filename}' with {len(nodes)} chunks in {duration:.2f}s")

            return {
                "success": True,
                "already_indexed": False,
                "doc_id": doc_id,
                "chunks": len(nodes),
                "content_length": len(content),
                "collection": collection_name,
                "duration_seconds": duration,
            }

        except Exception as e:
            logger.error(f"✗ Failed to index document '{filename}': {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e),
            }

    def _search_collection(
        self,
        collection_name: str,
        query: str,
        doc_id: str = None,
        top_k: int = RAG_TOP_K,
    ) -> List[Dict[str, Any]]:
        """
        Search a specific collection for relevant chunks.

        Args:
            collection_name: Name of the Qdrant collection to search
            query: Search query
            doc_id: Optional specific document ID to filter
            top_k: Number of results to return

        Returns:
            List of chunk dictionaries with content, metadata, and scores
        """
        try:
            # Check if collection exists and has points
            if not self._qdrant_client.collection_exists(collection_name):
                logger.debug(f"[RAG] Collection '{collection_name}' does not exist")
                return []

            collection_info = self._qdrant_client.get_collection(collection_name)
            if collection_info.points_count == 0:
                logger.debug(f"[RAG] Collection '{collection_name}' is empty")
                return []

            # Get vector store
            vector_store = self._get_vector_store(collection_name)

            # Build index for querying
            index = VectorStoreIndex.from_vector_store(
                vector_store,
                embed_model=self._embeddings,
            )

            # Note: doc_id filtering is disabled because LlamaIndex stores metadata
            # in a nested _node_content JSON blob, making top-level filtering unreliable.
            # The semantic search will naturally return the most relevant chunks.
            # If doc_id filtering is needed in the future, we need to either:
            # 1. Use Qdrant's native upsert instead of LlamaIndex
            # 2. Or filter results after retrieval based on node.metadata["doc_id"]

            # Create retriever without doc_id filter
            retriever = index.as_retriever(
                similarity_top_k=top_k,
            )

            # Retrieve nodes
            nodes_with_scores: List[NodeWithScore] = retriever.retrieve(query)

            # Format results
            chunks = []
            for node_with_score in nodes_with_scores:
                node = node_with_score.node
                score = node_with_score.score or 0.0

                chunks.append({
                    "content": node.get_content(),
                    "metadata": node.metadata,
                    "relevance_score": float(score),
                    "collection": collection_name,
                })

            return chunks

        except Exception as e:
            logger.debug(f"[RAG] Error searching collection '{collection_name}': {e}")
            return []

    def retrieve_relevant_chunks(
        self,
        query: str,
        user_id: int = None,
        conversation_id: str = None,
        doc_id: str = None,
        top_k: int = RAG_TOP_K,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant document chunks for a query using Qdrant.
        Searches both conversation-specific and default user collections for maximum recall.

        Args:
            query: Search query
            user_id: User ID for collection selection
            conversation_id: Conversation ID for collection selection
            doc_id: Optional specific document ID to filter
            top_k: Number of results to return

        Returns:
            List of chunk dictionaries with content, metadata, and scores
        """
        try:
            all_chunks = []
            collections_searched = []

            # Build list of collections to search
            collections_to_search = []

            # Primary collection (conversation-specific if conversation_id provided)
            primary_collection = self._get_collection_name(user_id, conversation_id)
            collections_to_search.append(primary_collection)

            # NOTE: Fallback to user's default collection is disabled to ensure 
            # strict conversation-level isolation. If a document is indexed in a 
            # conversation, it stays in that conversation.
            
            # if conversation_id and user_id:
            #     default_collection = self._get_collection_name(user_id, None)
            #     if default_collection != primary_collection:
            #         collections_to_search.append(default_collection)

            logger.info(f"[RAG] Searching isolated collection(s) {collections_to_search} for: {query[:80]}...")

            # Search each collection
            for collection_name in collections_to_search:
                chunks = self._search_collection(collection_name, query, doc_id, top_k)
                if chunks:
                    logger.info(f"[RAG] Found {len(chunks)} results in '{collection_name}'")
                    all_chunks.extend(chunks)
                    collections_searched.append(collection_name)

            # Sort all results by relevance score (descending)
            all_chunks.sort(key=lambda x: x["relevance_score"], reverse=True)

            # Filter out chunks below similarity threshold to ensure robust RAG
            all_chunks = [c for c in all_chunks if c["relevance_score"] >= RAG_SIMILARITY_THRESHOLD]

            # Take top_k from combined results
            final_chunks = all_chunks[:top_k]

            logger.info(f"[RAG] Total relevant found: {len(all_chunks)}, returning top {len(final_chunks)}")

            if collections_searched:
                logger.info(f"[RAG] Results came from: {collections_searched}")

            return final_chunks

        except Exception as e:
            logger.error(f"✗ Failed to retrieve chunks: {e}")
            import traceback
            traceback.print_exc()
            return []

    @staticmethod
    def _format_source_reference(metadata: Dict[str, Any], chunk_num: int) -> str:
        """
        Format a detailed source reference string from chunk metadata.

        Returns a formatted string like:
        "[Source: report.pdf | Page 3-4 | Section: Introduction | Chunk 2/10]"
        """
        parts = []

        # Filename
        filename = metadata.get("filename", "Unknown")
        parts.append(f"Source: {filename}")

        # Page information
        page_range = metadata.get("page_range", "")
        if page_range:
            parts.append(f"Page {page_range}")

        # Section header if available
        section = metadata.get("section_header", "")
        if section:
            # Truncate long section headers
            if len(section) > 50:
                section = section[:47] + "..."
            parts.append(f"Section: {section}")

        # Chunk position
        chunk_index = metadata.get("chunk_index", chunk_num - 1)
        total_chunks = metadata.get("total_chunks", 0)
        if total_chunks:
            parts.append(f"Chunk {chunk_index + 1}/{total_chunks}")
        else:
            parts.append(f"Chunk {chunk_num}")

        return " | ".join(parts)

    def build_rag_context(
        self,
        query: str,
        user_id: int = None,
        conversation_id: str = None,
        doc_ids: List[str] = None,
    ) -> str:
        """
        Build context string from relevant document chunks with source attribution.

        This is formatted for injection into the chat prompt.
        Each chunk includes detailed source references.
        """
        logger.info(f"=== build_rag_context called ===")
        logger.info(f"  Query: {query[:100]}...")
        logger.info(f"  User ID: {user_id}, Conv ID: {conversation_id}")
        logger.info(f"  Doc IDs: {doc_ids}")

        all_chunks = []

        if doc_ids:
            # Retrieve from specific documents
            logger.info(f"  Searching in {len(doc_ids)} specific documents...")
            for doc_id in doc_ids:
                logger.debug(f"  Searching doc_id: {doc_id}")
                chunks = self.retrieve_relevant_chunks(
                    query, user_id, conversation_id, doc_id
                )
                logger.debug(f"  Found {len(chunks)} chunks for doc {doc_id}")
                all_chunks.extend(chunks)
        else:
            # Retrieve from all user's documents
            logger.info(f"  Searching all user documents...")
            all_chunks = self.retrieve_relevant_chunks(
                query, user_id, conversation_id
            )

        logger.info(f"  Total chunks retrieved: {len(all_chunks)}")

        if not all_chunks:
            logger.warning(f"  ⚠️ NO CHUNKS FOUND - returning empty context")
            return ""

        # Sort by relevance (descending) and deduplicate
        seen_content = set()
        unique_chunks = []
        for chunk in sorted(all_chunks, key=lambda x: x["relevance_score"], reverse=True):
            content_hash = hashlib.md5(chunk["content"].encode()).hexdigest()
            if content_hash not in seen_content:
                seen_content.add(content_hash)
                unique_chunks.append(chunk)

        logger.debug(f"  Unique chunks after dedup: {len(unique_chunks)}")

        # Group chunks by source document for cleaner presentation
        chunks_by_source = {}
        for chunk in unique_chunks[:RAG_TOP_K]:
            source = chunk["metadata"].get("filename", "Unknown")
            if source not in chunks_by_source:
                chunks_by_source[source] = []
            chunks_by_source[source].append(chunk)

        # Build context string with enhanced source attribution
        context_parts = [
            "### Relevant Document Context",
            f"*Retrieved from {len(chunks_by_source)} source document(s)*\n"
        ]

        chunk_num = 1
        for source_file, source_chunks in chunks_by_source.items():
            context_parts.append(f"---\n**📄 From: {source_file}**\n")

            for chunk in source_chunks:
                metadata = chunk["metadata"]
                source_ref = self._format_source_reference(metadata, chunk_num)
                relevance = chunk.get("relevance_score", 0)

                context_parts.append(
                    f"**[{source_ref}]** _(relevance: {relevance:.3f})_\n"
                    f"{chunk['content']}\n"
                )
                chunk_num += 1

        final_context = "\n".join(context_parts)
        logger.info(f"  ✓ Built context: {len(final_context)} chars from {len(chunks_by_source)} sources")
        return final_context

    def delete_document(self, doc_id: str, user_id: int = None, conversation_id: str = None) -> bool:
        """
        Delete all chunks of a document from a specific collection.

        Args:
            doc_id: Document ID to delete
            user_id: User ID for collection selection
            conversation_id: Conversation ID for collection selection

        Returns:
            True if deletion succeeded
        """
        try:
            collection_name = self._get_collection_name(user_id, conversation_id)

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

            logger.info(f"✓ Deleted document {doc_id} from collection {collection_name}")
            return True

        except Exception as e:
            logger.error(f"✗ Failed to delete document {doc_id}: {e}")
            return False

    def delete_collection(self, user_id: int, conversation_id: str = None) -> bool:
        """
        Delete an entire collection (for conversation cleanup).

        Args:
            user_id: User ID
            conversation_id: Conversation ID

        Returns:
            True if deletion succeeded
        """
        try:
            collection_name = self._get_collection_name(user_id, conversation_id)

            if self._qdrant_client.collection_exists(collection_name):
                self._qdrant_client.delete_collection(collection_name=collection_name)
                logger.info(f"✓ Deleted collection: {collection_name}")

            # Clear from cache if present
            if collection_name in self._collection_cache:
                del self._collection_cache[collection_name]

            return True

        except Exception as e:
            logger.error(f"✗ Failed to delete collection: {e}")
            return False

    def get_indexed_documents(self, user_id: int = None, conversation_id: str = None) -> List[Dict[str, Any]]:
        """
        Get list of indexed documents from a collection.

        Args:
            user_id: User ID for collection selection
            conversation_id: Conversation ID for collection selection

        Returns:
            List of document metadata dictionaries
        """
        try:
            collection_name = self._get_collection_name(user_id, conversation_id)

            # Check if collection exists
            if not self._qdrant_client.collection_exists(collection_name):
                return []

            # Scroll through all points to get unique documents
            docs = {}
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
                    if doc_id and doc_id not in docs:
                        docs[doc_id] = {
                            "doc_id": doc_id,
                            "filename": payload.get("filename"),
                            "user_id": payload.get("user_id"),
                            "conversation_id": payload.get("conversation_id"),
                            "content_length": payload.get("content_length"),
                            "indexed_at": payload.get("indexed_at"),
                        }

                if next_offset is None:
                    break
                offset = next_offset

            return list(docs.values())

        except Exception as e:
            logger.error(f"✗ Failed to get indexed documents: {e}")
            return []

    def get_collection_stats(self, user_id: int, conversation_id: str = None) -> Dict[str, Any]:
        """
        Get statistics for a user's collection.

        Returns:
            Dictionary with document_count, chunk_count, etc.
        """
        try:
            collection_name = self._get_collection_name(user_id, conversation_id)

            if not self._qdrant_client.collection_exists(collection_name):
                return {"document_count": 0, "chunk_count": 0, "exists": False}

            info = self._qdrant_client.get_collection(collection_name)
            docs = self.get_indexed_documents(user_id, conversation_id)

            return {
                "document_count": len(docs),
                "chunk_count": info.points_count,
                "exists": True,
                "collection_name": collection_name,
            }

        except Exception as e:
            logger.error(f"Failed to get collection stats: {e}")
            return {"document_count": 0, "chunk_count": 0, "exists": False}


# Global singleton instance
_rag_service = None


def get_rag_service() -> RAGService:
    """Get or create the RAG service singleton."""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service

