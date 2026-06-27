# ChatABT — Enterprise AI Chat Platform

> Secure, local-first LLM chat with RAG, vision, web search, and Active Directory integration.

---

## Table of Contents

- [Overview](#overview)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [Project Structure](#project-structure)
- [API Reference](#api-reference)
- [Deployment](#deployment)
- [Monitoring](#monitoring)
- [Development](#development)

---

## Overview

ChatABT is a high-performance, enterprise-grade AI chat application built for secure, on-premise LLM interactions. It combines local inference (via Ollama) with Retrieval-Augmented Generation (RAG), multi-modal vision support, real-time web search, and enterprise authentication — all containerized for easy deployment.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18, TypeScript, Vite, CSS Modules, Lucide React |
| **Backend** | Python 3.10+, Flask, Gunicorn |
| **LLM / Inference** | Ollama (Qwen, MedGemma, DeepSeek), LlamaIndex, LangChain, LiteLLM |
| **RAG / Vectors** | Qdrant, Ollama Embeddings (`qwen3-embedding:8b`) |
| **Database** | PostgreSQL (prod), SQLite (dev) |
| **Auth** | LDAP / Active Directory via `ldap3` |
| **Infrastructure** | Docker, Docker Compose, Nginx, Kubernetes (AKS) |
| **Web Search** | Tavily API |
| **File Processing** | PyMuPDF, python-docx, openpyxl, python-pptx, Pandas |

---

## Architecture

```
User (HTTPS)
    │
    ▼
Nginx (Reverse Proxy / SSL)
    ├── Static Files → React SPA (Frontend)
    └── API Requests → Flask API (Backend)
                            ├── Active Directory / LDAP
                            ├── PostgreSQL (metadata)
                            ├── Qdrant (vector store)
                            ├── Web Search Service → Internet
                            └── Ollama Service → NVIDIA GPU
```

### RAG Data Flow

1. **Ingest** — User uploads a document (PDF, DOCX, etc.)
2. **Parse** — Backend extracts text and generates vision-ready representations
3. **Embed** — Chunks are sent to Ollama for local embedding generation
4. **Store** — Vectors and metadata are persisted in Qdrant
5. **Query** — User submits a question
6. **Retrieve** — Relevant chunks are fetched from Qdrant
7. **Generate** — Context + prompt are sent to the LLM for a grounded response

---

## Features

- **Multi-Modal Chat** — Text and image-based interactions; thinking mode for DeepSeek/Qwen models
- **MiniVerse (Advanced RAG)** — Domain-specific RAG contexts with high-precision chunking and multi-stage retrieval
- **Web Search** — Real-time results via Tavily API, summarized by the LLM
- **Enterprise Security** — AD/SSO, file encryption at rest, RBAC via AD groups
- **Document Generation** — Export conversations or RAG outputs as PDF or DOCX
- **GPU Monitoring** — Real-time VRAM and utilization tracking via admin dashboard

---

## Prerequisites

- [Docker](https://www.docker.com/) & Docker Compose
- NVIDIA GPU with drivers installed (for Ollama GPU acceleration)
- Active Directory server *(optional — can be disabled)*
- Tavily API key *(for web search)*

---

## Getting Started

```bash
# 1. Clone the repository
git clone <your-gitlab-repo-url>
cd chatabt

# 2. Configure environment variables
cp .env.example .env
# Edit .env with your values

# 3. Start the full stack
docker-compose up -d

# 4. Access the application
open http://localhost:11000
```

---

## Environment Variables

| Variable | Description |
|---|---|
| `INFERENCE_BACKEND` | Inference engine to use (e.g., `ollama`) |
| `OLLAMA_BASE_URL` | URL to the Ollama API |
| `CHATAPP_DB_HOST` | PostgreSQL host address |
| `TAVILY_API_KEY` | API key for Tavily web search |

See `.env.example` for the full list.

---

## Project Structure

```
chatabt/
├── backend/                  # Python Flask API
│   ├── app.py                # API endpoints & WebSocket handlers
│   ├── database_pg.py        # PostgreSQL abstraction layer
│   ├── rag_service.py        # Core RAG logic
│   ├── ollama_service.py     # LLM client implementation
│   └── ad_auth.py            # Active Directory authentication
├── frontend/                 # React + Vite SPA
│   └── src/
│       ├── components/       # Reusable UI components (Chat, Sidebar, Modals)
│       ├── contexts/         # State management (Auth, Chat, Theme)
│       └── services/         # API client abstractions
├── nginx/                    # Reverse proxy config & SSL certificates
├── websearch/                # Web search microservice
├── K8S/                      # Kubernetes manifests
├── docker-compose.yml        # Main orchestration file
└── .env                      # Environment configuration
```

---

## API Reference

### Authentication
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/login` | Authenticate a local user |
| `POST` | `/api/auth/register` | Register with a token |
| `GET` | `/api/auth/verify` | Validate current session |
| `POST` | `/api/auth/logout` | End session |

### Chat & Inference
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/chat/stream` | Streaming LLM response |
| `GET` | `/api/conversations/list` | Fetch chat history |
| `GET` | `/api/conversations/<id>` | Get conversation details |
| `DELETE` | `/api/conversations/<id>` | Delete a conversation |

### RAG & Files
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/files/upload` | Ingest a document |
| `GET` | `/api/files/list` | List uploaded files |
| `POST` | `/api/rag/query` | Query documents directly |

### MiniVerse
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/miniverse/create` | Create a MiniVerse domain |
| `GET` | `/api/miniverse/list` | List MiniVerses |
| `POST` | `/api/miniverse/chat/stream` | Stream a MiniVerse chat |

### System
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service health check |
| `GET` | `/api/gpu-status` | GPU utilization & VRAM stats |
| `GET` | `/api/settings/system` | Admin system configuration |

---

## Deployment

### Local / On-Premise (Docker Compose)

Suitable for development, testing, and small-scale private deployments. Ollama runs on the host with full GPU access via `host.docker.internal`.

```bash
docker-compose up -d
```

### Enterprise Cloud (Azure Kubernetes Service)

For production-scale deployments:

- **Azure PostgreSQL Flexible Server** — resilient metadata storage
- **Azure Blob Storage** — encrypted file persistence
- **AKS Cluster** — independent scaling of backend and frontend pods
- **GPU Node Pools** — dedicated inference nodes

Kubernetes manifests are located in the `K8S/` directory.

### Automation Scripts

| Script | Purpose |
|---|---|
| `deploy_mvp.ps1` | Deploy new versions |
| `docker-manage.ps1` | Container lifecycle management |
| `update-tags.ps1` | Update image tags across the stack |

---

## Monitoring

- **GPU Status** — `/api/gpu-status` returns real-time VRAM usage per model, GPU utilization %, and active PIDs
- **Backend Logs** — `backend/backend.log`
- **Docker Logs** — `backend_docker.log`
- **Audit Trail** — All critical user actions logged to the `audit_log` database table

---

## Development

```bash
# Frontend (hot reload)
cd frontend
npm install
npm run dev

# Backend
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Health checks are built into all containers to ensure zero-downtime readiness.

---

## License

Internal use only — © ChatABT Team