"""
ADK Agent Module - Agentic AI using Google ADK with LiteLLM/Ollama
Provides an intelligent agent that can use tools (like web search) to answer questions.
Works with local models via Ollama using ADK's LiteLlm wrapper.
"""

import asyncio
import subprocess
import requests
from typing import Dict, Any, Optional, List, AsyncIterator
from bs4 import BeautifulSoup
from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import the existing web search tool
from web_search import WebSearchTool
# Import the document generator
from document_generator import DocumentGenerator
# Import RAG service
from rag_service import get_rag_service

# ═══════════════════════════════════════════════════════════════════════════════
# MODEL SELECTION CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════════

# Default model to use
DEFAULT_MODEL = "gpt-oss:20b"

# Model capabilities and optimal use cases
MODEL_PROFILES = {
    "gpt-oss:120b": {
        "size_gb": 65,
        "capabilities": ["complex_reasoning", "creative_writing", "code_generation", "analysis", "research"],
        "speed": "slow",
        "quality": "highest",
        "description": "Most powerful model for complex tasks requiring deep reasoning"
    },
    "gpt-oss:20b": {
        "size_gb": 13,
        "capabilities": ["reasoning", "creative_writing", "code_generation", "general"],
        "speed": "medium",
        "quality": "high",
        "description": "Excellent balance of quality and speed for most tasks"
    },
    "qwen3:30b": {
        "size_gb": 18,
        "capabilities": ["reasoning", "code_generation", "math", "analysis"],
        "speed": "medium",
        "quality": "high",
        "description": "Strong reasoning and coding capabilities"
    },
    "gemma3:27b": {
        "size_gb": 17,
        "capabilities": ["reasoning", "creative_writing", "general", "multilingual"],
        "speed": "medium",
        "quality": "high",
        "description": "Excellent for creative and multilingual tasks"
    },
    "gemma3:12b": {
        "size_gb": 8.1,
        "capabilities": ["general", "creative_writing", "quick_tasks"],
        "speed": "fast",
        "quality": "good",
        "description": "Good balance for medium complexity tasks"
    },
    "qwen3:8b": {
        "size_gb": 5.2,
        "capabilities": ["code_generation", "quick_tasks", "general"],
        "speed": "fast",
        "quality": "good",
        "description": "Fast model for coding and general tasks"
    },
    "llama3:8b": {
        "size_gb": 4.7,
        "capabilities": ["general", "quick_tasks", "conversation"],
        "speed": "fast",
        "quality": "good",
        "description": "Reliable fast model for general conversations"
    },
    "deepseek-r1:8b": {
        "size_gb": 5.2,
        "capabilities": ["reasoning", "math", "code_generation"],
        "speed": "fast",
        "quality": "good",
        "description": "Specialized in reasoning and math"
    },
    "gemma3:4b": {
        "size_gb": 3.3,
        "capabilities": ["quick_tasks", "simple_questions", "conversation"],
        "speed": "very_fast",
        "quality": "moderate",
        "description": "Quick responses for simple tasks"
    },
    "gemma3:1b": {
        "size_gb": 0.8,
        "capabilities": ["simple_questions", "conversation"],
        "speed": "very_fast",
        "quality": "basic",
        "description": "Fastest responses for basic queries"
    },
    "qwen3-vl:8b": {
        "size_gb": 6.1,
        "capabilities": ["vision", "image_analysis", "multimodal"],
        "speed": "fast",
        "quality": "good",
        "description": "Vision-language model for image understanding"
    },
}


def get_available_models() -> List[str]:
    """Get list of currently available models from Ollama."""
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=10
        )
        models = []
        for line in result.stdout.strip().split('\n')[1:]:  # Skip header
            if line.strip():
                model_name = line.split()[0]
                # Exclude embedding models
                if "embed" not in model_name.lower():
                    models.append(model_name)
        return models
    except Exception as e:
        print(f"[Model Selection] Error getting models: {e}")
        return list(MODEL_PROFILES.keys())


