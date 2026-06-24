"""
FastAPI Backend for Hybrid RAG System
Provides REST API endpoints for file upload, preprocessing, and chat functionality.
"""

import os
import asyncio
import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional, List
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks, Header, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
from pydantic import BaseModel

from . import config
from . import database
from lightrag import LightRAG, QueryParam
from lightrag.utils import EmbeddingFunc, setup_logger
from .prompts import ENTITY_TYPES, apply_french_prompts

# Apply global French prompts once at module level
apply_french_prompts()

# Using LightRAG's default prompts - they are designed to work well
# with the graph + vector hybrid search structure

# Global state
rag_instance = None
preprocessing_status = None

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        dead = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                dead.append(connection)
        for conn in dead:
            try:
                self.active_connections.remove(conn)
            except ValueError:
                pass

manager = ConnectionManager()

def _default_preprocessing_status():
    return {
        "status": "idle",
        "progress": 0,
        "message": "",
        "files_processed": 0,
        "total_files": 0,
        "logs": []
    }

def _get_preprocessing_status():
    global preprocessing_status
    if preprocessing_status is None:
        preprocessing_status = _default_preprocessing_status()
    return preprocessing_status





async def init_rag():
    """Initialize the RAG instance."""
    global rag_instance
    setup_logger("WARNING")
    
    # Get source-specific paths
    source_paths = config.get_source_paths("default")
    
    # Initialize ReRanker if enabled
    reranker = None
    if config.ENABLE_RERANK:
        from .rerank import ReRanker
        reranker = ReRanker()
        print(f"[SUCCESS] Re-ranker initialized: {config.RERANK_BINDING}")

    async def llm_model_func(prompt, system_prompt=None, history_messages=[], **kwargs):
        from . import config
        
        stream = kwargs.get("stream", False)
        
        if config.LLM_BINDING == "vllm":
            from .vllm_client import VLLMClient
            client = VLLMClient()
            return await client.complete(
                prompt,
                system_prompt=system_prompt,
                max_tokens=config.OLLAMA_MAX_NEW_TOKENS,
                stream=stream,
                **kwargs
            )
            
        elif config.LLM_BINDING == "openai":
            from .openai_support import openai_model_complete
            if "stream" in kwargs:
                del kwargs["stream"]
            return await openai_model_complete(
                prompt, 
                system_prompt=system_prompt,
                history_messages=history_messages,
                stream=stream,
                **kwargs
            )
            
        else:
            from .ollama_support import ollama_model_complete
            if "stream" in kwargs:
                del kwargs["stream"]
            return await ollama_model_complete(
                prompt, 
                system_prompt=system_prompt,
                history_messages=history_messages,
                model=config.LLM_MODEL,
                host=config.OLLAMA_HOST,
                stream=stream,
                **kwargs
            )
            
    if config.LLM_BINDING == "openai":
        from .openai_support import openai_embedding
        embed_func = EmbeddingFunc(
            embedding_dim=config.EMBEDDING_DIMENSION,
            max_token_size=8192,
            func=lambda texts: openai_embedding(texts)
        )
    else:
        from .ollama_support import ollama_embedding
        embed_func = EmbeddingFunc(
            embedding_dim=config.EMBEDDING_DIMENSION,
            max_token_size=8192,
            func=lambda texts: ollama_embedding(texts, model=config.EMBEDDING_MODEL, host=config.OLLAMA_HOST)
        )
    
    rag_kwargs = {
        "working_dir": str(source_paths["lightrag_dir"]),
        "llm_model_name": config.LLM_MODEL,
        "graph_storage": "Neo4JStorage",
        "chunk_token_size": config.CHUNK_TOKEN_SIZE,
        "chunk_overlap_token_size": config.CHUNK_OVERLAP_TOKEN_SIZE,
        "default_embedding_timeout": config.EMBEDDING_TIMEOUT,
        "default_llm_timeout": config.LLM_TIMEOUT,
        "addon_params": {"language": "French", "entity_types": ENTITY_TYPES},
        "vector_storage": "MilvusVectorDBStorage",
        "vector_db_storage_cls_kwargs": {
            "uri": config.MILVUS_URI,
            "user": config.MILVUS_USER,
            "password": config.MILVUS_PASSWORD,
            "db_name": config.MILVUS_DB_NAME,
            "collection_name": source_paths["milvus_collection"]
        },
        "embedding_func_max_async": config.EMBEDDING_WORKERS,
        "llm_model_max_async": config.LLM_WORKERS
    }

    if reranker:
        rag_kwargs["rerank_model_func"] = reranker.rerank
        print(f"[INFO] LightRAG configured with re-ranker")
    
    rag_kwargs["llm_model_func"] = llm_model_func
    rag_kwargs["embedding_func"] = embed_func
    
    try:
        print(f"Initializing LightRAG work_dir: {source_paths['lightrag_dir']}")
        print(f"LLM Binding: {config.LLM_BINDING}")
        rag_instance = LightRAG(**rag_kwargs)
        
        print("Initializing storages...")
        await rag_instance.initialize_storages()
        print(f"RAG initialization complete.")
    except Exception as e:
        print(f"ERROR during RAG initialization: {str(e)}")
        import traceback
        traceback.print_exc()
        raise e
    
    return rag_instance


