#!/bin/bash

# ChatApp Nginx HTTPS Setup Script
# This script installs and configures Nginx with SSL for ChatApp

set -e

echo "🔒 ChatApp Nginx HTTPS Setup"
echo "============================"
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root (sudo ./setup_nginx.sh)"
    exit 1
fi

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "📦 Installing Nginx..."
apt update
apt install -y nginx

echo ""
echo "📁 Setting up SSL certificates..."

# Create SSL directory
mkdir -p /etc/nginx/ssl

# Check if certs exist in project, otherwise generate new ones
if [ -f "$PROJECT_DIR/backend/certs/cert.pem" ] && [ -f "$PROJECT_DIR/backend/certs/key.pem" ]; then
    echo "✅ Using existing certificates from backend/certs/"
    cp "$PROJECT_DIR/backend/certs/cert.pem" /etc/nginx/ssl/
    cp "$PROJECT_DIR/backend/certs/key.pem" /etc/nginx/ssl/
else
    echo "🔐 Generating self-signed SSL certificate..."
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout /etc/nginx/ssl/key.pem \
        -out /etc/nginx/ssl/cert.pem \
        -subj "/C=US/ST=State/L=City/O=ChatApp/CN=localhost"
fi

chmod 600 /etc/nginx/ssl/key.pem
chmod 644 /etc/nginx/ssl/cert.pem

echo ""
echo "📦 Deploying frontend build..."

# Create web directory and copy frontend build
mkdir -p /var/www/chatapp
if [ -d "$PROJECT_DIR/frontend/dist" ]; then
    cp -r "$PROJECT_DIR/frontend/dist/"* /var/www/chatapp/
    echo "✅ Frontend deployed to /var/www/chatapp"
else
    echo "❌ Frontend build not found! Run 'cd frontend && npm run build' first."
    exit 1
fi

echo ""
echo "⚙️  Configuring Nginx..."

# Copy config
cp "$SCRIPT_DIR/chatapp.conf" /etc/nginx/sites-available/chatapp

# Remove default site if exists
rm -f /etc/nginx/sites-enabled/default

# Enable chatapp site
ln -sf /etc/nginx/sites-available/chatapp /etc/nginx/sites-enabled/chatapp

echo ""
echo "🔍 Testing Nginx configuration..."
nginx -t

echo ""
echo "🚀 Restarting Nginx..."
systemctl restart nginx
systemctl enable nginx

echo ""
echo "✅ Nginx HTTPS setup complete!"
echo ""
echo "📝 Your app is now available at:"
echo "   - https://localhost"
echo "   - https://$(hostname -I | awk '{print $1}')"
echo ""
echo "⚠️  Note: Self-signed certificates will show a browser warning."
echo "   For production, use Let's Encrypt or a real certificate."
echo ""
echo "🔧 Make sure your app is running:"
echo "   - Backend:  cd backend && python3 app.py"
echo "   - Frontend: cd frontend && npm run dev"
echo ""

