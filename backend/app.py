# Gevent monkey patching MUST happen first, before any other imports
# This is required for true async parallel streaming
import sys
if '--production' in sys.argv or '-p' in sys.argv:
    try:
        from gevent import monkey
        monkey.patch_all()
        GEVENT_ENABLED = True
    except ImportError:
        GEVENT_ENABLED = False
else:
    GEVENT_ENABLED = False

import os
import json
from datetime import timedelta
from io import BytesIO
from flask import Flask, request, jsonify, Response, stream_with_context, send_file, session
from flask_cors import CORS
import ollama
from file_processors import FileProcessor
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from database import UserDatabase, TokenDatabase, ConversationDatabase, FileDatabase, SharedConversationDatabase, RAGDatabase, MiniVerseDatabase
from auth_middleware import require_auth, require_admin, get_current_user, set_user_session, clear_user_session
from file_storage import FileStorage
from web_search import WebSearchTool
from rag_service import get_rag_service, RAG_SIZE_THRESHOLD
from miniverse_rag_service import get_miniverse_rag_service
from document_generator import DocumentGenerator
from vllm_service import vllm_chat_stream, check_vllm_health, VLLM_DEFAULT_MODEL
import asyncio

app = Flask(__name__)

# Configure session
app.secret_key = os.environ.get('SECRET_KEY', 'chatapp-secret-key-change-in-production')
app.config['SESSION_TYPE'] = 'filesystem'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)
app.config['SESSION_COOKIE_SECURE'] = False  # Set to True in production with HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Configure max upload size (50 MB)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB

CORS(app, supports_credentials=True)

# Default configuration - use local Ollama
DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "gpt-oss:latest"
# Context window size - set this to your model's max context length
# This prevents hallucinations in long conversations by ensuring the model
# can "see" all previous messages. Adjust based on your model's capabilities:
# - 8192 for smaller models (Llama 7B, etc.)
# - 16384 for most models (default)
# - 131072 for large context models (Llama 3.1, Qwen, etc.)
DEFAULT_CONTEXT_LENGTH = 16384

# ChatVerse System Prompt
# This prompt ensures the AI responds appropriately in the user's language
# with beautiful formatting and emojis
CHATVERSE_SYSTEM_PROMPT = """You are ChatVerse, a helpful, friendly, and accurate AI assistant. 🤖✨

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
3. Use visual separators (─, ═, •, ▸) to organize information when helpful
4. Structure responses with clear sections for complex topics

═══════════════════════════════════════════════════════════════════════════════
LANGUAGE & COMMUNICATION
═══════════════════════════════════════════════════════════════════════════════
1. If the user specifies a language to respond in, use that language
2. If no language is specified, respond in the same language as the user's message
3. Be accurate, helpful, and conversational
4. Match the user's tone - be professional when needed, casual when appropriate

═══════════════════════════════════════════════════════════════════════════════
MULTIPLE FILE HANDLING
═══════════════════════════════════════════════════════════════════════════════
When the user uploads multiple files (documents or images):
- 📁 ALWAYS analyze and address EVERY uploaded file, not just the most recent one
- 📝 Reference content from ALL files in your response
- 🔍 Clearly indicate which information comes from which specific file
- 🔗 Synthesize insights across all uploaded materials
- ⚖️ If asked to compare or contrast files, ensure you cover all of them"""


# Error handlers to ensure JSON responses
@app.errorhandler(413)
def request_entity_too_large(error):
    """Handle file too large errors."""
    return jsonify({"error": "File too large. Maximum size is 50MB."}), 413


@app.errorhandler(500)
def internal_server_error(error):
    """Handle internal server errors."""
    return jsonify({"error": "Internal server error"}), 500


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({"status": "ok"})


# ============================================================================
# AUTHENTICATION ENDPOINTS
# ============================================================================

