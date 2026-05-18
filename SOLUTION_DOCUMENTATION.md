# ChatApp: The Ultimate Technical Blueprint

## 1. Executive Summary
ChatApp is a high-performance, enterprise-grade AI orchestration platform designed for banking and highly regulated environments. It features a sophisticated **multi-container microservices architecture** optimized for **Azure Kubernetes Service (AKS)**, leveraging local LLM inference for maximum data privacy and a multimodal RAG pipeline for deep document understanding.

---

## 2. Technical Stack & Core Technologies

### 🖥️ Frontend (Client Layer)
- **Framework**: React 18 (Vite-powered SPA)
- **Language**: TypeScript (Strict typing for enterprise reliability)
- **Styling**: Vanilla CSS (Tailwind compatible)
- **State Management**: React Context & Custom Hooks
- **Key Libraries**: 
  - `lucide-react`: Professional iconography
  - `react-markdown`: Rich text rendering with GFM support
  - `jspdf` / `html2canvas`: Client-side report generation
  - `gevent`: Backend-aligned streaming support

### ⚙️ Backend (API Layer)
- **Framework**: Flask (Python 3.11+)
- **Concurrency**: `Gevent` for high-concurrency async streaming
- **AI Orchestration**: LlamaIndex & LangChain (Dual-framework synergy)
- **Authentication**: AD / OIDC integration with a custom simulated AD middleware for dev/test environments.
- **Relational Storage**: Oracle Database (Production) & SQLite (Local/Dev)
- **Vector Storage**: Qdrant (Distributed mode for K8S)

### 🧠 AI Engine (Inference Layer)
- **Inference VM (172.21.29.3)**: 
  - Host to **LLMVerse API** running **Qwen3.5-35B** (Fixed 4-bit Quantized).
- **Vision & Embeddings VM (172.21.29.2)**:
  - Host to **Ollama** running:
    - `qwen3-embedding:8b` (4096-dim high-fidelity vectors)
    - `qwen3-vl:4b` (Multimodal vision for PDF/Image processing)

---

## 3. System Architecture

### Multi-VM Hybrid Design
The solution splits AI tasks across two specialized virtual machines to balance load and maximize throughput:

```mermaid
graph TD
    User((User)) -->|HTTPS| Nginx[Nginx Ingress]
    Nginx -->|Static| FE[React Frontend]
    Nginx -->|API| BE[Flask Backend]
    
    subgraph "VM 1 (172.21.29.2) - Utility AI"
        BE -->|Embeddings| OllamaEmb[Ollama: qwen3-embedding]
        BE -->|Vision| OllamaVis[Ollama: qwen3-vl]
        BE -->|Telemetry| GPUMon1[GPU Monitor Socket]
    end
    
    subgraph "VM 2 (172.21.29.3) - Inference"
        BE -->|Chat Inference| LLMVerse[LLMVerse: Qwen3.5-35B]
        BE -->|Telemetry| GPUMon2[GPU Monitor Socket]
    end
    
    subgraph "Infrastructure Services"
        BE -->|Relational| Oracle[(Oracle DB)]
        BE -->|Vector| Qdrant[(Qdrant Cluster)]
        BE -->|Storage| PVC[Azure Persistent Volumes]
    end
```

---

## 4. LLM & RAG Configurations

### LLMVerse Inference (Chat)
- **Fixed Model**: `Qwen3.5-35B-A3B-Q4_K_M.gguf`
- **Context Budget**: 14,000 tokens per user slot (aligned with 350K total context / 25 parallel slots).
- **Optimized for**: Complex reasoning, coding, and French/Arabic linguistic accuracy.

### Multimodal RAG Strategy
- **Image Description**: PDFs are pre-processed by `qwen3-vl:4b`. Images are extracted, described by the vision model, and the description is embedded *in place* within the document text.
- **Isolation**: Each **MiniVerse** (Specialized Agent) has its own isolated Qdrant collection, preventing cross-domain data leakage.
- **Deduplication**: Intelligent image hashing skips logos and headers/footers appearing on multiple pages.

### RAG Parameters:
| Parameter | Global Value | MiniVerse Value |
| :--- | :--- | :--- |
| **Chunk Size** | 1000 chars | 800 chars |
| **Chunk Overlap** | 250 chars | 200 chars |
| **Top K (Retrieval)** | 6 | 8 |
| **Similarity Threshold** | 0.35 | 0.35 |
| **RAG Threshold** | 3000 chars | N/A |

---

## 5. Deployment Blueprint

### 🏗️ Kubernetes (AKS) Deployment
- **Namespaces**: Isolated `chatapp` namespace.
- **Backend Deployment**:
  - Replicas: 3-10 (HPA enabled)
  - Resources: 1Gi RAM / 1000m CPU (Requests), 2Gi RAM / 1200m CPU (Limits).
  - Persistence: 5 separate PVCs for user files, vector stores, and generated reports.
- **Frontend Deployment**:
  - Replicas: 2-5 (HPA enabled)
  - Nginx-based static serving with custom `nginx.conf` for API proxying.

### 🔄 CI/CD & Automation
- **Scripted Pipeline**: `push_mvp1.1.ps1` automates:
  1. Frontend build (Vite/TS)
  2. Docker image creation for FE and BE
  3. Tagging for Azure ACR (`hciacr.azurecr.io`)
  4. Pushing to registry
- **Deployment Script**: `deploy.ps1` handles `kubectl apply` and rollout verification.

---

## 6. Detailed Configuration Map

### Database Schema Nuances
- **NCLOB Columns**: Implemented for `messages` and `mini_verse_messages` to support 4-byte UTF-8 (Emojis).
- **Unicode Fix**: Application-layer encoding (`{{U+XXXXX}}`) ensures characters survive Oracle's `WE8MSWIN1252` charset if used.
- **Audit Logging**: Comprehensive tracking of `total_prompt_tokens` and `total_completion_tokens` per user for cost/usage auditing.

### System Settings (Admin Configurable)
- **GPU Telemetry**: Real-time monitoring of VRAM utilization and temperature via a custom TCP socket server on port `7600`.
- **Token Management**: Admins can generate unique registration tokens to control system access without requiring external IAM for internal banking trials.
- **File Limits**: Enforced 50MB per file upload with `MAX_CONTENT_LENGTH` protection.

---

## 7. Security & Governance
- **Data Privacy**: All AI inference occurs on internal private IPs (`172.21.29.x`). No data leaves the organization.
- **Network Isolation**: Backend acts as a gateway; LLM and Vector DBs are not exposed to the public internet.
- **Encryption**: Support for file-level encryption at rest before storage in the persistent volume.
- **Compliance**: Designed for banking-grade audits with session persistence, history tracking, and clear separation of concerns.
