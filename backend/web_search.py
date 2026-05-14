"""
Web Search Module (Client Mode).
Connects to the dedicated WebSearch microservice.
"""

import logging
import requests
import os
from typing import Dict, Any, Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# WebSearch Service URL
WEBSEARCH_SERVICE_URL = os.environ.get("WEBSEARCH_SERVICE_URL", "http://websearch:8001")

class WebSearchTool:
    """Client for the WebSearch service."""

    @staticmethod
    def search(
        query: str,
        max_results: int = 5,
        region: str = "wt-wt",
        safesearch: str = "moderate",
        timelimit: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform a web search by calling the WebSearch microservice.
        """
        try:
            payload = {
                "query": query,
                "max_results": max_results,
                "timelimit": timelimit
            }
            
            # Use a session with trust_env=False to bypass environment proxies for internal calls
            logger.info(f"[WebSearch] Calling search endpoint: {WEBSEARCH_SERVICE_URL}/search")
            with requests.Session() as session:
                session.trust_env = False
                response = session.post(
                    f"{WEBSEARCH_SERVICE_URL}/search", 
                    json=payload, 
                    timeout=30
                )
            
            if response.status_code != 200:
                logger.error(f"WebSearch service returned {response.status_code}: {response.text}")
                return {
                    'success': False,
                    'query': query,
                    'results': [],
                    'count': 0,
                    'error': f"Service Error: {response.text}"
                }
                
            return response.json()

        except Exception as e:
            error_msg = str(e)
            logger.error(f"Web search client error: {error_msg}")
            return {
                'success': False,
                'query': query,
                'results': [],
                'count': 0,
                'error': f"Client Error: {error_msg}"
            }

    @staticmethod
    def scrape_url(
        url: str,
        # FIX: Default extract_images to FALSE — image processing calls Ollama vision per image
        # which can take 60s each × 10 images = 600s, causing gateway timeouts in AKS.
        # Pass extract_images=True explicitly only when vision processing is actually needed.
        extract_images: bool = False
    ) -> Dict[str, Any]:
        """
        Scrape a URL by calling the WebSearch microservice.
        """
        try:
            payload = {
                "url": url,
                "extract_images": extract_images
            }
            
            # Use a session with trust_env=False to completely ignore environment proxies (HTTP_PROXY/HTTPS_PROXY)
            # for this internal service-to-service call.
            logger.info(f"[WebSearch] Calling scrape endpoint: {WEBSEARCH_SERVICE_URL}/scrape for {url}")
            with requests.Session() as session:
                session.trust_env = False
                response = session.post(
                    f"{WEBSEARCH_SERVICE_URL}/scrape", 
                    json=payload, 
                    timeout=60
                )
            
            if response.status_code != 200:
                logger.error(f"WebSearch service (scrape) returned {response.status_code}: {response.text}")
                return {
                    'success': False,
                    'url': url,
                    'error': f"Service Error: {response.text}"
                }
                
            return response.json()

        except Exception as e:
            error_msg = str(e)
            logger.error(f"Web search client scrape error: {error_msg}")
            return {
                'success': False,
                'url': url,
                'error': f"Client Error: {error_msg}"
            }
    
    @staticmethod
    def format_search_results_for_context(search_data: Dict[str, Any]) -> str:
        """Format search results locally (same logic as before)."""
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
    
    @staticmethod
    def search_and_format(
        query: str,
        max_results: int = 5,
        timelimit: Optional[str] = None
    ) -> str:
        """Convenience method to search and format."""
        search_data = WebSearchTool.search(
            query=query,
            max_results=max_results,
            timelimit=timelimit
        )
        return WebSearchTool.format_search_results_for_context(search_data)


class WebSearchRAG:
    """Client for the WebSearch service (RAG mode)."""

    @classmethod
    def search_with_rag(
        cls,
        query: str,
        max_results: int = 5,
        top_k: int = 5,
        timelimit: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Perform RAG web search by calling the WebSearch microservice.
        """
        try:
            payload = {
                "query": query,
                "max_results": max_results,
                "top_k": top_k,
                "timelimit": timelimit
            }
            
            # Use a session with trust_env=False for internal cluster communication
            logger.info(f"[WebSearch] Calling RAG endpoint: {WEBSEARCH_SERVICE_URL}/search/rag")
            with requests.Session() as session:
                session.trust_env = False
                response = session.post(
                    f"{WEBSEARCH_SERVICE_URL}/search/rag", 
                    json=payload, 
                    timeout=480 # Increased timeout for heavy RAG operations
                )
            
            if response.status_code != 200:
                logger.error(f"WebSearch service (RAG) returned {response.status_code}: {response.text}")
                return {
                    'success': False,
                    'error': f"Service Error: {response.text}",
                    'query': query,
                    'chunks': [],
                    'sources': []
                }
                
            return response.json()

        except Exception as e:
            logger.error(f"WebSearch client (RAG) error: {e}")
            return {
                'success': False,
                'error': f"Client Error: {str(e)}",
                'query': query,
                'chunks': [],
                'sources': []
            }

    @classmethod
    def format_rag_results_for_context(cls, rag_data: Dict[str, Any]) -> str:
        """Format RAG search results locally."""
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

    @classmethod
    def search_and_format_rag(
        cls,
        query: str,
        max_results: int = 5,
        top_k: int = 5,
        timelimit: Optional[str] = None,
    ) -> tuple[str, Dict[str, Any]]:
        """Convenience method."""
        rag_data = cls.search_with_rag(
            query=query,
            max_results=max_results,
            top_k=top_k,
            timelimit=timelimit
        )
        formatted = cls.format_rag_results_for_context(rag_data)
        return formatted, rag_data
