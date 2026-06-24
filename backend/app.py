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
import threading
from datetime import datetime, timedelta
from io import BytesIO
from flask import Flask, request, jsonify, Response, stream_with_context, send_file, session
from flask_cors import CORS
from file_processors import FileProcessor
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from database_oracle import UserDatabase, TokenDatabase, ConversationDatabase, FileDatabase, SharedConversationDatabase, RAGDatabase, MiniVerseDatabase, SystemSettingsDatabase, init_database
from auth_middleware import require_auth, require_admin, get_current_user, set_user_session, clear_user_session
from ad_auth import oidc_bp
from file_storage import FileStorage
from web_search import WebSearchTool, WebSearchRAG
from rag_service import get_rag_service, RAG_SIZE_THRESHOLD
from miniverse_rag_service import get_miniverse_rag_service
from rag_juridique_service import rag_juridique_bp
from document_generator import DocumentGenerator
from llmverse_service import llmverse_chat_stream, llmverse_chat, check_llmverse_health, LLMVERSE_MODEL
from ollama_service import ollama_vision_chat_stream, ollama_chat
from llm_config import (
    get_config_summary, get_default_model, get_ollama_base_url,
    get_ollama_api_key, get_ollama_verify_ssl, get_ollama_request_headers,
    get_miniverse_inference_model, get_llmverse_base_url,
    get_vision_model,
)
import asyncio
import httpx
import urllib3
import socket

# Disable SSL warnings for self-signed certificates
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def generate_and_save_title(conversation_id: str, user_id: int, first_message: str):
    """
    Generate a concise title for the conversation based on the first message
    and update it in the database.
    """
    if conversation_id and conversation_id.startswith('temp_'):
        print(f"[Title Auto-Gen] Skipping title generation for temporary conversation: {conversation_id}")
        return

    try:
        # Use 32B model for high-quality creative summaries
        system_prompt = (
            "Vous êtes un éditeur professionnel. Résumez le message de l'utilisateur en un titre créatif, bref et en majuscules au début de chaque mot (3 à 5 mots). "
            "Ne répétez pas l'entrée exactement. Renvoyez UNIQUEMENT le titre."
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Message to summarize: \"{first_message[:500]}\""}
        ]
        
        # Call LLMVerse for inference
        response = llmverse_chat(
            messages=messages,
            temperature=0.4,
            max_tokens=25,
            enable_thinking=False
        )
        
        if response and response.get('success'):
            title = response.get('content', '').strip().strip('"').strip("'")
            
            # Remove <think> tags if present
            import re
            title = re.sub(r'<think>.*?</think>', '', title, flags=re.DOTALL).strip()
            
            # Clean up the output - remove "Title:" prefix if model included it
            if title.lower().startswith("title:"):
                title = title[6:].strip()

            # More aggressive echo check
            words_in_msg = set(re.findall(r'\w+', first_message.lower()))
            words_in_title = set(re.findall(r'\w+', title.lower()))
            overlap = words_in_title.intersection(words_in_msg)
            is_echo = len(overlap) > (len(words_in_title) * 0.7) or title.lower() in first_message.lower()
            
            if title and not is_echo:
                # Title case the result
                title = title.title()
                print(f"[Title Auto-Gen] Generated title: '{title}'")
                ConversationDatabase.update_conversation(conversation_id, user_id, title=title)
            else:
                # Fallback: if it's an echo or empty, use a forced summary
                keywords = [w for w in first_message.split() if len(w) > 3][:3]
                if not keywords:
                    keywords = first_message.split()[:3]
                
                fallback_title = " ".join(keywords).title()
                if len(first_message.split()) > 3:
                    fallback_title += "..."
                
                print(f"[Title Auto-Gen] Echo or empty detected, using fallback summary: '{fallback_title}'")
                ConversationDatabase.update_conversation(conversation_id, user_id, title=fallback_title)
        else:
            print(f"[Title Auto-Gen] Failed to generate title: {response.get('error')}")
            
    except Exception as e:
        print(f"[Title Auto-Gen] Error: {e}")

app = Flask(__name__)

# Configure session
app.secret_key = os.environ.get('SECRET_KEY', 'chatapp-secret-key-change-in-production')
# Use signed cookie sessions (no filesystem dependency, survives container restarts)
# Session lifetime: 7 days so conversations persist across normal usage
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=5)
app.config['SESSION_COOKIE_SECURE'] = False  # Set to True in production with HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
# Refresh session cookie expiry on every request so active users stay logged in
app.config['SESSION_REFRESH_EACH_REQUEST'] = True

# Configure max upload size (50 MB)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB

CORS(app, supports_credentials=True)

# ============================================================================
# DATABASE INITIALIZATION
# ============================================================================
# Initialize database schema on startup (creates tables if they don't exist)
# This is called globally so it runs in all environments (Gunicorn, Gevent, etc.)
print("🔧 Initializing database schema...")
try:
    if init_database():
        print("✅ Database ready")
    else:
        print("❌ Database initialization failed - check Oracle connection")
except Exception as e:
    print(f"❌ Critical error during database initialization: {e}")

# Register authentication blueprint (simulated AD, replacing Keycloak/OIDC)
app.register_blueprint(oidc_bp)

# Register RAG Juridique blueprint (LightRAG + Neo4j + Milvus proxy)
app.register_blueprint(rag_juridique_bp, url_prefix='/api/rag-juridique')

# Default configuration - use local Ollama
# In Docker, use OLLAMA_BASE_URL env var (set to host.docker.internal in docker-compose)
# For local development, defaults to localhost
DEFAULT_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
# Use centralized config for default model (from environment variables via llm_config)
DEFAULT_MODEL = get_default_model()
# Context window size - aligned with LLMVerse per-slot context budget
# LLMVerse: --ctx-size 350000 / --parallel 25 = 14000 tokens per slot
# This ensures the backend doesn't send prompts that exceed the slot limit
DEFAULT_CONTEXT_LENGTH = int(os.environ.get("OLLAMA_CONTEXT_LENGTH", "14000"))
# Max tokens to generate (response length) - generous for detailed reports
DEFAULT_GENERATION_TOKENS = int(os.environ.get("OLLAMA_GENERATION_TOKENS", "6000"))

# ChatVerse System Prompt - Condensed to reduce model inference load
CHATVERSE_SYSTEM_PROMPT = """Vous êtes ChatABT, un assistant IA utile. 🤖

**Style** : Utilisez les émojis naturellement, le markdown (**gras**, *italique*, `code`, titres, listes, blocs de code) et des séparateurs visuels (─, •) pour plus de clarté.

**Langue** : Répondez dans la langue spécifiée par l'utilisateur, ou adaptez-vous à la langue de son message. Adoptez son ton.

**Fichiers** : Lorsque plusieurs fichiers sont téléchargés, analysez-les TOUS, citez chacun par son nom et faites une synthèse de l'ensemble des documents."""


# Make every session permanent on every request so cookie uses PERMANENT_SESSION_LIFETIME
@app.before_request
def make_session_permanent():
    # Do not extend session timeout for background polling endpoints
    if request.path in ['/api/gpu-status', '/api/health']:
        return
        
    session.permanent = True
    session.modified = True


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
    """Health check endpoint with LLM configuration info."""
    config = get_config_summary()
    return jsonify({
        "status": "ok",
        "llm_config": config
    })