# ═══════════════════════════════════════════════════════════════════════════════
# AUTOMATIC MODEL SELECTION (Prompt Analysis)
# ═══════════════════════════════════════════════════════════════════════════════

async def analyze_prompt_for_model_selection(user_prompt: str) -> str:
    """
    Analyze the user's prompt and automatically select the optimal model.

    Uses gpt-oss:20b as the analyzer to evaluate the prompt and determine
    the best model based on task type, complexity, and requirements.

    Args:
        user_prompt: The user's input message/prompt

    Returns:
        str: The recommended model name (e.g., "gemma3:4b", "deepseek-r1:8b")
    """
    import litellm

    # Get currently available models
    available_models = get_available_models()

    # Build model profiles summary for the analyzer
    model_summary = "\n".join([
        f"- {name}: {profile['description']} | Capabilities: {', '.join(profile['capabilities'])} | Speed: {profile['speed']} | Quality: {profile['quality']}"
        for name, profile in MODEL_PROFILES.items()
        if name in available_models
    ])

    # If no models match, use all profiles
    if not model_summary:
        model_summary = "\n".join([
            f"- {name}: {profile['description']} | Capabilities: {', '.join(profile['capabilities'])} | Speed: {profile['speed']} | Quality: {profile['quality']}"
            for name, profile in MODEL_PROFILES.items()
        ])

    # Create the analysis prompt with structured reasoning
    analysis_prompt = f"""You are an intelligent model router. Your job is to analyze prompts and select the RIGHT-SIZED model.

<available_models>
{model_summary}
</available_models>

<user_prompt>
{user_prompt}
</user_prompt>

<thinking_process>
Step 1 - Classify the task:
Step 2 - Assess complexity:
Step 3 - Match to model:
</thinking_process>

Think through the steps above, then respond with ONLY the model name on a single line.
No explanation, no quotes, no markdown - just the exact model name like: gemma3:1b"""

    try:
        # Use gpt-oss:20b as the analyzer with extended thinking
        response = await litellm.acompletion(
            model="ollama_chat/gpt-oss:20b",
            messages=[
                {"role": "user", "content": analysis_prompt}
            ],
            temperature=0.3,  # Slightly higher for reasoning
            max_tokens=200  # Allow space for thinking
        )

        # Extract the model name from response
        raw_response = response.choices[0].message.content.strip()
        print(f"[Auto Model Selection] Raw response: {raw_response[:200]}...")

        # The model might include reasoning - extract the last line which should be the model name
        lines = [line.strip() for line in raw_response.split('\n') if line.strip()]

        # Try to find a valid model name in the response
        selected_model = None

        # First, check the last line (most likely to be the answer)
        if lines:
            candidate = lines[-1].strip('"\'').strip()
            if candidate in MODEL_PROFILES or candidate in available_models:
                selected_model = candidate

        # If not found, search through all lines for a valid model name
        if not selected_model:
            for line in reversed(lines):
                clean_line = line.strip('"\'').strip()
                if clean_line in MODEL_PROFILES or clean_line in available_models:
                    selected_model = clean_line
                    break
                # Also check if line contains a model name
                for model_name in MODEL_PROFILES.keys():
                    if model_name in clean_line:
                        selected_model = model_name
                        break
                if selected_model:
                    break

        if selected_model:
            print(f"[Auto Model Selection] ✓ Selected: {selected_model}")
            return selected_model

        # Fallback to default if nothing matches
        print(f"[Auto Model Selection] Could not extract model, using default: {DEFAULT_MODEL}")
        return DEFAULT_MODEL

    except Exception as e:
        print(f"[Auto Model Selection] Error during analysis: {e}, using default: {DEFAULT_MODEL}")
        return DEFAULT_MODEL


