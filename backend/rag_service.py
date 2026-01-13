"""
RAG (Retrieval Augmented Generation) Service for ChatVerse.
Uses LangChain with Ollama embeddings and ChromaDB for vector storage.
Implements the latest 2025 approach with automatic chunking and retrieval.
Enhanced with source tracking for multi-document traceability.
"""

import os
import re
import hashlib
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

# LangChain imports (2025 latest)
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

# Configuration
CHROMA_PERSIST_DIR = os.path.join(os.path.dirname(__file__), "vector_store")
DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"  # Good local embedding model for Ollama
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"

# RAG thresholds
RAG_SIZE_THRESHOLD = 2000  # 2000 chars - files larger than this will use RAG
RAG_CHUNK_SIZE = 1000  # Characters per chunk
RAG_CHUNK_OVERLAP = 200  # Overlap between chunks
RAG_TOP_K = 5  # Number of relevant chunks to retrieve


class RAGService:
    """
    Service for managing RAG (Retrieval Augmented Generation).
    Handles document indexing, vector storage, and retrieval.
    """
    
    _instance = None
    _embeddings = None
    _vector_store = None
    
    def __new__(cls):
        """Singleton pattern to reuse embeddings and vector store."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize RAG service with Ollama embeddings and ChromaDB."""
        if self._embeddings is None:
            self._initialize()
    
    def _initialize(self):
        """Initialize embeddings and vector store."""
        try:
            # Ensure persist directory exists
            os.makedirs(CHROMA_PERSIST_DIR, exist_ok=True)
            
            # Initialize Ollama embeddings (2025 approach - using langchain-ollama)
            self._embeddings = OllamaEmbeddings(
                model=DEFAULT_EMBEDDING_MODEL,
                base_url=DEFAULT_OLLAMA_BASE_URL,
            )
            
            # Initialize ChromaDB vector store with persistence
            self._vector_store = Chroma(
                collection_name="chatverse_documents",
                embedding_function=self._embeddings,
                persist_directory=CHROMA_PERSIST_DIR,
            )
            
            print(f"✓ RAG Service initialized with ChromaDB at {CHROMA_PERSIST_DIR}")
        except Exception as e:
            print(f"✗ Failed to initialize RAG Service: {str(e)}")
            raise
    
    @property
    def embeddings(self) -> OllamaEmbeddings:
        """Get embeddings instance."""
        return self._embeddings
    
    @property
    def vector_store(self) -> Chroma:
        """Get vector store instance."""
        return self._vector_store
    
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

    def chunk_document(self, content: str, metadata: Dict[str, Any] = None) -> List[Document]:
        """
        Split document into chunks for indexing with enhanced source tracking.

        Each chunk includes metadata for:
        - Original filename (from parent metadata)
        - Page number(s) the chunk spans (for PDFs)
        - Section/chapter header if detected
        - Chunk position (index and total)
        - Character offset in source document

        Uses RecursiveCharacterTextSplitter for intelligent splitting.
        """
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=RAG_CHUNK_SIZE,
            chunk_overlap=RAG_CHUNK_OVERLAP,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

        # Extract page information from content
        pages = self._extract_page_info(content)
        total_pages = max([p["page_number"] for p in pages]) if pages else 0

        chunks = text_splitter.split_text(content)

        documents = []
        current_pos = 0  # Track position in original content

        for i, chunk in enumerate(chunks):
            # Find this chunk's position in the original content
            chunk_start = content.find(chunk, current_pos)
            if chunk_start == -1:
                # Fallback: search from beginning (handles overlaps)
                chunk_start = content.find(chunk)
            chunk_end = chunk_start + len(chunk) if chunk_start >= 0 else current_pos + len(chunk)

            # Find page numbers for this chunk
            page_numbers, page_range = self._find_pages_for_chunk(chunk_start, chunk_end, pages)

            # Try to detect section header
            section_header = self._detect_section_header(chunk)

            # Build enhanced metadata
            doc_metadata = {
                # Basic chunk info
                "chunk_index": i,
                "total_chunks": len(chunks),
                # Source tracking - position in document
                "char_offset_start": chunk_start if chunk_start >= 0 else 0,
                "char_offset_end": chunk_end,
                # Page information (for PDFs)
                "page_numbers": ",".join(map(str, page_numbers)) if page_numbers else "",
                "page_range": page_range,
                "total_pages": total_pages,
                # Section information
                "section_header": section_header or "",
                # Parent metadata
                **(metadata or {})
            }

            documents.append(Document(page_content=chunk, metadata=doc_metadata))

            # Update position for next search (accounting for overlap)
            current_pos = max(current_pos, chunk_start + len(chunk) - RAG_CHUNK_OVERLAP)

        return documents
    
    def index_document(
        self,
        content: str,
        filename: str,
        user_id: int,
        conversation_id: str = None,
        file_id: int = None,
    ) -> Dict[str, Any]:
        """
        Index a document into the vector store.
        Returns indexing status and metadata.
        """
        try:
            doc_id = self.generate_document_id(content, filename)
            
            # Check if document already indexed
            existing = self._vector_store.get(where={"doc_id": doc_id})
            if existing and existing.get("ids"):
                return {
                    "success": True,
                    "already_indexed": True,
                    "doc_id": doc_id,
                    "chunks": len(existing["ids"]),
                }
            
            # Create metadata for all chunks
            metadata = {
                "doc_id": doc_id,
                "filename": filename,
                "user_id": user_id,
                "conversation_id": conversation_id or "",
                "file_id": file_id or 0,
                "content_length": len(content),
            }
            
            # Chunk the document
            documents = self.chunk_document(content, metadata)

            # Add documents to vector store
            self._vector_store.add_documents(documents)

            print(f"✓ Indexed document '{filename}' with {len(documents)} chunks")

            return {
                "success": True,
                "already_indexed": False,
                "doc_id": doc_id,
                "chunks": len(documents),
                "content_length": len(content),
            }
        except Exception as e:
            print(f"✗ Failed to index document: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }

    def retrieve_relevant_chunks(
        self,
        query: str,
        user_id: int = None,
        conversation_id: str = None,
        doc_id: str = None,
        top_k: int = RAG_TOP_K,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant document chunks for a query.
        Optionally filter by user and/or document.
        Note: conversation_id is NOT used for filtering because documents are
        indexed before conversations are created, so the stored conversation_id
        may not match.
        """
        try:
            # Build filter conditions for ChromaDB
            # ChromaDB requires $and/$or operators when multiple conditions are used
            # Priority: doc_id > user_id (if doc_id specified, that's most specific)
            filter_conditions = []

            if doc_id:
                # If specific doc_id provided, filter by that (most specific)
                filter_conditions.append({"doc_id": {"$eq": doc_id}})

            if user_id is not None:
                # Also filter by user for security
                filter_conditions.append({"user_id": {"$eq": user_id}})

            # Build the final filter
            if len(filter_conditions) == 0:
                filter_dict = None
            elif len(filter_conditions) == 1:
                # Single condition doesn't need $and
                filter_dict = filter_conditions[0]
            else:
                # Multiple conditions require $and
                filter_dict = {"$and": filter_conditions}

            print(f"  [RAG] Searching with filter: {filter_dict}")
            print(f"  [RAG] Query: {query[:80]}...")

            # Perform similarity search
            if filter_dict:
                results = self._vector_store.similarity_search_with_score(
                    query,
                    k=top_k,
                    filter=filter_dict,
                )
            else:
                results = self._vector_store.similarity_search_with_score(
                    query,
                    k=top_k,
                )

            print(f"  [RAG] Found {len(results)} results")

            # Format results
            chunks = []
            for doc, score in results:
                chunks.append({
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "relevance_score": float(score),
                })
                print(f"  [RAG] Chunk score: {score}, content preview: {doc.page_content[:100]}...")

            return chunks
        except Exception as e:
            print(f"✗ Failed to retrieve chunks: {str(e)}")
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
        Each chunk includes detailed source references:
        - Original filename
        - Page number(s) for PDFs
        - Section/chapter if detected
        - Chunk position within the document
        """
        print(f"=== build_rag_context called ===")
        print(f"  Query: {query[:100]}...")
        print(f"  User ID: {user_id}, Conv ID: {conversation_id}")
        print(f"  Doc IDs: {doc_ids}")

        all_chunks = []

        if doc_ids:
            # Retrieve from specific documents
            print(f"  Searching in {len(doc_ids)} specific documents...")
            for doc_id in doc_ids:
                print(f"  Searching doc_id: {doc_id}")
                chunks = self.retrieve_relevant_chunks(
                    query, user_id, conversation_id, doc_id
                )
                print(f"  Found {len(chunks)} chunks for doc {doc_id}")
                all_chunks.extend(chunks)
        else:
            # Retrieve from all user's documents
            print(f"  Searching all user documents...")
            all_chunks = self.retrieve_relevant_chunks(
                query, user_id, conversation_id
            )

        print(f"  Total chunks retrieved: {len(all_chunks)}")

        if not all_chunks:
            print(f"  ⚠️ NO CHUNKS FOUND - returning empty context")
            return ""

        # Sort by relevance and deduplicate
        seen_content = set()
        unique_chunks = []
        for chunk in sorted(all_chunks, key=lambda x: x["relevance_score"]):
            content_hash = hashlib.md5(chunk["content"].encode()).hexdigest()
            if content_hash not in seen_content:
                seen_content.add(content_hash)
                unique_chunks.append(chunk)

        print(f"  Unique chunks after dedup: {len(unique_chunks)}")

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
        print(f"  ✓ Built context: {len(final_context)} chars from {len(chunks_by_source)} sources")
        return final_context

    def delete_document(self, doc_id: str) -> bool:
        """Delete all chunks of a document from the vector store."""
        try:
            self._vector_store.delete(where={"doc_id": doc_id})
            print(f"✓ Deleted document {doc_id} from vector store")
            return True
        except Exception as e:
            print(f"✗ Failed to delete document: {str(e)}")
            return False

    def get_indexed_documents(self, user_id: int = None) -> List[Dict[str, Any]]:
        """Get list of indexed documents, optionally filtered by user."""
        try:
            filter_dict = {"user_id": user_id} if user_id else None
            results = self._vector_store.get(where=filter_dict) if filter_dict else self._vector_store.get()

            # Group by doc_id to get unique documents
            docs = {}
            if results and results.get("metadatas"):
                for metadata in results["metadatas"]:
                    doc_id = metadata.get("doc_id")
                    if doc_id and doc_id not in docs:
                        docs[doc_id] = {
                            "doc_id": doc_id,
                            "filename": metadata.get("filename"),
                            "user_id": metadata.get("user_id"),
                            "conversation_id": metadata.get("conversation_id"),
                            "content_length": metadata.get("content_length"),
                        }

            return list(docs.values())
        except Exception as e:
            print(f"✗ Failed to get indexed documents: {str(e)}")
            return []


# Global singleton instance
_rag_service = None


def get_rag_service() -> RAGService:
    """Get or create the RAG service singleton."""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service