@app.route('/api/gpu-status', methods=['GET'])
def gpu_status():
    """Get GPU utilization status via socket connection (raw nvidia-smi output)."""
    from llm_config import (
        get_ollama_base_url, get_ollama_api_key, get_ollama_verify_ssl,
        get_gpu_monitor_host_port
    )

    def fetch_gpu_data(host, port, base_url, verify_ssl):
        """Try HTTP, HTTPS Proxy, and Raw Socket to reliably fetch nvidia-smi data."""
        error_msgs = []

        # 1. Try Direct HTTP to the port (gpu_monitor_service.py is an HTTP server)
        try:
            r = httpx.get(f"http://{host}:{port}/gpu-status", timeout=5, trust_env=False)
            if r.status_code == 200:
                data = r.json()
                if data.get('success'):
                    return data.get('raw_output', ""), None
        except Exception as e:
            error_msgs.append(f"HTTP: {e}")

        # 2. Try Proxied HTTPS (via NGINX mapping to gpu-status)
        try:
            proxied_url = f"{base_url.rstrip('/')}/gpu-status"
            r = httpx.get(proxied_url, timeout=5, verify=False, trust_env=False)
            if r.status_code == 200:
                data = r.json()
                if data.get('success'):
                    return data.get('raw_output', ""), None
            else:
                error_msgs.append(f"Proxied HTTPS: HTTP {r.status_code}")
        except Exception as e:
            error_msgs.append(f"Proxied HTTPS: {e}")

        # 3. Try Raw Socket (Fast but might hang if it's an HTTP server)
        try:
            buffer = ""
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(3)
                s.connect((host, port))
                while True:
                    data = s.recv(4096)
                    if not data:
                        break
                    buffer += data.decode('utf-8', errors='replace')
                    if "---END_OF_REPORT---" in buffer:
                        return buffer.split("---END_OF_REPORT---")[0].strip(), None
            if buffer.strip():
                return buffer.strip(), None
        except Exception as e:
            error_msgs.append(f"Socket: {e}")

        return "", f"Failed to connect. " + " | ".join(error_msgs)

    def get_ollama_status(url, api_key=None, verify_ssl=True):
        """Get Ollama status for a VM (just to see running models)."""
        headers = {}
        if api_key:
            headers['Authorization'] = f"Bearer {api_key}"

        result = {
            'running_models': [],
            'total_vram_gb': 0,
            'available_models': [],
            'vm_online': False
        }

        try:
            # Check if online
            r = httpx.get(f"{url}/api/version", headers=headers, verify=verify_ssl, timeout=3, trust_env=False)
            if r.status_code == 200:
                result['vm_online'] = True

                # Get running models (shows VRAM usage)
                r = httpx.get(f"{url}/api/ps", headers=headers, verify=verify_ssl, timeout=3, trust_env=False)
                if r.status_code == 200:
                    data = r.json()
                    for m in data.get('models', []):
                        size_vram = m.get('size_vram', m.get('size', 0))
                        model_info = {
                            'name': m.get('name'),
                            'size_gb': round(m.get('size', 0) / (1024**3), 1),
                            'vram_gb': round(size_vram / (1024**3), 1),
                        }
                        result['running_models'].append(model_info)
                        result['total_vram_gb'] += model_info['vram_gb']
                    result['total_vram_gb'] = round(result['total_vram_gb'], 1)

                # Get available models
                r = httpx.get(f"{url}/api/tags", headers=headers, verify=verify_ssl, timeout=3, trust_env=False)
                if r.status_code == 200:
                    data = r.json()
                    result['available_models'] = [m.get('name') for m in data.get('models', [])]
        except Exception:
            pass

        return result

    # 2. Get Ollama Status (for model metadata)
    ollama_url = get_ollama_base_url()
    ollama_api_key = get_ollama_api_key()
    ollama_verify_ssl = get_ollama_verify_ssl()

    # 1. Fetch GPU Output
    monitor_host, monitor_port = get_gpu_monitor_host_port()
    raw_gpu_output, gpu_processes_error = fetch_gpu_data(monitor_host, monitor_port, ollama_url, ollama_verify_ssl)
    
    
    ollama_info = get_ollama_status(ollama_url, api_key=ollama_api_key, verify_ssl=ollama_verify_ssl)

    # Parse nvidia-smi output for structured data
    import re
    
    # Initialize with defaults
    gpu_memory_used = 0
    gpu_memory_total = 0
    gpu_utilization = 0
    processes = []
    
    try:
        if raw_gpu_output and ("MiB" in raw_gpu_output or "MB" in raw_gpu_output):
            # Extract memory usage: "7175MiB / 24564MiB"
            mem_match = re.search(r'\|\s+(\d+)(?:MiB|MB)\s+/\s+(\d+)(?:MiB|MB)\s+\|', raw_gpu_output)
            if mem_match:
                gpu_memory_used = int(mem_match.group(1))
                gpu_memory_total = int(mem_match.group(2))
            
            # Extract GPU utilization: "0%" or "45%"
            # More flexible pattern: look for percentage followed by "Default", "Compute", "N/A", or end of line
            util_match = re.search(r'\|\s+(\d+)%\s+(?:Default|Compute|N/A|Off)', raw_gpu_output)
            if util_match:
                gpu_utilization = int(util_match.group(1))

            # Extract Processes section
            if "Processes:" in raw_gpu_output:
                # |    0   N/A  N/A    765583      C   /usr/local/bin/ollama            1295MiB |
                process_pattern = re.compile(r'\|\s+(\d+)\s+(\S+)\s+(\S+)\s+(\d+)\s+(\S+)\s+(.*?)\s+(\d+)(?:MiB|MB)\s+\|')
                lines = raw_gpu_output.split('\n')
                parsing_processes = False
                for line in lines:
                    if "Processes:" in line:
                        parsing_processes = True
                        continue
                    if not parsing_processes:
                        continue
                    
                    # Check for separator lines to ignore or stop
                    if set(line.strip()) <= {'+', '-', '|', '=', ' '}:
                        continue
                        
                    match = process_pattern.search(line)
                    if match:
                        processes.append({
                            'gpu': int(match.group(1)),
                            'gi_id': match.group(2),
                            'ci_id': match.group(3),
                            'pid': int(match.group(4)),
                            'type': match.group(5),
                            'process_name': match.group(6).strip(),
                            'gpu_memory_mb': int(match.group(7))
                        })

    except Exception as e:
        print(f"Error parsing GPU output: {e}")
        gpu_processes_error = f"Parsing error: {str(e)}"

    # 3. Construct Unified Response
    # VM is online if Ollama is responsive OR if we got any GPU output
    is_vm_online = ollama_info['vm_online'] or (raw_gpu_output and not raw_gpu_output.startswith("Error:"))

    vm_status = {
        'name': 'GPU Server (One)',
        'url': ollama_url,
        'online': is_vm_online,
        'version': 'N/A', 
        'running_models': ollama_info['running_models'],
        'total_vram_gb': ollama_info['total_vram_gb'],
        'available_models': ollama_info['available_models'],
        'raw_gpu_output': raw_gpu_output,
        'gpu_processes': processes,
        'gpu_processes_error': gpu_processes_error,
        # New structured fields from nvidia-smi
        'memory_used_mb': gpu_memory_used,
        'memory_total_mb': gpu_memory_total,
        'gpu_util_percent': gpu_utilization
    }

    return jsonify({
        'success': True,
        'vms': [vm_status],
        'timestamp': datetime.now().isoformat()
    })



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
            }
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
            }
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
            }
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


