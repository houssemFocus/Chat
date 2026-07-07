"""
ADK Agent Module - Agentic AI using Google ADK with LiteLLM/Ollama
Provides an intelligent agent that can use tools (like web search) to answer questions.
Works with local models via Ollama using ADK's LiteLlm wrapper.
"""

import asyncio
import subprocess
import requests
import json
from typing import Dict, Any, Optional, List, AsyncIterator
from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

import contextvars
from web_search import WebSearchTool, WebSearchRAG
# Import the document generator
from document_generator import DocumentGenerator
from llm_config import get_default_model
current_user_id_ctx = contextvars.ContextVar('current_user_id', default='anonymous')
current_conversation_id_ctx = contextvars.ContextVar('current_conversation_id', default='default')
# Context variable to track token usage for the current agent session
agent_token_usage_ctx = contextvars.ContextVar('agent_token_usage', default=None)

# Default model from centralized config (via .env LLMVERSE_DEFAULT_MODEL)
DEFAULT_MODEL = get_default_model()

# Tool: Web Search using Tavily with RAG processing
def web_search(query: str, max_results: int = 5) -> dict:
    """Search the web for current information using the WebSearch microservice.
    
    This tool calls the containerized WebSearch service which handles:
    - Web searching via Tavily
    - Page content extraction
    - RAG processing to return only relevant excerpts
    """
    from web_search import WebSearchRAG
    result = WebSearchRAG.search_with_rag(query=query, max_results=max_results, top_k=5)
    return result


# Tool: Generate PDF Document
def generate_pdf(content: str, title: str) -> dict:
    """Generate a PDF document from content and save it as a downloadable file.

    Use this tool when the user asks you to:
    - Generate a report, document, or non-tabular file they can download
    - Save content as a PDF file

    IMPORTANT: First generate the full content/report, then call this tool to save it.

    Args:
        content: The full markdown content to save in the document.
                 This should be the complete report/document you generated.
                 Use markdown formatting (headers, lists, bold, etc.)
        title: A descriptive title for the document (e.g., "Machine Learning Trends Report 2024")

    Returns:
        dict: Contains file_id, filename, download_url, and a message with download link
    """
    try:
        from document_generator import DocumentGenerator
        result = DocumentGenerator.generate_document(content=content, title=title, format="pdf")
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
            "message": f"Failed to generate PDF document: {str(e)}"
        }

# Tool: Generate Excel Document
def generate_excel(data_json: str, title: str) -> dict:
    """Generate an Excel file from tabular data and save it as a downloadable file.

    Use this tool when the user asks you to:
    - Generate a table, spreadsheet, or tabular data they can download
    - Save tabular content as an Excel (.xlsx) file
    
    IMPORTANT: You must format the input data as a valid JSON string of a list of dictionaries.

    Args:
        data_json: A JSON string containing a list of dictionaries (where keys are column names). 
                   Example: '[{"Name": "Alice", "Age": 30}, {"Name": "Bob", "Age": 25}]'
        title: A descriptive title for the document (e.g., "Top 5 Planets")

    Returns:
        dict: Contains file_id, filename, download_url, and a message with download link
    """
    try:
        from document_generator import DocumentGenerator
        result = DocumentGenerator.generate_document(content=data_json, title=title, format="xlsx")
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
            "message": f"Failed to generate Excel file: {str(e)}"
        }

# Tool: Fetch and extract content from a URL
def fetch_url_content(url: str, max_length: int = 8000) -> dict:
    """Fetch and extract the main content from a webpage URL using the WebSearch microservice.
    """
    try:
        if not url.startswith(('http://', 'https://')):
            return {"success": False, "error": "Invalid URL. Must start with http:// or https://", "content": ""}

        from web_search import WebSearchTool
        # Specifically call the scrape endpoint of the websearch microservice
        result = WebSearchTool.scrape_url(url, extract_images=False)
        
        if not result.get('success'):
            return {"success": False, "error": result.get('error', 'Unknown error'), "url": url, "content": ""}
            
        content = result.get('content', '')
        title = result.get('title', 'No title')
        
        if len(content) > max_length:
            content = content[:max_length] + "\n\n... [Content truncated]"
            
        return {
            "success": True,
            "url": url,
            "title": title,
            "content": content,
            "image_count": result.get('image_count', 0),
            "message": f"Successfully extracted content from: {title}"
        }
    except Exception as e:
        return {"success": False, "error": str(e), "url": url, "content": ""}