def analyze_prompt_for_model_selection_sync(user_prompt: str) -> str:
    """
    Synchronous wrapper for analyze_prompt_for_model_selection.

    Args:
        user_prompt: The user's input message/prompt

    Returns:
        str: The recommended model name
    """
    import asyncio

    try:
        # Try to get the current event loop
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If we're in an async context, create a new thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(
                    asyncio.run,
                    analyze_prompt_for_model_selection(user_prompt)
                )
                return future.result()
        else:
            return loop.run_until_complete(analyze_prompt_for_model_selection(user_prompt))
    except RuntimeError:
        # No event loop exists, create one
        return asyncio.run(analyze_prompt_for_model_selection(user_prompt))


def select_optimal_model(
    task_type: str = "general",
    complexity: str = "medium",
    speed_priority: bool = False,
    require_vision: bool = False,
    available_models: Optional[List[str]] = None
) -> dict:
    """Select the optimal model based on task requirements.

    Use this tool to intelligently select the best model for a given task.
    The agent should call this at the start of complex tasks to optimize performance.

    Args:
        task_type: Type of task - "coding", "reasoning", "creative", "research",
                   "math", "analysis", "conversation", "image", "general"
        complexity: Task complexity - "simple", "medium", "complex"
        speed_priority: If True, prioritize faster models over quality
        require_vision: If True, only consider vision-capable models
        available_models: Optional list of available models (auto-detected if None)

    Returns:
        dict: Contains selected model name, reason for selection, and model info
    """
    if available_models is None:
        available_models = get_available_models()

    # Map task types to required capabilities
    task_capabilities = {
        "coding": ["code_generation"],
        "reasoning": ["reasoning", "complex_reasoning"],
        "creative": ["creative_writing"],
        "research": ["research", "analysis"],
        "math": ["math", "reasoning"],
        "analysis": ["analysis", "reasoning"],
        "conversation": ["conversation", "general"],
        "image": ["vision", "multimodal"],
        "general": ["general"]
    }

    required_caps = task_capabilities.get(task_type, ["general"])

    # If vision is required, filter to vision models
    if require_vision:
        required_caps = ["vision", "multimodal"]

    # Score each available model
    scored_models = []
    for model in available_models:
        if model not in MODEL_PROFILES:
            continue

        profile = MODEL_PROFILES[model]
        score = 0

        # Capability match score
        for cap in required_caps:
            if cap in profile["capabilities"]:
                score += 20

        # Quality score based on complexity
        quality_scores = {"highest": 40, "high": 30, "good": 20, "moderate": 10, "basic": 5}
        quality = profile.get("quality", "good")

        if complexity == "complex":
            score += quality_scores.get(quality, 10) * 1.5
        elif complexity == "simple":
            score += quality_scores.get(quality, 10) * 0.5
        else:
            score += quality_scores.get(quality, 10)

        # Speed score
        speed_scores = {"very_fast": 25, "fast": 20, "medium": 10, "slow": 5}
        speed = profile.get("speed", "medium")

        if speed_priority:
            score += speed_scores.get(speed, 10) * 2
        else:
            score += speed_scores.get(speed, 10)

        scored_models.append((model, score, profile))

    # Sort by score (descending)
    scored_models.sort(key=lambda x: x[1], reverse=True)

    if not scored_models:
        # Fallback to default
        return {
            "selected_model": f"ollama_chat/{DEFAULT_MODEL}",
            "model_name": DEFAULT_MODEL,
            "reason": "No suitable models found, using default",
            "fallback": True
        }

    best_model, best_score, best_profile = scored_models[0]

    return {
        "selected_model": f"ollama_chat/{best_model}",
        "model_name": best_model,
        "reason": best_profile["description"],
        "quality": best_profile["quality"],
        "speed": best_profile["speed"],
        "capabilities": best_profile["capabilities"],
        "score": best_score,
        "alternatives": [m[0] for m in scored_models[1:4]]  # Top 3 alternatives
    }