async def get_or_init_rag():
    """Get or initialize the RAG instance."""
    global rag_instance
    if rag_instance is not None:
        return rag_instance
    return await init_rag()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Auto-migrate old flat data layout to sources structure
    _auto_migrate_data()
    
    # Startup
    await init_rag()
    yield
    # Shutdown
    pass


def _auto_migrate_data():
    """Migrate old flat data/input/ and data/lightrag_store/ into sources/default/."""
    import shutil
    
    old_input = config.DATA_DIR / "input"
    old_lightrag = config.DATA_DIR / "lightrag_store"
    bct_docs = Path("bct_documents/bct_documents")
    
    source_paths = config.get_source_paths("default")
    new_input = source_paths["input_dir"]
    new_lightrag = source_paths["lightrag_dir"]
    
    migrated = 0
    
    # Migrate input files from old data/input
    if old_input.exists() and any(old_input.iterdir()):
        new_input.mkdir(parents=True, exist_ok=True)
        for item in old_input.iterdir():
            dest = new_input / item.name
            if not dest.exists():
                shutil.move(str(item), str(dest))
                migrated += 1
                print(f"  [MIGRATE] {item.name} -> sources/default/input/")
    
    # Migrate files from bct_documents if they exist
    if bct_docs.exists() and bct_docs.is_dir():
        new_input.mkdir(parents=True, exist_ok=True)
        for item in bct_docs.iterdir():
            if item.is_file() and not item.name.startswith('.'):
                dest = new_input / item.name
                if not dest.exists():
                    shutil.copy2(str(item), str(dest)) # Copy instead of move for safety
                    migrated += 1
                    print(f"  [MIGRATE] bct_documents/{item.name} -> sources/default/input/")

    # Migrate lightrag store
    if old_lightrag.exists() and any(old_lightrag.iterdir()):
        new_lightrag.mkdir(parents=True, exist_ok=True)
        for item in old_lightrag.iterdir():
            dest = new_lightrag / item.name
            if not dest.exists():
                shutil.move(str(item), str(dest))
                migrated += 1
                print(f"  [MIGRATE] {item.name} -> sources/default/lightrag_store/")
    
    if migrated > 0:
        print(f"✅ Auto-migrated {migrated} items to sources/default/")


app = FastAPI(
    title="Hybrid RAG API",
    description="API for the Hybrid RAG System with LightRAG + Neo4j",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============ Pydantic Models ============

class ChatRequest(BaseModel):
    message: str
    stream: bool = False
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    timestamp: str
    conversation_id: Optional[str] = None


class Message(BaseModel):
    id: str | int
    role: str
    content: str
    timestamp: str


class ConversationCreate(BaseModel):
    title: str = "New Chat"





class ConversationUpdate(BaseModel):
    title: str


class Conversation(BaseModel):
    id: str
    title: str
    createdAt: str
    updatedAt: str
    messages: List[Message]


class FileInfo(BaseModel):
    id: str
    name: str
    size: int
    type: str
    uploaded_at: str
    status: str  # uploaded, processed


class SettingsUpdate(BaseModel):
    llm_binding: Optional[str] = None
    llm_model: Optional[str] = None
    embedding_model: Optional[str] = None


class StatusResponse(BaseModel):
    neo4j_connected: bool
    ollama_available: bool
    llm_binding: str
    llm_model: str
    embedding_model: str
    files_count: int
    preprocessing_status: str


# ============ Helper Functions ============

def get_uploaded_files() -> List[dict]:
    """Get list of uploaded files with metadata, synced with disk."""
    files = []
    source_paths = config.get_source_paths("default")
    input_dir = source_paths["input_dir"]
    metadata_file = input_dir / ".file_metadata.json"
    
    if metadata_file.exists():
        try:
            with open(metadata_file, 'r', encoding='utf-8') as f:
                files = json.load(f)
        except Exception:
            files = []
    
    # Sync with disk: find files on disk that aren't in metadata
    disk_files = [f for f in input_dir.iterdir() if f.is_file() and not f.name.startswith('.')]
    metadata_filenames = {f["name"] for f in files}
    
    changed = False
    for df in disk_files:
        if df.name not in metadata_filenames:
            # Add missing file to metadata
            new_file = {
                "id": str(uuid.uuid4()),
                "name": df.name,
                "size": df.stat().st_size,
                "type": df.suffix[1:] if df.suffix else "unknown",
                "uploaded_at": datetime.fromtimestamp(df.stat().st_ctime).isoformat(),
                "status": "uploaded"
            }
            files.append(new_file)
            changed = True
    
    # Remove files from metadata that aren't on disk
    disk_filenames = {df.name for df in disk_files}
    original_count = len(files)
    files = [f for f in files if f["name"] in disk_filenames]
    if len(files) != original_count:
        changed = True
        
    if changed:
        save_file_metadata(files)
    
    return files


def save_file_metadata(files: List[dict]):
    """Save file metadata."""
    source_paths = config.get_source_paths("default")
    metadata_file = source_paths["input_dir"] / ".file_metadata.json"
    with open(metadata_file, 'w') as f:
        json.dump(files, f, indent=2)


def add_file_metadata(filename: str, size: int, file_type: str) -> dict:
    """Add metadata for a new file."""
    files = get_uploaded_files()
    
    file_info = {
        "id": str(uuid.uuid4()),
        "name": filename,
        "size": size,
        "type": file_type,
        "uploaded_at": datetime.now().isoformat(),
        "status": "uploaded"
    }
    
    # Remove existing entry with same name if exists
    files = [f for f in files if f["name"] != filename]
    files.append(file_info)
    
    save_file_metadata(files)
    return file_info


def _check_neo4j_connection_sync() -> bool:
    """Check if Neo4j is accessible (sync, runs in thread pool)."""
    try:
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(
            config.NEO4J_URI,
            auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD)
        )
        driver.verify_connectivity()
        driver.close()
        return True
    except Exception:
        return False