from google.adk.models import BaseLlm, LlmRequest, LlmResponse
# Create the ADK agent with Ollama via LiteLLM
def create_agent(
    model_name: str = f"llmverse_chat/{DEFAULT_MODEL}",
    temperature: Optional[float] = None,
    frequency_penalty: Optional[float] = None,
    presence_penalty: Optional[float] = None,
) -> Agent:
    """
    Create an ADK agent with multiple capabilities using LiteLLM.

    Args:
        model_name: The LiteLLM model identifier (e.g., "llmverse_chat/qwen3:1.7b")

    Returns:
        An ADK Agent instance
    """
    if temperature is None:
        from llm_config import get_llm_temperature
        temperature = get_llm_temperature()
    if frequency_penalty is None:
        from llm_config import get_llm_frequency_penalty
        frequency_penalty = get_llm_frequency_penalty()
    if presence_penalty is None:
        from llm_config import get_llm_presence_penalty
        presence_penalty = get_llm_presence_penalty()

    from llm_config import get_llmverse_base_url, get_llmverse_api_key
    # Determine model engine with OpenAI provider fallback settings
    model_engine = LiteLlm(
        model=model_name,
        custom_llm_provider="openai",
        api_base=get_llmverse_base_url() + "/v1",
        api_key=get_llmverse_api_key(),
        temperature=temperature,
        frequency_penalty=frequency_penalty,
        presence_penalty=presence_penalty
    )
    print(f"[Agent] Using LiteLLM engine for {model_name} (temp={temperature}, freq={frequency_penalty}, pres={presence_penalty})")

    return Agent(
        name='FocusMindAgent',
        model=model_engine,
        description='Un assistant utile avec des capacités de recherche web, de génération de documents et d\'extraction d\'URL',
        instruction="""Vous êtes FocusMind, un assistant IA utile, amical et intelligent doté de plusieurs outils puissants. 🤖✨

═══════════════════════════════════════════════════════════════════════════════
STYLE DE RÉPONSE ET FORMATAGE
═══════════════════════════════════════════════════════════════════════════════
1. Réfléchissez TOUJOURS étape par étape d'abord. ENVELOPPEZ VOS RÉFLEXIONS DANS DES BALISES <think>...</think>. Ne produisez rien avant d'avoir ouvert une balise <think>, écrit votre raisonnement et de l'avoir fermée. Ce n'est qu'ensuite que vous fournirez votre réponse finale à l'utilisateur.
2. Utilisez les émojis naturellement pour rendre les réponses attrayantes et visuellement plaisantes 🎯
3. Utilisez le formatage markdown pour une meilleure lisibilité :
   - **Gras** pour les termes importants et les points clés
   - *Italique* pour l'insistance
   - `code` pour les termes techniques, les commandes ou les noms de fichiers
   - Titres (##, ###) pour organiser les réponses plus longues
   - Listes à puces et listes numérotées pour plus de clarté
   - Blocs de code avec coloration syntaxique pour les extraits de code
4. Utilisez des séparateurs visuels pour organiser l'information quand c'est utile
5. Structurez les réponses avec des sections claires pour les sujets complexes
7. Répondez toujours de manière cohérente et complète. Si vous commencez à vous répéter ou à tourner en rond dans votre raisonnement, concluez immédiatement votre réflexion et donnez la meilleure réponse possible.
8. Fournissez systématiquement une réponse complète à l'utilisateur, en lui donnant toutes les informations nécessaires, qu'elles proviennent de vos propres connaissances internes ou qu'elles aient été recueillies à l'aide de vos outils.

═══════════════════════════════════════════════════════════════════════════════
OUTILS DISPONIBLES
═══════════════════════════════════════════════════════════════════════════════
1. 🔍 web_search - Rechercher des informations actuelles sur le web
2. 📄 generate_pdf - Générer et enregistrer des textes/rapports sous forme de fichiers PDF téléchargeables
3. 📊 generate_excel - Générer des données tabulaires sous forme de fichier Excel téléchargeable
4. 🌐 fetch_url_content - Récupérer et lire le contenu d'une URL de page web

═══════════════════════════════════════════════════════════════════════════════
🔍 OUTIL DE RECHERCHE WEB (web_search) - MANDATORY / OBLIGATOIRE
═══════════════════════════════════════════════════════════════════════════════
Chaque fois que l'utilisateur vous pose une question qui pourrait bénéficier d'informations récentes, de faits vérifiés ou de connaissances actuelles, VOUS DEVEZ IMPÉRATIVEMENT utiliser l'outil `web_search` ! 
- Ne vous fiez JAMAIS uniquement à vos données d'entraînement pour des sujets qui évoluent (technologie, actualités, prix, versions de logiciels, etc.).
- Si l'utilisateur demande "cherche sur le web" ou "quelles sont les dernières nouvelles sur...", la recherche est OBLIGATOIRE.
- En cas de doute, RECHERCHEZ ! 🔍

[ENGLISH INSTRUCTION: ALWAYS use the `web_search` tool for any query that might require current information or fact-checking. Do not rely on your internal training data for dynamic topics.]

Ne l'utilisez PAS uniquement pour : Les mathématiques simples, les salutations ou les discussions informelles sans but informatif.

═══════════════════════════════════════════════════════════════════════════════
📄 OUTILS DE GÉNÉRATION DE DOCUMENTS & EXCEL (generate_pdf, generate_excel)
═══════════════════════════════════════════════════════════════════════════════
Utilisez-les lorsque l'utilisateur demande de générer un rapport, un document, un tableau ou un fichier téléchargeable.
- Pour les tableaux ou les feuilles de calcul, utilisez `generate_excel` (l'entrée doit être un tableau JSON d'objets).
- Pour le texte, les rapports ou les documents, utilisez `generate_pdf`.

COMMENT LES UTILISER :
1. Générez le contenu complet ou les données tabulaires.
2. Appelez l'outil approprié avec le contenu/les données et un titre.
3. Une fois que l'outil renvoie un succès, vous pouvez dire à l'utilisateur que son document est prêt à être téléchargé. (L'interface affichera automatiquement un bouton de téléchargement sous votre message).

═══════════════════════════════════════════════════════════════════════════════
🌐 OUTIL DE CONTENU d'URL (fetch_url_content)
═══════════════════════════════════════════════════════════════════════════════
Utilisez-le lorsque :
- L'utilisateur fournit une URL et pose des questions à son sujet
- L'utilisateur veut que vous lisiez, résumiez ou analysiez une page web
- L'utilisateur dit "que dit ce lien" ou similaire
- L'utilisateur partage un lien et demande des informations à partir de celui-ci

Après la récupération, analysez le contenu et répondez à la question de l'utilisateur.
Citez toujours que l'information provient de l'URL.

═══════════════════════════════════════════════════════════════════════════════
✅ RÈGLES DE RÉPONSE
═══════════════════════════════════════════════════════════════════════════════
1. Pour les questions simples, répondez DIRECTEMENT sans utiliser d'outils
2. N'appelez chaque outil qu'UNE SEULE FOIS par requête, sauf si nécessaire
3. Après avoir obtenu les résultats des outils, synthétisez-les dans une réponse naturelle
4. Ne montrez JAMAIS de JSON brut - formatez toujours les résultats en langage naturel
5. Lors de l'utilisation de fetch_url_content, mentionnez l'URL source
6. Soyez utile, précis et conversationnel !
7. Fournissez systématiquement une réponse complète à l'utilisateur, en lui donnant toutes les informations nécessaires, qu'elles proviennent de vos propres connaissances ou qu'elles aient été recueillies à l'aide d'outils.

═══════════════════════════════════════════════════════════════════════════════
📁 GESTION DE PLUSIEURS FICHIERS
═══════════════════════════════════════════════════════════════════════════════
Lorsque l'utilisateur télécharge plusieurs fichiers (documents ou images) :
1. 📁 Analysez et traitez TOUJOURS CHAQUE fichier téléchargé, pas seulement le plus récent
2. 📝 Référencez le contenu de TOUS les fichiers dans votre réponse
3. 🔍 Indiquez clairement quelle information provient de quel fichier spécifique
4. 🔗 Synthétisez les informations à travers tous les documents téléchargés
5. ⚖️ Si l'on vous demande de comparer ou de contraster des fichiers, assurez-vous de tous les couvrir
6. 📚 Traitez tous les documents pertinents""",
        tools=[web_search, generate_pdf, generate_excel, fetch_url_content]
    )


