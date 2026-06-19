#!/bin/bash

# Configuration
PROJECT_DIR="/home/uid1833/chatapp-db"
VM_IP="10.5.13.6"

echo "=== ChatApp Database VM Setup (IP: $VM_IP) ==="

# 1. Update and install dependencies
apt-get update
apt-get install -y curl git ca-certificates gnupg lsb-release

# 2. Install Docker if not present
if ! command -v docker &> /dev/null; then
    echo "Installing Docker..."
    apt-get update
    apt-get install -y docker.io docker-compose
fi

# 3. Create project directory
mkdir -p $PROJECT_DIR
cd $PROJECT_DIR

# 4. Create docker-compose.yml (copied from deployment/docker-compose.db.yml)
cat <<EOF > docker-compose.yml
version: '3.8'

services:
  postgres:
    image: postgres:16-alpine
    container_name: chatapp-postgres
    restart: unless-stopped
    environment:
      - POSTGRES_DB=chatapp
      - POSTGRES_USER=chatapp_user
      - POSTGRES_PASSWORD=ChatApp2026!Secure
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: [ "CMD-SHELL", "pg_isready -U chatapp_user -d chatapp" ]
      interval: 10s
      timeout: 5s
      retries: 5

  qdrant:
    image: qdrant/qdrant:latest
    container_name: chatapp-qdrant
    restart: unless-stopped
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - qdrant_data:/qdrant/storage
    healthcheck:
      test: [ "CMD-SHELL", "bash -c ':> /dev/tcp/localhost/6333' || exit 1" ]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  postgres_data:
  qdrant_data:
EOF

# 5. Start services
echo "Starting Database services..."
docker-compose up -d

echo "=== Setup Complete ==="
echo "PostgreSQL: 10.5.13.6:5432"
echo "Qdrant: 10.5.13.6:6333"