def _check_ollama_available_sync() -> bool:
    """Check if Ollama is running (sync, runs in thread pool)."""
    try:
        import httpx
        # Respect SSL verification setting from config
        verify = config.OLLAMA_VERIFY_SSL
        # Also pass Authorization header if API key is provided
        headers = {}
        if config.OLLAMA_API_KEY:
            headers["Authorization"] = f"Bearer {config.OLLAMA_API_KEY}"
        response = httpx.get(f"{config.OLLAMA_HOST}/api/tags", headers=headers, verify=verify, timeout=3)
        return response.status_code == 200
    except Exception as e:
        print(f"Error checking Ollama status: {e}")
        return False


async def check_neo4j_connection() -> bool:
    """Check Neo4j without blocking the event loop."""
    return await asyncio.to_thread(_check_neo4j_connection_sync)


async def check_ollama_available() -> bool:
    """Check Ollama without blocking the event loop."""
    return await asyncio.to_thread(_check_ollama_available_sync)


# ============ API Endpoints ============

@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    await manager.connect(websocket)
    try:
        # Send initial status
        await websocket.send_json({
            "type": "connection_established",
            "client_id": client_id,
            "timestamp": datetime.now().isoformat()
        })
        
        while True:
            try:
                # Wait for messages with a timeout; send a ping if idle
                data = await asyncio.wait_for(websocket.receive_text(), timeout=60)
                # Handle ping from client
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
            except asyncio.TimeoutError:
                # Send a server-side ping to keep connection alive
                try:
                    await websocket.send_json({"type": "ping"})
                except Exception:
                    break
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)


@app.get("/api/test-ingestion")
async def test_ingestion():
    """Test ingestion with a simple string to verify Neo4j connection."""
    global rag_instance
    if not rag_instance:
        await init_rag()
    
    test_text = f"Test document created at {datetime.now().isoformat()}. Paris is the capital of France. LightRAG is being tested."
    
    try:
        print("Starting test insertion...")
        await rag_instance.ainsert(test_text)
        print("Test insertion complete.")
        
        # Check Neo4j
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(
            config.NEO4J_URI,
            auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD)
        )
        with driver.session() as session:
            result = session.run("MATCH (n) RETURN count(n) as count")
            count = result.single()["count"]
        driver.close()
        
        return {
            "message": "Test ingestion successful",
            "text_inserted": test_text,
            "neo4j_node_count": count
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e), "traceback": traceback.format_exc()}


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "Hybrid RAG API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/api/status", response_model=StatusResponse)
async def get_status():
    """Get system status (non-blocking)."""
    # Run blocking checks concurrently in thread pool
    neo4j_ok, ollama_ok, files = await asyncio.gather(
        check_neo4j_connection(),
        check_ollama_available(),
        asyncio.to_thread(get_uploaded_files),
    )
    
    return StatusResponse(
        neo4j_connected=neo4j_ok,
        ollama_available=ollama_ok,
        llm_binding=config.LLM_BINDING,
        llm_model=config.LLM_MODEL,
        embedding_model=config.EMBEDDING_MODEL,
        files_count=len(files),
        preprocessing_status=_get_preprocessing_status()["status"]
    )




