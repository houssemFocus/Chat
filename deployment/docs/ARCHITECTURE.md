# Architecture Overview

The ChatApp is deployed using a **Two-Tier Architecture** to separate the application logic from the data storage, improving performance and security.

## 🗺️ System Map

```mermaid
graph TD
    User([User Browser]) -- Port 80/443 --> Nginx[Nginx Reverse Proxy]
    
    subgraph VM_App ["Application VM (10.5.13.5)"]
        Nginx -- Proxy --> FE[Frontend - React]
        Nginx -- Proxy --> BE[Backend - Flask]
        BE -- Local --> WS[Websearch Service]
        BE -- Local --> Ollama[Ollama LLM Engine]
    end

    subgraph VM_DB ["Database VM (10.5.13.6)"]
        BE -- Port 5432 --> PG[(PostgreSQL)]
        BE -- Port 6333 --> QD[(Qdrant Vector DB)]
    end
```

## 🖥️ Node Roles

### 1. Application VM (`10.5.13.5`)
- **Nginx**: Serves as the entry point, handles SSL/TLS (future), and routes traffic to Frontend and Backend.
- **Frontend**: The React/Vite user interface.
- **Backend**: The Flask REST API handling business logic and RAG workflows.
- **Websearch**: Utility service for performing internet searches.
- **Ollama**: (Host Service) The inference engine for running LLMs.

### 2. Database VM (`10.5.13.6`)
- **PostgreSQL**: Stores relational data (users, conversations, history).
- **Qdrant**: High-performance vector database for RAG (Retrieval Augmented Generation) and document storage.

## 🔄 Data Flow
1. User interacts with the **Frontend**.
2. Frontend sends requests to the **Backend** via **Nginx**.
3. Backend processes the request, fetching chat history from **PostgreSQL** and vector embeddings from **Qdrant**.
4. LLM responses are generated using **Ollama** and sent back to the user.
