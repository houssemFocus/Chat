"""
Web Search Engine Module using Tavily with RAG support.
Standalone version for the websearch microservice.
"""

import logging
import re
import os
import concurrent.futures
from typing import List, Dict, Any, Optional, Tuple
from tavily import TavilyClient
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Environment Configuration
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
if not TAVILY_API_KEY:
    # Use hardcoded fallback if env var is missing or empty
    TAVILY_API_KEY = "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"

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434")
OLLAMA_EMBEDDING_MODEL = os.getenv("OLLAMA_EMBEDDING_MODEL", "qwen3-embedding:8b")
CONNECTION_TIMEOUT = float(os.getenv("CONNECTION_TIMEOUT", "30"))
WEB_SEARCH_RAG_ENABLED = os.getenv("WEB_SEARCH_RAG_ENABLED", "true").lower() == "true"

# --- PROXY/SSL WORKAROUND ---
# Disable SSL verification globally for corporate proxies that perform SSL inspection
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Monkeypatch requests to always use verify=False
import requests
_orig_session_request = requests.Session.request
def _unverified_session_request(self, *args, **kwargs):
    kwargs['verify'] = False
    return _orig_session_request(self, *args, **kwargs)
requests.Session.request = _unverified_session_request
# ----------------------------

# Web Search RAG Configuration
WEB_SEARCH_CHUNK_SIZE = 512
WEB_SEARCH_CHUNK_OVERLAP = 50
WEB_SEARCH_TOP_K = 5
WEB_SEARCH_MAX_CONTENT_LENGTH = 50000