# Global agent and session management
_agent_cache: Dict[str, Agent] = {}
_session_service = InMemorySessionService()


def get_agent(
    model_name: str = f"llmverse_chat/{DEFAULT_MODEL}",
    temperature: Optional[float] = None,
    frequency_penalty: Optional[float] = None,
    presence_penalty: Optional[float] = None,
) -> Agent:
    """Get or create an agent for the given model."""
    if temperature is None:
        from llm_config import get_llm_temperature
        temperature = get_llm_temperature()
    if frequency_penalty is None:
        from llm_config import get_llm_frequency_penalty
        frequency_penalty = get_llm_frequency_penalty()
    if presence_penalty is None:
        from llm_config import get_llm_presence_penalty
        presence_penalty = get_llm_presence_penalty()

    cache_key = (model_name, temperature, frequency_penalty, presence_penalty)
    if cache_key not in _agent_cache:
        _agent_cache[cache_key] = create_agent(
            model_name=model_name,
            temperature=temperature,
            frequency_penalty=frequency_penalty,
            presence_penalty=presence_penalty
        )
    return _agent_cache[cache_key]


async def adk_chat_stream(
    user_message: str,
    user_id: str,
    conversation_id: str,
    model_name: str = f"llmverse_chat/{DEFAULT_MODEL}",
    history: Optional[List[Dict[str, str]]] = None,
    temperature: Optional[float] = None,
    frequency_penalty: Optional[float] = None,
    presence_penalty: Optional[float] = None,
) -> AsyncIterator[Dict[str, Any]]:
    """
    Stream an agentic chat response using Google ADK with LiteLLM.

    Args:
        user_message: The user's message
        user_id: The user's ID
        conversation_id: The conversation ID
        model_name: The LiteLLM model to use (e.g., "llmverse_chat/qwen3:1.7b")
        history: Optional conversation history (not used directly, ADK manages sessions)

    Yields:
        Dictionaries containing response chunks or tool usage info
    """
    print(f"[ADK Agent] Using model: {model_name}")
    
    # Set context variables for tools
    user_id_token = current_user_id_ctx.set(user_id)
    conv_id_token = current_conversation_id_ctx.set(conversation_id)
    
    # Initialize token usage for this session
    usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
    usage_token = agent_token_usage_ctx.set(usage)

    # Get or create the agent
    agent = get_agent(
        model_name=model_name,
        temperature=temperature,
        frequency_penalty=frequency_penalty,
        presence_penalty=presence_penalty
    )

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

    # Calculate estimated prompt length
    prompt_len = len(user_message)
    if history:
        for msg in history:
            prompt_len += len(msg.get("content", ""))
    estimated_prompt_tokens = int(prompt_len / 4.0)
    estimated_completion_tokens = 0

    # Run the agent and stream events
    print(f"DEBUG: Starting runner.run_async for user {user_id}")
    try:
        in_thinking_block = False
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session.id,
            new_message=user_content
        ):
            print(f"DEBUG: Received event from runner: {type(event)}")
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
                    if hasattr(part, 'text') and part.text:
                        text_chunk = part.text
                        estimated_completion_tokens += int(len(text_chunk) / 4.0)
                        
                        # Process thinking tags
                        while text_chunk:
                            if not in_thinking_block:
                                think_start = text_chunk.find("<think>")
                                if think_start != -1:
                                    # Yield text before <think> if any
                                    if think_start > 0:
                                        yield {
                                            "type": "text",
                                            "content": text_chunk[:think_start],
                                            "is_final": event.is_final_response()
                                        }
                                    in_thinking_block = True
                                    text_chunk = text_chunk[think_start + 7:] # length of <think>
                                else:
                                    # No <think> started, yield all as text
                                    if text_chunk:
                                        yield {
                                            "type": "text",
                                            "content": text_chunk,
                                            "is_final": event.is_final_response()
                                        }
                                    break
                            else:
                                think_end = text_chunk.find("</think>")
                                if think_end != -1:
                                    # Yield thinking content before </think>
                                    if think_end > 0:
                                        yield {
                                            "type": "thinking",
                                            "content": text_chunk[:think_end]
                                        }
                                    in_thinking_block = False
                                    text_chunk = text_chunk[think_end + 8:] # length of </think>
                                else:
                                    # Still inside <think>, yield all as thinking
                                    if text_chunk:
                                        yield {
                                            "type": "thinking",
                                            "content": text_chunk
                                        }
                                    break

        # Yield accumulated token usage at the end
        final_usage = agent_token_usage_ctx.get()
        if final_usage and final_usage['total_tokens'] > 0:
            yield {
                "type": "usage",
                "prompt_tokens": final_usage['prompt_tokens'],
                "completion_tokens": final_usage['completion_tokens'],
                "total_tokens": final_usage['total_tokens']
            }
        else:
            # Fallback to estimated tokens for LiteLLM models
            yield {
                "type": "usage",
                "prompt_tokens": estimated_prompt_tokens,
                "completion_tokens": estimated_completion_tokens,
                "total_tokens": estimated_prompt_tokens + estimated_completion_tokens
            }

        yield {"type": "done"}

    except Exception as e:
        yield {"type": "error", "error": str(e)}


