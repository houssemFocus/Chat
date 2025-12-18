#!/bin/bash
# Fix Ollama parallel settings for RTX 4090 (24GB) with gpt-oss:20b

echo "Creating new Ollama override configuration..."

sudo tee /etc/systemd/system/ollama.service.d/override.conf << 'EOF'
[Unit]
Description=Ollama Service
After=network-online.target
 
[Service]
User=ollama
Group=ollama
Restart=always
RestartSec=3
Environment="OLLAMA_HOST=0.0.0.0"
Environment="OLLAMA_KEEP_ALIVE=-1"
Environment="OLLAMA_MODELS=/home/testbench/ollama_models"
Environment="OLLAMA_NUM_PARALLEL=4"
Environment="OLLAMA_MAX_LOADED_MODELS=1"

[Install]
WantedBy=default.target
EOF

echo "Reloading systemd and restarting Ollama..."
sudo systemctl daemon-reload
sudo systemctl restart ollama

echo "Waiting for Ollama to start..."
sleep 5

echo "Checking Ollama status..."
systemctl status ollama --no-pager

echo ""
echo "Done! New settings:"
echo "  OLLAMA_NUM_PARALLEL=4 (was 50)"
echo "  OLLAMA_MAX_LOADED_MODELS=1 (was 2)"