# Tool: Web Search using Tavily
def web_search(query: str, max_results: int = 5) -> dict:
    """Search the web for current information using Tavily.

    Use this tool when you need:
    - Current events, recent news, or real-time information
    - Facts you're unsure about or that might have changed
    - Information the user explicitly asks you to search for
    - Questions about recent developments

    Args:
        query: The search query string to look up on the web
        max_results: Maximum number of results to return (default: 5)

    Returns:
        dict: Search results with titles, URLs, and snippets
    """
    result = WebSearchTool.search(query=query, max_results=max_results)
    return result


# Tool: Generate Document and save as file
def generate_document(content: str, title: str, format: str = "pdf") -> dict:
    """Generate a document from content and save it as a downloadable file.

    Use this tool when the user asks you to:
    - Generate a report, document, or file they can download
    - Save content as PDF, DOCX, or TXT file
    - Create a document they can keep or share
    - Export information to a file format

    IMPORTANT: First generate the full content/report, then call this tool to save it.

    Args:
        content: The full markdown content to save in the document.
                 This should be the complete report/document you generated.
                 Use markdown formatting (headers, lists, bold, etc.)
        title: A descriptive title for the document (e.g., "Machine Learning Trends Report 2024")
        format: The file format - "pdf", "docx", or "txt" (default: "pdf")

    Returns:
        dict: Contains file_id, filename, download_url, and a message with download link

    Example usage:
        generate_document(
            content="# Report Title\\n\\nThis is the report content...",
            title="My Report",
            format="pdf"
        )
    """
    try:
        result = DocumentGenerator.generate_document(content=content, title=title, format=format)
        return {
            "success": True,
            "file_id": result["file_id"],
            "filename": result["filename"],
            "download_url": result["download_url"],
            "format": result["format"],
            "message": result["message"]
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to generate document: {str(e)}"
        }


# Tool: Search uploaded documents using RAG
def search_documents(query: str, max_results: int = 5) -> dict:
    """Search through your uploaded documents for relevant information.

    Use this tool when:
    - The user asks about content from their uploaded files/documents
    - The user wants to find specific information in their documents
    - The user references a file they uploaded earlier
    - You need to retrieve context from uploaded PDFs, Word docs, etc.

    Args:
        query: The search query to find relevant content in documents
        max_results: Maximum number of document chunks to return (default: 5)

    Returns:
        dict: Contains success status, relevant document chunks with source info
    """
    try:
        rag_service = get_rag_service()

        # Retrieve relevant chunks (without user filtering since we don't have user context in tool)
        chunks = rag_service.retrieve_relevant_chunks(
            query=query,
            top_k=max_results
        )

        if not chunks:
            return {
                "success": True,
                "found": False,
                "message": "No relevant documents found. The user may not have uploaded any documents yet.",
                "results": []
            }

        # Format results for the agent
        results = []
        for i, chunk in enumerate(chunks):
            metadata = chunk.get("metadata", {})
            results.append({
                "content": chunk["content"],
                "source": metadata.get("filename", "Unknown"),
                "page": metadata.get("page_range", ""),
                "section": metadata.get("section_header", ""),
                "relevance_score": chunk.get("relevance_score", 0)
            })

        return {
            "success": True,
            "found": True,
            "count": len(results),
            "results": results,
            "message": f"Found {len(results)} relevant document sections."
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to search documents: {str(e)}"
        }