class WebSearchTool:
    """Handles web search using Tavily search engine."""

    @staticmethod
    def search(
        query: str,
        max_results: int = 5,
        timelimit: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform a web search using Tavily.
        """
        try:
            client = TavilyClient(TAVILY_API_KEY)
            response = client.search(query=query, max_results=max_results)

            formatted_results = []
            for result in response.get('results', []):
                formatted_results.append({
                    'title': result.get('title', ''),
                    'url': result.get('url', ''),
                    'snippet': result.get('content', '')
                })

            return {
                'success': True,
                'query': query,
                'results': formatted_results,
                'count': len(formatted_results)
            }

        except Exception as e:
            error_msg = str(e)
            logger.error(f"Web search error: {error_msg}")
            if "timeout" in error_msg.lower():
                error_msg = "Search request timed out."
            elif "connection" in error_msg.lower():
                error_msg = "Unable to connect to search service."
            elif "api" in error_msg.lower():
                error_msg = "Search API error."

            return {
                'success': False,
                'query': query,
                'results': [],
                'count': 0,
                'error': error_msg
            }
    
    @staticmethod
    def format_search_results_for_context(search_data: Dict[str, Any]) -> str:
        """Format search results into a text string suitable for LLM context."""
        if not search_data.get('success') or not search_data.get('results'):
            return ""
        
        context_parts = [
            f"Web Search Results for: '{search_data['query']}'",
            f"Found {search_data['count']} results:\n"
        ]
        
        for i, result in enumerate(search_data['results'], 1):
            context_parts.append(f"{i}. {result['title']}")
            context_parts.append(f"   URL: {result['url']}")
            context_parts.append(f"   {result['snippet']}\n")
        
        return "\n".join(context_parts)

from llama_index.core.embeddings import BaseEmbedding
from openai import OpenAI
import httpx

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

class WebSearchRAG:
    """
    RAG-enhanced web search that fetches full page content, chunks it,
    and returns only the most relevant chunks.
    """

    _embeddings = None
    _initialized = False

    @classmethod
    def _initialize_embeddings(cls):
        """Initialize embeddings model (lazy loading)."""
        if cls._initialized:
            return

        try:
            base_url = os.getenv("LLMVERSE_BASE_URL", OLLAMA_BASE_URL)
            api_key = os.getenv("LLMVERSE_API_KEY", "sk-3de8dcebd86d47ab97a1bb81a12a7005")
            model = os.getenv("LLMVERSE_EMBEDDING_MODEL", "qwen3-embedding")
            
            logger.info(f"Initializing embeddings with URL: {base_url}, Model: {model}")
            
            # Using custom LLMVerseEmbedding to bypass OpenAI model name validation
            # and ensure trust_env=False for internal calls
            cls._embeddings = LLMVerseEmbedding(
                model_name=model,
                base_url=base_url,
                api_key=api_key,
                verify_ssl=False
            )
            cls._initialized = True
            logger.info("✓ WebSearchRAG embeddings initialized (LLMVerse)")

        except Exception as e:
            logger.error(f"Failed to initialize WebSearchRAG embeddings: {e}")
            raise

    @staticmethod
    def fetch_page_content(url: str, timeout: int = 15) -> Dict[str, Any]:
        """Fetch and extract text content from a URL."""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            }

            # FORCE SSL BYPASS
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            
            try:
                # Try standard request first (with verify=False)
                response = requests.get(
                    url, 
                    headers=headers, 
                    timeout=timeout, 
                    allow_redirects=True, 
                    verify=False
                )
            except Exception:
                # Fallback to session with trust_env=False if first attempt fails
                with requests.Session() as s:
                    s.trust_env = False
                    s.verify = False
                    response = s.get(
                        url, 
                        headers=headers, 
                        timeout=timeout, 
                        allow_redirects=True
                    )

            # DO NOT raise on 4xx/5xx from sites — accept all content
            logger.info(f"RAG Fetch status={response.status_code} for {url}")

            content_type = response.headers.get('content-type', '').lower()

            if 'text/html' not in content_type and 'application/xhtml' not in content_type:
                content = response.text.strip()[:WEB_SEARCH_MAX_CONTENT_LENGTH]
                return {
                    "success": True,
                    "title": urlparse(url).netloc,
                    "content": content,
                    "url": url,
                }

            soup = BeautifulSoup(response.text, 'html.parser')

            title = None
            if soup.title and soup.title.string:
                title = soup.title.string.strip()
            if not title:
                h1 = soup.find('h1')
                title = h1.get_text(strip=True) if h1 else urlparse(url).netloc

            for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'form', 'noscript', 'iframe', 'ad', 'advertisement']):
                element.decompose()

            content = ""
            main_selectors = ['main', 'article', '[role="main"]', '.content', '.post', '.entry', '#content', '.article-body']

            for selector in main_selectors:
                main_content = soup.select_one(selector)
                if main_content:
                    content = main_content.get_text(separator='\n', strip=True)
                    break

            if not content:
                body = soup.find('body')
                if body:
                    content = body.get_text(separator='\n', strip=True)

            content = re.sub(r'\n\s*\n', '\n\n', content)
            content = re.sub(r' +', ' ', content)
            content = content.strip()[:WEB_SEARCH_MAX_CONTENT_LENGTH]

            return {
                "success": True,
                "title": title or urlparse(url).netloc,
                "content": content,
                "url": url,
            }

        except Exception as e:
            logger.debug(f"Failed to fetch {url}: {e}")
            return {"success": False, "url": url, "error": str(e)}

    @staticmethod
    def chunk_text(text: str, chunk_size: int = WEB_SEARCH_CHUNK_SIZE) -> List[str]:
        """Simple sentence-aware text chunking."""
        if not text or len(text) < chunk_size:
            return [text] if text else []

        sentences = re.split(r'(?<=[.!?])\s+', text)
        chunks = []
        current_chunk = ""

        for sentence in sentences:
            if len(current_chunk) + len(sentence) <= chunk_size:
                current_chunk += " " + sentence if current_chunk else sentence
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence

        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks

    @classmethod
    def compute_similarity(cls, query_embedding: List[float], chunk_embedding: List[float]) -> float:
        """Compute cosine similarity."""
        import numpy as np
        query_arr = np.array(query_embedding)
        chunk_arr = np.array(chunk_embedding)

        dot_product = np.dot(query_arr, chunk_arr)
        norm_query = np.linalg.norm(query_arr)
        norm_chunk = np.linalg.norm(chunk_arr)

        if norm_query == 0 or norm_chunk == 0:
            return 0.0

        return float(dot_product / (norm_query * norm_chunk))

    @classmethod
    def search_with_rag(
        cls,
        query: str,
        max_results: int = 5,
        top_k: int = WEB_SEARCH_TOP_K,
        timelimit: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Perform web search with RAG processing."""
        try:
            logger.info(f"--- START WEB SEARCH: {query[:50]}... ---")
            
            # 1. TAVILY SEARCH
            logger.info("[1/3] Calling Tavily API...")
            search_results = WebSearchTool.search(
                query=query,
                max_results=max_results,
                timelimit=timelimit
            )

            if not search_results.get('success') or not search_results.get('results'):
                logger.warning(f"Tavily search failed or returned no results: {search_results.get('error')}")
                return {
                    'success': False,
                    'error': search_results.get('error', 'No search results'),
                    'query': query,
                    'chunks': [],
                    'sources': []
                }

            # Handle Snippets-only mode if RAG is disabled
            if not WEB_SEARCH_RAG_ENABLED:
                logger.info("RAG mode is disabled. Returning snippets.")
                return {
                    'success': True,
                    'query': query,
                    'chunks': [
                        {
                            'content': r['snippet'], 
                            'source': r['url'], 
                            'title': r['title'], 
                            'relevance_score': 1.0 - (i * 0.1)
                        }
                        for i, r in enumerate(search_results['results'])
                    ],
                    'sources': search_results['results'],
                    'method': 'snippets_only'
                }

            cls._initialize_embeddings()
            
            urls = [r['url'] for r in search_results['results']]
            logger.info(f"[2/3] Found {len(urls)} URLs. Scraping content...")

            # 2. SCRAPING
            page_contents = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                future_to_url = {
                    executor.submit(cls.fetch_page_content, url): url
                    for url in urls
                }
                for future in concurrent.futures.as_completed(future_to_url, timeout=45):
                    try:
                        result = future.result()
                        if result.get('success') and result.get('content'):
                            page_contents.append(result)
                            logger.info(f"  ✓ Scraped: {result.get('url')[:50]}...")
                    except Exception as e:
                        logger.debug(f"Failed to fetch page: {e}")

            if not page_contents:
                logger.warning("No page content could be scraped. Falling back to snippets.")
                return {
                    'success': True,
                    'query': query,
                    'chunks': [
                        {'content': r['snippet'], 'source': r['url'], 'title': r['title'], 'relevance_score': 1.0 - (i * 0.1)}
                        for i, r in enumerate(search_results['results'][:top_k])
                    ],
                    'sources': search_results['results'][:top_k],
                    'method': 'snippets_fallback'
                }

            all_chunks = []
            for page in page_contents:
                chunks = cls.chunk_text(page['content'])
                # Limit chunks per page to avoid overwhelming the embedding model
                page_chunks = 0
                for chunk in chunks:
                    if len(chunk.strip()) > 50:
                        all_chunks.append({
                            'content': chunk,
                            'source': page['url'],
                            'title': page['title']
                        })
                        page_chunks += 1
                        if page_chunks >= 15:
                            break
            
            logger.info(f"[3/3] Created {len(all_chunks)} chunks from {len(page_contents)} pages. Generating embeddings...")

            # 3. EMBEDDING & RANKING
            try:
                logger.info(f"  Calling embedding model: {OLLAMA_EMBEDDING_MODEL} at {OLLAMA_BASE_URL}...")
                query_embedding = cls._embeddings.get_text_embedding(query)
                chunk_texts = [c['content'] for c in all_chunks]
                chunk_embeddings = cls._embeddings.get_text_embedding_batch(chunk_texts)
                logger.info("  ✓ Embeddings generated successfully.")
            except Exception as e:
                logger.error(f"  ✗ Embedding generation failed: {e}")
                # Fallback to snippets if embedding fails
                return {
                    'success': True,
                    'query': query,
                    'chunks': [
                        {'content': r['snippet'], 'source': r['url'], 'title': r['title'], 'relevance_score': 1.0 - (i * 0.1)}
                        for i, r in enumerate(search_results['results'][:top_k])
                    ],
                    'sources': search_results['results'][:top_k],
                    'method': 'snippets_fallback_after_embedding_error'
                }

            for i, chunk in enumerate(all_chunks):
                chunk['relevance_score'] = cls.compute_similarity(query_embedding, chunk_embeddings[i])

            all_chunks.sort(key=lambda x: x['relevance_score'], reverse=True)
            top_chunks = all_chunks[:top_k]

            seen_sources = set()
            sources = []
            for chunk in top_chunks:
                if chunk['source'] not in seen_sources:
                    seen_sources.add(chunk['source'])
                    sources.append({'url': chunk['source'], 'title': chunk['title']})

            logger.info(f"--- FINISHED RAG SEARCH: Returning {len(top_chunks)} chunks ---")
            return {
                'success': True,
                'query': query,
                'chunks': top_chunks,
                'sources': sources,
                'total_chunks_processed': len(all_chunks),
                'pages_fetched': len(page_contents),
                'method': 'rag'
            }

        except Exception as e:
            logger.error(f"[WebSearchRAG] Error: {e}")
            import traceback
            traceback.print_exc()
            return {
                'success': False,
                'error': str(e),
                'query': query,
                'chunks': [],
                'sources': []
            }

    @classmethod
    def format_rag_results_for_context(cls, rag_data: Dict[str, Any]) -> str:
        """Format RAG search results into a text string."""
        if not rag_data.get('success') or not rag_data.get('chunks'):
            return ""

        context_parts = [
            f"### Web Search Results for: '{rag_data['query']}'",
            f"*{len(rag_data['chunks'])} relevant excerpts from {len(rag_data.get('sources', []))} sources*\n"
        ]

        for i, chunk in enumerate(rag_data['chunks'], 1):
            relevance = chunk.get('relevance_score', 0)
            context_parts.append(
                f"**[{i}] From: {chunk['title']}** _(relevance: {relevance:.2f})_\n"
                f"{chunk['content']}\n"
                f"Source: {chunk['source']}\n"
            )

        return "\n".join(context_parts)

class WebScraper:
    """
    Handles direct web scraping — TEXT ONLY.
    Image/vision processing is DISABLED to avoid Ollama timeouts.
    Moved from backend to websearch service to utilize internet access.
    """
    
    @staticmethod
    def generate_image_description(image_base64: str) -> str:
        """
        Generate a description for an image using the Ollama PDF image model.
        NOTE: Currently NOT called from scrape_url (vision disabled).
              Kept for potential future use.
        """
        try:
            # Use OLLAMA_VISION_BASE_URL for vision server, OLLAMA_PDF_IMAGE_MODEL for the model
            ollama_url = os.getenv("OLLAMA_VISION_BASE_URL", OLLAMA_BASE_URL)
            api_key = os.getenv("OLLAMA_VISION_API_KEY", os.getenv("OLLAMA_API_KEY", "ATJ-OLLAMA-0d28d0acdf159a00b22ed8b28ffef456-wE4HtBADSkZhJSGa-PROD-2026"))
            model = os.getenv("OLLAMA_PDF_IMAGE_MODEL", "qwen3-vl:4b")
            
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}"
            }
            
            prompt = "Describe this image in 2-3 sentences. Provide details about the main content, key objects, any visible text, data, charts, diagrams, or important information."
            
            payload = {
                "model": model,
                "messages": [{
                    "role": "user",
                    "content": prompt,
                    "images": [image_base64]
                }],
                "stream": False,
                "options": {
                    "num_ctx": 40000
                },
                "think": False
            }
            
            # Use SSL verification setting
            # FORCE FALSE as per user request to "never verify"
            verify_ssl = False 
            
            # Use a session with trust_env=False to bypass corporate proxy for internal Ollama communication
            with requests.Session() as session:
                session.trust_env = False
                response = session.post(
                    f"{ollama_url}/api/chat", 
                    json=payload, 
                    headers=headers, 
                    timeout=60,
                    verify=False # Hardcoded False
                )
            
            if response.status_code == 200:
                result = response.json()
                content = result.get('message', {}).get('content', '')
                return content.strip()
            else:
                return f"[Error: Ollama returned {response.status_code}]"
                
        except Exception as e:
            logger.error(f"Image description generation failed: {e}")
            return f"[Error generating description: {str(e)}]"

    @classmethod
    def scrape_url(
        cls, 
        url: str, 
        timeout: int = 30, 
        extract_images: bool = False,  # DISABLED: no Ollama vision calls
        verify_ssl: bool = False
    ) -> Dict[str, Any]:
        """
        Fetch content from a URL and extract readable TEXT ONLY.
        Image/vision processing is DISABLED to prevent Ollama timeouts.
        SSL verification is disabled by default for corporate proxy environments.
        """
        import time
        t0 = time.time()

        def elapsed():
            return f"{time.time() - t0:.1f}s"

        try:
            import warnings

            # Suppress SSL warnings
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            warnings.filterwarnings('ignore', message='Unverified HTTPS request')
            verify_ssl = False

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            }

            # ── STEP 1: Fetch URL ───────────────────────────────────────────
            logger.info(f"[SCRAPE][{elapsed()}] STEP 1: Fetching URL: {url}")
            try:
                response = requests.get(
                    url,
                    headers=headers,
                    timeout=timeout,
                    allow_redirects=True,
                    verify=False
                )
                # DO NOT raise_for_status() - accept everything
                logger.info(f"[SCRAPE][{elapsed()}] STEP 1 OK: status={response.status_code} content_type={response.headers.get('content-type','?')[:40]}")
            except Exception as e:
                logger.warning(f"[SCRAPE][{elapsed()}] STEP 1 FAILED ({type(e).__name__}: {e}), retrying with trust_env=False")
                try:
                    with requests.Session() as s:
                        s.verify = False
                        s.trust_env = False
                        response = s.get(url, headers=headers, timeout=timeout, allow_redirects=True)
                        # DO NOT raise_for_status()
                    logger.info(f"[SCRAPE][{elapsed()}] STEP 1 RETRY OK: status={response.status_code}")
                except Exception as final_e:
                    logger.error(f"[SCRAPE][{elapsed()}] STEP 1 TOTAL FAIL: {final_e}")
                    return {"success": False, "error": str(final_e), "url": url}

            # ── STEP 2: Content-type check ──────────────────────────────────
            logger.info(f"[SCRAPE][{elapsed()}] STEP 2: Checking content type")
            content_type = response.headers.get('content-type', '').lower()
            if 'text/html' not in content_type and 'application/xhtml' not in content_type:
                content = response.text.strip()
                logger.info(f"[SCRAPE][{elapsed()}] STEP 2: Non-HTML ({content_type[:40]}), returning raw text ({len(content)} chars)")
                return {
                    "success": True, "title": urlparse(url).netloc,
                    "content": content, "content_length": len(content),
                    "url": url, "image_count": 0, "images": []
                }

            # ── STEP 3: Parse HTML ──────────────────────────────────────────
            logger.info(f"[SCRAPE][{elapsed()}] STEP 3: Parsing HTML ({len(response.text)} bytes)")
            soup = BeautifulSoup(response.text, 'html.parser')

            title = None
            if soup.title and soup.title.string:
                title = soup.title.string.strip()
            if not title:
                h1 = soup.find('h1')
                title = h1.get_text(strip=True) if h1 else urlparse(url).netloc
            logger.info(f"[SCRAPE][{elapsed()}] STEP 3 OK: title='{title[:60] if title else ''}'")

            # ── STEP 4: Image processing — DISABLED ─────────────────────────
            # Vision/image processing is completely disabled to prevent Ollama timeouts.
            # Web scraping returns TEXT ONLY. No Ollama calls are made.
            logger.info(f"[SCRAPE][{elapsed()}] STEP 4: SKIPPED — Image processing DISABLED (text-only mode)")

            # ── STEP 5: Cleanup & extract text ──────────────────────────────
            logger.info(f"[SCRAPE][{elapsed()}] STEP 5: Cleaning HTML and extracting text")
            
            # Save a copy before decomposition for meta extraction
            meta_description = ""
            desc_tag = soup.find('meta', attrs={'name': 'description'}) or soup.find('meta', attrs={'property': 'og:description'})
            if desc_tag:
                meta_description = desc_tag.get('content', '').strip()
            
            meta_keywords = ""
            key_tag = soup.find('meta', attrs={'name': 'keywords'})
            if key_tag:
                meta_keywords = key_tag.get('content', '').strip()

            for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'form', 'noscript', 'iframe']):
                element.decompose()

            content = ""
            for selector in ['main', 'article', '[role="main"]', '.content', '#content']:
                main_content = soup.select_one(selector)
                if main_content:
                    content = main_content.get_text(separator='\n', strip=True)
                    break

            if not content:
                body = soup.find('body')
                if body:
                    content = body.get_text(separator='\n', strip=True)

            # ── STEP 6: Fallback for empty content (SPA/React sites) ────────
            if not content or len(content.strip()) < 50:
                logger.info(f"[SCRAPE][{elapsed()}] STEP 6: Content empty or too short. Falling back to meta info.")
                parts = []
                if title:
                    parts.append(f"Title: {title}")
                if meta_description:
                    parts.append(f"Description: {meta_description}")
                if meta_keywords:
                    parts.append(f"Keywords: {meta_keywords}")
                
                if parts:
                    content = "\n\n".join(parts)
                    logger.info(f"[SCRAPE][{elapsed()}] Fallback successful: {len(content)} chars")

            content = re.sub(r'\n\s*\n', '\n\n', content)
            content = re.sub(r' +', ' ', content).strip()

            logger.info(f"[SCRAPE][{elapsed()}] DONE: {len(content)} chars extracted")
            logger.info(f"\n====================== RAW SCRAPED CONTENT PREVIEW ({url}) ======================\n{content[:1000]}\n=================================================================================\n")

            return {
                "success": True,
                "title": title or urlparse(url).netloc,
                "content": content,
                "content_length": len(content),
                "url": url,
                "image_count": 0,
                "image_descriptions": []
            }

        except Exception as e:
            logger.error(f"[SCRAPE][{elapsed()}] UNCAUGHT ERROR: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {
                "success": False,
                "error": str(e),
                "url": url
            }