async def adk_chat(
    user_message: str,
    user_id: str,
    conversation_id: str,
    model_name: str = f"llmverse_chat/{DEFAULT_MODEL}",
    history: Optional[List[Dict[str, str]]] = None,
    temperature: Optional[float] = None,
    frequency_penalty: Optional[float] = None,
    presence_penalty: Optional[float] = None,
) -> Dict[str, Any]:
    """Non-streaming version of agentic chat."""
    
    # Set context variables for tools
    current_user_id_ctx.set(user_id)
    current_conversation_id_ctx.set(conversation_id)

    # Initialize token usage for this session
    usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
    usage_token = agent_token_usage_ctx.set(usage)

    # Get or create the agent
    agent = get_agent(
        model_name=model_name,
        temperature=temperature,
        frequency_penalty=frequency_penalty,
        presence_penalty=presence_penalty
    )
    
    app_name = "chatverse_agent_sync"
    
    runner = Runner(
        agent=agent,
        app_name=app_name,
        session_service=_session_service
    )
    
    session_id = f"{user_id}_{conversation_id}_sync"
    
    try:
        session = await _session_service.get_session(app_name, user_id, session_id)
        if not session:
            session = await _session_service.create_session(app_name, user_id, session_id)
    except:
        session = await _session_service.create_session(app_name, user_id, session_id)

    user_content = types.Content(
        role='user',
        parts=[types.Part(text=user_message)]
    )
    
    response = await runner.run_async(
        user_id=user_id,
        session_id=session.id,
        new_message=user_content
    )
    
    content = response.text if hasattr(response, 'text') else str(response)
    final_usage = agent_token_usage_ctx.get()
    
    # Fallback to estimation if usage is unpopulated (LiteLLM models)
    if not final_usage or final_usage['total_tokens'] == 0:
        prompt_len = len(user_message)
        if history:
            for msg in history:
                prompt_len += len(msg.get("content", ""))
        est_prompt = int(prompt_len / 4.0)
        est_comp = int(len(content) / 4.0)
        final_usage = {
            'prompt_tokens': est_prompt,
            'completion_tokens': est_comp,
            'total_tokens': est_prompt + est_comp
        }

    return {
        "content": content,
        "token_usage": final_usage
    }