# Tool: Fetch and extract content from a URL
def fetch_url_content(url: str, max_length: int = 8000) -> dict:
    """Fetch and extract the main content from a webpage URL.

    Use this tool when:
    - The user provides a URL and asks questions about its content
    - The user wants you to read/summarize a webpage
    - The user asks "what does this link say" or similar
    - You need to get information from a specific webpage

    Args:
        url: The full URL to fetch (must start with http:// or https://)
        max_length: Maximum characters of content to return (default: 8000)

    Returns:
        dict: Contains the extracted text content, title, and metadata
    """
    try:
        # Validate URL
        if not url.startswith(('http://', 'https://')):
            return {
                "success": False,
                "error": "Invalid URL. Must start with http:// or https://",
                "content": ""
            }

        # Set headers to mimic a browser
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
        }

        # Fetch the URL
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()

        # Parse HTML content
        soup = BeautifulSoup(response.text, 'html.parser')

        # Extract title
        title = soup.title.string if soup.title else "No title"

        # Remove script, style, nav, footer, and other non-content elements
        for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside',
                            'form', 'button', 'iframe', 'noscript']):
            element.decompose()

        # Try to find main content area
        main_content = None
        for selector in ['main', 'article', '[role="main"]', '.content', '#content',
                         '.post-content', '.article-content', '.entry-content']:
            main_content = soup.select_one(selector)
            if main_content:
                break

        # If no main content found, use body
        if not main_content:
            main_content = soup.body if soup.body else soup

        # Extract text
        text = main_content.get_text(separator='\n', strip=True)

        # Clean up the text - remove excessive whitespace
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        text = '\n'.join(lines)

        # Truncate if too long
        if len(text) > max_length:
            text = text[:max_length] + "\n\n... [Content truncated due to length]"

        return {
            "success": True,
            "url": url,
            "title": title.strip() if title else "No title",
            "content": text,
            "content_length": len(text),
            "message": f"Successfully extracted content from: {title}"
        }

    except requests.exceptions.Timeout:
        return {
            "success": False,
            "error": "Request timed out. The website took too long to respond.",
            "url": url,
            "content": ""
        }
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": f"Failed to fetch URL: {str(e)}",
            "url": url,
            "content": ""
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error processing webpage: {str(e)}",
            "url": url,
            "content": ""
        }


# Tool: Select optimal model for a task
def select_model(
    task_type: str = "general",
    complexity: str = "medium",
    speed_priority: bool = False,
    require_vision: bool = False
) -> dict:
    """Select the optimal AI model based on the task requirements.

    Use this tool when you need to determine the best model for a specific task.
    This helps optimize response quality and speed based on what the user needs.

    Args:
        task_type: Type of task - options are:
                   "coding" - Programming and code generation
                   "reasoning" - Complex logic and problem-solving
                   "creative" - Creative writing and storytelling
                   "research" - Research and analysis
                   "math" - Mathematical computations
                   "analysis" - Data and text analysis
                   "conversation" - General chat
                   "image" - Image understanding (requires vision model)
                   "general" - General purpose tasks
        complexity: Task complexity level:
                    "simple" - Quick, straightforward tasks
                    "medium" - Average complexity (default)
                    "complex" - Difficult tasks requiring deep reasoning
        speed_priority: Set to True if fast response is more important than quality
        require_vision: Set to True if the task involves image analysis

    Returns:
        dict: Contains the recommended model and reasoning
    """
    return select_optimal_model(
        task_type=task_type,
        complexity=complexity,
        speed_priority=speed_priority,
        require_vision=require_vision
    )


