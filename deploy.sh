#!/bin/bash

# ChatApp Production Deployment Script
# Builds frontend, deploys to Nginx, starts backend

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "🚀 ChatApp Production Deployment"
echo "================================="
echo ""

# 1. Build frontend
echo "📦 Building frontend..."
cd frontend
npm run build
cd ..

# 2. Deploy to Nginx
echo ""
echo "📂 Deploying frontend to /var/www/chatapp..."
sudo mkdir -p /var/www/chatapp
sudo rm -rf /var/www/chatapp/*
sudo cp -r frontend/dist/* /var/www/chatapp/
sudo chown -R www-data:www-data /var/www/chatapp

# 3. Generate SSL certificates for this server
echo ""
echo "🔐 Generating SSL certificates..."
./nginx/generate_certs.sh

# 4. Setup Nginx
echo ""
echo "⚙️  Configuring Nginx..."
sudo mkdir -p /etc/nginx/ssl
sudo cp backend/certs/cert.pem /etc/nginx/ssl/
sudo cp backend/certs/key.pem /etc/nginx/ssl/
sudo chmod 600 /etc/nginx/ssl/key.pem

sudo cp nginx/chatapp.conf /etc/nginx/sites-available/chatapp
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -sf /etc/nginx/sites-available/chatapp /etc/nginx/sites-enabled/chatapp

echo ""
echo "🔍 Testing Nginx configuration..."
sudo nginx -t

echo ""
echo "🔄 Restarting Nginx..."
sudo systemctl restart nginx

# 5. Start backend
echo ""
echo "🐍 Starting backend..."
pkill -f "python3 app.py" 2>/dev/null || true
cd backend
nohup python3 app.py > /dev/null 2>&1 &
cd ..

echo ""
echo "✅ Deployment complete!"
echo ""
echo "🌐 Access your app at:"
for ip in $(hostname -I); do
    echo "   https://$ip"
done
echo ""
echo "⚠️  Note: Self-signed certificate - click 'Advanced' → 'Proceed' in browser"
echo ""

