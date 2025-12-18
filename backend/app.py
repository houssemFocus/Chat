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
from flask import Flask, request, jsonify, Response, stream_with_context, send_file
from flask_cors import CORS
import ollama
from file_processors import FileProcessor
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from database import UserDatabase, TokenDatabase, ConversationDatabase, FileDatabase, SharedConversationDatabase
from auth_middleware import require_auth, require_admin, get_current_user, set_user_session, clear_user_session
from file_storage import FileStorage
from web_search import WebSearchTool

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
# and stays focused on the request without exceeding it
CHATVERSE_SYSTEM_PROMPT = """You are ChatVerse, a helpful and accurate AI assistant.

Instructions:
1. If the user specifies a language to respond in, use that language.
2. If no language is specified, respond in the same language as the user's message.
3. Be accurate and concise. Respond only to what is asked - do not exceed the scope of the request.
4. Provide direct, helpful answers without unnecessary elaboration."""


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
    """Register a new user - requires hardcoded token."""
    try:
        data = request.json
        username = data.get('username')
        password = data.get('password')
        token = data.get('token')

        if not username or not password:
            return jsonify({"error": "Username and password required"}), 400

        if not token:
            return jsonify({"error": "Token required"}), 400

        # Trim whitespace from token
        token = token.strip()

        # Import the hardcoded token from database module
        from database import HARDCODED_AUTH_TOKEN

        # Validate token before allowing registration
        if token != HARDCODED_AUTH_TOKEN:
            return jsonify({"error": "Invalid authentication token"}), 401

        if len(password) < 6:
            return jsonify({"error": "Password must be at least 6 characters"}), 400

        user = UserDatabase.create_user(username, password)

        if not user:
            return jsonify({"error": "Username already taken"}), 400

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


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Handle file upload and extract text content."""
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

        # Read file content
        file_content = file.read()

        # Process the file with optional model parameter
        result = FileProcessor.process_file(file.filename, file_content, model)

        if result['success']:
            return jsonify({
                "success": True,
                "filename": result['filename'],
                "text": result['text'],
                "size": result['size'],
                "type": result['type']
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


@app.route('/api/chat/stream', methods=['POST'])
def chat_stream():
    """Handle streaming chat completion requests using LangChain ChatOllama."""
    try:
        data = request.json
        messages = data.get('messages', [])
        model = data.get('model', DEFAULT_MODEL)
        web_search_enabled = data.get('webSearch', False)
        temperature = data.get('temperature', 0.3)  # Default to 0.3 if not provided

        if not messages:
            return jsonify({"error": "No messages provided"}), 400

        def generate():
            try:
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

                                # Add text content if present, with image instruction prefix
                                image_instruction = "[Use the following provided image(s) to answer the user's request accurately. Analyze the visual content carefully.]"
                                if content:
                                    multimodal_content.append({
                                        "type": "text",
                                        "text": f"{content}\n\n{image_instruction}"
                                    })
                                else:
                                    multimodal_content.append({
                                        "type": "text",
                                        "text": f"Please analyze the following image(s):\n\n{image_instruction}"
                                    })

                                # Add image content
                                for att in attachments:
                                    if att.get('isImage', False) and att.get('imageData'):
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

                # Initialize ChatOllama with streaming
                # Enable reasoning extraction for models that support it
                # When reasoning=True, thinking is captured in additional_kwargs['reasoning_content']
                # Some models (like Gemma) don't support reasoning, so we'll retry without it if needed
                reasoning_enabled = True

                def create_llm(with_reasoning=True):
                    return ChatOllama(
                        model=model,
                        base_url=DEFAULT_BASE_URL,
                        temperature=temperature,
                        num_ctx=DEFAULT_CONTEXT_LENGTH,  # Prevent hallucinations in long conversations
                        reasoning=with_reasoning,  # Extract thinking/reasoning blocks
                    )

                llm = create_llm(with_reasoning=True)

                # Stream the response
                chunk_count = 0
                # print("=== DEBUG: Starting to stream response ===")
                # print(f"DEBUG: Model: {model}, Reasoning enabled: {reasoning_enabled}")

                # Try to stream with reasoning, retry without if model doesn't support it
                try:
                    stream_iterator = llm.stream(langchain_messages)
                    # Try to get the first chunk to detect if reasoning is supported
                    first_chunk = next(stream_iterator)
                    # If we got here, reasoning is supported (or at least didn't error)
                    # Process the first chunk and then continue with the rest
                    from itertools import chain
                    full_stream = chain([first_chunk], stream_iterator)
                except Exception as reasoning_error:
                    error_msg = str(reasoning_error).lower()
                    if "does not support thinking" in error_msg or "does not support reasoning" in error_msg:
                        # print(f"DEBUG: Model {model} does not support reasoning, retrying without it...")
                        reasoning_enabled = False
                        llm = create_llm(with_reasoning=False)
                        full_stream = llm.stream(langchain_messages)
                    else:
                        # Re-raise if it's a different error
                        raise reasoning_error

                for chunk in full_stream:
                    chunk_count += 1

                    # Check for reasoning content in additional_kwargs
                    # When reasoning=True, thinking is in additional_kwargs['reasoning_content']
                    if hasattr(chunk, 'additional_kwargs') and chunk.additional_kwargs:
                        reasoning_content = chunk.additional_kwargs.get('reasoning_content')
                        if reasoning_content:
                            data = json.dumps({'thinking': reasoning_content, 'done': False})
                            yield f"data: {data}\n\n"

                    # Send regular content
                    if hasattr(chunk, 'content') and chunk.content:
                        # Check if content is a list (multimodal/structured response)
                        if isinstance(chunk.content, list):
                            for idx, item in enumerate(chunk.content):
                                if isinstance(item, dict):
                                    # Handle text content
                                    if item.get('type') == 'text':
                                        text_content = item.get('text', '')
                                        if text_content:
                                            data = json.dumps({'content': text_content, 'done': False})
                                            yield f"data: {data}\n\n"
                        else:
                            # Regular string content
                            data = json.dumps({'content': chunk.content, 'done': False})
                            yield f"data: {data}\n\n"

                # If web search was used, append sources at the end
                if search_context and search_results.get('success'):
                    sources_text = "\n\n---\n**Sources:**\n"
                    for idx, result in enumerate(search_results.get('results', []), 1):
                        sources_text += f"{idx}. [{result['title']}]({result['url']})\n"

                    # Send sources as final content
                    data = json.dumps({'content': sources_text, 'done': False})
                    yield f"data: {data}\n\n"

                # Send completion signal
                yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"
                yield "data: [DONE]\n\n"
                # print("=== STREAMING COMPLETE ===")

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

        # Delete files from file system
        FileStorage.delete_conversation_files(user['id'], conversation_id)

        # Delete conversation from database (cascades to messages and files)
        success = ConversationDatabase.delete_conversation(conversation_id, user['id'])

        if success:
            return jsonify({"success": True})
        else:
            return jsonify({"error": "Conversation not found"}), 404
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
                    # Save new file
                    safe_filename, file_path = FileStorage.save_file(
                        user['id'],
                        file_content,
                        attachment['filename'],
                        conversation_id
                    )

                    # Save file metadata to database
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
                        file_hash=file_hash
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

        # Save file to storage
        safe_filename, file_path = FileStorage.save_file(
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

        # Save file metadata to database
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
            file_hash=file_hash
        )

        if file_id:
            return jsonify({
                "success": True,
                "file_id": file_id,
                "filename": safe_filename,
                "original_filename": file.filename,
                "size": len(file_content),
                "image_description": image_description,
                "already_exists": False
            })
        else:
            return jsonify({"error": "Failed to save file"}), 500
    except Exception as e:
        print(f"Error uploading file: {str(e)}")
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

