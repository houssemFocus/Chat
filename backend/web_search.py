"""
Web Search Module using Tavily.
Provides high-quality web search functionality with AI-powered results.
"""

from typing import List, Dict, Any, Optional
from tavily import TavilyClient


# Tavily API key
TAVILY_API_KEY = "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"


class WebSearchTool:
    """Handles web search using Tavily search engine."""

    @staticmethod
    def search(
        query: str,
        max_results: int = 5,
        region: str = "wt-wt",
        safesearch: str = "moderate",
        timelimit: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform a web search using Tavily.

        Args:
            query: Search query string
            max_results: Maximum number of results to return (default: 5)
            region: Region code (not used by Tavily, kept for API compatibility)
            safesearch: Safe search setting (not used by Tavily, kept for API compatibility)
            timelimit: Time limit for results (not used by Tavily, kept for API compatibility)

        Returns:
            Dictionary containing:
                - success: Boolean indicating if search was successful
                - query: The search query used
                - results: List of search results with title, url, and snippet
                - count: Number of results returned
                - error: Error message if search failed
        """
        try:
            # Initialize Tavily client
            client = TavilyClient(TAVILY_API_KEY)

            # Perform search
            response = client.search(
                query=query,
                max_results=max_results
            )

            # Format results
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
            print(f"Web search error: {error_msg}")
            # Return a more user-friendly error message
            if "timeout" in error_msg.lower():
                error_msg = "Search request timed out. Please try again."
            elif "connection" in error_msg.lower():
                error_msg = "Unable to connect to search service. Please check your internet connection."
            elif "api" in error_msg.lower() or "key" in error_msg.lower():
                error_msg = "Search API error. Please check API configuration."

            return {
                'success': False,
                'query': query,
                'results': [],
                'count': 0,
                'error': error_msg
            }
    
    @staticmethod
    def format_search_results_for_context(search_data: Dict[str, Any]) -> str:
        """
        Format search results into a text string suitable for LLM context.
        
        Args:
            search_data: Dictionary returned from search() method
        
        Returns:
            Formatted string with search results
        """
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
        """
        Convenience method to search and return formatted results in one call.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            timelimit: Time limit for results
        
        Returns:
            Formatted string with search results ready for LLM context
        """
        search_data = WebSearchTool.search(
            query=query,
            max_results=max_results,
            timelimit=timelimit
        )
        return WebSearchTool.format_search_results_for_context(search_data)

