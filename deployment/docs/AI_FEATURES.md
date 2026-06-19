# AI Features & RAG Inference Documentation

This document provides a comprehensive deep dive into the AI architecture of the ChatApp, focusing on the end-to-end Document-to-Inference pipeline using LlamaIndex, Qdrant, and LLMVerse.

## 🧠 LLMVerse Inference Engine

The application utilizes **LLMVerse** as the core inference engine. It is responsible for two major tasks:
1. **Text Generation**: Generating chat responses based on user queries and provided context.
2. **Embeddings**: Creating high-dimensional vector embeddings (`LLMVerseEmbedding`) for documents before they are stored in the vector database.

---

## ⚙️ The End-to-End Document-to-Inference Pipeline

The pipeline relies on **LlamaIndex** to orchestrate chunking, indexing, and retrieval, while **Qdrant** acts as the high-performance vector store. Here is the detailed step-by-step breakdown of how a document becomes an AI-generated answer.

### Phase 1: Ingestion & Chunking
When a user uploads a document, it must be broken down into digestible pieces for the AI.
1. **Document Parsing**: The document is read and converted into raw text (`LlamaDocument`).
2. **Intelligent Chunking (LlamaIndex)**: The text is passed through LlamaIndex's `SentenceSplitter`. 
   - **Chunk Size (`RAG_CHUNK_SIZE`)**: Defines the maximum number of tokens per chunk to maintain context without overflowing the LLM window.
   - **Chunk Overlap (`RAG_CHUNK_OVERLAP`)**: Ensures sentences at the edge of chunks aren't cut off by carrying over a small percentage of text into the next chunk.
3. **Metadata Enrichment**: Each chunk is converted into a `TextNode`. The system enriches these nodes with structural metadata, including the source filename, page numbers, character offsets, section headers, and the specific conversation ID to ensure strict data isolation.

### Phase 2: Embedding & Indexing
Once chunked, the text needs to be converted into numbers (vectors) so the system can measure semantic similarity.
1. **Vectorization**: Each `TextNode` is sent to the `LLMVerseEmbedding` model, which converts the text into a dense vector array.
2. **Storage Context (LlamaIndex & Qdrant)**: A LlamaIndex `StorageContext` binds the vector index directly to the Qdrant backend.
3. **Vector Storage**: The vectors and their metadata are inserted into an isolated Qdrant collection (e.g., `user_{id}_conv_{conv_id}`). Qdrant is configured to use **Cosine Similarity** to measure the distance between vectors.

### Phase 3: Retrieval (Semantic Search)
When a user submits a prompt, the system must find the most relevant context from the document.
1. **Query Embedding**: The user's query is embedded using the exact same `LLMVerseEmbedding` model used during ingestion.
2. **Vector Search**: The system queries the specific Qdrant collection. Qdrant mathematically compares the query vector against all document vectors in that collection using cosine similarity.
3. **Scoring & Filtering (LlamaIndex)**: LlamaIndex receives the results and returns them as a list of `NodeWithScore` objects.
   - **Top K (`RAG_TOP_K`)**: The system limits the results to the top *K* most relevant chunks.
   - **Thresholding (`RAG_SIMILARITY_THRESHOLD`)**: Any chunk that scores below this threshold is aggressively discarded to prevent the LLM from hallucinating based on loosely related data.

### Phase 4: Generation & Inference
With the relevant context retrieved, the LLM generates the final answer.
1. **Context Assembly**: The `rag_service.py` (`build_rag_context()`) compiles the retrieved chunks into a single string. It formats them with specific source references (e.g., `"Source: report.pdf | Page 3-4 | Section: Introduction | Chunk 2/10"`).
2. **Prompt Injection**: The assembled context string is prepended to the user's original query to create an enriched prompt.
3. **LLMVerse Streaming**: The enriched prompt is sent to the LLMVerse text generation endpoint. 
4. **Response Delivery**: LLMVerse streams the generated answer back to the backend chunk-by-chunk, which forwards it to the React frontend in real-time, completing the inference loop.

---

## 📁 Python File Mapping

The following Python files are responsible for orchestrating these AI features:

### 1. `backend/rag_service.py`
- **Purpose**: The primary orchestrator for the LlamaIndex & Qdrant RAG pipeline.
- **Key Responsibilities**:
  - Initializes the Qdrant client and `LLMVerseEmbedding`.
  - Splits files into `TextNode`s via `chunk_document()`.
  - Pushes vectors into per-conversation Qdrant collections via `index_document()`.
  - Executes the vector search via `retrieve_relevant_chunks()`.
  - Compiles the retrieved chunks into a prompt-friendly string using `build_rag_context()`.

### 2. `backend/miniverse_rag_service.py`
- **Purpose**: A specialized variant of the RAG service.
- **Key Responsibilities**: Handles inference and retrieval workflows specifically tailored for smaller, custom Miniverse models, while retaining the core Qdrant/LlamaIndex integration.

### 3. `backend/llm_config.py`
- **Purpose**: Centralized configuration for the entire AI stack.
- **Key Responsibilities**: 
  - Manages environment variables for LLMVerse.
  - Sets RAG tuning parameters such as `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`, `RAG_TOP_K`, and `RAG_SIMILARITY_THRESHOLD`.
  - Defines connection details for `QDRANT_HOST`.

### 4. `backend/app.py`
- **Purpose**: The main Flask API entry point.
- **Key Responsibilities**: Defines the HTTP endpoints for chat inference and document uploading, bridging the gap between the frontend UI, the RAG service, and the LLMVerse streaming endpoints.