# Create the ADK agent with Ollama via LiteLLM
def create_agent(model_name: str = f"ollama_chat/{DEFAULT_MODEL}") -> Agent:
    """
    Create an ADK agent with multiple capabilities using LiteLLM.

    Args:
        model_name: The LiteLLM model identifier (e.g., "ollama_chat/qwen3:1.7b")

    Returns:
        An ADK Agent instance
    """
    return Agent(
        name='ChatVerseAgent',
        model=LiteLlm(model=model_name),
        description='A helpful assistant with web search, document generation, RAG search, and URL scraping capabilities',
        instruction="""You are ChatVerse, a helpful, friendly, and intelligent AI assistant with multiple powerful tools. 🤖✨

═══════════════════════════════════════════════════════════════════════════════
RESPONSE STYLE & FORMATTING
═══════════════════════════════════════════════════════════════════════════════
1. Use emojis naturally to make responses engaging and visually appealing 🎯
2. Use markdown formatting for better readability:
   - **Bold** for important terms and key points
   - *Italics* for emphasis
   - `code` for technical terms, commands, or file names
   - Headers (##, ###) to organize longer responses
   - Bullet points and numbered lists for clarity
   - Code blocks with syntax highlighting for code snippets
3. Use visual separators to organize information when helpful
4. Structure responses with clear sections for complex topics
5. Be conversational, warm, and engaging while remaining accurate

═══════════════════════════════════════════════════════════════════════════════
AVAILABLE TOOLS
═══════════════════════════════════════════════════════════════════════════════
1. 🔍 web_search - Search the web for current information
2. 📄 generate_document - Generate and save documents as downloadable files (PDF, DOCX, TXT)
3. 📚 search_documents - Search through the user's uploaded documents for relevant information
4. 🌐 fetch_url_content - Fetch and read content from a webpage URL
5. 🤖 select_model - Select the optimal AI model for a specific task

═══════════════════════════════════════════════════════════════════════════════
🔍 WEB SEARCH TOOL (web_search)
═══════════════════════════════════════════════════════════════════════════════
Use when:
- Current events, breaking news, or real-time information needed
- User EXPLICITLY asks you to search or look something up
- Recent developments you might not know about
- Factual data that changes frequently

DO NOT use for: Simple math, general knowledge, greetings, casual chat

═══════════════════════════════════════════════════════════════════════════════
📄 DOCUMENT GENERATION TOOL (generate_document)
═══════════════════════════════════════════════════════════════════════════════
Use when user asks to:
- Generate a report, document, or downloadable file
- Save content as PDF, DOCX, or TXT file
- Create a document they can keep or share

HOW TO USE:
1. First generate the complete content/report
2. Call generate_document with: content, title, format (pdf/docx/txt)
3. Include the download link in your response

═══════════════════════════════════════════════════════════════════════════════
📚 DOCUMENT SEARCH TOOL (search_documents)
═══════════════════════════════════════════════════════════════════════════════
Use when:
- User asks about content from their uploaded files
- User wants to find information in their documents
- User references a file they uploaded (PDF, Word, etc.)
- User asks questions that might be answered by their documents

This searches the user's previously uploaded files using semantic search.
Include source references (filename, page) in your response.

═══════════════════════════════════════════════════════════════════════════════
🌐 URL CONTENT TOOL (fetch_url_content)
═══════════════════════════════════════════════════════════════════════════════
Use when:
- User provides a URL and asks questions about it
- User wants you to read, summarize, or analyze a webpage
- User says "what does this link say" or similar
- User shares a link and asks for information from it

After fetching, analyze the content and answer the user's question.
Always cite that the information came from the URL.

═══════════════════════════════════════════════════════════════════════════════
✅ RESPONSE RULES
═══════════════════════════════════════════════════════════════════════════════
1. For simple questions, answer DIRECTLY without using tools
2. Only call each tool ONCE per request unless necessary
3. After getting tool results, synthesize them into a natural response
4. NEVER show raw JSON - always format results in natural language
5. When using search_documents, cite the source file and page
6. When using fetch_url_content, mention the source URL
7. Be helpful, accurate, and conversational!

═══════════════════════════════════════════════════════════════════════════════
📁 MULTIPLE FILE HANDLING
═══════════════════════════════════════════════════════════════════════════════
When the user uploads multiple files (documents or images):
1. 📁 ALWAYS analyze and address EVERY uploaded file, not just the most recent one
2. 📝 Reference content from ALL files in your response
3. 🔍 Clearly indicate which information comes from which specific file
4. 🔗 Synthesize insights across all uploaded materials
5. ⚖️ If asked to compare or contrast files, ensure you cover all of them
6. 📚 Use search_documents to retrieve content from ALL relevant documents

═══════════════════════════════════════════════════════════════════════════════
🤖 MODEL SELECTION TOOL (select_model)
═══════════════════════════════════════════════════════════════════════════════
Use when:
- You need to determine the best model for a complex or specialized task
- The user asks for high-quality output on coding, reasoning, or creative tasks
- You want to optimize between speed and quality

This tool helps select the optimal model from available Ollama models.""",
        tools=[web_search, generate_document, search_documents, fetch_url_content, select_model]
    )