@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload a document file."""
    # Validate file type
    allowed_extensions = ['.pdf', '.txt', '.md']
    file_ext = Path(file.filename).suffix.lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"File type not allowed. Supported: {', '.join(allowed_extensions)}"
        )
    
    source_paths = config.get_source_paths("default")
    input_dir = source_paths["input_dir"]
    
    # Save file
    file_path = input_dir / file.filename
    content = await file.read()
    
    with open(file_path, 'wb') as f:
        f.write(content)
    
    # Add metadata
    file_info = add_file_metadata(
        filename=file.filename,
        size=len(content),
        file_type=file_ext[1:]
    )
    
    return {
        "message": "File uploaded successfully",
        "file": file_info
    }


@app.get("/api/files")
async def list_files():
    """List all uploaded files."""
    files = get_uploaded_files()
    return {"files": files}


@app.get("/api/files/{file_id}")
async def get_file(file_id: str):
    """Get file content/preview."""
    files = get_uploaded_files()
    file_info = next((f for f in files if f["id"] == file_id), None)
    
    if not file_info:
        raise HTTPException(status_code=404, detail="File not found")
    
    source_paths = config.get_source_paths("default")
    file_path = source_paths["input_dir"] / file_info["name"]
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")
    
    content = ""
    if file_info["type"] in ["txt", "md"]:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    elif file_info["type"] == "pdf":
        try:
            import fitz
            doc = fitz.open(file_path)
            for page in doc:
                content += page.get_text() + "\n"
            doc.close()
        except Exception as e:
            content = f"Error reading PDF: {str(e)}"
    
    return {
        "file": file_info,
        "content": content[:50000]  # Limit content size
    }


@app.get("/api/files/download/{filename:path}")
async def download_file_endpoint(filename: str):
    """Download a specific file by its filename."""
    source_paths = config.get_source_paths("default")
    input_dir = source_paths["input_dir"]
    file_path = input_dir / filename
    
    if not file_path.exists() or not file_path.is_file():
        import re
        def normalize_name(name: str) -> str:
            # Lowercase and remove all non-alphanumeric characters from the base name
            base = Path(name).stem.lower()
            return re.sub(r'[^a-z0-9]', '', base)
            
        req_norm = normalize_name(filename)
        match_found = False
        
        # First pass: try to find an exact normalized match
        for f in input_dir.iterdir():
            if f.is_file() and not f.name.startswith('.'):
                if normalize_name(f.name) == req_norm:
                    file_path = f
                    match_found = True
                    break
                    
        # Second pass: substring match if not found
        if not match_found:
            for f in input_dir.iterdir():
                if f.is_file() and not f.name.startswith('.'):
                    f_norm = normalize_name(f.name)
                    if req_norm and f_norm and (req_norm in f_norm or f_norm in req_norm):
                        file_path = f
                        match_found = True
                        break

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
        
    return FileResponse(
        path=file_path,
        filename=file_path.name,
        media_type="application/pdf" if file_path.name.lower().endswith('.pdf') else "application/octet-stream"
    )


@app.delete("/api/files/{file_id}")
async def delete_file(file_id: str):
    """Delete a file."""
    files = get_uploaded_files()
    file_info = next((f for f in files if f["id"] == file_id), None)
    
    if not file_info:
        raise HTTPException(status_code=404, detail="File not found")
    
    source_paths = config.get_source_paths("default")
    # Delete from disk
    file_path = source_paths["input_dir"] / file_info["name"]
    if file_path.exists():
        os.remove(file_path)
    
    # Remove from metadata
    files = [f for f in files if f["id"] != file_id]
    save_file_metadata(files)
    
    return {"message": "File deleted successfully"}


@app.post("/api/preprocess")
async def start_preprocessing(background_tasks: BackgroundTasks):
    """Start document preprocessing/ingestion."""
    global preprocessing_status
    status = _get_preprocessing_status()
    
    if status["status"] == "processing":
        raise HTTPException(status_code=400, detail="Preprocessing already in progress")
    
    # Reset status
    preprocessing_status = {
        "status": "processing",
        "progress": 0,
        "message": "Starting...",
        "files_processed": 0,
        "total_files": 0,
        "logs": []
    }
    
    # Start background task
    background_tasks.add_task(run_preprocessing)
    
    # Notify via WebSocket
    await manager.broadcast({
        "type": "preprocessing_started",
        "status": preprocessing_status
    })
    
    return {"message": "Preprocessing started", "status": preprocessing_status}


async def run_preprocessing():
    """Background task for preprocessing documents."""
    status = _get_preprocessing_status()
    
    try:
        import fitz
        
        rag = await get_or_init_rag()
        
        source_paths = config.get_source_paths("default")
        input_dir = source_paths["input_dir"]
        
        input_files = [f for f in input_dir.rglob("*") 
                       if f.is_file() and not f.name.startswith('.')]
        
        status["total_files"] = len(input_files)
        status["logs"].append(f"Found {len(input_files)} files to process")
        
        # Get current metadata to check status
        files_metadata = get_uploaded_files()
        metadata_map = {f["name"]: f for f in files_metadata}
        
        for idx, file_path in enumerate(input_files):
            try:
                # Skip if already processed
                if file_path.name in metadata_map and metadata_map[file_path.name].get("status") == "processed":
                    status["logs"].append(f"Skipping {file_path.name} (already processed)")
                    status["files_processed"] = idx + 1
                    status["progress"] = int((idx + 1) / len(input_files) * 100) if len(input_files) > 0 else 100
                    continue

                status["message"] = f"Processing {file_path.name}..."
                status["logs"].append(f"Processing: {file_path.name}")
                
                content = ""
                
                if file_path.suffix.lower() == '.pdf':
                    doc = fitz.open(file_path)
                    for page in doc:
                        content += page.get_text() + "\n"
                    doc.close()
                    
                elif file_path.suffix.lower() in ['.txt', '.md']:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                
                if content:
                    # Ingest into LightRAG instance
                    await rag.ainsert(content, file_paths=[str(file_path)])
                    status["logs"].append(f"✓ Ingested {file_path.name}")
                    
                    # Update file status in metadata
                    for f in files_metadata:
                        if f["name"] == file_path.name:
                            f["status"] = "processed"
                    save_file_metadata(files_metadata)
                
                status["files_processed"] = idx + 1
                status["progress"] = int((idx + 1) / len(input_files) * 100)
                
                # Broadcast progress update
                await manager.broadcast({
                    "type": "preprocessing_progress",
                    "status": status
                })
                
            except Exception as e:
                status["logs"].append(f"✗ Error with {file_path.name}: {str(e)}")
                await manager.broadcast({
                    "type": "preprocessing_error",
                    "message": str(e),
                    "file": file_path.name
                })
        
        status["status"] = "complete"
        status["message"] = "Preprocessing complete!"
        status["logs"].append("All files processed successfully")
        
        # Final broadcast
        await manager.broadcast({
            "type": "preprocessing_complete",
            "status": status
        })
        
    except Exception as e:
        status["status"] = "error"
        status["message"] = f"Error: {str(e)}"
        status["logs"].append(f"Fatal error during preprocessing: {str(e)}")


@app.get("/api/preprocess/status")
async def get_preprocessing_status_endpoint():
    """Get current preprocessing status."""
    return _get_preprocessing_status()



async def extract_keywords(query: str):
    """Extract search keywords using the RAG instance."""
    try:
        prompt = f"""
        Analyze the following user query and extract key search terms.
        Return a JSON object with these keys:
        - "entities": list of names, places, organizations
        - "years": list of years or time periods
        - "concepts": list of abstract concepts or topics
        
        Query: "{query}"
        
        Return ONLY the JSON.
        """
        
        rag = await get_or_init_rag()
        response = await rag.llm_model_func(prompt)
        
        import re
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(0))
        return {"entities": [], "years": [], "concepts": []}
        
    except Exception as e:
        print(f"Keyword extraction failed: {e}")
        return {"entities": [], "years": [], "concepts": []}


# ============ Conversation Endpoints ============

@app.get("/api/conversations")
async def list_conversations(x_user_id: str = Header(None)):
    """List all conversations for the specific user."""
    if not x_user_id:
        return {"conversations": []}
    conversations = database.get_conversations_for_user(x_user_id)
    return {"conversations": conversations}

@app.post("/api/conversations")
async def create_conversation(req: ConversationCreate, x_user_id: str = Header(None)):
    """Create a new conversation."""
    if not x_user_id:
        raise HTTPException(status_code=400, detail="x-user-id header required")
    new_conv = database.create_conversation(x_user_id, req.title)
    return new_conv

@app.get("/api/conversations/{conv_id}")
async def get_conversation(conv_id: str, x_user_id: str = Header(None)):
    """Get a specific conversation and all messages."""
    if not x_user_id:
        raise HTTPException(status_code=400, detail="x-user-id header required")
    conv = database.get_conversation_full(conv_id, x_user_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv

@app.delete("/api/conversations/{conv_id}")
async def delete_conversation(conv_id: str, x_user_id: str = Header(None)):
    """Delete a conversation."""
    if not x_user_id:
        raise HTTPException(status_code=400, detail="x-user-id header required")
    success = database.delete_conversation(conv_id, x_user_id)
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"message": "Conversation deleted successfully"}

@app.put("/api/conversations/{conv_id}")
async def rename_conversation(conv_id: str, req: ConversationUpdate, x_user_id: str = Header(None)):
    """Rename a conversation."""
    if not x_user_id:
        raise HTTPException(status_code=400, detail="x-user-id header required")
    conv = database.rename_conversation(conv_id, x_user_id, req.title)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


class ChatRequest(BaseModel):
    message: str
    stream: bool = False
    conversation_id: Optional[str] = None


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, x_user_id: str = Header(None)):
    """Send a chat message and get RAG response."""
    rag = await get_or_init_rag()
    
    try:
        # Enforce context via query modification
        query_text = request.message
        
        # Load conversation history if provided
        current_conv = None
        if request.conversation_id and x_user_id:
            current_conv = database.get_conversation_full(request.conversation_id, x_user_id)
            if current_conv and current_conv.get("messages"):
                # Take last 6 messages to provide conversational context
                recent_msgs = current_conv["messages"][-6:]
                history_text = "\n".join([f"{msg['role'].capitalize()}: {msg['content']}" for msg in recent_msgs])
                query_text = f"Previous conversation context:\n{history_text}\n\nCurrent user question: {request.message}"
        elif not request.conversation_id and x_user_id:
            title = request.message[:30] + "..." if len(request.message) > 30 else request.message
            current_conv = database.create_conversation(x_user_id, title)
            request.conversation_id = current_conv["id"]

        
        # ---------------------------------------------------------
        # STREAMING RESPONSE
        # ---------------------------------------------------------
        if request.stream:
            async def generate_chunks():
                # 1. Yield extraction status
                yield json.dumps({"type": "status", "message": "Extracting keywords..."}) + "\n"
                
                # 2. Extract and yield keywords
                keywords = await extract_keywords(query_text)
                yield json.dumps({"type": "keywords", "data": keywords}) + "\n"
                
                # 3. Yield search status
                yield json.dumps({"type": "status", "message": "Searching knowledge graph..."}) + "\n"
                
                # 4. Use LightRAG's streaming capability
                yield json.dumps({"type": "status", "message": "Génération de la réponse..."}) + "\n"
                stream_result = await rag.aquery(
                    query_text,
                    param=QueryParam(
                        mode="hybrid",
                        only_need_context=False,
                        enable_rerank=config.ENABLE_RERANK,
                        top_k=config.RETRIEVAL_TOP_K,
                        stream=True
                    )
                )
                
                full_response = ""
                full_thinking = ""
                # Handle list return (no context found) gracefully
                if isinstance(stream_result, list):
                    full_response = " ".join(str(r) for r in stream_result if r) if stream_result else ""
                    if not full_response.strip():
                        full_response = "Je n'ai pas suffisamment d'informations pour répondre à cette question."
                    yield json.dumps({"type": "content", "chunk": full_response}) + "\n"
                elif hasattr(stream_result, '__aiter__'):
                    # ── Think-tag aware streaming parser ───────────────────
                    # Buffer to handle <think>...</think> split across chunks
                    tag_buf = ""          # rolling buffer for partial tag detection
                    in_think = False      # currently inside <think> block
                    think_buf = ""        # accumulates thinking text for deduplication
                    
                    THINK_OPEN  = "<think>"
                    THINK_CLOSE = "</think>"
                    
                    async for raw_chunk in stream_result:
                        if not raw_chunk:
                            continue
                        
                        tag_buf += raw_chunk
                        
                        # Process the buffer character by character is expensive; 
                        # instead, drain complete tokens we can identify
                        while tag_buf:
                            if in_think:
                                close_idx = tag_buf.find(THINK_CLOSE)
                                if close_idx == -1:
                                    # Need more data — but emit what is safe
                                    # Keep last len(THINK_CLOSE)-1 chars in buf for boundary split
                                    safe_end = max(0, len(tag_buf) - len(THINK_CLOSE) + 1)
                                    if safe_end > 0:
                                        think_chunk = tag_buf[:safe_end]
                                        tag_buf = tag_buf[safe_end:]
                                        full_thinking += think_chunk
                                        think_buf += think_chunk
                                        yield json.dumps({"type": "thinking", "chunk": think_chunk}) + "\n"
                                    break  # wait for more chunks
                                else:
                                    # Emit remaining thinking up to </think>
                                    think_chunk = tag_buf[:close_idx]
                                    tag_buf = tag_buf[close_idx + len(THINK_CLOSE):]
                                    if think_chunk:
                                        full_thinking += think_chunk
                                        yield json.dumps({"type": "thinking", "chunk": think_chunk}) + "\n"
                                    in_think = False
                                    # Continue processing rest of tag_buf as content
                            else:
                                open_idx = tag_buf.find(THINK_OPEN)
                                if open_idx == -1:
                                    # No think tag — emit safely (keep boundary chars)
                                    safe_end = max(0, len(tag_buf) - len(THINK_OPEN) + 1)
                                    if safe_end > 0:
                                        content_chunk = tag_buf[:safe_end]
                                        tag_buf = tag_buf[safe_end:]
                                        full_response += content_chunk
                                        yield json.dumps({"type": "content", "chunk": content_chunk}) + "\n"
                                    break  # wait for more chunks
                                elif open_idx > 0:
                                    # Emit content before <think>
                                    content_chunk = tag_buf[:open_idx]
                                    tag_buf = tag_buf[open_idx:]
                                    full_response += content_chunk
                                    yield json.dumps({"type": "content", "chunk": content_chunk}) + "\n"
                                else:
                                    # open_idx == 0 — consume the tag
                                    if len(tag_buf) >= len(THINK_OPEN):
                                        tag_buf = tag_buf[len(THINK_OPEN):]
                                        in_think = True
                                    else:
                                        break  # partial tag, wait for more
                    
                    # Flush remaining buffer
                    if tag_buf:
                        if in_think:
                            # Unclosed <think> — treat rest as thinking
                            if tag_buf:
                                full_thinking += tag_buf
                                yield json.dumps({"type": "thinking", "chunk": tag_buf}) + "\n"
                        else:
                            full_response += tag_buf
                            yield json.dumps({"type": "content", "chunk": tag_buf}) + "\n"
                    # ── end think-tag parser ────────────────────────────────
                else:
                    full_response = str(stream_result) if stream_result else ""
                    if not full_response.strip():
                        full_response = "Je n'ai pas suffisamment d'informations pour répondre à cette question."
                    # Also strip any <think> blocks from non-streaming result
                    import re as _re
                    think_match = _re.search(r'<think>(.*?)</think>', full_response, _re.DOTALL)
                    if think_match:
                        full_thinking = think_match.group(1).strip()
                        full_response = _re.sub(r'<think>.*?</think>', '', full_response, flags=_re.DOTALL).strip()
                        if full_thinking:
                            yield json.dumps({"type": "thinking", "chunk": full_thinking}) + "\n"
                    yield json.dumps({"type": "content", "chunk": full_response}) + "\n"
                
                # 5. Yield done signal with conversation_id
                yield json.dumps({"type": "done", "conversation_id": request.conversation_id}) + "\n"
                
                # Save to conversation history
                if current_conv and x_user_id:
                    database.add_message(request.conversation_id, "user", request.message)
                    database.add_message(request.conversation_id, "assistant", full_response)


            return StreamingResponse(
                generate_chunks(), 
                media_type="application/x-ndjson" 
            )

        # ---------------------------------------------------------
        # STANDARD RESPONSE (Blocking)
        # ---------------------------------------------------------
        result = await rag.aquery(
            query_text,
            param=QueryParam(
                mode="hybrid",
                only_need_context=False,
                enable_rerank=config.ENABLE_RERANK,
                top_k=config.RETRIEVAL_TOP_K
            )
        )
        
        # aquery may return a list when no context is found — safely coerce to string
        if isinstance(result, list):
            result = " ".join(str(r) for r in result if r) if result else ""
        elif result is None:
            result = ""
        else:
            result = str(result)
        
        if not result or result.strip() == "":
            result = "Je n'ai pas suffisamment d'informations pour répondre à cette question."
        
        # Extract <think>...</think> blocks and return separately
        import re as _re
        thinking_text = ""
        think_match = _re.search(r'<think>(.*?)</think>', result, _re.DOTALL)
        if think_match:
            thinking_text = think_match.group(1).strip()
            result = _re.sub(r'<think>.*?</think>', '', result, flags=_re.DOTALL).strip()
        if not result:
            result = "Je n'ai pas suffisamment d'informations pour répondre à cette question."
            
        # Save to conversation history
        if current_conv and x_user_id:
            database.add_message(request.conversation_id, "user", request.message)
            database.add_message(request.conversation_id, "assistant", result)
        
        resp_data = {
            "response": result,
            "timestamp": datetime.now().isoformat(),
            "conversation_id": request.conversation_id,
        }
        if thinking_text:
            resp_data["thinking"] = thinking_text
        return resp_data
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@app.get("/api/settings")
async def get_settings():
    """Get current settings."""
    return {
        "llm_binding": config.LLM_BINDING,
        "llm_model": config.LLM_MODEL,
        "embedding_model": config.EMBEDDING_MODEL,
        "ollama_host": config.OLLAMA_HOST,
        "neo4j_uri": config.NEO4J_URI
    }


@app.put("/api/settings")
async def update_settings(settings: SettingsUpdate):
    """Update settings and re-initialize RAG."""
    global rag_instance
    
    if settings.llm_binding:
        config.LLM_BINDING = settings.llm_binding
    if settings.llm_model:
        config.LLM_MODEL = settings.llm_model
    if settings.embedding_model:
        config.EMBEDDING_MODEL = settings.embedding_model
    
    # Re-initialize RAG with new settings
    await init_rag()
    
    return {"message": "Settings updated", "settings": await get_settings()}


@app.delete("/api/admin/clear-all")
async def clear_all_data():
    """Clear all data."""
    global rag_instance, preprocessing_status
    
    try:
        import shutil
        import gc
        from pymilvus import MilvusClient
        
        print("🛑 Clearing all data...")
        
        # 1. Finalize RAG instance to flush all in-memory state to disk
        #    BEFORE deleting files, so we don't race against async flushes
        if rag_instance is not None:
            try:
                await rag_instance.finalize_storages()
            except Exception as e:
                print(f"Warning: Could not finalize RAG storages (non-fatal): {e}")
            rag_instance = None
        gc.collect()
        
        import asyncio
        await asyncio.sleep(1.0) # Wait for any lingering async file writes to complete
        
        # Get source paths
        source_paths = config.get_source_paths("default")
        
        # 2. Delete ALL uploaded files and metadata (including hidden .file_metadata.json)
        input_dir = source_paths["input_dir"]
        if input_dir.exists():
            print(f"🗑️ Deleting input files in {input_dir}")
            shutil.rmtree(input_dir, ignore_errors=True)
        input_dir.mkdir(parents=True, exist_ok=True)

        # 3. Clear and recreate LightRAG working directory
        lightrag_dir = source_paths["lightrag_dir"]
        if lightrag_dir.exists():
            print(f"🗑️ Deleting LightRAG store in {lightrag_dir}")
            for _ in range(3):
                try:
                    shutil.rmtree(lightrag_dir, ignore_errors=False)
                    break
                except Exception as e:
                    import time
                    time.sleep(0.5)
            # Failsafe clean
            if lightrag_dir.exists():
                shutil.rmtree(lightrag_dir, ignore_errors=True)
        lightrag_dir.mkdir(parents=True, exist_ok=True)
        
        # 4. Clear Milvus collections
        try:
            print(f"Connecting to Milvus at {config.MILVUS_URI}...")
            client = MilvusClient(
                uri=config.MILVUS_URI,
                user=config.MILVUS_USER,
                password=config.MILVUS_PASSWORD,
                db_name=config.MILVUS_DB_NAME
            )
            
            base_col = source_paths["milvus_collection"]
            collections_to_drop = [
                base_col, 
                f"{base_col}_entities", 
                f"{base_col}_relationships",
                f"{base_col}_chunks"
            ]
            
            for col_name in collections_to_drop:
                if client.has_collection(collection_name=col_name):
                    client.drop_collection(collection_name=col_name)
                    print(f"✓ Dropped Milvus collection: {col_name}")
            
            client.close()
        except Exception as e:
            print(f"Warning: Could not clear Milvus collections: {e}")

        # 4.5 Clear Neo4j
        try:
            from neo4j import GraphDatabase
            driver = GraphDatabase.driver(
                config.NEO4J_URI,
                auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD)
            )
            with driver.session() as session:
                session.run("MATCH (n) DETACH DELETE n")
                print("✓ Neo4j database cleared")
            driver.close()
        except Exception as e:
            print(f"Warning: Could not clear Neo4j: {e}")
        
        # 5. Reset preprocessing status
        preprocessing_status = _default_preprocessing_status()
        
        # 6. Re-initialize RAG instance
        await init_rag()
        
        return {
            "message": "All data cleared successfully.",
            "cleared": {
                "files": True,
                "metadata": True,
                "vector_storage": True,
                "preprocessing_status": True
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to clear data: {str(e)}")


@app.delete("/api/clear-documents")
async def clear_all_documents():
    """Clear only the uploaded document files."""
    try:
        import shutil
        source_paths = config.get_source_paths("default")
        input_dir = source_paths["input_dir"]
        
        print("🗑️ Clearing uploaded documents...")
        
        if input_dir.exists():
            for item in input_dir.iterdir():
                if item.is_file():
                    item.unlink()
                elif item.is_dir():
                    shutil.rmtree(item)
                    
        # Reset metadata
        save_file_metadata([])
        
        return {"message": "All documents cleared successfully."}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to clear documents: {str(e)}")


# Run with: uvicorn src.api:app --reload --port 8000
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
