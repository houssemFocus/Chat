#!/bin/bash

# Configuration
PROJECT_DIR="/home/uid1833/chatapp"
VM_IP="10.5.13.5"
DB_IP="10.5.13.6"

echo "=== ChatApp Application VM Setup (IP: $VM_IP) ==="

# 1. Update and install dependencies
apt-get update
apt-get install -y curl git ca-certificates gnupg lsb-release

# 2. Install Docker if not present
if ! command -v docker &> /dev/null; then
    echo "Installing Docker..."
    apt-get update
    apt-get install -y docker.io docker-compose
fi

# 3. Navigate to project directory (Assuming user copied it)
if [ ! -d "$PROJECT_DIR" ]; then
    echo "Error: Project directory $PROJECT_DIR not found. Please copy the project files to this VM first."
    exit 1
fi

cd $PROJECT_DIR

# 4. Use the production environment file
if [ -f "deployment/.env.production" ]; then
    cp deployment/.env.production .env
    echo "Applied production .env"
fi

# 5. Build and Start services
echo "Building and Starting Application services..."
set -a
source .env
set +a
docker-compose -f deployment/docker-compose.app.yml up -d --build --force-recreate

echo "=== Setup Complete ==="
echo "Frontend/Nginx: http://$VM_IP"
echo "Backend: http://$VM_IP:11002"
echo "Check logs: docker-compose -f deployment/docker-compose.app.yml logs -f"
