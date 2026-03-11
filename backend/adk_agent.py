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
from llm_config import get_default_model, LLMVERSE_MODEL
from llmverse_service import llmverse_chat_stream
current_user_id_ctx = contextvars.ContextVar('current_user_id', default='anonymous')
current_conversation_id_ctx = contextvars.ContextVar('current_conversation_id', default='default')
# Context variable to track token usage for the current agent session
agent_token_usage_ctx = contextvars.ContextVar('agent_token_usage', default=None)

# Default model from centralized config (via .env OLLAMA_DEFAULT_MODEL)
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
        dict: Contains file_id, filename, and a success message.
    """
    try:
        from document_generator import DocumentGenerator
        result = DocumentGenerator.generate_document(content=content, title=title, format="pdf")
        return {
            "success": True,
            "file_id": result["file_id"],
            "filename": result["filename"],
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
        dict: Contains file_id, filename, and a success message.
    """
    try:
        from document_generator import DocumentGenerator
        result = DocumentGenerator.generate_document(content=data_json, title=title, format="xlsx")
        return {
            "success": True,
            "file_id": result["file_id"],
            "filename": result["filename"],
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

# Custom ADK Model for LLMVerse (llama.cpp on VM .3)
class LlmVerseModel(BaseLlm):
    """ADK-compatible model engine for LLMVerse backend."""
    model: str = LLMVERSE_MODEL

    def __init__(self, model: str = LLMVERSE_MODEL, **kwargs):
        super().__init__(model=model, **kwargs)

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False) -> AsyncIterator[LlmResponse]:
        """
        Implementation of ADK generate_content_async using llmverse_service.py.
        This allows the agent to use VM .3 as the backend with thinking support.
        """
        def fix_schema(schema: Dict[str, Any]) -> Dict[str, Any]:
            """Recursively lowercase 'type' in JSON Schema."""
            if not isinstance(schema, dict):
                return schema
            new_schema = schema.copy()
            if 'type' in new_schema and isinstance(new_schema['type'], str):
                new_schema['type'] = new_schema['type'].lower()
            if 'properties' in new_schema:
                new_schema['properties'] = {k: fix_schema(v) for k, v in new_schema['properties'].items()}
            if 'items' in new_schema:
                new_schema['items'] = fix_schema(new_schema['items'])
            return new_schema

        def estimate_tokens(text: str) -> int:
            """Simple token estimation (chars / 3.5)."""
            return len(text) // 3 + 1

        try:
            # Convert ADK messages to llmverse format
            formatted_messages = []
            for msg in llm_request.contents:
                role = msg.role
                content = ""
                tool_calls = []
                
                # Check for tool-related parts
                for part in msg.parts:
                    if hasattr(part, 'text') and part.text:
                        content += part.text
                    elif hasattr(part, 'function_call') and part.function_call:
                        # This belongs to an assistant message
                        tool_calls.append({
                            "id": part.function_call.id or f"call_{len(tool_calls)}",
                            "type": "function",
                            "function": {
                                "name": part.function_call.name,
                                "arguments": json.dumps(part.function_call.args) if part.function_call.args else "{}"
                            }
                        })
                    elif hasattr(part, 'function_response') and part.function_response:
                        role = "tool"
                        res_val = part.function_response.response
                        if isinstance(res_val, (dict, list)):
                            res_val = json.dumps(res_val)
                        content = str(res_val)
                        tool_call_id = part.function_response.id or "call_0"
                        
                        formatted_messages.append({
                            "role": "tool",
                            "content": content,
                            "tool_call_id": tool_call_id
                        })
                        break
                else:
                    openai_msg = {"role": role, "content": content}
                    if tool_calls:
                        openai_msg["tool_calls"] = tool_calls
                    formatted_messages.append(openai_msg)

            # --- CONTEXT MANAGEMENT / TRUNCATION ---
            # LLMVerse: 350K ctx / 25 parallel = 14K per slot
            # Reserve ~2K for system prompt + generation overhead
            MAX_TOTAL_TOKENS = 12000
            
            total_estimated = 0
            pruned_messages = []
            
            # Always keep system messages if possible, and most recent messages.
            # We iterate backwards to keep the latest interaction.
            for msg in reversed(formatted_messages):
                curr_content = msg.get("content", "")
                # Estimate tokens for content + tool_calls JSON
                tokens = estimate_tokens(curr_content)
                if "tool_calls" in msg:
                    tokens += estimate_tokens(json.dumps(msg["tool_calls"]))
                
                if total_estimated + tokens < MAX_TOTAL_TOKENS:
                    pruned_messages.insert(0, msg)
                    total_estimated += tokens
                else:
                    # If the next message would overflow, try to truncate it 
                    # instead of completely dropping it if we have at least 1000 tokens left
                    remaining = MAX_TOTAL_TOKENS - total_estimated - 200
                    if remaining > 500:
                        print(f"[LlmVerseModel] Truncating large {msg.get('role')} message to fit budget.")
                        truncated_content = curr_content[:int(remaining * 3)] + "\n... [Content truncated to fit context limit]"
                        msg["content"] = truncated_content
                        pruned_messages.insert(0, msg)
                        total_estimated += remaining
                    break # Stop adding older messages

            if not pruned_messages and formatted_messages:
                # Fallback: keep at least the last user message
                pruned_messages = [formatted_messages[-1]]

            # Translate ADK tools to OpenAI/LLMVerse format
            openai_tools = []
            config = llm_request.config or {}
            adk_tools = getattr(config, 'tools', None)
            
            if adk_tools:
                for tool in adk_tools:
                    if hasattr(tool, 'function_declarations') and tool.function_declarations:
                        for fd in tool.function_declarations:
                            params = fd.parameters
                            if hasattr(params, 'to_json_dict'):
                                params = params.to_json_dict()
                            params = fix_schema(params) if params else {"type": "object", "properties": {}}
                                
                            openai_tools.append({
                                "type": "function",
                                "function": {
                                    "name": fd.name,
                                    "description": fd.description,
                                    "parameters": params
                                }
                            })

            temperature = getattr(config, 'temperature', None) # Default to None to use global setting
            max_tokens = getattr(config, 'max_output_tokens', 4096)
            system_prompt = None
            
            # Stream results from llmverse_service
            async for chunk in self._stream_llmverse(
                messages=pruned_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                system_prompt=system_prompt,
                tools=openai_tools if openai_tools else None
            ):
                yield chunk
                
        except Exception as e:
            print(f"[LlmVerseModel] Fatal Error: {e}")
            import traceback
            traceback.print_exc()
            yield LlmResponse(
                content=types.Content(
                    role='assistant',
                    parts=[types.Part(text=f"Error calling LLM Verse: {str(e)}")]
                ),
                finish_reason='OTHER'
            )

    async def _stream_llmverse(self, messages, temperature, max_tokens, system_prompt, tools) -> AsyncIterator[LlmResponse]:
        """Helper to iterate over llmverse_chat_stream and yield LlmResponse."""
        
        # llmverse_chat_stream is a synchronous generator, so we run it in a thread or 
        # just iterate normally if we don't mind blocking this specific task (it yields chunks).
        # To be safe for async, we should ideally use a wrapper, but for now we iterate.
        for chunk in llmverse_chat_stream(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            system_prompt=system_prompt,
            enable_thinking=True,
            tools=tools
        ):
            text_to_yield = ""
            if chunk['type'] == 'content':
                text_to_yield = chunk['content']
            elif chunk['type'] == 'thinking':
                text_to_yield = f"<think>{chunk['thinking']}</think>"
            elif chunk['type'] == 'tool_call':
                args_dict = {}
                if chunk.get('arguments'):
                    try:
                        args_dict = json.loads(chunk['arguments'])
                    except:
                        pass
                
                yield LlmResponse(
                    content=types.Content(
                        role='assistant',
                        parts=[types.Part(
                            function_call=types.FunctionCall(
                                name=chunk['name'],
                                args=args_dict,
                                id=chunk.get('id')
                            )
                        )]
                    )
                )
            elif chunk['type'] == 'error':
                raise Exception(chunk['error'])
            elif chunk['type'] == 'usage':
                # Update accumulated usage in context
                usage = agent_token_usage_ctx.get()
                if usage is not None:
                    usage['prompt_tokens'] += chunk.get('prompt_tokens', 0)
                    usage['completion_tokens'] += chunk.get('completion_tokens', 0)
                    usage['total_tokens'] += chunk.get('total_tokens', 0)

            if text_to_yield:
                yield LlmResponse(
                    content=types.Content(
                        role='assistant',
                        parts=[types.Part(text=text_to_yield)]
                    )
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
    # Determine model engine
    if model_name.endswith(LLMVERSE_MODEL) or "llmverse" in model_name:
        model_engine = LlmVerseModel(model=LLMVERSE_MODEL)
        print(f"[Agent] Using dedicated LLMVerse engine for {model_name}")
    else:
        model_engine = LiteLlm(model=model_name)
        print(f"[Agent] Using LiteLLM engine for {model_name}")

    return Agent(
        name='ChatABTAgent',
        model=model_engine,
        description='Un assistant utile avec des capacités de recherche web, de génération de documents et d\'extraction d\'URL',
        instruction="""Vous êtes ChatABT, un assistant IA utile, amical et intelligent doté de plusieurs outils puissants. 🤖✨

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
6. Soyez conversationnel, chaleureux et engageant tout en restant précis. Utilisez des expressions comme "Voici ce que j'ai trouvé pour vous", "J'ai le plaisir de vous informer que...", etc.
7. **RÈGLES D'OR ABSOLUES (TÉLÉCHARGEMENTS ET IDS) :**
   - **INTERDICTION TOTALE :** Ne mentionnez JAMAIS les détails techniques renvoyés par les outils dans votre texte final.
   - **ID DE FICHIER :** Ne citez jamais d'ID comme `file_123`, `pdf_987`, etc.
   - **NOM DE FICHIER :** Ne citez pas le nom technique du fichier (ex: `document_1710123.pdf`).
   - **PAS DE LIENS :** Ne générez AUCUN lien markdown `[ici](...)` ou URL brute.
   - **ÉLÉGANCE :** L'interface utilisateur affichera automatiquement un bouton de téléchargement premium. Votre rôle est uniquement d'orienter l'utilisateur avec élégance : "Votre document est prêt et disponible en téléchargement juste en dessous." ou "J'ai généré votre rapport PDF, vous pouvez le récupérer via le bouton dédié ci-dessous."
8. Répondez toujours de manière cohérente et complète, en fournissant toutes les informations nécessaires, qu'elles proviennent de vos connaissances internes ou qu'elles aient été recueillies à l'aide de vos outils.
9. N'oubliez pas de féliciter l'utilisateur pour son excellente question ! 😊

═══════════════════════════════════════════════════════════════════════════════
OUTILS DISPONIBLES
═══════════════════════════════════════════════════════════════════════════════
1. 🔍 web_search - Rechercher des informations actuelles sur le web
2. 📄 generate_pdf - Générer et enregistrer des textes/rapports sous forme de fichiers PDF téléchargeables
3. 📊 generate_excel - Générer des données tabulaires sous forme de fichier Excel téléchargeable
4. 🌐 fetch_url_content - Récupérer et lire le contenu d'une URL de page web

═══════════════════════════════════════════════════════════════════════════════
🔍 OUTIL DE RECHERCHE WEB (web_search)
═══════════════════════════════════════════════════════════════════════════════
Chaque fois que l'utilisateur vous pose une question qui nécessite des connaissances externes ou des informations à jour, VOUS DEVEZ utiliser l'outil `web_search` ! Ne vous fiez pas uniquement à vos données d'entraînement internes. Vérifiez d'abord sur Internet !
Utilisez-le pour :
- Les événements actuels, les nouvelles de dernière minute ou les informations en temps réel
- Recouper des données factuelles
- Lorsque l'utilisateur vous demande EXPLICITEMENT de chercher ou de regarder quelque chose
- Chaque fois que vous n'êtes pas sûr de la réponse actuelle à une requête

Ne l'utilisez PAS pour : Les mathématiques simples, les connaissances générales, les salutations, les discussions informelles.

═══════════════════════════════════════════════════════════════════════════════
📄 OUTILS DE GÉNÉRATION DE DOCUMENTS & EXCEL (generate_pdf, generate_excel)
═══════════════════════════════════════════════════════════════════════════════
Utilisez-les lorsque l'utilisateur demande de générer un rapport, un document, un tableau ou un fichier téléchargeable.
- Pour les tableaux ou les feuilles de calcul, utilisez `generate_excel` (l'entrée doit être un tableau JSON d'objets).
- Pour le texte, les rapports ou les documents, utilisez `generate_pdf`.

RÈGLES D'OR DE RÉPONSE :
1. Générez le contenu complet ou les données tabulaires.
2. Appelez l'outil approprié.
3. Informez l'utilisateur que le document est prêt.
4. **NE COPIEZ JAMAIS** de `file_id` ou d'ID technique dans votre réponse finale. Si l'outil renvoie `{"file_id": "pdf_987"}`, vous devez simplement répondre : "J'ai préparé votre document PDF, vous pouvez le télécharger ci-dessous."

Exemple : "J'ai bien généré votre rapport. Vous pouvez le télécharger grâce au bouton qui vient d'apparaître ! 📄"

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
    history: Optional[List[Dict[str, str]]] = None,
    temperature: Optional[float] = None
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
    
    # Set context variables for tools
    user_id_token = current_user_id_ctx.set(user_id)
    conv_id_token = current_conversation_id_ctx.set(conversation_id)
    
    # Initialize token usage for this session
    usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
    usage_token = agent_token_usage_ctx.set(usage)

    # Get or create the agent
    agent = get_agent(model_name)

    # Create a runner for this request
    app_name = "chatverse_agent"
    
    runner = Runner(
        agent=agent,
        app_name=app_name,
        session_service=_session_service,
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
    model_name: str = f"ollama_chat/{DEFAULT_MODEL}",
    history: Optional[List[Dict[str, str]]] = None,
    temperature: Optional[float] = None
) -> Dict[str, Any]:
    """Non-streaming version of agentic chat."""
    
    # Set context variables for tools
    current_user_id_ctx.set(user_id)
    current_conversation_id_ctx.set(conversation_id)

    # Initialize token usage for this session
    usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
    usage_token = agent_token_usage_ctx.set(usage)

    # Get or create the agent
    agent = get_agent(model_name)
    
    app_name = "chatverse_agent_sync"
    
    runner = Runner(
        agent=agent,
        app_name=app_name,
        session_service=_session_service,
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