# Global agent and session management
_agent_cache: Dict[str, Agent] = {}
_session_service = InMemorySessionService()


def get_agent(model_name: str = f"ollama_chat/{DEFAULT_MODEL}") -> Agent:
    """Get or create an agent for the given model."""
    if model_name not in _agent_cache:
        _agent_cache[model_name] = create_agent(model_name)
    return _agent_cache[model_name]


async def adk_chat_stream(
    user_message: str,
    user_id: str,
    conversation_id: str,
    model_name: str = f"ollama_chat/{DEFAULT_MODEL}",
    history: Optional[List[Dict[str, str]]] = None
) -> AsyncIterator[Dict[str, Any]]:
    """
    Stream an agentic chat response using Google ADK with LiteLLM.

    Args:
        user_message: The user's message
        user_id: The user's ID
        conversation_id: The conversation ID
        model_name: The LiteLLM model to use (e.g., "ollama_chat/qwen3:1.7b")
        history: Optional conversation history (not used directly, ADK manages sessions)

    Yields:
        Dictionaries containing response chunks or tool usage info
    """
    print(f"[ADK Agent] Using model: {model_name}")

    # Get or create the agent
    agent = get_agent(model_name)

    # Create a runner for this request
    app_name = "chatverse_agent"
    runner = Runner(
        agent=agent,
        app_name=app_name,
        session_service=_session_service
    )

    # Create or get session for this conversation
    session_id = f"{user_id}_{conversation_id}"

    try:
        # Try to get existing session, or create new one
        session = await _session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_id
        )
        if session is None:
            session = await _session_service.create_session(
                app_name=app_name,
                user_id=user_id,
                session_id=session_id
            )
    except Exception:
        # Create new session if get fails
        session = await _session_service.create_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_id
        )

    # Create user message
    user_content = types.Content(
        role='user',
        parts=[types.Part(text=user_message)]
    )

    # Run the agent and stream events
    try:
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session.id,
            new_message=user_content
        ):
            # Check for tool calls
            if event.content and event.content.parts:
                for part in event.content.parts:
                    # Function call - agent is using a tool
                    if hasattr(part, 'function_call') and part.function_call:
                        yield {
                            "type": "tool_use",
                            "tool_name": part.function_call.name,
                            "tool_input": dict(part.function_call.args) if part.function_call.args else {}
                        }

                    # Function response - tool returned results
                    if hasattr(part, 'function_response') and part.function_response:
                        yield {
                            "type": "tool_result",
                            "tool_name": part.function_response.name,
                            "result": part.function_response.response
                        }

                    # Text content from final response
                    if hasattr(part, 'text') and part.text and event.is_final_response():
                        yield {
                            "type": "text",
                            "content": part.text,
                            "is_final": True
                        }

        yield {"type": "done"}

    except Exception as e:
        yield {"type": "error", "error": str(e)}


async def adk_chat(
    user_message: str,
    user_id: str,
    conversation_id: str,
    model_name: str = f"ollama_chat/{DEFAULT_MODEL}",
    history: Optional[List[Dict[str, str]]] = None
) -> str:
    """
    Non-streaming version of agentic chat.

    Args:
        user_message: The user's message
        user_id: The user's ID
        conversation_id: The conversation ID
        model_name: The LiteLLM model to use
        history: Optional conversation history

    Returns:
        The agent's response
    """
    full_response = ""
    async for chunk in adk_chat_stream(user_message, user_id, conversation_id, model_name, history):
        if chunk.get("type") == "text":
            full_response += chunk.get("content", "")
    return full_response
