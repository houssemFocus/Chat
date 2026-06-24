# Hybrid RAG System: Graph + Vector Intelligence

This repository contains a high-performance **Hybrid RAG (Retrieval-Augmented Generation)** system that combines the semantic power of **Vector Search** with the relational depth of **Knowledge Graphs (Neo4j)**.

## 🌟 Overview

Unlike standard RAG, which only looks for text similarity, this system extracts entities and relationships from your documents to build a "mental map" of your data. This allows it to answer complex, interconnected questions that typical vector-only systems miss.

### Key Capabilities:
- **Hybrid Search:** Combines vector and graph retrieval for maximum accuracy.
- **Multimodal Ingestion:** Automatically Extracts text and "reads" images in PDFs.
- **Local-First:** Designed to run privately via **Ollama** and **Docker**.
- **Modern UI:** Premium ChatGPT-style interface built with React.

## 🛠️ Tech Stack
- **Framework:** LightRAG
- **Database:** Neo4j (Graph)
- **LLM/Embeddings:** Ollama (Llama 3, Gemma, BGE-M3)
- **Backend:** FastAPI
- **Frontend:** React + Vite

## 📖 Documentation
For a deep dive into how the system works, the architecture, and the hybrid retrieval logic, see:
👉 **[HYBRID_RAG_GUIDE.md](./HYBRID_RAG_GUIDE.md)**

## 🚀 Getting Started

1. **Prerequisites:**
   - Docker installed (for Neo4j).
   - Ollama installed (for local LLMs).

2. **Setup:**
   ```bash
   pip install -r requirements.txt
   docker-compose up -d
   ```

3. **Ingest Data:**
   Place your documents in `data/input/` and run:
   ```bash
   python src/ingest.py
   ```

4. **Query:**
   ```bash
   python src/query.py "Your question here"
   ```

5. **API & UI:**
   Start the backend:
   ```bash
   uvicorn src.api:app --reload
   ```
   Start the frontend:
   ```bash
   cd frontend && npm run dev
   ```

---

*Built for accuracy, scale, and privacy.*
