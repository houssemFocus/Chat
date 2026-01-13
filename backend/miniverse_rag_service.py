"""
Mini Verse RAG Service for isolated, specialized RAG environments.
Each Mini Verse has its own ChromaDB collection for isolated document storage.
Extends the base RAG functionality with Mini Verse-specific features.
"""

import os
import hashlib
import re
from typing import List, Dict, Any, Optional
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

# Configuration
MINIVERSE_PERSIST_DIR = os.path.join(os.path.dirname(__file__), "miniverse_stores")
DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"

# RAG settings for Mini Verses
MINIVERSE_CHUNK_SIZE = 800  # Smaller chunks for more precise retrieval
MINIVERSE_CHUNK_OVERLAP = 150
MINIVERSE_TOP_K = 8  # More chunks for specialized contexts


class MiniVerseRAGService:
    """
    RAG Service for Mini Verses with isolated storage per environment.
    Each Mini Verse gets its own ChromaDB collection.
    """
    
    _embeddings = None
    _collections: Dict[str, Chroma] = {}
    
    def __init__(self):
        """Initialize Mini Verse RAG service."""
        if MiniVerseRAGService._embeddings is None:
            self._initialize_embeddings()
    
    def _initialize_embeddings(self):
        """Initialize shared embeddings instance."""
        try:
            os.makedirs(MINIVERSE_PERSIST_DIR, exist_ok=True)
            MiniVerseRAGService._embeddings = OllamaEmbeddings(
                model=DEFAULT_EMBEDDING_MODEL,
                base_url=DEFAULT_OLLAMA_BASE_URL,
            )
            print(f"✓ Mini Verse RAG embeddings initialized")
        except Exception as e:
            print(f"✗ Failed to initialize Mini Verse RAG embeddings: {str(e)}")
            raise
    
    def _get_collection_name(self, mini_verse_id: str) -> str:
        """Generate collection name for a Mini Verse."""
        return f"miniverse_{mini_verse_id}"
    
    def _get_persist_path(self, mini_verse_id: str) -> str:
        """Get persistence path for a Mini Verse collection."""
        return os.path.join(MINIVERSE_PERSIST_DIR, mini_verse_id)
    
    def get_collection(self, mini_verse_id: str) -> Chroma:
        """Get or create a ChromaDB collection for a Mini Verse."""
        if mini_verse_id not in self._collections:
            persist_path = self._get_persist_path(mini_verse_id)
            os.makedirs(persist_path, exist_ok=True)
            
            self._collections[mini_verse_id] = Chroma(
                collection_name=self._get_collection_name(mini_verse_id),
                embedding_function=self._embeddings,
                persist_directory=persist_path,
            )
            print(f"✓ Created/loaded collection for Mini Verse: {mini_verse_id}")
        
        return self._collections[mini_verse_id]
    
    @staticmethod
    def generate_document_id(content: str, filename: str) -> str:
        """Generate unique document ID from content hash."""
        content_hash = hashlib.md5(content.encode()).hexdigest()[:12]
        return f"mv_{filename}_{content_hash}"
    
    def chunk_document(self, content: str, metadata: Dict[str, Any]) -> List[Document]:
        """Chunk a document with metadata for each chunk."""
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=MINIVERSE_CHUNK_SIZE,
            chunk_overlap=MINIVERSE_CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        
        chunks = splitter.split_text(content)
        documents = []
        
        for i, chunk in enumerate(chunks):
            doc_metadata = {
                **metadata,
                "chunk_index": i,
                "total_chunks": len(chunks),
            }
            documents.append(Document(page_content=chunk, metadata=doc_metadata))
        
        return documents
    
    def index_document(
        self,
        mini_verse_id: str,
        content: str,
        filename: str,
        user_id: int,
        image_descriptions: str = None,
    ) -> Dict[str, Any]:
        """
        Index a document into a Mini Verse's collection.
        Includes image descriptions if available for searchable image content.
        """
        try:
            collection = self.get_collection(mini_verse_id)
            doc_id = self.generate_document_id(content, filename)
            
            # Check if already indexed
            existing = collection.get(where={"doc_id": doc_id})
            if existing and existing.get("ids"):
                return {
                    "success": True,
                    "already_indexed": True,
                    "doc_id": doc_id,
                    "chunks": len(existing["ids"]),
                }
            
            # Combine content with image descriptions for full-text search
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
            }
            
            documents = self.chunk_document(full_content, metadata)
            collection.add_documents(documents)
            
            print(f"✓ Indexed '{filename}' in Mini Verse {mini_verse_id}: {len(documents)} chunks")

            return {
                "success": True,
                "already_indexed": False,
                "doc_id": doc_id,
                "chunks": len(documents),
                "content_length": len(full_content),
            }
        except Exception as e:
            print(f"✗ Failed to index in Mini Verse: {str(e)}")
            return {"success": False, "error": str(e)}

    def retrieve_relevant_chunks(
        self,
        mini_verse_id: str,
        query: str,
        user_id: int = None,
        top_k: int = MINIVERSE_TOP_K,
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant chunks from a Mini Verse's collection."""
        try:
            collection = self.get_collection(mini_verse_id)

            filter_dict = None
            if user_id is not None:
                filter_dict = {"user_id": {"$eq": user_id}}

            if filter_dict:
                results = collection.similarity_search_with_score(
                    query, k=top_k, filter=filter_dict
                )
            else:
                results = collection.similarity_search_with_score(query, k=top_k)

            chunks = []
            for doc, score in results:
                chunks.append({
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "relevance_score": float(score),
                })

            return chunks
        except Exception as e:
            print(f"✗ Failed to retrieve from Mini Verse: {str(e)}")
            return []

    def build_rag_context(
        self,
        mini_verse_id: str,
        query: str,
        user_id: int = None,
        include_sources: bool = True,
    ) -> str:
        """Build RAG context from Mini Verse documents."""
        chunks = self.retrieve_relevant_chunks(mini_verse_id, query, user_id)

        if not chunks:
            return ""

        # Deduplicate by content
        seen = set()
        unique_chunks = []
        for chunk in chunks:
            content_hash = hashlib.md5(chunk["content"].encode()).hexdigest()
            if content_hash not in seen:
                seen.add(content_hash)
                unique_chunks.append(chunk)

        # Build context string
        context_parts = ["### Mini Verse Knowledge Base Context\n"]

        for i, chunk in enumerate(unique_chunks, 1):
            filename = chunk["metadata"].get("filename", "Unknown")
            if include_sources:
                context_parts.append(f"**[Source: {filename}]**\n{chunk['content']}\n")
            else:
                context_parts.append(f"{chunk['content']}\n")

        return "\n".join(context_parts)

    def delete_document(self, mini_verse_id: str, doc_id: str) -> bool:
        """Delete a document from a Mini Verse collection."""
        try:
            collection = self.get_collection(mini_verse_id)
            collection.delete(where={"doc_id": doc_id})
            print(f"✓ Deleted {doc_id} from Mini Verse {mini_verse_id}")
            return True
        except Exception as e:
            print(f"✗ Failed to delete from Mini Verse: {str(e)}")
            return False

    def delete_collection(self, mini_verse_id: str) -> bool:
        """Delete entire Mini Verse collection."""
        try:
            if mini_verse_id in self._collections:
                # Delete from ChromaDB
                collection = self._collections[mini_verse_id]
                collection.delete_collection()
                del self._collections[mini_verse_id]

            # Remove persistence directory
            import shutil
            persist_path = self._get_persist_path(mini_verse_id)
            if os.path.exists(persist_path):
                shutil.rmtree(persist_path)

            print(f"✓ Deleted Mini Verse collection: {mini_verse_id}")
            return True
        except Exception as e:
            print(f"✗ Failed to delete Mini Verse collection: {str(e)}")
            return False

    def get_collection_stats(self, mini_verse_id: str) -> Dict[str, Any]:
        """Get statistics for a Mini Verse collection."""
        try:
            collection = self.get_collection(mini_verse_id)
            results = collection.get()

            doc_ids = set()
            total_chunks = 0

            if results and results.get("metadatas"):
                total_chunks = len(results["metadatas"])
                for metadata in results["metadatas"]:
                    if "doc_id" in metadata:
                        doc_ids.add(metadata["doc_id"])

            return {
                "document_count": len(doc_ids),
                "chunk_count": total_chunks,
                "documents": list(doc_ids),
            }
        except Exception as e:
            print(f"✗ Failed to get collection stats: {str(e)}")
            return {"document_count": 0, "chunk_count": 0, "documents": []}

    # URL Fetching and Indexing
    @staticmethod
    def fetch_url_content(url: str, timeout: int = 30, extract_images: bool = True) -> Dict[str, Any]:
        """
        Fetch content from a URL and extract readable text and images.
        Images are described using the vision model, similar to PDF processing.
        Returns title, content, and metadata.
        """
        try:
            from urllib.parse import urljoin
            import base64

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            }

            response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
            response.raise_for_status()

            # Parse HTML
            soup = BeautifulSoup(response.text, 'html.parser')

            # Extract title
            title = None
            if soup.title:
                title = soup.title.string.strip() if soup.title.string else None
            if not title:
                h1 = soup.find('h1')
                title = h1.get_text(strip=True) if h1 else urlparse(url).netloc

            # Extract images before removing elements
            image_descriptions = []
            if extract_images:
                try:
                    from pdf_image_processor import PDFImageProcessor

                    # Find all significant images (skip small icons/decorative)
                    images = soup.find_all('img')
                    processed_srcs = set()  # Track processed images

                    for idx, img in enumerate(images[:10]):  # Limit to 10 images
                        src = img.get('src') or img.get('data-src')
                        if not src:
                            continue

                        # Resolve relative URLs
                        img_url = urljoin(url, src)

                        # Skip if already processed or is a data URI we'll handle separately
                        if img_url in processed_srcs:
                            continue
                        processed_srcs.add(img_url)

                        # Get alt text for context
                        alt_text = img.get('alt', '').strip()

                        try:
                            # Handle data URIs
                            if src.startswith('data:image'):
                                # Extract base64 data
                                if ';base64,' in src:
                                    img_base64 = src.split(';base64,')[1]
                                else:
                                    continue
                            else:
                                # Fetch image
                                img_response = requests.get(img_url, headers=headers, timeout=10)
                                if img_response.status_code != 200:
                                    continue

                                # Skip small images (likely icons)
                                if len(img_response.content) < 5000:  # < 5KB
                                    continue

                                img_base64 = base64.b64encode(img_response.content).decode('utf-8')

                            # Generate description using vision model
                            description = PDFImageProcessor.generate_image_description(img_base64)
                            if description and not description.startswith('[Error'):
                                image_descriptions.append(f"Image {idx + 1}: {description}")
                                print(f"  ✓ Described image from {img_url[:50]}...")

                        except Exception as img_err:
                            print(f"  ✗ Failed to process image: {str(img_err)}")
                            continue

                except ImportError:
                    print("  Note: PDFImageProcessor not available, skipping image descriptions")
                except Exception as e:
                    print(f"  Warning: Image extraction failed: {str(e)}")

            # Remove unwanted elements
            for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'form', 'noscript', 'iframe']):
                element.decompose()

            # Extract main content - try common content containers first
            content = ""
            main_selectors = ['main', 'article', '[role="main"]', '.content', '.post', '.entry', '#content']

            for selector in main_selectors:
                main_content = soup.select_one(selector)
                if main_content:
                    content = main_content.get_text(separator='\n', strip=True)
                    break

            # Fallback to body
            if not content:
                body = soup.find('body')
                if body:
                    content = body.get_text(separator='\n', strip=True)

            # Clean up content - remove excessive whitespace
            content = re.sub(r'\n\s*\n', '\n\n', content)
            content = re.sub(r' +', ' ', content)
            content = content.strip()

            # Append image descriptions to content (like PDF processing)
            if image_descriptions:
                content += "\n\n[IMAGE DESCRIPTIONS FROM WEBPAGE]\n" + "\n".join(image_descriptions)

            return {
                "success": True,
                "title": title,
                "content": content,
                "content_length": len(content),
                "url": url,
                "image_count": len(image_descriptions),
            }
        except requests.exceptions.Timeout:
            return {"success": False, "error": f"Timeout fetching URL: {url}"}
        except requests.exceptions.RequestException as e:
            return {"success": False, "error": f"Request error: {str(e)}"}
        except Exception as e:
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
        Fetch and index content from a URL into a Mini Verse's collection.
        """
        try:
            collection = self.get_collection(mini_verse_id)
            doc_id = self.generate_url_id(url)

            # Check if already indexed (unless force refresh)
            if not force_refresh:
                existing = collection.get(where={"doc_id": doc_id})
                if existing and existing.get("ids"):
                    return {
                        "success": True,
                        "already_indexed": True,
                        "doc_id": doc_id,
                        "chunks": len(existing["ids"]),
                    }
            else:
                # Delete existing if force refresh
                collection.delete(where={"doc_id": doc_id})

            # Fetch URL content (includes image extraction and description)
            print(f"=== Fetching URL content: {url} ===")
            fetch_result = self.fetch_url_content(url)
            if not fetch_result.get("success"):
                return fetch_result

            content = fetch_result["content"]
            title = fetch_result["title"]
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
            }

            documents = self.chunk_document(content, metadata)
            collection.add_documents(documents)

            print(f"✓ Indexed URL '{url}' in Mini Verse {mini_verse_id}: {len(documents)} chunks, {image_count} images")

            return {
                "success": True,
                "already_indexed": False,
                "doc_id": doc_id,
                "title": title,
                "chunks": len(documents),
                "content_length": len(content),
                "image_count": image_count,
            }
        except Exception as e:
            print(f"✗ Failed to index URL in Mini Verse: {str(e)}")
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

