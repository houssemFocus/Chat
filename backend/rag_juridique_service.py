"""
RAG Juridique Service — ChatApp Bridge
Proxies requests from ChatApp to the Hybrid RAG FastAPI backend (LightRAG + Neo4j + Milvus).

User endpoints (authenticated):
  POST /api/rag-juridique/chat/stream   — streaming SSE chat
  POST /api/rag-juridique/chat          — blocking chat
  GET  /api/rag-juridique/status        — system status

Admin endpoints (admin only):
  GET    /api/rag-juridique/admin/files                — list uploaded files
  POST   /api/rag-juridique/admin/upload               — upload document
  DELETE /api/rag-juridique/admin/files/<file_id>      — delete document
  POST   /api/rag-juridique/admin/preprocess           — trigger ingestion
  GET    /api/rag-juridique/admin/preprocess/status    — ingestion progress
"""

import os
import json
import httpx
from flask import Blueprint, request, jsonify, Response, stream_with_context
from auth_middleware import require_auth, require_admin, get_current_user
import uuid
from database_oracle import ConversationDatabase

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
RAG_JURIDIQUE_URL = os.environ.get("RAG_JURIDIQUE_URL", "http://localhost:21006")

rag_juridique_bp = Blueprint("rag_juridique", __name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _rag_headers() -> dict:
    """Build headers for requests to the RAG backend."""
    return {"Content-Type": "application/json", "Accept": "application/json"}


def _forward_post(path: str, body: dict, stream: bool = False, timeout: float = 120.0):
    """Forward a POST request to the RAG backend."""
    url = f"{RAG_JURIDIQUE_URL}{path}"
    client = httpx.Client(timeout=timeout)
    if stream:
        return client.stream("POST", url, json=body, headers=_rag_headers())
    resp = client.post(url, json=body, headers=_rag_headers())
    client.close()
    return resp


def _forward_get(path: str, timeout: float = 15.0):
    """Forward a GET request to the RAG backend."""
    url = f"{RAG_JURIDIQUE_URL}{path}"
    with httpx.Client(timeout=timeout) as client:
        return client.get(url, headers=_rag_headers())


def _forward_delete(path: str, timeout: float = 15.0):
    """Forward a DELETE request to the RAG backend."""
    url = f"{RAG_JURIDIQUE_URL}{path}"
    with httpx.Client(timeout=timeout) as client:
        return client.delete(url, headers=_rag_headers())


# ---------------------------------------------------------------------------
# User Endpoints
# ---------------------------------------------------------------------------

def generate_rag_title(conversation_id: str, user_id: int, message: str):
    """Generate a very brief title based on the first question (max 4 words)."""
    try:
        from llmverse_service import llmverse_chat
        system_prompt = "Résumez cette question juridique en 4 mots maximum pour un titre. Renvoyez uniquement le titre, sans guillemets."
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": message[:500]}
        ]
        response = llmverse_chat(messages=messages, temperature=0.3, max_tokens=15, enable_thinking=False)
        if response and response.get('success'):
            title = response.get('content', '').strip().strip('"').strip("'")
            import re
            title = re.sub(r'<think>.*?</think>', '', title, flags=re.DOTALL).strip()
            if title.lower().startswith("titre:") or title.lower().startswith("title:"):
                title = title.split(":", 1)[1].strip()
            
            if title:
                title = title.title()
                ConversationDatabase.update_conversation(conversation_id, user_id, title=title)
                print(f"[RAG Title Gen] Updated title to: {title}", flush=True)
    except Exception as e:
        print(f"[RAG Title Gen] Error: {e}", flush=True)



@rag_juridique_bp.route("/status", methods=["GET"])
@require_auth
def get_status():
    """Get RAG system status (Neo4j, Milvus, files count)."""
    try:
        resp = _forward_get("/api/status")
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": f"RAG backend unavailable: {str(e)}"}), 503

@rag_juridique_bp.route("/files/download/<path:filename>", methods=["GET"])
# Note: require_auth might be problematic if the browser opens a new tab and doesn't send the token in headers.
# If auth is required, cookies are sent, but if using Bearer tokens, normal <a> tags won't work.
# Assuming standard cookie auth is used, require_auth will work.
@require_auth
def download_file(filename):
    """Proxy file download from RAG backend to frontend for viewing."""
    filename = filename.strip()
    # Ensure any spaces in filename are properly url encoded for the request to the backend
    import urllib.parse
    encoded_filename = urllib.parse.quote(filename)
    url = f"{RAG_JURIDIQUE_URL}/api/files/download/{encoded_filename}"
    try:
        client = httpx.Client(timeout=60.0)
        req = client.build_request("GET", url)
        response = client.send(req, stream=True)
        
        if response.status_code != 200:
            client.close()
            return jsonify({"error": "File not found on RAG server"}), response.status_code
            
        def generate():
            try:
                for chunk in response.iter_bytes(chunk_size=8192):
                    yield chunk
            finally:
                response.close()
                client.close()

        headers = {
            "Content-Type": "application/pdf",
            "Content-Disposition": f'inline; filename="{filename}"'
        }
        
        return Response(stream_with_context(generate()), headers=headers)
        
    except Exception as e:
        return jsonify({"error": f"Failed to retrieve file: {str(e)}"}), 500