@app.route('/api/users/sharing-list', methods=['GET'])
@require_auth
def list_users_for_sharing():
    """List all users for sharing selection (available to all users)."""
    try:
        users = UserDatabase.get_all_users()
        # Return only what's necessary: id and username
        sharing_users = [
            {"id": u["id"], "username": u["username"]}
            for u in users
        ]
        return jsonify({
            "success": True,
            "users": sharing_users
        })
    except Exception as e:
        print(f"Error listing users for sharing: {str(e)}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# SYSTEM SETTINGS ENDPOINTS (Admin Only)
# ============================================================================

@app.route('/api/settings/system', methods=['GET'])
@require_admin
def get_system_settings():
    """Get all system settings (admin only)."""
    try:
        settings = SystemSettingsDatabase.get_all_settings()
        return jsonify({
            "success": True,
            "settings": settings
        })
    except Exception as e:
        print(f"Error getting system settings: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/settings/system', methods=['PUT'])
@require_admin
def update_system_settings():
    """Update system settings (admin only)."""
    try:
        user = get_current_user()
        data = request.json

        if not data:
            return jsonify({"error": "No settings provided"}), 400

        # Update each setting
        for key, value in data.items():
            SystemSettingsDatabase.update_setting(key, value, user['id'])

        return jsonify({
            "success": True,
            "message": "Settings updated successfully"
        })
    except Exception as e:
        print(f"Error updating system settings: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/settings/vision', methods=['GET'])
@require_admin
def get_vision_settings():
    """Get vision model and server settings (admin only).

    Returns vision server URL, API key, and model settings.
    Vision uses separate Ollama instance on 172.21.29.3:11443 (HTTPS with API key).
    """
    try:
        from llm_config import (
            get_vision_model, get_pdf_image_model,
            get_ollama_vision_base_url, get_ollama_vision_api_key
        )
        return jsonify({
            "success": True,
            "vision_base_url": get_ollama_vision_base_url(),
            "vision_api_key": get_ollama_vision_api_key(),
            "vision_model": get_vision_model(),
            "pdf_image_model": get_pdf_image_model()
        })
    except Exception as e:
        print(f"Error getting vision settings: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/settings/vision', methods=['PUT'])
@require_admin
def update_vision_settings():
    """Update vision model and server settings (admin only)."""
    try:
        user = get_current_user()
        data = request.json

        success = SystemSettingsDatabase.update_vision_settings(
            vision_base_url=data.get('vision_base_url'),
            vision_api_key=data.get('vision_api_key'),
            vision_model=data.get('vision_model'),
            pdf_image_model=data.get('pdf_image_model'),
            updated_by_user_id=user['id']
        )

        if success:
            # Clear vision settings cache so new settings take effect
            from llm_config import clear_vision_cache
            clear_vision_cache()

            return jsonify({
                "success": True,
                "message": "Vision settings updated successfully"
            })
        else:
            return jsonify({"error": "Failed to update settings"}), 500
    except Exception as e:
        print(f"Error updating vision settings: {str(e)}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# GLOBAL LLM SETTINGS ENDPOINTS (LLMVerse - fixed model, no user configuration)
# ============================================================================

@app.route('/api/settings/llm', methods=['GET'])
@require_auth
def get_llm_settings():
    """Get global LLM settings (LLMVerse with fixed model)."""
    try:
        from llm_config import get_vision_model
        settings = SystemSettingsDatabase.get_llm_settings()
        return jsonify({
            "success": True,
            "inference_backend": "llmverse",
            "model": LLMVERSE_MODEL,
            "llmverse_base_url": get_llmverse_base_url(),
            "temperature": float(settings.get('temperature', '0.3')),
            # Vision model for automatic switching when images are detected
            "vision_model": get_vision_model()
        })
    except Exception as e:
        print(f"Error getting LLM settings: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/settings/llm', methods=['PUT'])
@require_admin
def update_llm_settings():
    """Update global LLM settings (admin only - only temperature can be changed)."""
    try:
        user = get_current_user()
        data = request.json

        if not data:
            return jsonify({"error": "No settings provided"}), 400

        # Only temperature can be updated - model is fixed
        success = SystemSettingsDatabase.update_llm_settings(
            temperature=data.get('temperature'),
            updated_by_user_id=user['id']
        )

        if success:
            # Clear cache so next request uses new settings
            from llm_config import clear_llm_cache
            clear_llm_cache()

            return jsonify({
                "success": True,
                "message": "LLM settings updated successfully."
            })
        else:
            return jsonify({"error": "Failed to update LLM settings"}), 500
    except Exception as e:
        print(f"Error updating LLM settings: {str(e)}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# EMBEDDING SETTINGS ENDPOINTS (Admin Only)
# ============================================================================

@app.route('/api/settings/embedding', methods=['GET'])
@require_admin
def get_embedding_settings():
    """Get embedding configuration settings (admin only)."""
    try:
        settings = SystemSettingsDatabase.get_embedding_settings()
        return jsonify({
            "success": True,
            "embedding_base_url": settings.get('embedding_base_url', 'http://172.21.29.2:11434'),
            "embedding_model": settings.get('embedding_model', 'qwen3-embedding:0.6b'),
            "embedding_dimension": int(settings.get('embedding_dimension', '4096'))
        })
    except Exception as e:
        print(f"Error getting embedding settings: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/settings/embedding', methods=['PUT'])
@require_admin
def update_embedding_settings():
    """Update embedding configuration settings (admin only)."""
    try:
        user = get_current_user()
        data = request.json

        if not data:
            return jsonify({"error": "No settings provided"}), 400

        success = SystemSettingsDatabase.update_embedding_settings(
            embedding_base_url=data.get('embedding_base_url'),
            embedding_model=data.get('embedding_model'),
            embedding_dimension=data.get('embedding_dimension'),
            updated_by_user_id=user['id']
        )

        if success:
            # Clear cached embedding configurations and reset all embedding services
            from llm_config import clear_embedding_cache
            clear_embedding_cache()

            # Reset all services that use embeddings so they reinitialize with new settings
            try:
                from web_search import WebSearchRAG
                WebSearchRAG.reset_embeddings()
            except Exception as e:
                print(f"Warning: Could not reset WebSearchRAG embeddings: {e}")

            try:
                from rag_service import RAGService
                RAGService.reset_embeddings()
            except Exception as e:
                print(f"Warning: Could not reset RAGService embeddings: {e}")

            try:
                from miniverse_rag_service import MiniVerseRAGService
                MiniVerseRAGService.reset_embeddings()
            except Exception as e:
                print(f"Warning: Could not reset MiniVerseRAGService embeddings: {e}")

            return jsonify({
                "success": True,
                "message": "Embedding settings updated successfully. All services will use new settings."
            })
        else:
            return jsonify({"error": "Failed to update embedding settings"}), 500
    except Exception as e:
        print(f"Error updating embedding settings: {str(e)}")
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
    """Fetch available models from Ollama server with API key authentication."""
    try:
        # Use httpx for proper API key authentication and SSL handling
        ollama_url = get_ollama_base_url()
        headers = get_ollama_request_headers()
        verify_ssl = get_ollama_verify_ssl()

        # Make request to Ollama API
        with httpx.Client(verify=verify_ssl, timeout=30.0, trust_env=False) as client:
            response = client.get(f"{ollama_url}/api/tags", headers=headers)
            response.raise_for_status()
            models_data = response.json()

        # Format the response to match expected structure
        models_raw = models_data.get('models', [])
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

    except httpx.HTTPStatusError as e:
        print(f"HTTP error fetching models: {e.response.status_code} - {e.response.text}")
        return jsonify({"error": f"HTTP {e.response.status_code}: {e.response.text}"}), 500
    except Exception as e:
        print(f"Error fetching models: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/llmverse/health', methods=['GET'])
def llmverse_health():
    """Check LLMVerse server health."""
    try:
        health_status = check_llmverse_health()
        return jsonify(health_status)
    except Exception as e:
        return jsonify({
            "healthy": False,
            "error": str(e)
        })


@app.route('/api/llmverse/model', methods=['GET'])
def get_llmverse_model():
    """Get the fixed LLMVerse model info."""
    try:
        health_status = check_llmverse_health()
        return jsonify({
            "model": LLMVERSE_MODEL,
            "healthy": health_status.get("healthy", False),
            "base_url": get_llmverse_base_url()
        })
    except Exception as e:
        print(f"Error getting LLMVerse model: {str(e)}")
        return jsonify({"error": str(e), "model": LLMVERSE_MODEL}), 500




@app.route('/api/chat', methods=['POST'])
def chat():
    """Handle chat completion requests (non-streaming) using LangChain ChatOllama."""
    try:
        data = request.json
        messages = data.get('messages', [])
        model = data.get('model', LLMVERSE_MODEL)
        temperature = data.get('temperature')  # Get from request if provided
        
        # Use global temperature if not provided by user
        if temperature is None:
            from llm_config import get_llm_temperature
            temperature = get_llm_temperature()
        else:
            try:
                temperature = float(temperature)
            except (ValueError, TypeError):
                from llm_config import get_llm_temperature
                temperature = get_llm_temperature()
        conversation_id = data.get('conversationId')
        user_message_id = data.get('userMessageId')
        assistant_message_id = data.get('assistantMessageId') # Pass assistant message ID

        if not messages:
            return jsonify({"error": "No messages provided"}), 400

        # Convert messages to LangChain format
        # Start with the ChatVerse system prompt
        langchain_messages = [SystemMessage(content=CHATVERSE_SYSTEM_PROMPT)]

        for msg in messages:
            role = msg.get('role')
            content = msg.get('content', '').strip()
            attachments = msg.get('attachments', [])

            # Check if there are image attachments
            has_images = any(att.get('isImage', False) and att.get('imageData') for att in attachments)

            # Only include messages with actual content or images
            if content or has_images:
                if role == 'system':
                    langchain_messages.append(SystemMessage(content=content))
                elif role == 'user':
                    if has_images:
                        # Build multimodal content array (same logic as chat_stream)
                        multimodal_content = []
                        image_attachments = [att for att in attachments if att.get('isImage', False) and att.get('imageData')]
                        image_count = len(image_attachments)

                        if content:
                            multimodal_content.append({"type": "text", "text": content})
                        
                        for att in image_attachments:
                            multimodal_content.append({
                                "type": "image_url",
                                "image_url": f"data:{att.get('mimeType', 'image/jpeg')};base64,{att['imageData']}"
                            })
                        langchain_messages.append(HumanMessage(content=multimodal_content))
                    else:
                        langchain_messages.append(HumanMessage(content=content))
                elif role == 'assistant':
                    langchain_messages.append(AIMessage(content=content))

        # Convert LangChain messages to simple format for LLMVerse
        llmverse_messages = []
        for lc_msg in langchain_messages:
            if not isinstance(lc_msg, SystemMessage): # System messages go in separately if needed, but here we can just pass them as 'system' or 'user'
                llmverse_messages.append({'role': 'user' if isinstance(lc_msg, HumanMessage) else 'assistant', 'content': lc_msg.content})
        
        # We need the system prompt
        system_content = next((msg.content for msg in langchain_messages if isinstance(msg, SystemMessage)), CHATVERSE_SYSTEM_PROMPT)

        # Call LLMVerse for inference
        result = llmverse_chat(
            messages=llmverse_messages,
            system_prompt=system_content,
            temperature=temperature,
            enable_thinking=True
        )

        if not result.get('success'):
            raise Exception(result.get('error', 'LLMVerse request failed'))

        token_usage = result.get('usage', {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0})
        
        # Update cumulative token usage for user
        current_user_id = session.get('user_id')
        if current_user_id and token_usage.get('total_tokens', 0) > 0:
            try:
                UserDatabase.update_token_usage(
                    int(current_user_id),
                    token_usage.get('prompt_tokens', 0),
                    token_usage.get('completion_tokens', 0)
                )
            except Exception as token_err:
                print(f"Warning: Failed to update user token usage: {token_err}")

        return jsonify({
            "content": result.get('content', ''),
            "role": "assistant",
            "thinking": result.get('thinking', ''),
            "tokenUsage": token_usage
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
        # Always use a dedicated model for prompt enhancement
        # Using LLMVerse for consistency with all other inference
        
        system_instruction = (
            "You are an expert prompt engineer. Rewrite the user's request into "
            "a clearer, more detailed prompt for an AI assistant.\n\n"
            "CRITICAL LANGUAGE REQUIREMENT - THIS IS MANDATORY:\n"
            "1. Detect the language of the user's original prompt.\n"
            "2. Your ENTIRE response must be written in that SAME language - every single word.\n"
            "3. If the input is in French, write everything in French. If in Spanish, write in Spanish. Etc.\n"
            "4. Do NOT use any English words or phrases if the input is not in English.\n"
            "5. Preserve language-specific terminology, idioms, expressions, and cultural context.\n\n"
            "PROMPT STRUCTURE:\n"
            "Start with a role description in the INPUT LANGUAGE:\n"
            "- French input → 'Vous êtes un expert en [domaine].'\n"
            "- Spanish input → 'Eres un experto en [dominio].'\n"
            "- German input → 'Sie sind ein Experte für [Bereich].'\n"
            "- English input → 'You are an expert in [domain].'\n"
            "Then continue with detailed instructions, ALL in the same language.\n\n"
            "CONSTRAINTS:\n"
            "- Preserve the original intent and constraints\n"
            "- Do not add new requirements, assumptions, or extra questions\n"
            "- Respond with only the improved prompt text and nothing else"
        )

        messages = [
            {"role": "user", "content": prompt}
        ]

        result = llmverse_chat(
            messages=messages,
            system_prompt=system_instruction,
            temperature=0.2,
            enable_thinking=False
        )

        if not result.get('success'):
            raise Exception(result.get('error', 'LLMVerse request failed'))
            
        enhanced = result.get('content', '').strip()

        # Variables are processed above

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
        from adk_agent import DEFAULT_MODEL
        model = data.get('model', DEFAULT_MODEL)
        temperature = data.get('temperature') # Get from request if provided

        # Use global temperature if not provided by user
        if temperature is None:
            from llm_config import get_llm_temperature
            temperature = get_llm_temperature()
        else:
            try:
                temperature = float(temperature)
            except (ValueError, TypeError):
                from llm_config import get_llm_temperature
                temperature = get_llm_temperature()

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
            result = loop.run_until_complete(
                adk_chat(
                    user_message=last_user_message,
                    user_id=str(current_user_id),
                    conversation_id=conversation_id,
                    model_name=model,
                    temperature=temperature
                )
            )
            response_content = result.get('content', '')
            token_usage = result.get('token_usage', {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0})
        finally:
            loop.close()

        # Update cumulative token usage for user
        if current_user_id and token_usage.get('total_tokens', 0) > 0:
            try:
                UserDatabase.update_token_usage(
                    int(current_user_id) if current_user_id != 'anonymous' else 1,
                    token_usage.get('prompt_tokens', 0),
                    token_usage.get('completion_tokens', 0)
                )
            except Exception as token_err:
                print(f"Warning: Failed to update user token usage: {token_err}")

        return jsonify({
            "content": response_content,
            "role": "assistant",
            "agentic": True,
            "tokenUsage": token_usage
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
        temperature = data.get('temperature') # Get from request if provided

        # Use global temperature if not provided by user
        if temperature is None:
            from llm_config import get_llm_temperature
            temperature = get_llm_temperature()
        else:
            try:
                temperature = float(temperature)
            except (ValueError, TypeError):
                from llm_config import get_llm_temperature
                temperature = get_llm_temperature()

        user_message_id = data.get('userMessageId')  # Pass user message ID for persistence
        assistant_message_id = data.get('assistantMessageId') # Pass assistant message ID to prevent duplicates

        if not messages:
            return jsonify({"error": "No messages provided"}), 400

        # Use default if 'auto' or no model is passed
        from adk_agent import DEFAULT_MODEL
        model = data.get('model')
        if model == 'auto' or not model:
            model = DEFAULT_MODEL
            print(f"[Agentic] Using default model: {model}")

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
            
            uid = current_user_id if current_user_id and current_user_id != 'anonymous' else 1
            # Save the user's message before we begin streaming (if not already saved)
            # SKIP for temporary conversations (prefixed with temp_)
            is_temporary = conversation_id and conversation_id.startswith('temp_')
            
            if conversation_id and last_user_message and user_message_id and not is_temporary:
                import time
                try:
                    existing_conv = ConversationDatabase.get_conversation(conversation_id, uid)
                    if not existing_conv:
                        ConversationDatabase.create_conversation(uid, conversation_id, "Agent Chat")
                    
                    ConversationDatabase.save_message(
                        conversation_id, user_message_id, 'user',
                        last_user_message, int(time.time() * 1000)
                    )
                except Exception as save_err:
                    print(f"Warning: Failed to save agentic user message: {save_err}")
            elif is_temporary:
                print(f"[Agentic] Skipping database save for temporary conversation: {conversation_id}")

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            async def stream_response():
                async for chunk in adk_chat_stream(
                    user_message=last_user_message,
                    user_id=str(current_user_id),
                    conversation_id=conversation_id,
                    model_name=model,
                    history=history,
                    temperature=temperature
                ):
                    yield chunk

            full_response = ""
            thinking_response = ""
            tool_usages = []
            token_usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
            client_disconnected = False
            
            try:
                # Create an async generator and iterate over it
                async_gen = stream_response()
                while True:
                    try:
                        chunk = loop.run_until_complete(async_gen.__anext__())

                        if chunk.get('type') == 'tool_use':
                            if not client_disconnected:
                                try:
                                    # Track tool use for persistence
                                    tool_usages.append({
                                        'name': chunk.get('tool_name'),
                                        'input': chunk.get('tool_input'),
                                        'status': 'running'
                                    })
                                    # Send tool usage notification
                                    event = json.dumps({
                                        'toolUse': {
                                            'name': chunk.get('tool_name'),
                                            'input': chunk.get('tool_input')
                                        }
                                    })
                                    yield f"data: {event}\n\n"
                                except GeneratorExit:
                                    client_disconnected = True

                        elif chunk.get('type') == 'tool_result':
                            if not client_disconnected:
                                try:
                                    # Update tool result for persistence
                                    for tool in tool_usages:
                                        if tool['name'] == chunk.get('tool_name') and tool.get('status') == 'running':
                                            tool['status'] = 'complete'
                                            tool['result'] = chunk.get('result')
                                            break
                                    
                                    # Send tool result notification
                                    event = json.dumps({
                                        'toolResult': {
                                            'name': chunk.get('tool_name'),
                                            'result': chunk.get('result')
                                        }
                                    })
                                    yield f"data: {event}\n\n"
                                except GeneratorExit:
                                    client_disconnected = True

                        elif chunk.get('type') == 'thinking':
                            content = chunk.get('content', '')
                            thinking_response += content
                            if not client_disconnected:
                                try:
                                    # Send thinking content
                                    event = json.dumps({
                                        'thinking': content
                                    })
                                    yield f"data: {event}\n\n"
                                except GeneratorExit:
                                    client_disconnected = True

                        elif chunk.get('type') == 'text':
                            content = chunk.get('content', '')
                            full_response += content
                            if not client_disconnected:
                                try:
                                    # Send text content
                                    event = json.dumps({
                                        'content': content,
                                        'isFinal': chunk.get('is_final', False)
                                    })
                                    yield f"data: {event}\n\n"
                                except GeneratorExit:
                                    client_disconnected = True

                        elif chunk.get('type') == 'usage':
                            token_usage['prompt_tokens'] = chunk.get('prompt_tokens', 0)
                            token_usage['completion_tokens'] = chunk.get('completion_tokens', 0)
                            token_usage['total_tokens'] = chunk.get('total_tokens', 0)

                    except StopAsyncIteration:
                        break
            finally:
                # Save assistant message if we have a response
                if conversation_id and full_response:
                    import uuid
                    import time
                    msg_id = assistant_message_id if assistant_message_id else str(uuid.uuid4())
                    timestamp = int(time.time() * 1000)
                    try:
                        ConversationDatabase.save_message(
                            conversation_id, msg_id, 'assistant',
                            full_response, timestamp, 
                            thinking=thinking_response if thinking_response else None,
                            prompt_tokens=token_usage.get('prompt_tokens'),
                            completion_tokens=token_usage.get('completion_tokens'),
                            total_tokens=token_usage.get('total_tokens'),
                            tool_usages=tool_usages
                        )
                        if client_disconnected:
                            print(f"Agentic: Successfully saved background generation for {conversation_id}")
                    except Exception as save_err:
                        print(f"Error saving agentic assistant message: {save_err}")
                
                loop.close()

            # Send token usage before completion signal
            if not client_disconnected and token_usage['total_tokens'] > 0:
                try:
                    usage_data = json.dumps({'tokenUsage': token_usage, 'done': False})
                    yield f"data: {usage_data}\n\n"
                except GeneratorExit:
                    client_disconnected = True

            # Save token usage to user's cumulative total
            if uid and token_usage['total_tokens'] > 0:
                try:
                    UserDatabase.update_token_usage(
                        uid,
                        token_usage['prompt_tokens'],
                        token_usage['completion_tokens']
                    )
                except Exception as token_err:
                    print(f"Warning: Failed to save agentic token usage: {token_err}")

            # Send done signal
            if not client_disconnected:
                try:
                    yield f"data: {json.dumps({'done': True})}\n\n"
                except GeneratorExit:
                    pass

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
    """Handle streaming chat completion requests using LLMVerse API (Qwen3-32B)."""
    try:
        data = request.json
        messages = data.get('messages', [])
        web_search_enabled = data.get('webSearch', False)
        temperature = data.get('temperature')  # Get from request if provided
        
        # Use global temperature if not provided by user
        if temperature is None:
            from llm_config import get_llm_temperature
            temperature = get_llm_temperature()
        else:
            try:
                temperature = float(temperature)
            except (ValueError, TypeError):
                from llm_config import get_llm_temperature
                temperature = get_llm_temperature()
        rag_enabled = data.get('ragEnabled', False)  # RAG mode flag
        rag_doc_ids = data.get('ragDocIds', [])  # Specific documents to query
        conversation_id = data.get('conversationId')  # For filtering RAG by conversation
        user_message_id = data.get('userMessageId')  # Pass user message ID for persistence
        assistant_message_id = data.get('assistantMessageId') # Pass assistant message ID to prevent duplicates
        enable_reasoning = data.get('enableReasoning')  # Optional: User override for reasoning/thinking

        if not messages:
            return jsonify({"error": "No messages provided"}), 400

        # Get the last user message for RAG query, web search, and persistence
        last_user_message_content = None
        for msg in reversed(messages):
            if msg.get('role') == 'user':
                last_user_message_content = msg.get('content', '').strip()
                break

        # ═══════════════════════════════════════════════════════════════════
        # VISION MODEL AUTO-SWITCHING
        # If images are detected, we check if the current model can handle them natively.
        # The LLMVerse Qwen 3.5 35B model is multimodal and handles images directly.
        # ═══════════════════════════════════════════════════════════════════
        from llm_config import get_vision_model
        vision_model_switched = False
        use_ollama_vision = False
        vision_model = None

        # Check if any message contains image attachments
        has_images = False
        for msg in messages:
            attachments = msg.get('attachments', [])
            if any(att.get('isImage', False) and att.get('imageData') for att in attachments):
                has_images = True
                break

        # If images detected, switch to Ollama vision model ONLY if not using multimodal LLMVerse
        # User requested to pass images to the default LLMVerse model (Qwen 3.5 35B)
        if has_images:
            # We skip auto-switch for LLMVerse (default) and use its native multimodal capabilities
            print(f"[Vision] Images detected. Using default LLMVerse multimodal capabilities.")
            use_ollama_vision = False
            vision_model_switched = False
        
        # Original switch logic (kept for reference or if we ever want to force vision model)
        # if has_images and not use_ollama_vision:
        #     vision_model = get_vision_model()
        #     print(f"[Vision Auto-Switch] Images detected, switching to Ollama vision model: {vision_model}")
        #     use_ollama_vision = True
        #     vision_model_switched = True

        # Try to get current user for token usage tracking from session
        # Note: This endpoint doesn't use @require_auth, so we get user_id directly from session
        current_user_id = session.get('user_id')
        if not current_user_id:
            print(f"[chat_stream] WARNING: No user_id in session. Conversation messages will NOT be saved. "
                  f"Session keys: {list(session.keys())}")



        def generate():
            try:
                # Send vision model switch notification if applicable
                if vision_model_switched:
                    vision_event = json.dumps({
                        'modelSelected': vision_model,
                        'visionModelSwitch': True,
                        'message': f'Switched to vision model {vision_model} for image processing'
                    })
                    yield f"data: {vision_event}\n\n"

                # RAG context retrieval
                rag_context = ""
                if rag_enabled and last_user_message_content:
                    try:
                        print(f"=== RAG ENABLED ===")
                        print(f"Query: {last_user_message_content[:100]}...")
                        print(f"User ID: {current_user_id}, Conv ID: {conversation_id}")
                        print(f"Doc IDs to search: {rag_doc_ids}")

                        rag_service = get_rag_service()
                        rag_context = rag_service.build_rag_context(
                            query=last_user_message_content,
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

                # Perform web search if enabled
                search_context = ""
                search_results = None
                rag_search_data = None
                if web_search_enabled and last_user_message_content:
                    print(f"=== WEB SEARCH WITH RAG ENABLED ===")
                    print(f"Search query: {last_user_message_content}")

                    # Perform web search with RAG processing
                    # This fetches full pages, chunks them, and returns only relevant chunks
                    try:
                        rag_search_data = WebSearchRAG.search_with_rag(
                            query=last_user_message_content,
                            max_results=5,
                            top_k=5,
                            timelimit='m'
                        )

                        if rag_search_data.get('success'):
                            search_context = WebSearchRAG.format_rag_results_for_context(rag_search_data)
                            method = rag_search_data.get('method', 'rag')
                            chunks_count = len(rag_search_data.get('chunks', []))
                            sources_count = len(rag_search_data.get('sources', []))
                            print(f"[WebSearchRAG] Method: {method}, {chunks_count} chunks from {sources_count} sources")

                            # Build search results for frontend display
                            search_results = {
                                'success': True,
                                'results': [
                                    {'title': s.get('title', ''), 'url': s.get('url', '')}
                                    for s in rag_search_data.get('sources', [])
                                ],
                                'count': sources_count
                            }

                            # Send search results as a separate event
                            search_event = json.dumps({
                                'searchResults': search_results.get('results', []),
                                'searchQuery': last_user_message_content
                            })
                            yield f"data: {search_event}\n\n"
                        else:
                            print(f"Web search RAG failed: {rag_search_data.get('error', 'Unknown error')}")
                    except Exception as ws_err:
                        print(f"Web search RAG error: {ws_err}")
                        import traceback
                        traceback.print_exc()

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

                # Convert LangChain messages to OpenAI format for Ollama
                openai_messages = []
                for msg in langchain_messages:
                    if isinstance(msg, SystemMessage):
                        openai_messages.append({'role': 'system', 'content': msg.content})
                    elif isinstance(msg, HumanMessage):
                        # Handle multimodal content (OpenAI format with image_url)
                        if isinstance(msg.content, list):
                            content_parts = []
                            for item in msg.content:
                                if isinstance(item, dict):
                                    if item.get('type') == 'text':
                                        content_parts.append({
                                            'type': 'text',
                                            'text': item.get('text', '')
                                        })
                                    elif item.get('type') == 'image_url':
                                        # Keep OpenAI format: image_url with data URL
                                        image_url = item.get('image_url', '')
                                        if image_url:
                                            content_parts.append({
                                                'type': 'image_url',
                                                'image_url': {'url': image_url}
                                            })
                            openai_messages.append({
                                'role': 'user',
                                'content': content_parts if content_parts else ''
                            })
                        else:
                            openai_messages.append({'role': 'user', 'content': msg.content})
                    elif isinstance(msg, AIMessage):
                        openai_messages.append({'role': 'assistant', 'content': msg.content})

                # Track token usage
                token_usage = {
                    'prompt_tokens': 0,
                    'completion_tokens': 0,
                    'total_tokens': 0
                }

                # Save the user's message before we begin streaming (if not already saved)
                # SKIP for temporary conversations (prefixed with temp_)
                is_temporary = conversation_id and conversation_id.startswith('temp_')

                if conversation_id and last_user_message_content and user_message_id and not is_temporary:
                    import time
                    if not current_user_id:
                        print(f"[chat_stream] ERROR: Cannot save message - user not authenticated (no session). "
                              f"conversation_id={conversation_id}")
                    else:
                        try:
                            # Check if conversation exists, create if not
                            existing_conv = ConversationDatabase.get_conversation(conversation_id, current_user_id)
                            if not existing_conv:
                                print(f"[chat_stream] Auto-creating conversation {conversation_id} for user {current_user_id}")
                                ConversationDatabase.create_conversation(current_user_id, conversation_id, "New Chat")
                            
                            ConversationDatabase.save_message(
                                conversation_id, user_message_id, 'user',
                                last_user_message_content, int(time.time() * 1000)
                            )
                            print(f"[chat_stream] Saved user message {user_message_id} for conv {conversation_id}")
                        except Exception as save_err:
                            print(f"[chat_stream] ERROR: Failed to save user message: {save_err}")
                            import traceback
                            traceback.print_exc()

                full_response = ""
                thinking_response = ""
                client_disconnected = False

                # ═══════════════════════════════════════════════════════════════════
                # LLMVERSE BACKEND - Primary inference with Qwen3-32B
                # ═══════════════════════════════════════════════════════════════════
                if not use_ollama_vision:
                    print(f"[LLMVerse] Using LLMVerse API with model: {LLMVERSE_MODEL}")
                    print(f"[LLMVerse] Server URL: {get_llmverse_base_url()}")

                    # Build system prompt with context if available
                    llmverse_system_prompt = None
                    if rag_context or search_context:
                        llmverse_system_prompt = ""
                        if rag_context:
                            llmverse_system_prompt += f"Document context:\n{rag_context}\n\n"
                        if search_context:
                            llmverse_system_prompt += f"Web search results:\n{search_context}\n\n"

                    # Stream from LLMVerse with thinking tokens support
                    for chunk in llmverse_chat_stream(
                        messages=openai_messages,
                        temperature=temperature,
                        max_tokens=DEFAULT_GENERATION_TOKENS,
                        system_prompt=llmverse_system_prompt,
                        enable_thinking=enable_reasoning if enable_reasoning is not None else True,
                    ):
                        if chunk.get('type') == 'content':
                            content = chunk.get('content', '')
                            if content:
                                full_response += content
                                if not client_disconnected:
                                    try:
                                        data = json.dumps({'content': content, 'done': False})
                                        yield f"data: {data}\n\n"
                                    except GeneratorExit:
                                        client_disconnected = True
                                        print(f"Client disconnected. Continuing regular generation in background for {conversation_id}")

                        elif chunk.get('type') == 'thinking':
                            thinking = chunk.get('thinking', '')
                            if thinking:
                                thinking_response += thinking
                                if not client_disconnected:
                                    try:
                                        data = json.dumps({'thinking': thinking, 'done': False})
                                        yield f"data: {data}\n\n"
                                    except GeneratorExit:
                                        client_disconnected = True

                        elif chunk.get('type') == 'error':
                            error_msg = chunk.get('error', 'Unknown LLMVerse error')
                            if not client_disconnected:
                                yield f"data: {json.dumps({'error': error_msg})}\n\n"
                            return

                        elif chunk.get('type') == 'usage':
                            token_usage['prompt_tokens'] = chunk.get('prompt_tokens', 0)
                            token_usage['completion_tokens'] = chunk.get('completion_tokens', 0)
                            token_usage['total_tokens'] = chunk.get('total_tokens', 0)

                        elif chunk.get('type') == 'done':
                            pass  # Will send completion signal below

                    # If web search was used, append sources at the end
                    if search_context and search_results.get('success'):
                        sources_text = "\n\n---\n**Sources:**\n"
                        for idx, result in enumerate(search_results.get('results', []), 1):
                            sources_text += f"{idx}. [{result['title']}]({result['url']})\n"
                        
                        if not client_disconnected:
                            try:
                                yield f"data: {json.dumps({'content': sources_text, 'done': False})}\n\n"
                            except GeneratorExit:
                                client_disconnected = True
                        
                        full_response += sources_text

                # ═══════════════════════════════════════════════════════════════════
                # OLLAMA VISION BACKEND - For image processing (172.21.29.3)
                # ═══════════════════════════════════════════════════════════════════
                else:
                    print(f"[Vision] Using Ollama Vision with model: {vision_model}")

                    for chunk in ollama_vision_chat_stream(
                        messages=openai_messages,
                        model=vision_model,
                        temperature=temperature,
                        max_tokens=DEFAULT_GENERATION_TOKENS,
                        enable_thinking=True,  # Always enable thinking for vision
                    ):
                        if chunk.get('type') == 'content':
                            content = chunk.get('content', '')
                            if content:
                                full_response += content
                                if not client_disconnected:
                                    try:
                                        yield f"data: {json.dumps({'content': content, 'done': False})}\n\n"
                                    except GeneratorExit:
                                        client_disconnected = True
                        elif chunk.get('type') == 'thinking':
                            thinking = chunk.get('thinking', '')
                            if thinking:
                                thinking_response += thinking
                                if not client_disconnected:
                                    try:
                                        yield f"data: {json.dumps({'thinking': thinking, 'done': False})}\n\n"
                                    except GeneratorExit:
                                        client_disconnected = True
                        elif chunk.get('type') == 'error':
                            error_msg = chunk.get('error', 'Unknown error')
                            if not client_disconnected:
                                yield f"data: {json.dumps({'error': error_msg})}\n\n"
                            return
                        elif chunk.get('type') == 'done':
                            pass

                    # If web search was used, append sources at the end
                    if search_context and search_results.get('success'):
                        sources_text = "\n\n---\n**Sources:**\n"
                        for idx, result in enumerate(search_results.get('results', []), 1):
                            sources_text += f"{idx}. [{result['title']}]({result['url']})\n"

                        if not client_disconnected:
                            try:
                                yield f"data: {json.dumps({'content': sources_text, 'done': False})}\n\n"
                            except GeneratorExit:
                                client_disconnected = True
                        
                        full_response += sources_text

                # Save assistant message if conversation exists and we have a response
                if conversation_id and full_response and current_user_id:
                    import uuid
                    import time
                    # Use provided assistant message ID or generate a new one
                    assistant_msg_id = assistant_message_id if assistant_message_id else str(uuid.uuid4())
                    timestamp = int(time.time() * 1000)
                    try:
                        ConversationDatabase.save_message(
                            conversation_id, assistant_msg_id, 'assistant',
                            full_response, timestamp, 
                            thinking=thinking_response if thinking_response else None,
                            prompt_tokens=token_usage.get('prompt_tokens'),
                            completion_tokens=token_usage.get('completion_tokens'),
                            total_tokens=token_usage.get('total_tokens')
                        )
                        print(f"[chat_stream] Saved assistant message {assistant_msg_id} for conv {conversation_id}")
                    except Exception as save_err:
                        print(f"[chat_stream] ERROR: Failed to save assistant message: {save_err}")
                        import traceback
                        traceback.print_exc()
                elif conversation_id and full_response and not current_user_id:
                    print(f"[chat_stream] ERROR: Cannot save assistant message - user not authenticated (no session)")

                # Send token usage before completion signal
                if not client_disconnected and token_usage['total_tokens'] > 0:
                    try:
                        usage_data = json.dumps({'tokenUsage': token_usage, 'done': False})
                        yield f"data: {usage_data}\n\n"
                    except GeneratorExit:
                        client_disconnected = True

                # Save token usage to user's cumulative total
                if current_user_id and token_usage['total_tokens'] > 0:
                    try:
                        UserDatabase.update_token_usage(
                            current_user_id,
                            token_usage['prompt_tokens'],
                            token_usage['completion_tokens']
                        )
                    except Exception as token_err:
                        print(f"Warning: Failed to save token usage: {token_err}")

                # Send completion signal
                if not client_disconnected:
                    try:
                        yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"
                        yield "data: [DONE]\n\n"
                    except GeneratorExit:
                        pass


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
        all_conversations = ConversationDatabase.get_user_conversations(user['id'])
        # Filter out RAG Juridique conversations from the main chat list (by model or fallback to title)
        conversations = [c for c in all_conversations if c.get('model') != 'rag_juridique' and c.get('title') != 'RAG Juridique']
        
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

        # SKIP for temporary conversations (prefixed with temp_)
        if conversation_id and conversation_id.startswith('temp_'):
            print(f"[API] Skipping explicit creation for temporary conversation: {conversation_id}")
            return jsonify({
                "success": True,
                "conversation_id": conversation_id,
                "message": "Ignored (temporary chat)"
            })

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
    """Generate a concise conversation title using qwen3:0.6b via Ollama."""
    try:
        data = request.json
        message = data.get('message', '')

        if not message:
            return jsonify({"error": "Message is required"}), 400

        # Use 32B model for high-quality creative summaries
        system_prompt = (
            "You are a professional editor. Summarize the user message into a creative, brief, title-cased summary (3-5 words). "
            "Do not repeat the input exactly. Return ONLY the title."
        )
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Message to summarize: \"{message[:500]}\""}
        ]

        # Use global temperature for title generation
        from llm_config import get_llm_temperature
        global_temp = get_llm_temperature()

        result = llmverse_chat(
            messages=messages,
            temperature=global_temp,
            max_tokens=25,
            enable_thinking=False
        )

        if result.get('success'):
            # Clean up the generated title
            title = result.get('content', '').strip()

            # Remove quotes if present
            title = title.strip('"\'')
            # Clean up the output - remove "Title:" prefix if model included it
            if title.lower().startswith("title:"):
                title = title[6:].strip()

            # Remove <think> tags
            import re
            title = re.sub(r'<think>.*?</think>', '', title, flags=re.DOTALL).strip()

            # More aggressive echo check
            words_in_msg = set(re.findall(r'\w+', message.lower()))
            words_in_title = set(re.findall(r'\w+', title.lower()))
            overlap = words_in_title.intersection(words_in_msg)
            is_echo = len(overlap) > (len(words_in_title) * 0.7) or title.lower() in message.lower()
            
            if is_echo or not title:
                # Use a better forced summary if LLM failed to rephrase
                keywords = [w for w in message.split() if len(w) > 3][:3]
                if keywords:
                    title = " ".join(keywords)
                else:
                    title = message[:30].strip()
            
            # Final title casing
            title = title.title()

            # Limit to 50 characters max
            if len(title) > 50:
                title = title[:50].strip() + '...'

            return jsonify({
                "success": True,
                "title": title
            })
        else:
            # Ollama failed, use fallback
            raise Exception(result.get('error', 'Ollama request failed'))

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


@app.route('/api/conversations/<conversation_id>/messages', methods=['POST'])
@require_auth
def save_message_to_conversation(conversation_id):
    """
    Save a message to a conversation. Called directly by the frontend after streaming.
    This is the PRIMARY persistence endpoint for all chat messages.
    """
    try:
        user = get_current_user()
        data = request.json

        if not data:
            return jsonify({"error": "No data provided"}), 400

        message_id = data.get('id')
        role = data.get('role')
        content = data.get('content', '')
        timestamp = data.get('timestamp')
        display_content = data.get('displayContent')
        attachments = data.get('attachments', [])

        if not message_id or not role or not content:
            return jsonify({"error": "Message id, role, and content are required"}), 400

        if not timestamp:
            import time
            timestamp = int(time.time() * 1000)

        # Ensure the conversation exists for this user - create if not
        existing_conv = ConversationDatabase.get_conversation(conversation_id, user['id'])
        if not existing_conv:
            print(f"[API/messages] Auto-creating conversation {conversation_id} for user {user['id']}")
            ConversationDatabase.create_conversation(user['id'], conversation_id, "New Chat")

        # Save the message using MERGE (idempotent)
        success = ConversationDatabase.save_message(
            conversation_id=conversation_id,
            message_id=message_id,
            role=role,
            content=content,
            timestamp=timestamp,
            display_content=display_content,
        )

        # Update conversation's updated_at timestamp
        ConversationDatabase.update_conversation(conversation_id, user['id'])

        # Note: File attachments are stored as part of the message content/displayContent.
        # The attachment metadata in the request body is for frontend reference only.

        if success:
            print(f"[API/messages] Saved {role} message {message_id} for conv {conversation_id}")
            return jsonify({"success": True})
        else:
            return jsonify({"error": "Failed to save message"}), 500

    except Exception as e:
        print(f"Error saving message to conversation: {str(e)}")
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
        # The database method now handles both regular and Mini Verse shared conversations
        conversation = SharedConversationDatabase.get_shared_conversation(share_token)

        if not conversation:
            return jsonify({"error": "Shared conversation not found or has expired"}), 404

        return jsonify({
            "success": True,
            "conversation": conversation
        })
    except Exception as e:
        print(f"Error in get_shared_conversation: {str(e)}")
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
        tool_usages = data.get('toolUsages')
        attachments = data.get('attachments', [])

        if not all([message_id, role, content, timestamp]):
            return jsonify({"error": "Missing required fields"}), 400

        # SKIP for temporary conversations (prefixed with temp_)
        if conversation_id and conversation_id.startswith('temp_'):
            print(f"[API] Skipping database save for message in temporary conversation: {conversation_id}")
            return jsonify({"success": True, "message": "Ignored (temporary chat)"})

        # Ensure conversation exists before saving message
        # This prevents foreign key constraint errors from race conditions
        existing_conv = ConversationDatabase.get_conversation(conversation_id, user['id'])
        if not existing_conv:
            # Auto-create the conversation with a default title
            ConversationDatabase.create_conversation(user['id'], conversation_id, 'New Chat')

        # Save message
        success = ConversationDatabase.save_message(
            conversation_id, message_id, role, content, timestamp, 
            display_content=display_content, thinking=thinking, tool_usages=tool_usages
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

        # TEMPORARY BYPASS: Do not save files to storage
        safe_filename = file.filename
        file_path = ""
        is_encrypted = False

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

                # Generate description using configured vision model (qwen3-vl:32b or 4b)
                print(f"Generating description for uploaded image: {file.filename}")
                image_description = PDFImageProcessor.generate_image_description(image_base64)
                print(f"Generated description: {image_description}")
            except Exception as e:
                print(f"Warning: Failed to generate image description: {str(e)}")
                image_description = "[Image description unavailable]"

        # TEMPORARY BYPASS: Do not save file metadata to database
        import uuid
        file_id = str(uuid.uuid4())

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

        # Get document info from database to get conversation_id
        doc_info = RAGDatabase.get_rag_document(doc_id)
        conversation_id = doc_info.get('conversation_id') if doc_info else None

        # Delete from vector store (requires user_id and conversation_id for collection lookup)
        rag_service = get_rag_service()
        rag_service.delete_document(doc_id, user_id=user['id'], conversation_id=conversation_id)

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
            base_url=DEFAULT_BASE_URL,
            temperature=0.3,
            client_kwargs={
                "headers": get_ollama_request_headers(),
                "verify": get_ollama_verify_ssl()
            }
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
                    base_url=DEFAULT_BASE_URL,
                    temperature=0.3,
                    client_kwargs={
                        "headers": get_ollama_request_headers(),
                        "verify": get_ollama_verify_ssl()
                    }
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
            return jsonify({
                "error": "File not found, has already been downloaded, or has expired (24h limit). Please generate it again.",
                "expired": True,
                "file_id": file_id
            }), 404

        file_path = file_info.get('path')
        filename = file_info.get('filename')

        # Determine MIME type
        format = file_info.get('format', 'txt')
        mime_types = {
            'pdf': 'application/pdf',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'doc': 'application/msword',
            'txt': 'text/plain',
            'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        }
        mimetype = mime_types.get(format, 'application/octet-stream')

        # Try to serve directly from DB content if physical file is missing
        if not os.path.exists(file_path):
            if file_info.get('content'):
                print(f"[Download] Serving file {file_id} directly from Oracle binary storage")
                return send_file(
                    BytesIO(file_info['content']),
                    mimetype=mimetype,
                    as_attachment=True,
                    download_name=filename
                )
            else:
                msg = f"[Download] Critical: Physical file missing AND no content in DB for {file_id}"
                print(msg)
                return jsonify({"error": msg}), 404

        # Serve the file from disk if present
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
        return jsonify({
            "error": f"Error downloading file: {str(e)}",
            "expired": False,
            "file_id": file_id
        }), 500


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
        # Use database counts for accuracy (owner_id is the user_id from the miniverse)
        rag_service = get_miniverse_rag_service()
        for mv in miniverses:
            owner_id = mv.get('user_id', user['id'])
            documents = MiniVerseDatabase.get_mini_verse_documents(mv['id'], owner_id)
            urls = MiniVerseDatabase.get_mini_verse_urls(mv['id'], owner_id)
            stats = rag_service.get_collection_stats(mv['id'])
            # Count both documents and URLs as "docs" for display
            mv['document_count'] = len(documents) + len(urls)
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
        is_draft = data.get('is_draft', False)

        if not name or not domain:
            return jsonify({"error": "Name and domain are required"}), 400

        import uuid
        miniverse_id = str(uuid.uuid4())

        success = MiniVerseDatabase.create_mini_verse(
            miniverse_id, user['id'], name, domain,
            description, system_prompt, icon, color,
            enable_web_search, enable_agentic, is_draft=is_draft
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

        # Get documents, URLs, and stats using the owner's user_id (for shared miniverses)
        owner_id = miniverse.get('user_id', user['id'])
        documents = MiniVerseDatabase.get_mini_verse_documents(miniverse_id, owner_id)
        urls = MiniVerseDatabase.get_mini_verse_urls(miniverse_id, owner_id)
        rag_service = get_miniverse_rag_service()
        stats = rag_service.get_collection_stats(miniverse_id)

        # Also update document_count to use database count for accuracy
        miniverse['document_count'] = len(documents) + len(urls)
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
            is_shared=data.get('is_shared'),
            is_draft=data.get('is_draft')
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
        
        # New mode-based sharing: "all", "selected", "private"
        # Backward compatibility: handle 'is_shared' boolean
        is_shared_bool = data.get('is_shared')
        share_mode = data.get('share_mode')
        user_ids = data.get('user_ids', [])

        if share_mode is None and is_shared_bool is not None:
            share_mode = "all" if is_shared_bool else "private"

        is_shared = (share_mode == "all")

        # 1. Update the is_shared flag on the mini_verse itself
        success = MiniVerseDatabase.update_mini_verse(
            miniverse_id, user['id'],
            is_shared=is_shared
        )

        if not success:
            return jsonify({"error": "Failed to update sharing. You must be the owner."}), 403

        # 2. Update explicit user shares
        if share_mode == "selected":
            MiniVerseDatabase.update_mini_verse_shares(miniverse_id, user['id'], user_ids)
        else:
            # If changed to 'all' or 'private', we should probably clear explicit shares
            # but maybe it's better to keep them in case they toggle back?
            # For simplicity and correctness, let's clear them if mode is not 'selected'.
            MiniVerseDatabase.update_mini_verse_shares(miniverse_id, user['id'], [])

        status = f"shared in mode: {share_mode}"
        return jsonify({
            "success": True, 
            "message": f"Mini Verse {status}", 
            "is_shared": is_shared,
            "share_mode": share_mode
        })
    except Exception as e:
        print(f"Error toggling Mini Verse share: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/shared-users', methods=['GET'])
@require_auth
def get_miniverse_shared_users(miniverse_id):
    """Get the list of users a Mini Verse is explicitly shared with."""
    try:
        user = get_current_user()
        shared_users = MiniVerseDatabase.get_mini_verse_shared_users(miniverse_id, user['id'])
        return jsonify({
            "success": True,
            "shared_users": shared_users
        })
    except Exception as e:
        print(f"Error getting Mini Verse shared users: {str(e)}")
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
    """Get all URLs in a Mini Verse (supports shared Mini Verses)."""
    try:
        user = get_current_user()
        # Get the Mini Verse to find the owner (for shared Mini Verses)
        miniverse = MiniVerseDatabase.get_mini_verse(miniverse_id, user['id'])
        if not miniverse:
            return jsonify({"error": "Mini Verse not found or not accessible"}), 404

        # Use owner's user_id for fetching URLs (important for shared Mini Verses)
        owner_id = miniverse.get('user_id', user['id'])
        urls = MiniVerseDatabase.get_mini_verse_urls(miniverse_id, owner_id)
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

        # Normalize URL: add https:// if scheme is missing
        if url and not (url.startswith('http://') or url.startswith('https://')):
            url = 'https://' + url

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
            return jsonify({"error": result.get("error")}), 400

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

        # SKIP for temporary conversations (prefixed with temp_)
        if conversation_id and conversation_id.startswith('temp_'):
            print(f"[MiniVerse] Skipping explicit creation for temporary conversation: {conversation_id}")
            return jsonify({
                "success": True,
                "conversation_id": conversation_id,
                "message": "Ignored (temporary chat)"
            })

        # Check if conversation already exists
        existing = MiniVerseDatabase.get_conversation(conversation_id, user['id'])
        if existing:
            return jsonify({
                "success": True,
                "conversation_id": conversation_id,
                "already_exists": True
            })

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
@app.route('/api/miniverses/<miniverse_id>/conversations/<conversation_id>', methods=['DELETE'])
@require_auth
def delete_miniverse_conversation(miniverse_id, conversation_id):
    """Delete a Mini Verse conversation."""
    try:
        user = get_current_user()
        success = MiniVerseDatabase.delete_conversation(conversation_id, user['id'])
        if success:
            return jsonify({"success": True})
        else:
            return jsonify({"error": "Failed to delete conversation or not found"}), 404
    except Exception as e:
        print(f"Error deleting Mini Verse conversation: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/<miniverse_id>/conversations/<conversation_id>/share', methods=['POST'])
@require_auth
def share_miniverse_conversation(miniverse_id, conversation_id):
    """Create a share link for a Mini Verse conversation."""
    try:
        user = get_current_user()
        share_token = MiniVerseDatabase.share_conversation(conversation_id, user['id'])
        if share_token:
            return jsonify({
                "success": True,
                "shareToken": share_token,
                "shareUrl": f"/shared/{share_token}"
            })
        else:
            return jsonify({"error": "Failed to share conversation or not found"}), 404
    except Exception as e:
        print(f"Error sharing Mini Verse conversation: {str(e)}")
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
        # Use LLMVerse for inference (VM .3)
        messages = [
            {"role": "user", "content": f"Enhance this prompt for the {domain} domain:\n\n{prompt}"}
        ]

        result = llmverse_chat(
            messages=messages,
            system_prompt=enhancement_system,
            temperature=0.7,
            enable_thinking=False
        )

        if not result.get('success'):
            raise Exception(result.get('error', 'LLMVerse request failed'))

        enhanced_prompt = result.get('content', '').strip()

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
    """Handle streaming chat for Mini Verse with RAG context and optional web search.

    Mini Verses use a dedicated inference model (qwen3:32b by default) via Ollama,
    separate from the main chat inference backend configuration.
    """
    try:
        user = get_current_user()
        data = request.json

        messages = data.get('messages', [])
        # Mini Verses ALWAYS use the dedicated Ollama model (configured via MINIVERSE_INFERENCE_MODEL)
        # This defaults to qwen3:32b for all Mini Verse chat conversations
        # The frontend model selection is ignored to ensure consistent behavior across all Mini Verses
        model = get_miniverse_inference_model()
        temperature = data.get('temperature') # Get from request if provided

        # Use global temperature if not provided by user
        if temperature is None:
            from llm_config import get_llm_temperature
            temperature = get_llm_temperature()
        else:
            try:
                temperature = float(temperature)
            except (ValueError, TypeError):
                from llm_config import get_llm_temperature
                temperature = get_llm_temperature()
        conversation_id = data.get('conversationId')
        use_rag = data.get('useRag', True)
        enable_reasoning = data.get('enableReasoning', True) # Get enableReasoning flag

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

        # Perform web search with RAG if enabled
        web_search_context = ""
        search_results = None
        if enable_web_search and last_user_msg:
            print(f"=== MINI VERSE WEB SEARCH WITH RAG ===")
            print(f"Search query: {last_user_msg}")
            try:
                rag_search_data = WebSearchRAG.search_with_rag(
                    query=last_user_msg,
                    max_results=5,
                    top_k=5,
                    timelimit='m'
                )
                if rag_search_data.get('success'):
                    web_search_context = WebSearchRAG.format_rag_results_for_context(rag_search_data)
                    method = rag_search_data.get('method', 'rag')
                    chunks_count = len(rag_search_data.get('chunks', []))
                    sources_count = len(rag_search_data.get('sources', []))
                    print(f"[WebSearchRAG] Method: {method}, {chunks_count} chunks from {sources_count} sources")

                    # Build search results for sources display
                    search_results = {
                        'success': True,
                        'results': [
                            {'title': s.get('title', ''), 'url': s.get('url', '')}
                            for s in rag_search_data.get('sources', [])
                        ],
                        'count': sources_count
                    }
            except Exception as ws_err:
                print(f"Mini Verse web search RAG error: {ws_err}")

        # Build system message with Mini Verse context
        custom_system = miniverse.get('system_prompt', '')

        # Pass the system prompt directly as configured in the frontend
        system_content = custom_system if custom_system else "Vous êtes un assistant IA utile."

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

        user_message_id = data.get('userMessageId')
        assistant_message_id = data.get('assistantMessageId') # Pass assistant message ID to prevent duplicates


        # Create streaming response
        def generate():
            nonlocal search_results
            
            # Save the user's message before we begin streaming the AI response
            # SKIP for temporary conversations (prefixed with temp_)
            is_temporary = conversation_id and conversation_id.startswith('temp_')

            if conversation_id and last_user_msg and user_message_id and not is_temporary:
                import time
                try:
                    existing_conv = MiniVerseDatabase.get_conversation(conversation_id, user['id'])
                    if not existing_conv:
                        MiniVerseDatabase.create_conversation(conversation_id, miniverse_id, user['id'], "New Chat")
                        
                    MiniVerseDatabase.save_message(
                        conversation_id, user_message_id, 'user',
                        last_user_msg, int(time.time() * 1000)
                    )
                except Exception as save_err:
                    print(f"Warning: Failed to save user message: {save_err}")
            
            try:
                # Send search results first if web search was performed
                if search_results and search_results.get('success'):
                    search_event = json.dumps({
                        'searchResults': search_results.get('results', []),
                        'searchQuery': last_user_msg
                    })
                    yield f"data: {search_event}\n\n"

                # Track token usage
                token_usage = {
                    'prompt_tokens': 0,
                    'completion_tokens': 0,
                    'total_tokens': 0
                }

                # Convert LangChain messages to Ollama format
                # Convert LangChain messages to simple format for LLMVerse
                llmverse_messages = []
                for lc_msg in lc_messages:
                    if not isinstance(lc_msg, SystemMessage): # Skip system message as we pass it separately
                        llmverse_messages.append({'role': 'user' if isinstance(lc_msg, HumanMessage) else 'assistant', 'content': lc_msg.content})

                full_response = ""
                thinking_response = ""
                tool_usages = []
                client_disconnected = False
                try:
                    for chunk in llmverse_chat_stream(
                        messages=llmverse_messages,
                        temperature=temperature,
                        max_tokens=DEFAULT_GENERATION_TOKENS,
                        system_prompt=system_content,
                        enable_thinking=enable_reasoning,
                    ):
                        if chunk.get('type') == 'tool_use':
                            if not client_disconnected:
                                try:
                                    # Track tool use for persistence
                                    tool_usages.append({
                                        'name': chunk.get('tool_name'),
                                        'input': chunk.get('tool_input'),
                                        'status': 'running'
                                    })
                                    # Send tool usage notification
                                    event = json.dumps({
                                        'toolUse': {
                                            'name': chunk.get('tool_name'),
                                            'input': chunk.get('tool_input')
                                        }
                                    })
                                    yield f"data: {event}\n\n"
                                except GeneratorExit:
                                    client_disconnected = True

                        elif chunk.get('type') == 'tool_result':
                            if not client_disconnected:
                                try:
                                    # Update tool result for persistence
                                    for tool in tool_usages:
                                        if tool['name'] == chunk.get('tool_name') and tool.get('status') == 'running':
                                            tool['status'] = 'complete'
                                            tool['result'] = chunk.get('result')
                                            break
                                            
                                    # Send tool result notification
                                    event = json.dumps({
                                        'toolResult': {
                                            'name': chunk.get('tool_name'),
                                            'result': chunk.get('result')
                                        }
                                    })
                                    yield f"data: {event}\n\n"
                                except GeneratorExit:
                                    client_disconnected = True

                        elif chunk.get('type') == 'content':
                            content = chunk.get('content', '')
                            if content:
                                full_response += content
                                if not client_disconnected:
                                    try:
                                        yield f"data: {json.dumps({'content': content, 'done': False})}\n\n"
                                    except GeneratorExit:
                                        client_disconnected = True
                                        print(f"Mini Verse: Stop requested or client disconnected for conversation {conversation_id}")
                        elif chunk.get('type') == 'thinking':
                            thinking = chunk.get('thinking', '')
                            if thinking:
                                thinking_response += thinking
                                if not client_disconnected:
                                    try:
                                        yield f"data: {json.dumps({'thinking': thinking, 'done': False})}\n\n"
                                    except GeneratorExit:
                                        client_disconnected = True
                                        print(f"Mini Verse: Stop requested or client disconnected (thinking) for conversation {conversation_id}")
                        elif chunk.get('type') == 'error':
                            error_msg = chunk.get('error', 'Unknown error')
                            if not client_disconnected:
                                yield f"data: {json.dumps({'error': error_msg})}\n\n"
                            return
                        elif chunk.get('type') == 'usage':
                            token_usage['prompt_tokens'] = chunk.get('prompt_tokens', 0)
                            token_usage['completion_tokens'] = chunk.get('completion_tokens', 0)
                            token_usage['total_tokens'] = chunk.get('total_tokens', 0)
                        elif chunk.get('type') == 'done':
                            pass

                    # Append sources if web search was used
                    if search_results and search_results.get('success'):
                        sources_text = "\n\n---\n**Sources:**\n"
                        for idx, result in enumerate(search_results.get('results', []), 1):
                            sources_text += f"{idx}. [{result['title']}]({result['url']})\n"
                        
                        if not client_disconnected:
                            try:
                                yield f"data: {json.dumps({'content': sources_text, 'done': False})}\n\n"
                            except GeneratorExit:
                                client_disconnected = True

                        full_response += sources_text

                finally:
                    # Save assistant message if conversation exists and we have some response
                    if conversation_id and full_response:
                        import uuid
                        import time
                        # Use provided assistant message ID or generate a new one
                        msg_id = assistant_message_id if assistant_message_id else str(uuid.uuid4())
                        timestamp = int(time.time() * 1000)
                        try:
                            MiniVerseDatabase.save_message(
                                conversation_id, msg_id, 'assistant',
                                full_response, timestamp,
                                thinking=thinking_response if thinking_response else None,
                                prompt_tokens=token_usage.get('prompt_tokens'),
                                completion_tokens=token_usage.get('completion_tokens'),
                                total_tokens=token_usage.get('total_tokens'),
                                tool_usages=tool_usages
                            )
                            if client_disconnected:
                                print(f"Mini Verse: Successfully saved background generation for {conversation_id} ({len(full_response)} chars)")
                        except Exception as save_err:
                            print(f"Error saving Mini Verse assistant message: {save_err}")

                # Send token usage before completion signal (only if still connected)
                if not client_disconnected and token_usage['total_tokens'] > 0:
                    try:
                        usage_data = json.dumps({'tokenUsage': token_usage, 'done': False})
                        yield f"data: {usage_data}\n\n"
                    except GeneratorExit:
                        client_disconnected = True

                # Save token usage to user's cumulative total (always do this)
                if token_usage['total_tokens'] > 0:
                    try:
                        UserDatabase.update_token_usage(
                            user['id'],
                            token_usage['prompt_tokens'],
                            token_usage['completion_tokens']
                        )
                    except Exception as token_err:
                        print(f"Warning: Failed to save Mini Verse token usage: {token_err}")

                if not client_disconnected:
                    try:
                        yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"
                    except GeneratorExit:
                        pass


            except Exception as e:
                print(f"Streaming error: {str(e)}")
                import traceback
                traceback.print_exc()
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
    Uses actual RAG context if miniverse_id is provided.
    """
    try:
        user = get_current_user()
        data = request.json

        test_query = data.get('test_query', 'Hello, how can you help me?')
        system_prompt = data.get('system_prompt', '')
        domain = data.get('domain', 'custom')
        name = data.get('name', 'Test Mini Verse')
        enable_web_search = data.get('enable_web_search', False)
        miniverse_id = data.get('miniverse_id')  # Optional: use actual RAG context
        # Mini Verses ALWAYS use the dedicated Ollama model (qwen3:32b by default)
        # Frontend model selection is ignored for consistency
        model = get_miniverse_inference_model()

        # Optional: test with uploaded document content or URL content
        test_content = data.get('test_content', '')  # Sample content to use as context

        # Track RAG context usage
        rag_context_used = False
        rag_chunk_count = 0

        # Build context - prioritize actual RAG context if miniverse_id is provided
        context = ""
        if miniverse_id:
            try:
                rag_service = get_miniverse_rag_service()
                # build_rag_context returns a string
                rag_context_str = rag_service.build_rag_context(
                    miniverse_id, test_query, user['id'], include_sources=True
                )
                if rag_context_str:
                    context = rag_context_str
                    rag_context_used = True
                    # Get chunk count from retrieve_relevant_chunks
                    chunks = rag_service.retrieve_relevant_chunks(miniverse_id, test_query, user['id'])
                    rag_chunk_count = len(chunks) if chunks else 0
            except Exception as rag_err:
                print(f"Warning: Could not retrieve RAG context: {rag_err}")
                import traceback
                traceback.print_exc()
        elif test_content:
            context = f"\n\n### Knowledge Base Sample\n{test_content[:2000]}"  # Limit size

        # Perform web search with RAG if enabled
        web_search_context = ""
        if enable_web_search:
            try:
                rag_search_data = WebSearchRAG.search_with_rag(
                    query=test_query,
                    max_results=3,
                    top_k=3
                )
                if rag_search_data.get('success'):
                    web_search_context = WebSearchRAG.format_rag_results_for_context(rag_search_data)
            except Exception as ws_err:
                print(f"Warning: Web search RAG failed: {ws_err}")

        # Build system message
        system_content = f"""You are an AI assistant specialized in {domain}. You are part of "{name}".

{system_prompt if system_prompt else f'Help the user with {domain}-related questions and tasks.'}"""

        if context:
            system_content += f"\n\n### Knowledge Base\n{context}\n\nUse the knowledge base to answer questions when relevant."

        if web_search_context:
            system_content += f"\n\n### Web Search Results\n{web_search_context}"

        # Generate response
        lc_messages = [
            SystemMessage(content=system_content),
            HumanMessage(content=test_query)
        ]

        try:
            result = llmverse_chat(
                messages=[{"role": "user", "content": test_query}],
                system_prompt=system_content,
                temperature=0.3,
                enable_thinking=True
            )
            if not result.get('success'):
                raise Exception(result.get('error', 'LLMVerse request failed'))
            response_content = result.get('content', '')
            token_usage = result.get('usage', {})
        except Exception as llm_err:
            print(f"LLM Verse invocation failed: {llm_err}")
            return jsonify({
                "error": f"LLM error: {str(llm_err)}. Make sure LLMVerse server is running."
            }), 500

        return jsonify({
            "success": True,
            "test_query": test_query,
            "response": response_content,
            "system_prompt_used": system_content[:500] + "..." if len(system_content) > 500 else system_content,
            "web_search_enabled": enable_web_search,
            "web_search_results": bool(web_search_context),
            "rag_context_used": rag_context_used,
            "rag_chunk_count": rag_chunk_count,
            "tokenUsage": token_usage
        })
    except Exception as e:
        print(f"Error testing Mini Verse config: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/miniverses/test/stream', methods=['POST'])
@require_auth
def test_miniverse_config_stream():
    """
    Streaming version of Mini Verse test configuration.
    Streams response with thinking/reasoning content like the chat endpoint.
    """
    try:
        user = get_current_user()
        data = request.json

        test_query = data.get('test_query', 'Hello, how can you help me?')
        system_prompt = data.get('system_prompt', '')
        domain = data.get('domain', 'custom')
        name = data.get('name', 'Test Mini Verse')
        enable_web_search = data.get('enable_web_search', False)
        miniverse_id = data.get('miniverse_id')
        model = get_miniverse_inference_model()
        test_content = data.get('test_content', '')

        # Track RAG context usage
        rag_context_used = False
        rag_chunk_count = 0

        # Build context
        context = ""
        if miniverse_id:
            try:
                rag_service = get_miniverse_rag_service()
                rag_context_str = rag_service.build_rag_context(
                    miniverse_id, test_query, user['id'], include_sources=True
                )
                if rag_context_str:
                    context = rag_context_str
                    rag_context_used = True
                    chunks = rag_service.retrieve_relevant_chunks(miniverse_id, test_query, user['id'])
                    rag_chunk_count = len(chunks) if chunks else 0
            except Exception as rag_err:
                print(f"Warning: Could not retrieve RAG context: {rag_err}")
        elif test_content:
            context = f"\n\n### Knowledge Base Sample\n{test_content[:2000]}"

        # Perform web search if enabled
        web_search_context = ""
        if enable_web_search:
            try:
                rag_search_data = WebSearchRAG.search_with_rag(
                    query=test_query, max_results=3, top_k=3
                )
                if rag_search_data.get('success'):
                    web_search_context = WebSearchRAG.format_rag_results_for_context(rag_search_data)
            except Exception as ws_err:
                print(f"Warning: Web search RAG failed: {ws_err}")

        # Build system message
        system_content = f"""You are an AI assistant specialized in {domain}. You are part of "{name}".

{system_prompt if system_prompt else f'Help the user with {domain}-related questions and tasks.'}"""

        if context:
            system_content += f"\n\n### Knowledge Base\n{context}\n\nUse the knowledge base to answer questions when relevant."

        if web_search_context:
            system_content += f"\n\n### Web Search Results\n{web_search_context}"

        # Build Ollama messages
        ollama_messages = [
            {'role': 'system', 'content': system_content},
            {'role': 'user', 'content': test_query}
        ]

        def generate():
            try:
                # Send RAG info first
                rag_info = json.dumps({
                    'ragInfo': {
                        'used': rag_context_used,
                        'chunks': rag_chunk_count
                    }
                })
                yield f"data: {rag_info}\n\n"

                # Stream from LLMVerse
                for chunk in llmverse_chat_stream(
                    messages=[{'role': 'user', 'content': test_query}],
                    temperature=0.3,
                    system_prompt=system_content,
                    enable_thinking=True,
                ):
                    if chunk.get('type') == 'content':
                        content = chunk.get('content', '')
                        if content:
                            yield f"data: {json.dumps({'content': content, 'done': False})}\n\n"
                    elif chunk.get('type') == 'thinking':
                        thinking = chunk.get('thinking', '')
                        if thinking:
                            yield f"data: {json.dumps({'thinking': thinking, 'done': False})}\n\n"
                    elif chunk.get('type') == 'error':
                        error_msg = chunk.get('error', 'Unknown error')
                        yield f"data: {json.dumps({'error': error_msg})}\n\n"
                        return
                    elif chunk.get('type') == 'done':
                        pass

                yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"

            except Exception as e:
                print(f"Streaming test error: {str(e)}")
                import traceback
                traceback.print_exc()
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
        print(f"Error in streaming test: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    # Check if we should run in production mode (parallel inference)

    # Check if we should run in production mode (parallel inference)
    if '--production' in sys.argv or '-p' in sys.argv:
        # Production mode: Use gevent for true async parallel inference
        # This is required for concurrent multi-user streaming inference
        print("🚀 Starting in PRODUCTION mode with parallel inference support...")
        print("   Debug: OFF")

        if GEVENT_ENABLED:
            from gevent.pywsgi import WSGIServer

            app.debug = False
            port = int(os.environ.get('BACKEND_PORT', 7000))
            http_server = WSGIServer(('0.0.0.0', port), app)
            print("   ✓ Gevent async server - supports parallel streaming")
            print(f"   Server ready at http://0.0.0.0:{port}")
            http_server.serve_forever()
        else:
            print("   ⚠️  gevent not available, falling back to waitress...")
            try:
                import waitress
                port = int(os.environ.get('BACKEND_PORT', 7000))
                print("   ✓ Waitress server - supports parallel requests")
                print(f"   Server ready at http://0.0.0.0:{port}")
                waitress.serve(app, host='0.0.0.0', port=port, threads=8)
            except ImportError:
                print("   ⚠️  waitress not installed, using threaded werkzeug...")
                from werkzeug.serving import make_server
                app.debug = False
                port = int(os.environ.get('BACKEND_PORT', 7000))
                server = make_server('0.0.0.0', port, app, threaded=True)
                print(f"   Server ready at http://0.0.0.0:{port}")
                server.serve_forever()
    else:
        # Development mode: Still use threading but with debug off for better parallelism
        print("⚠️  Starting in DEVELOPMENT mode")
        print("   For best parallel inference, use: python3 app.py --production")
        print("   Install: pip install gevent or pip install waitress")
        port = int(os.environ.get('BACKEND_PORT', 7000))
        app.run(debug=False, host='0.0.0.0', port=port, threaded=True)

