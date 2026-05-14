# Application Services

The Application VM (`10.5.13.5`) hosts the core logic, UI, and proxy services.

## 🛠️ Components

### 1. Nginx (Reverse Proxy)
- **Purpose**: Routes traffic to Frontend and Backend.
- **Exposure**: Ports `80` (HTTP) and `443` (HTTPS).
- **Configuration**: Uses `/nginx/nginx.conf`.

### 2. Frontend (React/Vite)
- **Purpose**: Web user interface.
- **Build Process**: Multi-stage Docker build (Build with Node 18, serve with Nginx).
- **Endpoint**: Accessible via Nginx on Port 80.

### 3. Backend (Flask)
- **Purpose**: REST API and RAG engine.
- **Port**: `7000` (Internal), exposed via `11002` (External).
- **Key Features**: Ollama integration, document processing, AD authentication.

### 4. Websearch
- **Purpose**: Internal microservice for TAVILY-based web searching.
- **Port**: `8001` (Internal), exposed via `11001` (External).

## ⚙️ Configuration

Managed via `deployment/docker-compose.app.yml`. It uses the `.env` file (copied from `.env.production`) for all dynamic settings.

## 📦 Build and Deploy

To rebuild and restart all application services:
```bash
cd /root/chatapp
docker-compose -f deployment/docker-compose.app.yml up -d --build --force-recreate
```

## 🔍 Troubleshooting

**Check Backend Health**:
```bash
curl http://localhost:7000/api/health
```

**Monitor Logs**:
```bash
docker-compose -f deployment/docker-compose.app.yml logs -f backend
```

**Restart Nginx**:
```bash
docker-compose -f deployment/docker-compose.app.yml restart nginx
```