@rag_juridique_bp.route("/chat", methods=["POST"])
@require_auth
def chat_blocking():
    """Non-streaming chat endpoint — waits for full response."""
    user = get_current_user()
    data = request.get_json() or {}
    message = data.get("message", "").strip()
    conversation_id = data.get("conversation_id")
    mode = data.get("mode", "hybrid")

    if not message:
        return jsonify({"error": "message is required"}), 400

    # Auto-generate conversation ID if missing
    user_id = user["id"] if user else None
    if not conversation_id:
        conversation_id = str(uuid.uuid4())
        if user_id:
            ConversationDatabase.create_conversation(user_id, conversation_id, "RAG Juridique", model="rag_juridique")
            import threading
            threading.Thread(target=generate_rag_title, args=(conversation_id, user_id, message)).start()

    # Save User message
    user_msg_id = str(uuid.uuid4())
    if user_id:
        ConversationDatabase.save_message(conversation_id, user_msg_id, "user", message)

    payload = {
        "message": message + "\n\n(IMPORTANT: When listing 'Références Documentaires' or citing sources, you MUST explicitly include the exact filename ending in .pdf for each reference. Example: '[1] Title of document (Source: filename.pdf)')",
        "stream": False,
        "conversation_id": conversation_id,
    }

    try:
        resp = _forward_post("/api/chat", payload, timeout=180.0)
        result = resp.json()
        result["mode"] = mode
        result["user_id"] = user_id
        
        # Save Assistant message
        if user_id and "response" in result:
            ast_msg_id = str(uuid.uuid4())
            ast_timestamp = int(time.time() * 1000)
            thinking = result.get("thinking")
            ConversationDatabase.save_message(conversation_id, ast_msg_id, "assistant", result["response"], ast_timestamp, thinking=thinking)
            
        return jsonify(result), resp.status_code
    except Exception as e:
        return jsonify({"error": f"RAG query failed: {str(e)}"}), 500