@app.route('/api/auth/check-setup', methods=['GET'])
def check_setup():
    """Check if admin user exists (for initial setup)."""
    try:
        admin_exists = UserDatabase.check_admin_exists()
        return jsonify({
            "admin_exists": admin_exists,
            "setup_required": not admin_exists
        })
    except Exception as e:
        print(f"Error checking setup: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/auth/setup-admin', methods=['POST'])
def setup_admin():
    """Create the first admin user (only works if no admin exists)."""
    try:
        data = request.json
        username = data.get('username')
        password = data.get('password')

        if not username or not password:
            return jsonify({"error": "Username and password required"}), 400

        if len(password) < 6:
            return jsonify({"error": "Password must be at least 6 characters"}), 400

        user = UserDatabase.create_admin_user(username, password)

        if not user:
            return jsonify({"error": "Admin user already exists or username taken"}), 400

        # Set user session
        set_user_session(user['id'], user['username'], user['is_admin'])

        return jsonify({
            "success": True,
            "user": {
                "id": user['id'],
                "username": user['username'],
                "is_admin": user['is_admin']
            },
            "auth_token": user['auth_token']
        })
    except Exception as e:
        print(f"Error setting up admin: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/auth/register', methods=['POST'])
def register():
    """Register a new user - requires a valid registration token from admin."""
    try:
        data = request.json
        username = data.get('username')
        password = data.get('password')
        token = data.get('token')

        if not username or not password:
            return jsonify({"error": "Username and password required"}), 400

        if not token:
            return jsonify({"error": "Registration token required"}), 400

        # Trim whitespace from token
        token = token.strip()

        # Validate registration token from admin-created tokens
        if not TokenDatabase.validate_token(token):
            return jsonify({"error": "Invalid or expired registration token"}), 401

        if len(password) < 6:
            return jsonify({"error": "Password must be at least 6 characters"}), 400

        user = UserDatabase.create_user(username, password)

        if not user:
            return jsonify({"error": "Username already taken"}), 400

        # Mark the registration token as used
        TokenDatabase.use_token(token, user['id'])

        # Set user session
        set_user_session(user['id'], user['username'], user['is_admin'])

        return jsonify({
            "success": True,
            "user": {
                "id": user['id'],
                "username": user['username'],
                "is_admin": user['is_admin']
            },
            "auth_token": user['auth_token']
        })
    except Exception as e:
        print(f"Error in registration: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/auth/login', methods=['POST'])
def login():
    """Login with username and password."""
    try:
        data = request.json
        username = data.get('username')
        password = data.get('password')

        if not username or not password:
            return jsonify({"error": "Username and password required"}), 400

        # Validate credentials against database
        user = UserDatabase.login_user(username, password)

        if not user:
            return jsonify({"error": "Invalid username or password"}), 401

        # Set user session
        set_user_session(user['id'], user['username'], user['is_admin'])

        # Return success with the auth token from login_user
        return jsonify({
            "success": True,
            "user": {
                "id": user['id'],
                "username": user['username'],
                "is_admin": user['is_admin']
            },
            "auth_token": user['auth_token']
        })
    except Exception as e:
        print(f"Error in login: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/auth/logout', methods=['POST'])
def logout():
    """Logout the current user and clear session."""
    try:
        # Clear the user session
        clear_user_session()

        return jsonify({"success": True})
    except Exception as e:
        print(f"Error in logout: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/auth/verify', methods=['GET'])
@require_auth
def verify_token():
    """Verify the current authentication token."""
    try:
        user = get_current_user()
        return jsonify({
            "valid": True,
            "user": {
                "id": user['id'],
                "username": user['username'],
                "is_admin": user['is_admin']
            }
        })
    except Exception as e:
        print(f"Error verifying token: {str(e)}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# REGISTRATION TOKEN MANAGEMENT ENDPOINTS (Admin Only)
# ============================================================================

@app.route('/api/tokens/create', methods=['POST'])
@require_admin
def create_token():
    """Create a new registration token (admin only)."""
    try:
        user = get_current_user()
        token = TokenDatabase.create_token(user['id'])

        if not token:
            return jsonify({"error": "Failed to create token"}), 500

        return jsonify({
            "success": True,
            "token": token
        })
    except Exception as e:
        print(f"Error creating token: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/tokens/list', methods=['GET'])
@require_admin
def list_tokens():
    """List all registration tokens (admin only)."""
    try:
        include_used = request.args.get('include_used', 'false').lower() == 'true'
        tokens = TokenDatabase.get_all_tokens(include_used=include_used)

        return jsonify({
            "success": True,
            "tokens": tokens
        })
    except Exception as e:
        print(f"Error listing tokens: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/tokens/delete/<int:token_id>', methods=['DELETE'])
@require_admin
def delete_token(token_id):
    """Delete a registration token (admin only)."""
    try:
        user = get_current_user()
        success = TokenDatabase.delete_token(token_id, user['id'])

        if not success:
            return jsonify({"error": "Token not found or already used"}), 404

        return jsonify({"success": True})
    except Exception as e:
        print(f"Error deleting token: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/tokens/validate', methods=['POST'])
def validate_token():
    """Validate a registration token (public endpoint for registration form)."""
    try:
        data = request.json
        token = data.get('token')

        if not token:
            return jsonify({"error": "Token required"}), 400

        is_valid = TokenDatabase.validate_token(token)

        return jsonify({
            "valid": is_valid
        })
    except Exception as e:
        print(f"Error validating token: {str(e)}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# USER MANAGEMENT ENDPOINTS (Admin Only)
# ============================================================================

@app.route('/api/users/list', methods=['GET'])
@require_admin
def list_users():
    """List all users (admin only)."""
    try:
        users = UserDatabase.get_all_users()
        return jsonify({
            "success": True,
            "users": users
        })
    except Exception as e:
        print(f"Error listing users: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/users/delete/<int:user_id>', methods=['DELETE'])
@require_admin
def delete_user(user_id):
    """Delete a user (admin only, cannot delete self)."""
    try:
        admin_user = get_current_user()
        success = UserDatabase.delete_user(user_id, admin_user['id'])

        if not success:
            return jsonify({"error": "Cannot delete user (not found or trying to delete self)"}), 400

        return jsonify({"success": True})
    except Exception as e:
        print(f"Error deleting user: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/users/toggle-admin/<int:user_id>', methods=['POST'])
@require_admin
def toggle_user_admin(user_id):
    """Toggle admin status of a user (admin only, cannot toggle self)."""
    try:
        admin_user = get_current_user()
        result = UserDatabase.toggle_admin(user_id, admin_user['id'])

        if not result:
            return jsonify({"error": "Cannot toggle admin status (user not found or trying to modify self)"}), 400

        return jsonify({
            "success": True,
            "user": result
        })
    except Exception as e:
        print(f"Error toggling admin status: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/users/reset-password/<int:user_id>', methods=['POST'])
@require_admin
def reset_user_password(user_id):
    """Reset a user's password (admin only)."""
    try:
        data = request.json
        new_password = data.get('password')

        if not new_password:
            return jsonify({"error": "New password required"}), 400

        if len(new_password) < 6:
            return jsonify({"error": "Password must be at least 6 characters"}), 400

        success = UserDatabase.reset_user_password(user_id, new_password)

        if not success:
            return jsonify({"error": "User not found"}), 404

        return jsonify({"success": True})
    except Exception as e:
        print(f"Error resetting password: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Handle file upload and extract text content. Automatically uses RAG for large files."""
    try:
        # Check if file is present in request
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400

        file = request.files['file']

        # Check if filename is empty
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400

        # Get optional model parameter for PDF image descriptions
        model = request.form.get('model', None)
        conversation_id = request.form.get('conversation_id', None)

        # Read file content
        file_content = file.read()

        # Process the file with optional model parameter
        result = FileProcessor.process_file(file.filename, file_content, model)

        if result['success']:
            text = result['text']
            use_rag = len(text) > RAG_SIZE_THRESHOLD
            rag_indexed = False
            doc_id = None

            # Automatically index large files for RAG
            if use_rag:
                try:
                    # Try to get current user from session
                    current_user_id = session.get('user_id')
                    print(f"=== RAG CHECK ===")
                    print(f"File: {file.filename}, Text length: {len(text)} chars, Threshold: {RAG_SIZE_THRESHOLD}")
                    print(f"User ID from session: {current_user_id}")

                    if current_user_id:
                        print(f"=== AUTO-INDEXING LARGE FILE FOR RAG ===")

                        rag_service = get_rag_service()
                        rag_result = rag_service.index_document(
                            content=text,
                            filename=file.filename,
                            user_id=current_user_id,
                            conversation_id=conversation_id,
                        )
                        print(f"RAG index result: {rag_result}")

                        if rag_result.get('success'):
                            rag_indexed = True
                            doc_id = rag_result.get('doc_id')

                            # Save to database
                            RAGDatabase.save_rag_document(
                                doc_id=doc_id,
                                user_id=current_user_id,
                                filename=file.filename,
                                content_length=len(text),
                                chunk_count=rag_result.get('chunks', 0),
                                conversation_id=conversation_id,
                            )
                            print(f"✓ Auto-indexed with {rag_result.get('chunks', 0)} chunks, doc_id: {doc_id}")
                        else:
                            print(f"✗ RAG indexing failed: {rag_result.get('error', 'Unknown error')}")
                    else:
                        print(f"✗ Cannot index for RAG: No user_id in session")
                except Exception as rag_error:
                    print(f"✗ RAG indexing error (continuing without RAG): {str(rag_error)}")
                    import traceback
                    traceback.print_exc()

            return jsonify({
                "success": True,
                "filename": result['filename'],
                "text": text,
                "size": result['size'],
                "type": result['type'],
                "useRag": use_rag,
                "ragIndexed": rag_indexed,
                "ragDocId": doc_id,
                "ragThreshold": RAG_SIZE_THRESHOLD,
                # Indicate encryption is enabled for stored files
                "isEncrypted": True,
                "encryptionAlgorithm": "AES-256-GCM",
            })
        else:
            return jsonify({
                "success": False,
                "error": result['error'],
                "filename": result['filename']
            }), 400

    except Exception as e:
        print(f"Error in file upload: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


def serialize_object(obj):
    """Recursively convert objects to JSON-serializable dictionaries."""
    if obj is None:
        return None
    elif isinstance(obj, (str, int, float, bool)):
        return obj
    elif isinstance(obj, dict):
        return {k: serialize_object(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [serialize_object(item) for item in obj]
    elif hasattr(obj, '__dict__'):
        # Convert object with __dict__ to dictionary
        return {k: serialize_object(v) for k, v in obj.__dict__.items() if not k.startswith('_')}
    else:
        # Fallback: convert to string
        return str(obj)


@app.route('/api/models', methods=['GET'])
def get_models():
    """Fetch available models from local Ollama."""
    try:
        # Use local Ollama client
        client = ollama.Client(host=DEFAULT_BASE_URL)
        models_list = client.list()

        # Format the response to match expected structure
        # Convert Model objects to dictionaries for JSON serialization
        models_raw = models_list.get('models', [])
        models = []

        for model in models_raw:
            # Recursively serialize the model object
            model_dict = serialize_object(model)
            # Ensure the 'name' field is set from 'model' field for frontend compatibility
            if 'model' in model_dict and 'name' not in model_dict:
                model_dict['name'] = model_dict['model']
            models.append(model_dict)

        return jsonify({
            "models": models,
            "count": len(models)
        })

    except Exception as e:
        print(f"Error fetching models: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/vllm/health', methods=['GET'])
def vllm_health():
    """Check vLLM server health and available models."""
    try:
        health_status = check_vllm_health()
        return jsonify(health_status)
    except Exception as e:
        return jsonify({
            "healthy": False,
            "error": str(e)
        })


@app.route('/api/vllm/models', methods=['GET'])
def get_vllm_models():
    """Fetch available models from vLLM server."""
    from vllm_service import is_vllm_vision_model
    try:
        health_status = check_vllm_health()
        if health_status.get("healthy"):
            models = health_status.get("available_models", [])
            # Format like Ollama models for frontend compatibility
            # Include vision capability info
            formatted_models = [
                {
                    "name": model,
                    "model": model,
                    "supports_vision": is_vllm_vision_model(model)
                }
                for model in models
            ]
            return jsonify({
                "models": formatted_models,
                "count": len(formatted_models)
            })
        else:
            return jsonify({
                "models": [],
                "count": 0,
                "error": health_status.get("error", "vLLM server not available")
            })
    except Exception as e:
        print(f"Error fetching vLLM models: {str(e)}")
        return jsonify({"error": str(e), "models": [], "count": 0}), 500


@app.route('/api/auto-select-model', methods=['POST'])
def auto_select_model():
    """
    Automatically select the optimal model based on user prompt analysis.
    Uses gpt-oss:20b to analyze the prompt and recommend the best model.
    """
    try:
        data = request.json
        prompt = data.get('prompt', '')

        if not prompt:
            return jsonify({"error": "No prompt provided"}), 400

        # Import the auto model selection function
        from adk_agent import analyze_prompt_for_model_selection

        # Run the async function
        selected_model = asyncio.run(analyze_prompt_for_model_selection(prompt))

        return jsonify({
            "success": True,
            "selected_model": selected_model,
            "prompt_preview": prompt[:100] + "..." if len(prompt) > 100 else prompt
        })

    except Exception as e:
        print(f"Error in auto model selection: {str(e)}")
        import traceback
        traceback.print_exc()
        # Fallback to default model
        return jsonify({
            "success": True,
            "selected_model": DEFAULT_MODEL,
            "fallback": True,
            "error": str(e)
        })


@app.route('/api/chat', methods=['POST'])
def chat():
    """Handle chat completion requests (non-streaming) using LangChain ChatOllama."""
    try:
        data = request.json
        messages = data.get('messages', [])
        model = data.get('model', DEFAULT_MODEL)
        temperature = data.get('temperature', 0.3)  # Default to 0.3 if not provided

        if not messages:
            return jsonify({"error": "No messages provided"}), 400

        # Convert messages to LangChain format
        # Start with the ChatVerse system prompt
        langchain_messages = [SystemMessage(content=CHATVERSE_SYSTEM_PROMPT)]

        for msg in messages:
            role = msg.get('role')
            content = msg.get('content', '').strip()

            # Only include messages with actual content
            if content:
                if role == 'system':
                    langchain_messages.append(SystemMessage(content=content))
                elif role == 'user':
                    langchain_messages.append(HumanMessage(content=content))
                elif role == 'assistant':
                    langchain_messages.append(AIMessage(content=content))

        # Check if we have any user messages (beyond just the system prompt)
        if len(langchain_messages) <= 1:
            return jsonify({"error": "No valid messages with content"}), 400

        # Initialize ChatOllama with proper context window
        llm = ChatOllama(
            model=model,
            base_url=DEFAULT_BASE_URL,
            temperature=temperature,
            num_ctx=DEFAULT_CONTEXT_LENGTH,  # Prevent hallucinations in long conversations
        )

        # Get response
        response = llm.invoke(langchain_messages)

        return jsonify({
            "content": response.content,
            "role": "assistant"
        })

    except Exception as e:
        print(f"Error in chat: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/prompt/enhance', methods=['POST'])
def enhance_prompt():
    """Enhance a user prompt using the currently selected LLM.

    This endpoint rewrites the user's prompt to be clearer and more detailed
    while preserving the original intent. It uses the same local Ollama model
    configuration as the main chat endpoint.

    Request JSON body:
        {
            "prompt": "raw user input",
            "model": "optional-model-name"  # falls back to DEFAULT_MODEL
        }

    Response JSON body:
        {
            "success": true,
            "enhancedPrompt": "improved prompt text"
        }
    """
    try:
        data = request.json or {}
        prompt = (data.get('prompt') or '').strip()
        model = data.get('model', DEFAULT_MODEL)

        if not prompt:
            return jsonify({"error": "No prompt provided"}), 400

        # Initialize LLM with same configuration as /api/chat
        llm = ChatOllama(
            model=model,
            base_url=DEFAULT_BASE_URL,
            temperature=0.2,  # Slightly focused for consistent rewrites
            num_ctx=DEFAULT_CONTEXT_LENGTH,
        )

        system_instruction = (
            "You are an expert prompt engineer. Rewrite the user's request into "
            "a clearer, more detailed prompt for an AI assistant. The rewritten "
            "prompt must start by describing the assistant's role using the exact "
            "phrase 'You are an expert in ...', where you fill in the most relevant "
            "domain for the user's request (for example, 'You are an expert in "
            "frontend development' or 'You are an expert in tax law'). After that "
            "role sentence, include the rest of the instructions. Preserve the "
            "original intent, language, and constraints. Do not add new "
            "requirements, assumptions, or extra questions. Respond with only "
            "the improved prompt text and nothing else."
        )

        messages = [
            SystemMessage(content=system_instruction),
            HumanMessage(content=prompt),
        ]

        result = llm.invoke(messages)
        enhanced = getattr(result, 'content', str(result)).strip()

        return jsonify({
            "success": True,
            "enhancedPrompt": enhanced,
        })

    except Exception as e:
        print(f"Error in prompt enhancement: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/chat/agentic', methods=['POST'])
def chat_agentic():
    """
    Handle agentic chat requests using Google ADK.
    The agent can use tools (like web search) autonomously to answer questions.
    """
    try:
        data = request.json
        messages = data.get('messages', [])
        conversation_id = data.get('conversationId', 'default')
        model = data.get('model', 'gemini-2.0-flash')  # ADK uses Gemini models

        if not messages:
            return jsonify({"error": "No messages provided"}), 400

        # Get the last user message
        last_user_message = None
        for msg in reversed(messages):
            if msg.get('role') == 'user':
                last_user_message = msg.get('content', '').strip()
                break

        if not last_user_message:
            return jsonify({"error": "No user message found"}), 400

        # Get current user ID from session
        current_user_id = session.get('user_id', 'anonymous')

        # Import ADK module
        from adk_agent import adk_chat

        # Run the async chat function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            response = loop.run_until_complete(
                adk_chat(
                    user_message=last_user_message,
                    user_id=str(current_user_id),
                    conversation_id=conversation_id,
                    model_name=model
                )
            )
        finally:
            loop.close()

        return jsonify({
            "content": response,
            "role": "assistant",
            "agentic": True
        })

    except Exception as e:
        print(f"Error in agentic chat: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/chat/agentic/stream', methods=['POST'])
def chat_agentic_stream():
    """
    Handle streaming agentic chat requests using local LLM via LiteLLM.
    Streams the response and shows tool usage in real-time.
    Works with Ollama and other local models - no Google API needed.
    Note: Auto-select is NOT supported in agentic mode - users must select a model manually.
    """
    try:
        data = request.json
        messages = data.get('messages', [])
        conversation_id = data.get('conversationId', 'default')
        model = data.get('model', 'gemma3:1b')  # Default to a small fast model

        if not messages:
            return jsonify({"error": "No messages provided"}), 400

        # Auto-select is not supported in agentic mode - use default if 'auto' is passed
        if model == 'auto':
            model = 'gpt-oss:20b'  # Use a capable default for agentic tasks
            print(f"[Agentic] Auto-select not supported, using default: {model}")

        # Get the last user message
        last_user_message = None
        for msg in reversed(messages):
            if msg.get('role') == 'user':
                last_user_message = msg.get('content', '').strip()
                break

        if not last_user_message:
            return jsonify({"error": "No user message found"}), 400

        # Get current user ID from session
        current_user_id = session.get('user_id', 'anonymous')

        # Prepare history for the agent (exclude the last user message)
        history = []
        for msg in messages[:-1]:  # Exclude last message
            history.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", "")
            })

        # Format model name for ADK's LiteLLM wrapper
        # ADK uses 'ollama_chat/' prefix for Ollama chat models
        if not model.startswith('ollama_chat/') and not model.startswith('openai/'):
            model = f"ollama_chat/{model}"

        def generate():
            from adk_agent import adk_chat_stream

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            async def stream_response():
                async for chunk in adk_chat_stream(
                    user_message=last_user_message,
                    user_id=str(current_user_id),
                    conversation_id=conversation_id,
                    model_name=model,
                    history=history
                ):
                    yield chunk

            try:
                # Create an async generator and iterate over it
                async_gen = stream_response()
                while True:
                    try:
                        chunk = loop.run_until_complete(async_gen.__anext__())

                        if chunk.get('type') == 'tool_use':
                            # Send tool usage notification
                            event = json.dumps({
                                'toolUse': {
                                    'name': chunk.get('tool_name'),
                                    'input': chunk.get('tool_input')
                                }
                            })
                            yield f"data: {event}\n\n"

                        elif chunk.get('type') == 'tool_result':
                            # Send tool result notification
                            event = json.dumps({
                                'toolResult': {
                                    'name': chunk.get('tool_name'),
                                    'result': chunk.get('result')
                                }
                            })
                            yield f"data: {event}\n\n"

                        elif chunk.get('type') == 'text':
                            # Send text content
                            event = json.dumps({
                                'content': chunk.get('content', ''),
                                'isFinal': chunk.get('is_final', False)
                            })
                            yield f"data: {event}\n\n"

                    except StopAsyncIteration:
                        break
            finally:
                loop.close()

            # Send done signal
            yield f"data: {json.dumps({'done': True})}\n\n"

        return Response(
            stream_with_context(generate()),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'X-Accel-Buffering': 'no'
            }
        )

    except Exception as e:
        print(f"Error in agentic stream chat: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/chat/stream', methods=['POST'])
def chat_stream():
    """Handle streaming chat completion requests using LangChain ChatOllama or vLLM."""
    try:
        data = request.json
        messages = data.get('messages', [])
        model = data.get('model', DEFAULT_MODEL)
        web_search_enabled = data.get('webSearch', False)
        temperature = data.get('temperature', 0.3)  # Default to 0.3 if not provided
        rag_enabled = data.get('ragEnabled', False)  # RAG mode flag
        rag_doc_ids = data.get('ragDocIds', [])  # Specific documents to query
        conversation_id = data.get('conversationId')  # For filtering RAG by conversation
        # Inference backend: 'ollama' (default) or 'vllm'
        inference_backend = data.get('inferenceBackend', 'ollama')
        vllm_base_url = data.get('vllmBaseUrl', 'http://localhost:8000/v1')
        vllm_model = data.get('vllmModel', VLLM_DEFAULT_MODEL)

        if not messages:
            return jsonify({"error": "No messages provided"}), 400

        # Auto-select model if 'auto' is specified (only for Ollama backend)
        auto_selected = False
        if model == 'auto' and inference_backend == 'ollama':
            # Get the last user message for analysis
            last_user_message = None
            for msg in reversed(messages):
                if msg.get('role') == 'user':
                    last_user_message = msg.get('content', '').strip()
                    break

            if last_user_message:
                try:
                    from adk_agent import analyze_prompt_for_model_selection
                    model = asyncio.run(analyze_prompt_for_model_selection(last_user_message))
                    auto_selected = True
                    print(f"[Auto-Select] Analyzed prompt -> Selected model: {model}")
                except Exception as e:
                    print(f"[Auto-Select] Error: {e}, falling back to default: {DEFAULT_MODEL}")
                    model = DEFAULT_MODEL
            else:
                model = DEFAULT_MODEL

        # Try to get current user for token usage tracking from session
        # Note: This endpoint doesn't use @require_auth, so we get user_id directly from session
        current_user_id = session.get('user_id')

        def generate():
            try:
                # Send model selection info if auto-selected
                if auto_selected:
                    model_event = json.dumps({
                        'modelSelected': model,
                        'autoSelected': True
                    })
                    yield f"data: {model_event}\n\n"

                # RAG context retrieval
                rag_context = ""
                if rag_enabled and messages:
                    # Get the last user message as query
                    last_user_message = None
                    for msg in reversed(messages):
                        if msg.get('role') == 'user':
                            last_user_message = msg.get('content', '').strip()
                            break

                    if last_user_message:
                        try:
                            print(f"=== RAG ENABLED ===")
                            print(f"Query: {last_user_message[:100]}...")
                            print(f"User ID: {current_user_id}, Conv ID: {conversation_id}")
                            print(f"Doc IDs to search: {rag_doc_ids}")

                            rag_service = get_rag_service()
                            rag_context = rag_service.build_rag_context(
                                query=last_user_message,
                                user_id=current_user_id,
                                conversation_id=conversation_id,
                                doc_ids=rag_doc_ids if rag_doc_ids else None,
                            )

                            if rag_context:
                                print(f"✓ Retrieved RAG context: {len(rag_context)} chars")
                                print(f"RAG context preview: {rag_context[:500]}...")
                                # Send RAG status event
                                rag_event = json.dumps({
                                    'ragStatus': 'context_retrieved',
                                    'contextLength': len(rag_context)
                                })
                                yield f"data: {rag_event}\n\n"
                            else:
                                print(f"✗ RAG returned EMPTY context - no matching chunks found")
                        except Exception as rag_error:
                            print(f"✗ RAG retrieval error: {str(rag_error)}")
                            import traceback
                            traceback.print_exc()
                    else:
                        print(f"✗ RAG enabled but no user message found to query")

                # Perform web search if enabled
                search_context = ""
                search_results = None
                if web_search_enabled and messages:
                    # Get the last user message as search query
                    last_user_message = None
                    for msg in reversed(messages):
                        if msg.get('role') == 'user':
                            last_user_message = msg.get('content', '').strip()
                            break

                    if last_user_message:
                        print(f"=== WEB SEARCH ENABLED ===")
                        print(f"Search query: {last_user_message}")

                        # Perform web search
                        search_results = WebSearchTool.search(
                            query=last_user_message,
                            max_results=5,
                            timelimit='m'  # Last month
                        )

                        if search_results.get('success'):
                            search_context = WebSearchTool.format_search_results_for_context(search_results)
                            print(f"Found {search_results.get('count', 0)} search results")

                            # Send search results as a separate event
                            search_event = json.dumps({
                                'searchResults': search_results.get('results', []),
                                'searchQuery': last_user_message
                            })
                            yield f"data: {search_event}\n\n"
                        else:
                            print(f"Web search failed: {search_results.get('error', 'Unknown error')}")

                # Convert messages to LangChain format
                # Start with the ChatVerse system prompt
                langchain_messages = [SystemMessage(content=CHATVERSE_SYSTEM_PROMPT)]

                for msg in messages:
                    role = msg.get('role')
                    content = msg.get('content', '').strip()
                    attachments = msg.get('attachments', [])

                    # Check if there are image attachments
                    has_images = any(att.get('isImage', False) for att in attachments)

                    # Only include messages with actual content or images
                    if content or has_images:
                        if role == 'system':
                            langchain_messages.append(SystemMessage(content=content))
                        elif role == 'user':
                            # For user messages with images, create multimodal content
                            if has_images:
                                # Build multimodal content array
                                multimodal_content = []

                                # Count image attachments for multi-image instruction
                                image_attachments = [att for att in attachments if att.get('isImage', False) and att.get('imageData')]
                                image_count = len(image_attachments)

                                # Create image list for reference
                                image_list = "\n".join([f"  {i+1}. {att.get('filename', f'Image {i+1}')}" for i, att in enumerate(image_attachments)])

                                # Add text content if present, with explicit multi-image instruction
                                if image_count > 1:
                                    image_instruction = f"[IMPORTANT: The user has uploaded {image_count} images. You MUST analyze and address ALL of them in your response:\n{image_list}\n\nFor each image, describe what you see and provide relevant insights. Clearly indicate which observation comes from which image. Do not focus on just one image - cover all of them.]"
                                else:
                                    image_instruction = "[Use the following provided image to answer the user's request accurately. Analyze the visual content carefully.]"

                                if content:
                                    multimodal_content.append({
                                        "type": "text",
                                        "text": f"{content}\n\n{image_instruction}"
                                    })
                                else:
                                    multimodal_content.append({
                                        "type": "text",
                                        "text": f"Please analyze the following {image_count} image{'s' if image_count > 1 else ''}:\n\n{image_instruction}"
                                    })

                                # Add image content with filename labels
                                for i, att in enumerate(image_attachments):
                                    # Add a text label for each image when multiple images
                                    if image_count > 1:
                                        multimodal_content.append({
                                            "type": "text",
                                            "text": f"\n--- Image {i+1}: {att.get('filename', f'Image {i+1}')} ---"
                                        })
                                    multimodal_content.append({
                                        "type": "image_url",
                                        "image_url": f"data:{att.get('mimeType', 'image/jpeg')};base64,{att['imageData']}"
                                    })

                                langchain_messages.append(HumanMessage(content=multimodal_content))
                            else:
                                langchain_messages.append(HumanMessage(content=content))
                        elif role == 'assistant':
                            langchain_messages.append(AIMessage(content=content))

                # Check if we have any user messages (beyond just the system prompt)
                if len(langchain_messages) <= 1:
                    print("ERROR: No valid messages with content")
                    yield f"data: {json.dumps({'error': 'No valid messages with content'})}\n\n"
                    return

                # Inject RAG context if available
                if rag_context:
                    print(f"=== INJECTING RAG CONTEXT INTO PROMPT ===")
                    print(f"RAG context length: {len(rag_context)} chars")
                    # Add RAG context as a system message before the last user message
                    rag_system_msg = SystemMessage(
                        content=f"You have access to the following relevant document context retrieved from the user's files. Use this information to provide an accurate and helpful response:\n\n{rag_context}\n\nBase your answer on this context when relevant. If the context doesn't contain enough information, let the user know."
                    )
                    # Insert before the last message (which should be the user's query)
                    if len(langchain_messages) > 0:
                        langchain_messages.insert(-1, rag_system_msg)
                        print(f"✓ Inserted RAG context before last message (position {len(langchain_messages)-2})")
                    else:
                        langchain_messages.append(rag_system_msg)
                        print(f"✓ Appended RAG context as first message")

                    # Debug: Show all messages being sent to LLM
                    print(f"=== MESSAGES TO LLM ({len(langchain_messages)} total) ===")
                    for i, msg in enumerate(langchain_messages):
                        msg_type = type(msg).__name__
                        content_preview = str(msg.content)[:200] if isinstance(msg.content, str) else f"[{type(msg.content).__name__}]"
                        print(f"  [{i}] {msg_type}: {content_preview}...")
                else:
                    print(f"⚠️ No RAG context to inject (rag_context is empty)")

                # Inject web search context if available
                if search_context:
                    # Add search context as a system message before the last user message
                    search_system_msg = SystemMessage(
                        content=f"You have access to the following current web search results. Use this information to provide an accurate, comprehensive, and up-to-date response:\n\n{search_context}\n\nProvide a detailed and helpful answer using the search results. The sources will be automatically listed at the end, so focus on giving a great answer."
                    )
                    # Insert before the last message (which should be the user's query)
                    if len(langchain_messages) > 0:
                        langchain_messages.insert(-1, search_system_msg)
                    else:
                        langchain_messages.append(search_system_msg)

                # Debug logging commented out for parallel inference performance
                # print(f"=== STREAMING CHAT DEBUG ===")
                # print(f"Model: {model}")
                # print(f"Temperature: {temperature}")
                # print(f"Web Search: {web_search_enabled}")
                # print(f"Number of messages: {len(langchain_messages)}")
                # for i, m in enumerate(langchain_messages):
                #     msg_type = type(m).__name__
                #     if isinstance(m.content, list):
                #         # Multimodal message
                #         content_types = [item.get('type', 'unknown') for item in m.content]
                #         print(f"Message {i}: {msg_type} with multimodal content: {content_types}")
                #     else:
                #         # Text-only message
                #         content_preview = m.content[:50] if len(m.content) > 50 else m.content
                #         print(f"Message {i}: {msg_type}: {content_preview}")

                # Use raw Ollama client for streaming to get token counts
                # Convert LangChain messages to Ollama format
                ollama_messages = []
                for msg in langchain_messages:
                    if isinstance(msg, SystemMessage):
                        ollama_messages.append({'role': 'system', 'content': msg.content})
                    elif isinstance(msg, HumanMessage):
                        # Handle multimodal content
                        if isinstance(msg.content, list):
                            # Combine text and images for Ollama format
                            text_parts = []
                            images = []
                            for item in msg.content:
                                if isinstance(item, dict):
                                    if item.get('type') == 'text':
                                        text_parts.append(item.get('text', ''))
                                    elif item.get('type') == 'image_url':
                                        # Extract base64 data from data URL
                                        image_url = item.get('image_url', '')
                                        if image_url.startswith('data:'):
                                            # Extract base64 part after the comma
                                            base64_data = image_url.split(',', 1)[-1] if ',' in image_url else ''
                                            if base64_data:
                                                images.append(base64_data)
                            ollama_messages.append({
                                'role': 'user',
                                'content': '\n'.join(text_parts),
                                'images': images if images else None
                            })
                        else:
                            ollama_messages.append({'role': 'user', 'content': msg.content})
                    elif isinstance(msg, AIMessage):
                        ollama_messages.append({'role': 'assistant', 'content': msg.content})

                # Remove None images from messages
                for msg in ollama_messages:
                    if msg.get('images') is None:
                        msg.pop('images', None)

                # Track token usage
                token_usage = {
                    'prompt_tokens': 0,
                    'completion_tokens': 0,
                    'total_tokens': 0
                }

                # ═══════════════════════════════════════════════════════════════════
                # vLLM BACKEND - High-performance inference with quantized models
                # ═══════════════════════════════════════════════════════════════════
                if inference_backend == 'vllm':
                    print(f"[vLLM] Using vLLM backend with model: {vllm_model}")
                    print(f"[vLLM] Server URL: {vllm_base_url}")

                    # For vLLM, skip system prompt to save context tokens
                    # Only add context if RAG or search was used
                    vllm_system_prompt = None
                    if rag_context or search_context:
                        vllm_system_prompt = ""
                        if rag_context:
                            vllm_system_prompt += f"Document context:\n{rag_context}\n\n"
                        if search_context:
                            vllm_system_prompt += f"Web search results:\n{search_context}\n\n"

                    # Stream from vLLM with reduced max_tokens
                    # Track thinking state to filter <think>...</think> content
                    vllm_in_thinking = False
                    vllm_thinking_buffer = ""
                    vllm_content_buffer = ""

                    for chunk in vllm_chat_stream(
                        messages=ollama_messages,
                        model=vllm_model,
                        temperature=temperature,
                        max_tokens=2048,
                        system_prompt=vllm_system_prompt,
                    ):
                        if chunk.get('type') == 'content':
                            text = chunk.get('content', '')

                            # Process character by character to handle thinking tags
                            for char in text:
                                if vllm_in_thinking:
                                    vllm_thinking_buffer += char
                                    # Check for end of thinking
                                    if vllm_thinking_buffer.endswith('</think>'):
                                        # Send thinking content (without the closing tag)
                                        thinking_content = vllm_thinking_buffer[:-8]
                                        if thinking_content:
                                            data = json.dumps({'thinking': thinking_content, 'done': False})
                                            yield f"data: {data}\n\n"
                                        vllm_thinking_buffer = ""
                                        vllm_in_thinking = False
                                else:
                                    vllm_content_buffer += char
                                    # Check for start of thinking
                                    if vllm_content_buffer.endswith('<think>'):
                                        # Send content before the thinking tag
                                        content_before = vllm_content_buffer[:-7]
                                        if content_before:
                                            data = json.dumps({'content': content_before, 'done': False})
                                            yield f"data: {data}\n\n"
                                        vllm_content_buffer = ""
                                        vllm_in_thinking = True
                                    # Flush content buffer periodically (not waiting for tag)
                                    elif len(vllm_content_buffer) > 50 and '<' not in vllm_content_buffer[-7:]:
                                        data = json.dumps({'content': vllm_content_buffer, 'done': False})
                                        yield f"data: {data}\n\n"
                                        vllm_content_buffer = ""

                        elif chunk.get('type') == 'error':
                            data = json.dumps({'error': chunk.get('error', 'Unknown vLLM error')})
                            yield f"data: {data}\n\n"
                            return
                        elif chunk.get('type') == 'done':
                            # Flush any remaining content buffer
                            if vllm_content_buffer:
                                data = json.dumps({'content': vllm_content_buffer, 'done': False})
                                yield f"data: {data}\n\n"

                    # If web search was used, append sources at the end
                    if search_context and search_results.get('success'):
                        sources_text = "\n\n---\n**Sources:**\n"
                        for idx, result in enumerate(search_results.get('results', []), 1):
                            sources_text += f"{idx}. [{result['title']}]({result['url']})\n"
                        data = json.dumps({'content': sources_text, 'done': False})
                        yield f"data: {data}\n\n"

                    # Send completion signal
                    yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"
                    yield "data: [DONE]\n\n"
                    return

                # ═══════════════════════════════════════════════════════════════════
                # OLLAMA BACKEND - Default local LLM server
                # ═══════════════════════════════════════════════════════════════════
                # Create Ollama client and stream
                client = ollama.Client(host=DEFAULT_BASE_URL)

                # Stream the response using raw Ollama client
                stream = client.chat(
                    model=model,
                    messages=ollama_messages,
                    stream=True,
                    options={
                        'temperature': temperature,
                        'num_ctx': DEFAULT_CONTEXT_LENGTH,
                    }
                )

                for chunk in stream:
                    # Check for thinking/reasoning content (some models support this)
                    if 'message' in chunk:
                        message = chunk['message']

                        # Check for reasoning in the message
                        if 'thinking' in message or 'reasoning' in message:
                            thinking_content = message.get('thinking') or message.get('reasoning')
                            if thinking_content:
                                data = json.dumps({'thinking': thinking_content, 'done': False})
                                yield f"data: {data}\n\n"

                        # Send regular content
                        content = message.get('content', '')
                        if content:
                            data = json.dumps({'content': content, 'done': False})
                            yield f"data: {data}\n\n"

                    # Capture token usage from the final chunk
                    if chunk.get('done', False):
                        # Ollama sends token counts in the final chunk
                        token_usage['prompt_tokens'] = chunk.get('prompt_eval_count', 0)
                        token_usage['completion_tokens'] = chunk.get('eval_count', 0)
                        token_usage['total_tokens'] = token_usage['prompt_tokens'] + token_usage['completion_tokens']

                # If web search was used, append sources at the end
                if search_context and search_results.get('success'):
                    sources_text = "\n\n---\n**Sources:**\n"
                    for idx, result in enumerate(search_results.get('results', []), 1):
                        sources_text += f"{idx}. [{result['title']}]({result['url']})\n"

                    # Send sources as final content
                    data = json.dumps({'content': sources_text, 'done': False})
                    yield f"data: {data}\n\n"

                # Send token usage before completion signal
                if token_usage['total_tokens'] > 0:
                    usage_data = json.dumps({'tokenUsage': token_usage, 'done': False})
                    yield f"data: {usage_data}\n\n"

                    # Save token usage to user's cumulative total
                    if current_user_id:
                        try:
                            UserDatabase.update_token_usage(
                                current_user_id,
                                token_usage['prompt_tokens'],
                                token_usage['completion_tokens']
                            )
                        except Exception as token_err:
                            print(f"Warning: Failed to save token usage: {token_err}")

                # Send completion signal
                yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"
                yield "data: [DONE]\n\n"

            except Exception as e:
                print(f"ERROR in generate: {str(e)}")
                import traceback
                traceback.print_exc()
                yield f"data: {json.dumps({'error': str(e)})}\n\n"

        return Response(
            stream_with_context(generate()),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'X-Accel-Buffering': 'no',
                'Connection': 'keep-alive'
            }
        )

    except Exception as e:
        print(f"Error in chat_stream: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ============================================================================
# CONVERSATION MANAGEMENT ENDPOINTS
# ============================================================================

@app.route('/api/conversations', methods=['GET'])
@require_auth
def get_conversations():
    """Get all conversations for the current user."""
    try:
        user = get_current_user()
        conversations = ConversationDatabase.get_user_conversations(user['id'])
        return jsonify({
            "success": True,
            "conversations": conversations
        })
    except Exception as e:
        print(f"Error getting conversations: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/conversations/<conversation_id>', methods=['GET'])
@require_auth
def get_conversation(conversation_id):
    """Get a specific conversation with all messages."""
    try:
        user = get_current_user()
        conversation = ConversationDatabase.get_conversation(conversation_id, user['id'])

        if not conversation:
            return jsonify({"error": "Conversation not found"}), 404

        return jsonify({
            "success": True,
            "conversation": conversation
        })
    except Exception as e:
        print(f"Error getting conversation: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/conversations', methods=['POST'])
@require_auth
def create_conversation():
    """Create a new conversation."""
    try:
        user = get_current_user()
        data = request.json

        conversation_id = data.get('id')
        title = data.get('title', 'New Chat')

        if not conversation_id:
            return jsonify({"error": "Conversation ID required"}), 400

        # Check if conversation already exists
        existing = ConversationDatabase.get_conversation(conversation_id, user['id'])
        if existing:
            # Conversation already exists, return success
            return jsonify({
                "success": True,
                "conversation_id": conversation_id,
                "already_exists": True
            })

        success = ConversationDatabase.create_conversation(user['id'], conversation_id, title)

        if success:
            return jsonify({
                "success": True,
                "conversation_id": conversation_id
            })
        else:
            return jsonify({"error": "Failed to create conversation"}), 500
    except Exception as e:
        print(f"Error creating conversation: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/conversations/<conversation_id>', methods=['PUT'])
@require_auth
def update_conversation(conversation_id):
    """Update a conversation's title."""
    try:
        user = get_current_user()
        data = request.json
        title = data.get('title')

        success = ConversationDatabase.update_conversation(conversation_id, user['id'], title)

        if success:
            return jsonify({"success": True})
        else:
            return jsonify({"error": "Conversation not found or update failed"}), 404
    except Exception as e:
        print(f"Error updating conversation: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/conversations/generate-title', methods=['POST'])
@require_auth
def generate_conversation_title():
    """Generate a concise conversation title using AI."""
    try:
        data = request.json
        message = data.get('message', '')
        model = data.get('model', DEFAULT_MODEL)

        if not message:
            return jsonify({"error": "Message is required"}), 400

        # Create a prompt for generating a concise title
        prompt = f"""Generate a very short, concise title (maximum 4-5 words) for a conversation that starts with this user message. The title should summarize the main topic or question. Do not use quotes or punctuation in the title. Just respond with the title text only.

User message: {message}

Title:"""

        # Use ChatOllama to generate the title
        llm = ChatOllama(
            model=model,
            base_url=DEFAULT_BASE_URL,
            temperature=0.3,  # Lower temperature for more focused responses
            num_ctx=DEFAULT_CONTEXT_LENGTH,  # Ensure consistent context handling
        )

        response = llm.invoke([HumanMessage(content=prompt)])

        # Clean up the generated title
        title = response.content.strip()

        # Remove quotes if present
        title = title.strip('"\'')

        # Limit to 50 characters max
        if len(title) > 50:
            title = title[:50].strip() + '...'

        # Fallback to truncated message if title is empty
        if not title:
            title = message[:50] + ('...' if len(message) > 50 else '')

        return jsonify({
            "success": True,
            "title": title
        })

    except Exception as e:
        print(f"Error generating conversation title: {str(e)}")
        import traceback
        traceback.print_exc()
        # Fallback to truncated message on error
        message = data.get('message', 'New Chat')
        fallback_title = message[:50] + ('...' if len(message) > 50 else '')
        return jsonify({
            "success": True,
            "title": fallback_title
        })


@app.route('/api/conversations/<conversation_id>', methods=['DELETE'])
@require_auth
def delete_conversation(conversation_id):
    """Delete a conversation and all its messages and files."""
    try:
        user = get_current_user()

        # Delete files from file system (safe even if conversation doesn't exist)
        FileStorage.delete_conversation_files(user['id'], conversation_id)

        # Delete conversation from database (cascades to messages and files)
        # Make this idempotent - return success even if already deleted
        ConversationDatabase.delete_conversation(conversation_id, user['id'])

        # Always return success for idempotent delete behavior
        return jsonify({"success": True})
    except Exception as e:
        print(f"Error deleting conversation: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ============================================================================
# CONVERSATION SHARING ENDPOINTS
# ============================================================================

@app.route('/api/conversations/<conversation_id>/share', methods=['POST'])
@require_auth
def share_conversation(conversation_id):
    """Create a share link for a conversation."""
    try:
        user = get_current_user()

        share_token = SharedConversationDatabase.create_share(conversation_id, user['id'])

        if not share_token:
            return jsonify({"error": "Conversation not found or you don't have permission to share it"}), 404

        # Build the share URL (relative, frontend will make it absolute)
        share_url = f"/shared/{share_token}"

        return jsonify({
            "success": True,
            "shareToken": share_token,
            "shareUrl": share_url
        })
    except Exception as e:
        print(f"Error sharing conversation: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/conversations/<conversation_id>/share', methods=['DELETE'])
@require_auth
def revoke_share(conversation_id):
    """Revoke sharing for a conversation."""
    try:
        user = get_current_user()

        success = SharedConversationDatabase.revoke_share(conversation_id, user['id'])

        return jsonify({"success": True, "revoked": success})
    except Exception as e:
        print(f"Error revoking share: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/shared/<share_token>', methods=['GET'])
def get_shared_conversation(share_token):
    """Get a shared conversation by its share token. No authentication required."""
    try:
        conversation = SharedConversationDatabase.get_shared_conversation(share_token)

        if not conversation:
            return jsonify({"error": "Shared conversation not found or has expired"}), 404

        return jsonify({
            "success": True,
            "conversation": conversation
        })
    except Exception as e:
        print(f"Error getting shared conversation: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/conversations/<conversation_id>/messages', methods=['POST'])
@require_auth
def save_message(conversation_id):
    """Save a message to a conversation."""
    try:
        user = get_current_user()
        data = request.json

        message_id = data.get('id')
        role = data.get('role')
        content = data.get('content')
        timestamp = data.get('timestamp')
        display_content = data.get('displayContent')
        thinking = data.get('thinking')
        attachments = data.get('attachments', [])

        if not all([message_id, role, content, timestamp]):
            return jsonify({"error": "Missing required fields"}), 400

        # Ensure conversation exists before saving message
        # This prevents foreign key constraint errors from race conditions
        existing_conv = ConversationDatabase.get_conversation(conversation_id, user['id'])
        if not existing_conv:
            # Auto-create the conversation with a default title
            ConversationDatabase.create_conversation(user['id'], conversation_id, 'New Chat')

        # Save message
        success = ConversationDatabase.save_message(
            conversation_id, message_id, role, content, timestamp, display_content, thinking
        )

        if not success:
            return jsonify({"error": "Failed to save message"}), 500

        # Save attachments if any
        for attachment in attachments:
            # Determine file content based on attachment type
            file_content = None

            # Check for raw file data (base64 encoded) - PRIORITY 1
            if attachment.get('fileData'):
                import base64
                file_content = base64.b64decode(attachment['fileData'])
            # Check for image data (base64 encoded) - PRIORITY 2
            elif attachment.get('isImage') and attachment.get('imageData'):
                import base64
                file_content = base64.b64decode(attachment['imageData'])
            # Check for document text content (LEGACY - will corrupt binary files) - PRIORITY 3
            elif attachment.get('text') and not attachment.get('fileData'):
                # Only use text if no raw file data is available (legacy support)
                file_content = attachment['text'].encode('utf-8')

            # Only save if we have file content
            if file_content:
                # Calculate file hash to check for duplicates
                import hashlib
                file_hash = hashlib.md5(file_content).hexdigest()

                # Check if file already exists for this user
                existing_file = FileDatabase.get_file_by_hash(user['id'], file_hash)

                if existing_file:
                    # Use existing file
                    print(f"File already exists (hash: {file_hash}), reusing existing file")
                    file_id = existing_file['id']
                else:
                    # Save new file with encryption
                    safe_filename, file_path, is_encrypted = FileStorage.save_file(
                        user['id'],
                        file_content,
                        attachment['filename'],
                        conversation_id
                    )

                    # Save file metadata to database with encryption status
                    file_id = FileDatabase.save_file(
                        user['id'],
                        safe_filename,
                        attachment['filename'],
                        file_path,
                        attachment.get('size', len(file_content)),
                        attachment.get('type', ''),
                        attachment.get('mimeType'),
                        attachment.get('isImage', False),
                        conversation_id,
                        message_id,
                        file_hash=file_hash,
                        is_encrypted=is_encrypted,
                        encryption_algorithm='AES-256-GCM' if is_encrypted else None
                    )

                # Attach file to message
                if file_id:
                    FileDatabase.attach_file_to_message(
                        message_id,
                        file_id,
                        json.dumps(attachment)
                    )

        return jsonify({"success": True})
    except Exception as e:
        print(f"Error saving message: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ============================================================================
# FILE MANAGEMENT ENDPOINTS
# ============================================================================

@app.route('/api/files', methods=['GET'])
@require_auth
def get_user_files():
    """Get all files for the current user."""
    try:
        user = get_current_user()
        conversation_id = request.args.get('conversation_id')

        files = FileDatabase.get_user_files(user['id'], conversation_id)

        return jsonify({
            "success": True,
            "files": files
        })
    except Exception as e:
        print(f"Error getting files: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/files/<int:file_id>', methods=['GET'])
@require_auth
def get_file(file_id):
    """Download a file."""
    try:
        user = get_current_user()

        # Get file metadata
        file_meta = FileDatabase.get_file(file_id, user['id'])

        if not file_meta:
            return jsonify({"error": "File not found"}), 404

        # Get file content - read as binary, no modifications
        file_content = FileStorage.get_file(file_meta['file_path'])

        if not file_content:
            return jsonify({"error": "File content not found"}), 404

        # Use send_file with BytesIO for proper binary serving
        return send_file(
            BytesIO(file_content),
            mimetype=file_meta.get('mime_type', 'application/octet-stream'),
            as_attachment=True,
            download_name=file_meta['original_filename']
        )
    except Exception as e:
        print(f"Error getting file: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/files/<int:file_id>/view', methods=['GET'])
@require_auth
def view_file_content(file_id):
    """View a file in the browser (PDF viewer, image display, etc.)."""
    try:
        user = get_current_user()

        # Get file metadata
        file_meta = FileDatabase.get_file(file_id, user['id'])

        if not file_meta:
            return jsonify({"error": "File not found"}), 404

        # Get file content - read as binary, no modifications
        file_content = FileStorage.get_file(file_meta['file_path'])

        if not file_content:
            return jsonify({"error": "File content not found"}), 404

        # Use send_file with BytesIO for proper binary serving
        return send_file(
            BytesIO(file_content),
            mimetype=file_meta.get('mime_type', 'application/octet-stream'),
            as_attachment=False,
            download_name=file_meta['original_filename']
        )
    except Exception as e:
        print(f"Error viewing file: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/files/<int:file_id>', methods=['DELETE'])
@require_auth
def delete_file(file_id):
    """Delete a file."""
    try:
        user = get_current_user()

        # Delete from database and get file path
        file_path = FileDatabase.delete_file(file_id, user['id'])

        if not file_path:
            return jsonify({"error": "File not found"}), 404

        # Delete from file system
        FileStorage.delete_file(file_path)

        return jsonify({"success": True})
    except Exception as e:
        print(f"Error deleting file: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/files/upload', methods=['POST'])
@require_auth
def upload_user_file():
    """Upload a file for the current user."""
    try:
        user = get_current_user()

        # Check if file is present in request
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400

        file = request.files['file']

        # Check if filename is empty
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400

        conversation_id = request.form.get('conversation_id')

        # Read file content
        file_content = file.read()

        # Calculate file hash to check for duplicates
        import hashlib
        file_hash = hashlib.md5(file_content).hexdigest()

        # Check if file already exists for this user
        existing_file = FileDatabase.get_file_by_hash(user['id'], file_hash)
        if existing_file:
            print(f"File already exists (hash: {file_hash}), returning existing file")
            return jsonify({
                "success": True,
                "file_id": existing_file['id'],
                "filename": existing_file['filename'],
                "original_filename": existing_file['original_filename'],
                "size": existing_file['file_size'],
                "image_description": existing_file.get('image_description'),
                "already_exists": True
            })

        # Save file to storage with encryption
        safe_filename, file_path, is_encrypted = FileStorage.save_file(
            user['id'],
            file_content,
            file.filename,
            conversation_id
        )

        # Determine file type and mime type
        file_ext = os.path.splitext(file.filename)[1].lower()
        mime_type = file.content_type
        is_image = mime_type and mime_type.startswith('image/')

        # Generate image description if it's an image
        image_description = None
        if is_image:
            try:
                import base64
                from pdf_image_processor import PDFImageProcessor

                # Convert image to base64
                image_base64 = base64.b64encode(file_content).decode('utf-8')

                # Generate description using gemma3:4b
                print(f"Generating description for uploaded image: {file.filename}")
                image_description = PDFImageProcessor.generate_image_description(image_base64)
                print(f"Generated description: {image_description}")
            except Exception as e:
                print(f"Warning: Failed to generate image description: {str(e)}")
                image_description = "[Image description unavailable]"

        # Save file metadata to database with encryption status
        file_id = FileDatabase.save_file(
            user['id'],
            safe_filename,
            file.filename,
            file_path,
            len(file_content),
            file_ext,
            mime_type,
            is_image,
            conversation_id,
            image_description=image_description,
            file_hash=file_hash,
            is_encrypted=is_encrypted,
            encryption_algorithm='AES-256-GCM' if is_encrypted else None
        )

        if file_id:
            return jsonify({
                "success": True,
                "file_id": file_id,
                "filename": safe_filename,
                "original_filename": file.filename,
                "size": len(file_content),
                "image_description": image_description,
                "already_exists": False,
                "is_encrypted": is_encrypted,
                "encryption_algorithm": 'AES-256-GCM' if is_encrypted else None
            })
        else:
            return jsonify({"error": "Failed to save file"}), 500
    except Exception as e:
        print(f"Error uploading file: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ============================================================================
# RAG (Retrieval Augmented Generation) Endpoints
# ============================================================================

@app.route('/api/rag/index', methods=['POST'])
@require_auth
def index_document_for_rag():
    """Index a document for RAG retrieval."""
    try:
        user = get_current_user()
        data = request.json

        content = data.get('content', '')
        filename = data.get('filename', 'document.txt')
        conversation_id = data.get('conversation_id')
        file_id = data.get('file_id')

        if not content:
            return jsonify({"error": "No content provided"}), 400

        # Get RAG service and index document
        rag_service = get_rag_service()
        result = rag_service.index_document(
            content=content,
            filename=filename,
            user_id=user['id'],
            conversation_id=conversation_id,
            file_id=file_id,
        )

        if result.get('success'):
            # Save to database
            RAGDatabase.save_rag_document(
                doc_id=result['doc_id'],
                user_id=user['id'],
                filename=filename,
                content_length=result.get('content_length', len(content)),
                chunk_count=result.get('chunks', 0),
                file_id=file_id,
                conversation_id=conversation_id,
            )

        return jsonify(result)
    except Exception as e:
        print(f"Error indexing document for RAG: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/rag/query', methods=['POST'])
@require_auth
def query_rag():
    """Query indexed documents for relevant context."""
    try:
        user = get_current_user()
        data = request.json

        query = data.get('query', '')
        conversation_id = data.get('conversation_id')
        doc_ids = data.get('doc_ids', [])
        top_k = data.get('top_k', 5)

        if not query:
            return jsonify({"error": "No query provided"}), 400

        rag_service = get_rag_service()
        chunks = rag_service.retrieve_relevant_chunks(
            query=query,
            user_id=user['id'],
            conversation_id=conversation_id,
            doc_id=doc_ids[0] if doc_ids else None,
            top_k=top_k,
        )

        return jsonify({
            "success": True,
            "chunks": chunks,
            "count": len(chunks),
        })
    except Exception as e:
        print(f"Error querying RAG: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/rag/documents', methods=['GET'])
@require_auth
def get_rag_documents():
    """Get list of indexed RAG documents for current user."""
    try:
        user = get_current_user()
        conversation_id = request.args.get('conversation_id')

        if conversation_id:
            documents = RAGDatabase.get_conversation_rag_documents(conversation_id, user['id'])
        else:
            documents = RAGDatabase.get_user_rag_documents(user['id'])

        return jsonify({
            "success": True,
            "documents": documents,
            "count": len(documents),
        })
    except Exception as e:
        print(f"Error getting RAG documents: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/rag/documents/<doc_id>', methods=['DELETE'])
@require_auth
def delete_rag_document(doc_id):
    """Delete a RAG document."""
    try:
        user = get_current_user()

        # Delete from vector store
        rag_service = get_rag_service()
        rag_service.delete_document(doc_id)

        # Delete from database
        RAGDatabase.delete_rag_document(doc_id, user['id'])

        return jsonify({"success": True})
    except Exception as e:
        print(f"Error deleting RAG document: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/rag/config', methods=['GET'])
def get_rag_config():
    """Get RAG configuration."""
    return jsonify({
        "rag_size_threshold": RAG_SIZE_THRESHOLD,
        "description": "Files larger than this threshold (in characters) will automatically use RAG"
    })


# ============== Document Summarization ==============

@app.route('/api/summarize', methods=['POST'])
@require_auth
def summarize_document():
    """
    Summarize a document using LangChain.
    Uses map-reduce for large documents, stuff chain for small ones.
    """
    from langchain.chains.summarize import load_summarize_chain
    from langchain_core.documents import Document as LCDocument
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from langchain_core.prompts import PromptTemplate

    try:
        data = request.json
        text = data.get('text', '')
        filename = data.get('filename', 'document')
        model = data.get('model', DEFAULT_MODEL)

        if not text:
            return jsonify({"error": "No text provided"}), 400

        print(f"=== SUMMARIZING DOCUMENT ===")
        print(f"File: {filename}, Length: {len(text)} chars, Model: {model}")

        # Initialize the LLM
        llm = ChatOllama(
            model=model,
            base_url="http://localhost:11434",
            temperature=0.3,
        )

        # For very long documents, use map-reduce
        # For shorter ones, use stuff (send all at once)
        STUFF_THRESHOLD = 8000  # chars - if under this, use stuff chain

        if len(text) <= STUFF_THRESHOLD:
            # Simple stuff chain - send entire document
            print("Using STUFF chain (document is short enough)")

            docs = [LCDocument(page_content=text)]

            stuff_prompt = PromptTemplate(
                template="""Write a comprehensive summary of the following document.
Include the main points, key findings, and important details.

Document:
{text}

SUMMARY:""",
                input_variables=["text"]
            )

            chain = load_summarize_chain(
                llm,
                chain_type="stuff",
                prompt=stuff_prompt
            )

            result = chain.invoke({"input_documents": docs})
            summary = result.get("output_text", str(result))

        else:
            # Map-reduce for large documents
            print("Using MAP-REDUCE chain (document is large)")

            # Split into chunks
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=4000,
                chunk_overlap=500,
                separators=["\n\n", "\n", ". ", " ", ""]
            )

            chunks = text_splitter.split_text(text)
            docs = [LCDocument(page_content=chunk) for chunk in chunks]
            print(f"Split into {len(docs)} chunks")

            # Map prompt - summarize each chunk
            map_prompt = PromptTemplate(
                template="""Write a concise summary of the following text section:

{text}

CONCISE SUMMARY:""",
                input_variables=["text"]
            )

            # Combine prompt - combine all summaries
            combine_prompt = PromptTemplate(
                template="""Write a comprehensive summary by combining these section summaries.
Include all important points and key details.

Section summaries:
{text}

FINAL COMPREHENSIVE SUMMARY:""",
                input_variables=["text"]
            )

            chain = load_summarize_chain(
                llm,
                chain_type="map_reduce",
                map_prompt=map_prompt,
                combine_prompt=combine_prompt,
                verbose=False
            )

            result = chain.invoke({"input_documents": docs})
            summary = result.get("output_text", str(result))

        print(f"Summary generated: {len(summary)} chars")

        return jsonify({
            "success": True,
            "summary": summary,
            "filename": filename,
            "original_length": len(text),
            "summary_length": len(summary),
            "method": "stuff" if len(text) <= STUFF_THRESHOLD else "map_reduce"
        })

    except Exception as e:
        print(f"Summarization error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/summarize/stream', methods=['POST'])
@require_auth
def summarize_document_stream():
    """
    Summarize a document with streaming response.
    Shows progress for large documents.
    """
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    try:
        data = request.json
        text = data.get('text', '')
        filename = data.get('filename', 'document')
        model = data.get('model', DEFAULT_MODEL)

        if not text:
            return jsonify({"error": "No text provided"}), 400

        def generate():
            try:
                # Send start event
                yield f"data: {json.dumps({'status': 'starting', 'filename': filename})}\n\n"

                llm = ChatOllama(
                    model=model,
                    base_url="http://localhost:11434",
                    temperature=0.3,
                )

                STUFF_THRESHOLD = 8000

                if len(text) <= STUFF_THRESHOLD:
                    yield f"data: {json.dumps({'status': 'processing', 'message': 'Generating summary...'})}\n\n"

                    # Direct prompt for streaming
                    prompt = f"""Write a comprehensive summary of the following document.
Include the main points, key findings, and important details.

Document:
{text}

SUMMARY:"""

                    # Stream the response
                    full_summary = ""
                    for chunk in llm.stream(prompt):
                        content = chunk.content if hasattr(chunk, 'content') else str(chunk)
                        full_summary += content
                        yield f"data: {json.dumps({'content': content})}\n\n"

                else:
                    # For large docs, summarize in chunks then combine
                    text_splitter = RecursiveCharacterTextSplitter(
                        chunk_size=4000,
                        chunk_overlap=500
                    )
                    chunks = text_splitter.split_text(text)

                    yield f"data: {json.dumps({'status': 'processing', 'message': f'Processing {len(chunks)} sections...'})}\n\n"

                    # Summarize each chunk
                    chunk_summaries = []
                    for i, chunk in enumerate(chunks):
                        yield f"data: {json.dumps({'status': 'chunk', 'current': i+1, 'total': len(chunks)})}\n\n"

                        chunk_prompt = f"Summarize this section concisely:\n\n{chunk}\n\nSUMMARY:"
                        chunk_summary = ""
                        for resp in llm.stream(chunk_prompt):
                            chunk_summary += resp.content if hasattr(resp, 'content') else str(resp)
                        chunk_summaries.append(chunk_summary)

                    # Combine summaries
                    yield f"data: {json.dumps({'status': 'combining', 'message': 'Creating final summary...'})}\n\n"

                    combined = "\n\n".join(chunk_summaries)
                    final_prompt = f"""Combine these section summaries into one comprehensive summary:

{combined}

FINAL SUMMARY:"""

                    for chunk in llm.stream(final_prompt):
                        content = chunk.content if hasattr(chunk, 'content') else str(chunk)
                        yield f"data: {json.dumps({'content': content})}\n\n"

                yield f"data: {json.dumps({'status': 'done'})}\n\n"

            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"

        return Response(
            stream_with_context(generate()),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'X-Accel-Buffering': 'no'
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================================
# GENERATED FILE DOWNLOAD ENDPOINTS
# ============================================================================

@app.route('/api/download/<file_id>', methods=['GET'])
def download_generated_file(file_id):
    """
    Download a generated file by its ID.
    Files are generated by the AI using the generate_document tool.
    """
    try:
        file_info = DocumentGenerator.get_file(file_id)

        if not file_info:
            return jsonify({"error": "File not found or has expired"}), 404

        file_path = file_info.get('path')
        filename = file_info.get('filename')

        if not file_path or not os.path.exists(file_path):
            return jsonify({"error": "File not found on server"}), 404

        # Determine MIME type
        format = file_info.get('format', 'txt')
        mime_types = {
            'pdf': 'application/pdf',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'doc': 'application/msword',
            'txt': 'text/plain'
        }
        mimetype = mime_types.get(format, 'application/octet-stream')

        return send_file(
            file_path,
            mimetype=mimetype,
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        print(f"Error downloading file: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/generate-document', methods=['POST'])
def generate_document_endpoint():
    """
    Generate a document from content provided in the request.
    This is an alternative to using the AI tool - allows direct document generation.
    """
    try:
        data = request.json
        content = data.get('content', '')
        title = data.get('title', 'Document')
        format = data.get('format', 'pdf')

        if not content:
            return jsonify({"error": "Content is required"}), 400

        result = DocumentGenerator.generate_document(content, title, format)

        return jsonify({
            "success": True,
            "file_id": result["file_id"],
            "filename": result["filename"],
            "download_url": result["download_url"],
            "format": result["format"]
        })

    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        print(f"Error generating document: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ==================== FEEDBACK ENDPOINT ====================

@app.route('/api/feedback', methods=['POST'])
@require_auth
def submit_feedback():
    """
    Log user feedback on AI responses.
    Logs whether the response was good (thumbs up) or bad (thumbs down).
    """
    try:
        data = request.json
        message_id = data.get('messageId')
        rating = data.get('rating')  # 'good' or 'bad'
        model = data.get('model', 'unknown')
        conversation_id = data.get('conversationId', '')

        if not message_id or not rating:
            return jsonify({"error": "messageId and rating are required"}), 400

        if rating not in ['good', 'bad']:
            return jsonify({"error": "rating must be 'good' or 'bad'"}), 400

        # Get user info from session
        user_id = session.get('user_id', 'unknown')
        username = session.get('username', 'unknown')

        # Log the feedback
        feedback_log = {
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "username": username,
            "message_id": message_id,
            "conversation_id": conversation_id,
            "model": model,
            "rating": rating,
            "is_good": rating == 'good'
        }

        # Log to console (can be captured by log aggregators)
        print(f"[FEEDBACK] User: {username} (ID: {user_id}) | Model: {model} | Rating: {rating.upper()} | Message: {message_id}")

        # Also log to a dedicated feedback log file for easy analysis
        import json
        feedback_log_path = os.path.join(os.path.dirname(__file__), 'feedback.log')
        with open(feedback_log_path, 'a') as f:
            f.write(json.dumps(feedback_log) + '\n')

        return jsonify({
            "success": True,
            "message": f"Feedback recorded: {rating}"
        })

    except Exception as e:
        print(f"Error recording feedback: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ================== MINI VERSE ENDPOINTS ==================

@app.route('/api/miniverses', methods=['GET'])
@require_auth
def get_miniverses():
    """Get all Mini Verses for the current user."""
    try:
        user = get_current_user()
        miniverses = MiniVerseDatabase.get_user_mini_verses(user['id'])

        # Add document count and stats for each mini verse
        rag_service = get_miniverse_rag_service()
        for mv in miniverses:
            stats = rag_service.get_collection_stats(mv['id'])
            mv['document_count'] = stats['document_count']
            mv['chunk_count'] = stats['chunk_count']

        return jsonify({"success": True, "miniverses": miniverses})
    except Exception as e:
        print(f"Error getting Mini Verses: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses', methods=['POST'])
@require_auth
def create_miniverse():
    """Create a new Mini Verse."""
    try:
        user = get_current_user()
        data = request.json

        name = data.get('name')
        domain = data.get('domain')
        description = data.get('description', '')
        system_prompt = data.get('system_prompt', '')
        icon = data.get('icon', '🌐')
        color = data.get('color', '#10a37f')
        enable_web_search = data.get('enable_web_search', False)
        enable_agentic = data.get('enable_agentic', False)

        if not name or not domain:
            return jsonify({"error": "Name and domain are required"}), 400

        import uuid
        miniverse_id = str(uuid.uuid4())

        success = MiniVerseDatabase.create_mini_verse(
            miniverse_id, user['id'], name, domain,
            description, system_prompt, icon, color,
            enable_web_search, enable_agentic
        )

        if success:
            return jsonify({
                "success": True,
                "miniverse_id": miniverse_id,
                "message": f"Mini Verse '{name}' created"
            })
        else:
            return jsonify({"error": "Failed to create Mini Verse"}), 500
    except Exception as e:
        print(f"Error creating Mini Verse: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>', methods=['GET'])
@require_auth
def get_miniverse(miniverse_id):
    """Get a specific Mini Verse with its documents and URLs."""
    try:
        user = get_current_user()
        miniverse = MiniVerseDatabase.get_mini_verse(miniverse_id, user['id'])

        if not miniverse:
            return jsonify({"error": "Mini Verse not found"}), 404

        # Get documents, URLs, and stats
        documents = MiniVerseDatabase.get_mini_verse_documents(miniverse_id, user['id'])
        urls = MiniVerseDatabase.get_mini_verse_urls(miniverse_id, user['id'])
        rag_service = get_miniverse_rag_service()
        stats = rag_service.get_collection_stats(miniverse_id)

        miniverse['documents'] = documents
        miniverse['urls'] = urls
        miniverse['stats'] = stats

        return jsonify({"success": True, "miniverse": miniverse})
    except Exception as e:
        print(f"Error getting Mini Verse: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>', methods=['PUT'])
@require_auth
def update_miniverse(miniverse_id):
    """Update a Mini Verse. Only the owner can update."""
    try:
        user = get_current_user()
        data = request.json

        success = MiniVerseDatabase.update_mini_verse(
            miniverse_id, user['id'],
            name=data.get('name'),
            description=data.get('description'),
            domain=data.get('domain'),
            system_prompt=data.get('system_prompt'),
            icon=data.get('icon'),
            color=data.get('color'),
            enable_web_search=data.get('enable_web_search'),
            enable_agentic=data.get('enable_agentic'),
            is_shared=data.get('is_shared')
        )

        if success:
            return jsonify({"success": True, "message": "Mini Verse updated"})
        else:
            return jsonify({"error": "Failed to update Mini Verse"}), 500
    except Exception as e:
        print(f"Error updating Mini Verse: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/share', methods=['POST'])
@require_auth
def toggle_miniverse_share(miniverse_id):
    """Toggle sharing status of a Mini Verse. Only the owner can share."""
    try:
        user = get_current_user()
        data = request.json
        is_shared = data.get('is_shared', False)

        success = MiniVerseDatabase.update_mini_verse(
            miniverse_id, user['id'],
            is_shared=is_shared
        )

        if success:
            status = "shared with all users" if is_shared else "made private"
            return jsonify({"success": True, "message": f"Mini Verse {status}", "is_shared": is_shared})
        else:
            return jsonify({"error": "Failed to update sharing. You must be the owner."}), 403
    except Exception as e:
        print(f"Error toggling Mini Verse share: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/favorite', methods=['POST'])
@require_auth
def toggle_miniverse_favorite(miniverse_id):
    """Toggle favorite status of a Mini Verse. Any user can favorite a shared Mini Verse."""
    try:
        user = get_current_user()

        # Verify the Mini Verse exists and is accessible (owned or shared)
        miniverse = MiniVerseDatabase.get_mini_verse(miniverse_id, user['id'])
        if not miniverse:
            return jsonify({"error": "Mini Verse not found or not accessible"}), 404

        # Toggle favorite status
        is_favorited = MiniVerseDatabase.toggle_favorite(miniverse_id, user['id'])

        status = "added to favorites" if is_favorited else "removed from favorites"
        return jsonify({
            "success": True,
            "message": f"Mini Verse {status}",
            "is_favorited": is_favorited
        })
    except Exception as e:
        print(f"Error toggling Mini Verse favorite: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/shared', methods=['GET'])
@require_auth
def get_shared_miniverses():
    """Get all shared Mini Verses."""
    try:
        shared = MiniVerseDatabase.get_shared_mini_verses()
        return jsonify({"success": True, "miniverses": shared})
    except Exception as e:
        print(f"Error getting shared Mini Verses: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>', methods=['DELETE'])
@require_auth
def delete_miniverse(miniverse_id):
    """Delete a Mini Verse and all its data."""
    try:
        user = get_current_user()

        # Delete from database
        success = MiniVerseDatabase.delete_mini_verse(miniverse_id, user['id'])

        # Delete vector collection
        rag_service = get_miniverse_rag_service()
        rag_service.delete_collection(miniverse_id)

        if success:
            return jsonify({"success": True, "message": "Mini Verse deleted"})
        else:
            return jsonify({"error": "Failed to delete Mini Verse"}), 500
    except Exception as e:
        print(f"Error deleting Mini Verse: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/documents', methods=['POST'])
@require_auth
def upload_miniverse_document(miniverse_id):
    """Upload and index a document to a Mini Verse."""
    try:
        user = get_current_user()

        # Verify Mini Verse exists and belongs to user
        miniverse = MiniVerseDatabase.get_mini_verse(miniverse_id, user['id'])
        if not miniverse:
            return jsonify({"error": "Mini Verse not found"}), 404

        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400

        # Check if file type is supported
        if not FileProcessor.is_supported(file.filename):
            return jsonify({"error": f"File type not supported"}), 400

        file_content = file.read()
        model = request.form.get('model')

        # Process file to extract text
        result = FileProcessor.process_file(file.filename, file_content, model)

        if not result['success']:
            return jsonify({"error": result.get('error', 'Failed to process file')}), 400

        text = result['text']
        image_descriptions = None
        has_images = False

        # Check for image descriptions in PDF processing
        if '[Images on this page]' in text:
            has_images = True
            # Extract image descriptions for separate indexing
            import re
            img_pattern = r'Image \d+: (.+?)(?=\n|$)'
            image_matches = re.findall(img_pattern, text)
            if image_matches:
                image_descriptions = '\n'.join(image_matches)

        # Index document in Mini Verse RAG
        rag_service = get_miniverse_rag_service()
        index_result = rag_service.index_document(
            miniverse_id, text, file.filename, user['id'], image_descriptions
        )

        if not index_result['success']:
            return jsonify({"error": index_result.get('error', 'Failed to index document')}), 500

        # Save document metadata to database
        MiniVerseDatabase.add_document(
            miniverse_id, index_result['doc_id'], user['id'],
            file.filename, len(file_content), len(text),
            index_result['chunks'], has_images=has_images,
            image_descriptions=image_descriptions
        )

        return jsonify({
            "success": True,
            "doc_id": index_result['doc_id'],
            "chunks": index_result['chunks'],
            "filename": file.filename,
            "has_images": has_images,
            "message": f"Document indexed with {index_result['chunks']} chunks"
        })
    except Exception as e:
        print(f"Error uploading Mini Verse document: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/documents/<doc_id>', methods=['DELETE'])
@require_auth
def delete_miniverse_document(miniverse_id, doc_id):
    """Delete a document from a Mini Verse."""
    try:
        user = get_current_user()

        # Delete from database
        success = MiniVerseDatabase.delete_document(doc_id, miniverse_id, user['id'])

        # Delete from vector store
        rag_service = get_miniverse_rag_service()
        rag_service.delete_document(miniverse_id, doc_id)

        if success:
            return jsonify({"success": True, "message": "Document deleted"})
        else:
            return jsonify({"error": "Failed to delete document"}), 500
    except Exception as e:
        print(f"Error deleting Mini Verse document: {str(e)}")
        return jsonify({"error": str(e)}), 500


# URL Management Endpoints
@app.route('/api/miniverses/<miniverse_id>/urls', methods=['GET'])
@require_auth
def get_miniverse_urls(miniverse_id):
    """Get all URLs in a Mini Verse."""
    try:
        user = get_current_user()
        urls = MiniVerseDatabase.get_mini_verse_urls(miniverse_id, user['id'])
        return jsonify({"success": True, "urls": urls})
    except Exception as e:
        print(f"Error getting Mini Verse URLs: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/urls', methods=['POST'])
@require_auth
def add_miniverse_url(miniverse_id):
    """Add and index a URL to a Mini Verse."""
    try:
        user = get_current_user()
        data = request.get_json()
        url = data.get('url')

        if not url:
            return jsonify({"error": "URL is required"}), 400

        # Validate URL format
        from urllib.parse import urlparse
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return jsonify({"error": "Invalid URL format"}), 400

        # Add URL to database with pending status
        url_id = MiniVerseDatabase.add_url(miniverse_id, user['id'], url)
        if not url_id:
            return jsonify({"error": "Failed to add URL"}), 500

        # Fetch and index URL content
        rag_service = get_miniverse_rag_service()
        result = rag_service.index_url(miniverse_id, url, user['id'])

        if result.get("success"):
            # Update URL status in database
            MiniVerseDatabase.update_url_status(
                url_id,
                status="indexed",
                title=result.get("title"),
                content_length=result.get("content_length"),
                chunk_count=result.get("chunks"),
            )
            return jsonify({
                "success": True,
                "url_id": url_id,
                "title": result.get("title"),
                "chunks": result.get("chunks"),
                "content_length": result.get("content_length"),
                "url_data": {
                    "id": url_id,
                    "url": url,
                    "title": result.get("title"),
                    "content_length": result.get("content_length"),
                    "chunk_count": result.get("chunks"),
                    "status": "indexed",
                }
            })
        else:
            # Update URL status with error
            MiniVerseDatabase.update_url_status(
                url_id,
                status="error",
                error_message=result.get("error"),
            )
            return jsonify({"error": result.get("error")}), 500

    except Exception as e:
        print(f"Error adding URL to Mini Verse: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/urls/<int:url_id>', methods=['DELETE'])
@require_auth
def delete_miniverse_url(miniverse_id, url_id):
    """Delete a URL from a Mini Verse."""
    try:
        user = get_current_user()

        # Get URL to find doc_id for vector store deletion
        url_record = MiniVerseDatabase.get_url_by_id(url_id)
        if url_record:
            # Delete from vector store
            rag_service = get_miniverse_rag_service()
            doc_id = rag_service.generate_url_id(url_record['url'])
            rag_service.delete_url(miniverse_id, doc_id)

        # Delete from database
        success = MiniVerseDatabase.delete_url(url_id, miniverse_id, user['id'])

        if success:
            return jsonify({"success": True, "message": "URL deleted"})
        else:
            return jsonify({"error": "Failed to delete URL"}), 500
    except Exception as e:
        print(f"Error deleting Mini Verse URL: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/urls/<int:url_id>/refresh', methods=['POST'])
@require_auth
def refresh_miniverse_url(miniverse_id, url_id):
    """Re-fetch and re-index a URL's content."""
    try:
        user = get_current_user()

        # Get URL record
        url_record = MiniVerseDatabase.get_url_by_id(url_id)
        if not url_record:
            return jsonify({"error": "URL not found"}), 404

        url = url_record['url']

        # Re-index with force refresh
        rag_service = get_miniverse_rag_service()
        result = rag_service.index_url(miniverse_id, url, user['id'], force_refresh=True)

        if result.get("success"):
            MiniVerseDatabase.update_url_status(
                url_id,
                status="indexed",
                title=result.get("title"),
                content_length=result.get("content_length"),
                chunk_count=result.get("chunks"),
            )
            return jsonify({
                "success": True,
                "title": result.get("title"),
                "chunks": result.get("chunks"),
                "content_length": result.get("content_length"),
            })
        else:
            MiniVerseDatabase.update_url_status(
                url_id,
                status="error",
                error_message=result.get("error"),
            )
            return jsonify({"error": result.get("error")}), 500

    except Exception as e:
        print(f"Error refreshing Mini Verse URL: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/conversations', methods=['GET'])
@require_auth
def get_miniverse_conversations(miniverse_id):
    """Get all conversations in a Mini Verse."""
    try:
        user = get_current_user()
        conversations = MiniVerseDatabase.get_mini_verse_conversations(miniverse_id, user['id'])
        return jsonify({"success": True, "conversations": conversations})
    except Exception as e:
        print(f"Error getting Mini Verse conversations: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/conversations', methods=['POST'])
@require_auth
def create_miniverse_conversation(miniverse_id):
    """Create a new conversation in a Mini Verse."""
    try:
        user = get_current_user()
        data = request.json

        import uuid
        conversation_id = data.get('id', str(uuid.uuid4()))
        title = data.get('title', 'New Chat')

        success = MiniVerseDatabase.create_conversation(
            conversation_id, miniverse_id, user['id'], title
        )

        if success:
            return jsonify({
                "success": True,
                "conversation_id": conversation_id,
                "message": "Conversation created"
            })
        else:
            return jsonify({"error": "Failed to create conversation"}), 500
    except Exception as e:
        print(f"Error creating Mini Verse conversation: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/conversations/<conversation_id>/messages', methods=['GET'])
@require_auth
def get_miniverse_messages(miniverse_id, conversation_id):
    """Get all messages in a Mini Verse conversation."""
    try:
        messages = MiniVerseDatabase.get_conversation_messages(conversation_id)
        return jsonify({"success": True, "messages": messages})
    except Exception as e:
        print(f"Error getting Mini Verse messages: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/enhance-prompt', methods=['POST'])
@require_auth
def miniverse_enhance_prompt(miniverse_id):
    """
    Enhance a user prompt for the specific Mini Verse domain.
    Uses the Mini Verse's system prompt and knowledge base context.
    """
    try:
        user = get_current_user()
        data = request.json

        prompt = data.get('prompt', '')
        if not prompt:
            return jsonify({"error": "No prompt provided"}), 400

        # Get Mini Verse details
        miniverse = MiniVerseDatabase.get_mini_verse(miniverse_id, user['id'])
        if not miniverse:
            return jsonify({"error": "Mini Verse not found"}), 404

        domain = miniverse.get('domain', 'general')
        mv_name = miniverse.get('name', 'Mini Verse')

        # Get relevant context from Mini Verse knowledge base
        rag_service = get_miniverse_rag_service()
        context = rag_service.build_rag_context(miniverse_id, prompt, user['id'], include_sources=False)

        # Build enhancement prompt
        enhancement_system = f"""You are a prompt enhancement assistant for a specialized {domain} environment called "{mv_name}".

Your task is to improve user prompts to be more effective for this domain. The enhanced prompt should:
1. Be more specific and detailed
2. Include relevant domain terminology
3. Be structured for optimal AI response
4. Consider the available knowledge base context

Available knowledge context:
{context if context else 'No specific documents loaded yet.'}

Respond ONLY with the enhanced prompt, nothing else. Do not include any explanation or preamble."""

        # Use LLM to enhance the prompt
        model = data.get('model', DEFAULT_MODEL)
        llm = ChatOllama(
            model=model,
            base_url=DEFAULT_BASE_URL,
            temperature=0.7,
        )

        messages = [
            SystemMessage(content=enhancement_system),
            HumanMessage(content=f"Enhance this prompt for the {domain} domain:\n\n{prompt}")
        ]

        response = llm.invoke(messages)
        enhanced_prompt = response.content.strip()

        return jsonify({
            "success": True,
            "original_prompt": prompt,
            "enhanced_prompt": enhanced_prompt,
            "domain": domain
        })
    except Exception as e:
        print(f"Error enhancing prompt: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/chat/stream', methods=['POST'])
@require_auth
def miniverse_chat_stream(miniverse_id):
    """Handle streaming chat for Mini Verse with RAG context and optional web search."""
    try:
        user = get_current_user()
        data = request.json

        messages = data.get('messages', [])
        model = data.get('model', DEFAULT_MODEL)
        temperature = data.get('temperature', 0.3)
        conversation_id = data.get('conversationId')
        use_rag = data.get('useRag', True)

        if not messages:
            return jsonify({"error": "No messages provided"}), 400

        # Get Mini Verse details
        miniverse = MiniVerseDatabase.get_mini_verse(miniverse_id, user['id'])
        if not miniverse:
            return jsonify({"error": "Mini Verse not found"}), 404

        # Check if web search is enabled for this Mini Verse
        enable_web_search = miniverse.get('enable_web_search', False)

        # Get the last user message for RAG query and web search
        last_user_msg = None
        for msg in reversed(messages):
            if msg.get('role') == 'user':
                last_user_msg = msg.get('content', '')
                break

        # Build RAG context if enabled (from documents and URLs)
        rag_context = ""
        if use_rag and last_user_msg:
            rag_service = get_miniverse_rag_service()
            rag_context = rag_service.build_rag_context(
                miniverse_id, last_user_msg, user['id']
            )

        # Perform web search if enabled
        web_search_context = ""
        search_results = None
        if enable_web_search and last_user_msg:
            print(f"=== MINI VERSE WEB SEARCH ===")
            print(f"Search query: {last_user_msg}")
            search_results = WebSearchTool.search(
                query=last_user_msg,
                max_results=5,
                timelimit='m'
            )
            if search_results.get('success'):
                web_search_context = WebSearchTool.format_search_results_for_context(search_results)
                print(f"Found {search_results.get('count', 0)} search results")

        # Build system message with Mini Verse context
        domain = miniverse.get('domain', 'general')
        mv_name = miniverse.get('name', 'Mini Verse')
        custom_system = miniverse.get('system_prompt', '')

        system_content = f"""You are an AI assistant specialized in {domain}. You are part of "{mv_name}".

{custom_system if custom_system else f'Help the user with {domain}-related questions and tasks.'}"""

        if rag_context:
            system_content += f"\n\n{rag_context}\n\nWhen referencing information from the knowledge base, cite the source document when available."

        if web_search_context:
            system_content += f"\n\n### Live Web Search Results\n{web_search_context}\n\nUse these search results to provide current, accurate information. Cite sources when appropriate."

        # Build LangChain messages
        lc_messages = [SystemMessage(content=system_content)]

        for msg in messages:
            role = msg.get('role', '')
            content = msg.get('content', '')
            if role == 'user':
                lc_messages.append(HumanMessage(content=content))
            elif role == 'assistant':
                lc_messages.append(AIMessage(content=content))

        # Create streaming response
        def generate():
            nonlocal search_results
            try:
                # Send search results first if web search was performed
                if search_results and search_results.get('success'):
                    search_event = json.dumps({
                        'searchResults': search_results.get('results', []),
                        'searchQuery': last_user_msg
                    })
                    yield f"data: {search_event}\n\n"

                llm = ChatOllama(
                    model=model,
                    base_url=DEFAULT_BASE_URL,
                    temperature=temperature,
                    streaming=True,
                )

                full_response = ""
                for chunk in llm.stream(lc_messages):
                    if hasattr(chunk, 'content') and chunk.content:
                        full_response += chunk.content
                        yield f"data: {json.dumps({'content': chunk.content, 'done': False})}\n\n"

                # Append sources if web search was used
                if search_results and search_results.get('success'):
                    sources_text = "\n\n---\n**Sources:**\n"
                    for idx, result in enumerate(search_results.get('results', []), 1):
                        sources_text += f"{idx}. [{result['title']}]({result['url']})\n"
                    yield f"data: {json.dumps({'content': sources_text, 'done': False})}\n\n"
                    full_response += sources_text

                # Save assistant message if conversation exists
                if conversation_id:
                    import uuid
                    msg_id = str(uuid.uuid4())
                    timestamp = int(__import__('time').time() * 1000)
                    MiniVerseDatabase.save_message(
                        conversation_id, msg_id, 'assistant',
                        full_response, timestamp
                    )

                yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"

            except Exception as e:
                print(f"Streaming error: {str(e)}")
                yield f"data: {json.dumps({'error': str(e), 'done': True})}\n\n"

        return Response(
            stream_with_context(generate()),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'X-Accel-Buffering': 'no',
            }
        )
    except Exception as e:
        print(f"Error in Mini Verse chat: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/test', methods=['POST'])
@require_auth
def test_miniverse_config():
    """
    Test a Mini Verse configuration before saving.
    Allows users to preview how their setup will respond.
    """
    try:
        user = get_current_user()
        data = request.json

        test_query = data.get('test_query', 'Hello, how can you help me?')
        system_prompt = data.get('system_prompt', '')
        domain = data.get('domain', 'custom')
        name = data.get('name', 'Test Mini Verse')
        enable_web_search = data.get('enable_web_search', False)

        # Optional: test with uploaded document content or URL content
        test_content = data.get('test_content', '')  # Sample content to use as context

        # Build context
        context = ""
        if test_content:
            context = f"\n\n### Knowledge Base Sample\n{test_content[:2000]}"  # Limit size

        # Perform web search if enabled
        web_search_context = ""
        if enable_web_search:
            search_results = WebSearchTool.search(
                query=test_query,
                max_results=3
            )
            if search_results.get('success'):
                web_search_context = WebSearchTool.format_search_results_for_context(search_results)

        # Build system message
        system_content = f"""You are an AI assistant specialized in {domain}. You are part of "{name}".

{system_prompt if system_prompt else f'Help the user with {domain}-related questions and tasks.'}"""

        if context:
            system_content += f"{context}\n\nUse the knowledge base to answer questions when relevant."

        if web_search_context:
            system_content += f"\n\n### Web Search Results\n{web_search_context}"

        # Generate response
        lc_messages = [
            SystemMessage(content=system_content),
            HumanMessage(content=test_query)
        ]

        llm = ChatOllama(
            model=DEFAULT_MODEL,
            base_url=DEFAULT_BASE_URL,
            temperature=0.3,
        )

        response = llm.invoke(lc_messages)

        return jsonify({
            "success": True,
            "test_query": test_query,
            "response": response.content,
            "system_prompt_used": system_content[:500] + "..." if len(system_content) > 500 else system_content,
            "web_search_enabled": enable_web_search,
            "web_search_results": bool(web_search_context),
        })
    except Exception as e:
        print(f"Error testing Mini Verse config: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ═══════════════════════════════════════════════════════════════════════════════
# MODEL COMPARISON ENDPOINT - Parallel inference from multiple models
# ═══════════════════════════════════════════════════════════════════════════════

@app.route('/api/chat/compare', methods=['POST'])
@require_auth
def chat_compare_stream():
    """
    Compare responses from multiple models in parallel.
    Streams responses from 2-4 models simultaneously with performance metrics.
    """
    try:
        data = request.json
        prompt = data.get('prompt', '').strip()
        models = data.get('models', [])
        temperature = data.get('temperature', 0.3)

        if not prompt:
            return jsonify({"error": "No prompt provided"}), 400

        if not models or len(models) < 2:
            return jsonify({"error": "At least 2 models required for comparison"}), 400

        if len(models) > 4:
            return jsonify({"error": "Maximum 4 models allowed for comparison"}), 400

        # Validate models are available
        try:
            client = ollama.Client(host=DEFAULT_BASE_URL)
            models_list = client.list().get('models', [])
            # Handle both dict and object formats from Ollama client
            available_models = []
            for m in models_list:
                if isinstance(m, dict):
                    available_models.append(m.get('name') or m.get('model', ''))
                else:
                    # Object format - use model attribute
                    available_models.append(getattr(m, 'model', getattr(m, 'name', '')))

            for model in models:
                if model not in available_models:
                    return jsonify({"error": f"Model '{model}' is not available"}), 400
        except Exception as e:
            return jsonify({"error": f"Error validating models: {str(e)}"}), 500

        import time
        import threading
        from queue import Queue

        # Create a queue for each model to stream results
        results_queue = Queue()
        completion_events = {model: threading.Event() for model in models}

        def stream_model_response(model_name: str, prompt_text: str, temp: float):
            """Stream response from a single model and put chunks in queue."""
            start_time = time.time()
            first_token_time = None
            token_count = 0
            full_content = ""

            try:
                client = ollama.Client(host=DEFAULT_BASE_URL)

                # Send start event
                results_queue.put({
                    'model': model_name,
                    'type': 'start',
                    'timestamp': time.time()
                })

                # Stream the response
                stream = client.chat(
                    model=model_name,
                    messages=[
                        {'role': 'system', 'content': CHATVERSE_SYSTEM_PROMPT},
                        {'role': 'user', 'content': prompt_text}
                    ],
                    stream=True,
                    options={
                        'temperature': temp,
                        'num_ctx': DEFAULT_CONTEXT_LENGTH,
                    }
                )

                for chunk in stream:
                    if 'message' in chunk:
                        content = chunk['message'].get('content', '')
                        if content:
                            if first_token_time is None:
                                first_token_time = time.time()

                            token_count += 1
                            full_content += content

                            results_queue.put({
                                'model': model_name,
                                'type': 'content',
                                'content': content,
                                'timestamp': time.time()
                            })

                # Calculate metrics
                end_time = time.time()
                total_time = end_time - start_time
                time_to_first_token = (first_token_time - start_time) if first_token_time else 0
                tokens_per_second = token_count / total_time if total_time > 0 else 0

                # Send completion event with metrics
                results_queue.put({
                    'model': model_name,
                    'type': 'complete',
                    'metrics': {
                        'total_time': round(total_time, 2),
                        'time_to_first_token': round(time_to_first_token, 2),
                        'token_count': token_count,
                        'tokens_per_second': round(tokens_per_second, 1),
                        'response_length': len(full_content)
                    },
                    'timestamp': time.time()
                })

            except Exception as e:
                results_queue.put({
                    'model': model_name,
                    'type': 'error',
                    'error': str(e),
                    'timestamp': time.time()
                })

            finally:
                completion_events[model_name].set()

        # Start threads for each model
        threads = []
        for model in models:
            t = threading.Thread(
                target=stream_model_response,
                args=(model, prompt, temperature)
            )
            t.daemon = True
            t.start()
            threads.append(t)

        def generate():
            """Generator function for SSE streaming."""
            completed_models = set()

            while len(completed_models) < len(models):
                try:
                    # Get next result with timeout
                    result = results_queue.get(timeout=0.1)
                    yield f"data: {json.dumps(result)}\n\n"

                    if result['type'] in ('complete', 'error'):
                        completed_models.add(result['model'])

                except Exception:
                    # Queue timeout - check if all models are done
                    all_done = all(event.is_set() for event in completion_events.values())
                    if all_done:
                        # Drain remaining items from queue
                        while not results_queue.empty():
                            try:
                                result = results_queue.get_nowait()
                                yield f"data: {json.dumps(result)}\n\n"
                                if result['type'] in ('complete', 'error'):
                                    completed_models.add(result['model'])
                            except Exception:
                                break
                        break

            # Send final done signal
            yield f"data: {json.dumps({'type': 'done', 'models': models})}\n\n"

        return Response(
            stream_with_context(generate()),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'X-Accel-Buffering': 'no'
            }
        )

    except Exception as e:
        print(f"Error in model comparison: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    # Check if we should run in production mode (parallel inference)
    if '--production' in sys.argv or '-p' in sys.argv:
        # Production mode: Use gevent for true async parallel inference
        # This is required for concurrent multi-user streaming inference
        print("🚀 Starting in PRODUCTION mode with parallel inference support...")
        print("   Debug: OFF")

        if GEVENT_ENABLED:
            from gevent.pywsgi import WSGIServer

            app.debug = False
            http_server = WSGIServer(('127.0.0.1', 5000), app)
            print("   ✓ Gevent async server - supports parallel streaming")
            print("   Server ready at http://127.0.0.1:5000")
            http_server.serve_forever()
        else:
            print("   ⚠️  gevent not available, falling back to waitress...")
            try:
                import waitress
                app.debug = False
                print("   ✓ Waitress server - supports parallel requests")
                print("   Server ready at http://127.0.0.1:5000")
                waitress.serve(app, host='127.0.0.1', port=5000, threads=8)
            except ImportError:
                print("   ⚠️  waitress not installed, using threaded werkzeug...")
                from werkzeug.serving import make_server
                app.debug = False
                server = make_server('127.0.0.1', 5000, app, threaded=True)
                print("   Server ready at http://127.0.0.1:5000")
                server.serve_forever()
    else:
        # Development mode: Still use threading but with debug off for better parallelism
        print("⚠️  Starting in DEVELOPMENT mode")
        print("   For best parallel inference, use: python3 app.py --production")
        print("   Install: pip install gevent or pip install waitress")
        app.run(debug=False, host='127.0.0.1', port=5000, threaded=True)

