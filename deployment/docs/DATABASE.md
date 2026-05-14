# Database Services

The Database VM (`10.5.13.6`) hosts the data storage layer of the ChatApp.

## 🛠️ Components

### 1. PostgreSQL (Relational Database)
- **Image**: `postgres:16-alpine`
- **Port**: `5432`
- **Purpose**: Stores users, session data, chat history, and metadata.
- **Initialization**: Automated via scripts in `backend/db_init`.
- **Persistence**: Data is saved in the Docker volume `postgres_data`.

### 2. Qdrant (Vector Database)
- **Image**: `qdrant/qdrant:latest`
- **Ports**: `6333` (REST), `6334` (gRPC)
- **Purpose**: Fast similarity search for document-based RAG.
- **Persistence**: Data is saved in the Docker volume `qdrant_data`.

## ⚙️ Configuration

The services are managed via `deployment/docker-compose.db.yml`.

### Credentials (from .env.production)
- **Database Name**: `chatapp`
- **Username**: `chatapp_user`
- **Password**: `ChatApp2026!Secure`

## 🧹 Maintenance Commands

**View Container Status**:
```bash
docker ps
```

**View Logs**:
```bash
docker-compose -f docker-compose.db.yml logs -f
```

**Force Restart**:
```bash
docker-compose -f docker-compose.db.yml restart
```

**Wipe Data (Careful!)**:
```bash
docker-compose -f docker-compose.db.yml down -v
```