@rag_juridique_bp.route("/chat/stream", methods=["POST"])
@require_auth
def chat_stream():
    """Streaming SSE chat endpoint — proxies NDJSON from RAG backend to SSE."""
    user = get_current_user()
    data = request.get_json() or {}
    message = data.get("message", "").strip()
    conversation_id = data.get("conversation_id")
    mode = data.get("mode", "hybrid")

    if not message:
        return jsonify({"error": "message is required"}), 400

    user_id = user["id"] if user else None
    if not conversation_id:
        conversation_id = str(uuid.uuid4())
        if user_id:
            ConversationDatabase.create_conversation(user_id, conversation_id, "RAG Juridique", model="rag_juridique")
            import threading
            threading.Thread(target=generate_rag_title, args=(conversation_id, user_id, message)).start()

    user_msg_id = str(uuid.uuid4())
    import time
    timestamp = int(time.time() * 1000)
    if user_id:
        success = ConversationDatabase.save_message(conversation_id, user_msg_id, "user", message, timestamp)
        if success:
            print(f"[RAG Juridique] Saved user message {user_msg_id} for conv {conversation_id}", flush=True)

    payload = {
        "message": message + "\n\n(IMPORTANT: When listing 'Références Documentaires' or citing sources, you MUST explicitly include the exact filename ending in .pdf for each reference. Example: '[1] Title of document (Source: filename.pdf)')",
        "stream": True,
        "conversation_id": conversation_id,
    }

    def generate():
        assistant_content = ""
        thinking_content = ""
        try:
            with httpx.Client(timeout=180.0) as client:
                with client.stream("POST", f"{RAG_JURIDIQUE_URL}/api/chat",
                                   json=payload, headers=_rag_headers()) as response:
                    buffer = ""
                    for raw_chunk in response.iter_bytes():
                        buffer += raw_chunk.decode("utf-8", errors="replace")
                        # NDJSON: split on newlines
                        while "\n" in buffer:
                            line, buffer = buffer.split("\n", 1)
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                chunk_data = json.loads(line)
                                chunk_type = chunk_data.get("type", "")

                                if chunk_type == "content":
                                    text = chunk_data.get("chunk", "")
                                    assistant_content += text
                                    sse_payload = json.dumps({"content": text})
                                    yield f"data: {sse_payload}\n\n"

                                elif chunk_type == "status":
                                    msg = chunk_data.get("message", "")
                                    sse_payload = json.dumps({"status": msg})
                                    yield f"data: {sse_payload}\n\n"

                                elif chunk_type == "keywords":
                                    sse_payload = json.dumps({"keywords": chunk_data.get("data", {})})
                                    yield f"data: {sse_payload}\n\n"

                                elif chunk_type == "thinking":
                                    text = chunk_data.get("chunk", "")
                                    thinking_content += text
                                    sse_payload = json.dumps({"thinking": text})
                                    yield f"data: {sse_payload}\n\n"

                                elif chunk_type == "done":
                                    cid = chunk_data.get("conversation_id") or conversation_id
                                    if user_id and assistant_content:
                                        ast_msg_id = str(uuid.uuid4())
                                        import time
                                        ast_timestamp = int(time.time() * 1000)
                                        success = ConversationDatabase.save_message(
                                            cid, ast_msg_id, "assistant", assistant_content, 
                                            ast_timestamp, thinking=thinking_content if thinking_content else None
                                        )
                                        if success:
                                            print(f"[RAG Juridique] Saved assistant message {ast_msg_id} for conv {cid} (Thinking chars: {len(thinking_content)})", flush=True)
                                        else:
                                            print(f"[RAG Juridique] Failed to save assistant message {ast_msg_id} for conv {cid}", flush=True)
                                    
                                    if cid:
                                        sse_payload = json.dumps({"conversation_id": cid})
                                        yield f"data: {sse_payload}\n\n"
                                    yield "data: [DONE]\n\n"

                                elif chunk_type == "error":
                                    err_payload = json.dumps({"error": chunk_data.get("message", "Unknown error")})
                                    yield f"data: {err_payload}\n\n"

                            except json.JSONDecodeError:
                                # Partial chunk — keep accumulating
                                buffer = line + "\n" + buffer
                                break

        except httpx.TimeoutException:
            err = json.dumps({"error": "RAG backend timeout — query took too long"})
            yield f"data: {err}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            err = json.dumps({"error": f"RAG backend error: {str(e)}"})
            yield f"data: {err}\n\n"
            yield "data: [DONE]\n\n"

    return Response(
        stream_with_context(generate()),
        content_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


# ---------------------------------------------------------------------------
# Admin Endpoints
# ---------------------------------------------------------------------------

@rag_juridique_bp.route("/conversations", methods=["GET"])
@require_auth
def get_conversations():
    """Get all RAG Juridique conversations for current user."""
    try:
        user = get_current_user()
        all_convs = ConversationDatabase.get_user_conversations(user['id'])
        # Filter for RAG Juridique (by model or fallback to title for older conversations)
        rag_convs = [c for c in all_convs if c.get('model') == 'rag_juridique' or c.get('title') == 'RAG Juridique']
        return jsonify({"success": True, "conversations": rag_convs})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@rag_juridique_bp.route("/conversations/<conversation_id>", methods=["GET"])
@require_auth
def get_conversation(conversation_id):
    """Get specific RAG Juridique conversation and its messages."""
    try:
        user = get_current_user()
        conv = ConversationDatabase.get_conversation(conversation_id, user['id'])
        if not conv:
            return jsonify({"error": "Conversation not found"}), 404
        return jsonify({"success": True, "conversation": conv, "messages": conv.get("messages", [])})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@rag_juridique_bp.route("/conversations/<conversation_id>", methods=["DELETE"])
@require_auth
def delete_conversation(conversation_id):
    """Delete a RAG Juridique conversation."""
    try:
        user = get_current_user()
        ConversationDatabase.delete_conversation(conversation_id, user['id'])
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@rag_juridique_bp.route("/admin/files", methods=["GET"])
@require_admin
def admin_list_files():
    """List all documents available in the RAG system."""
    try:
        resp = _forward_get("/api/files")
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": f"RAG backend unavailable: {str(e)}"}), 503


@rag_juridique_bp.route("/admin/upload", methods=["POST"])
@require_admin
def admin_upload_file():
    """Upload a document to the RAG system (PDF, TXT, MD)."""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "Empty filename"}), 400

    # Forward as multipart to RAG backend
    try:
        url = f"{RAG_JURIDIQUE_URL}/api/upload"
        with httpx.Client(timeout=60.0) as client:
            file_content = file.read()
            resp = client.post(
                url,
                files={"file": (file.filename, file_content, file.content_type or "application/octet-stream")},
            )
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500


@rag_juridique_bp.route("/admin/files/<file_id>", methods=["DELETE"])
@require_admin
def admin_delete_file(file_id: str):
    """Delete a document from the RAG system."""
    try:
        resp = _forward_delete(f"/api/files/{file_id}")
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": f"Delete failed: {str(e)}"}), 500


@rag_juridique_bp.route("/admin/preprocess", methods=["POST"])
@require_admin
def admin_start_preprocessing():
    """Trigger document ingestion into LightRAG (Neo4j + Milvus)."""
    try:
        resp = _forward_post("/api/preprocess", {}, timeout=30.0)
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": f"Preprocessing failed to start: {str(e)}"}), 500


@rag_juridique_bp.route("/admin/preprocess/status", methods=["GET"])
@require_admin
def admin_preprocessing_status():
    """Poll the current ingestion progress."""
    try:
        resp = _forward_get("/api/preprocess/status")
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": f"RAG backend unavailable: {str(e)}"}), 503

@rag_juridique_bp.route("/admin/clear-all", methods=["DELETE"])
@require_admin
def admin_clear_all():
    """Clear all data from the RAG system."""
    try:
        resp = _forward_delete("/api/admin/clear-all", timeout=120.0)
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": f"Clear failed: {str(e)}"}), 500
