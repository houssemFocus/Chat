#!/bin/bash

# Generate SSL certificates for ChatApp
# Auto-detects ALL network IPs on the current server

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
CERT_DIR="$PROJECT_DIR/backend/certs"

echo "🔐 Generating SSL Certificates for ChatApp"
echo "==========================================="
echo ""

# Get ALL IPs on this machine (local + public)
ALL_IPS=$(hostname -I)
echo "📍 Detected IPs: $ALL_IPS"
echo ""

# Create cert directory if not exists
mkdir -p "$CERT_DIR"

# Build IP list for SAN
IP_INDEX=1
IP_ENTRIES="IP.$IP_INDEX = 127.0.0.1"
IP_INDEX=$((IP_INDEX + 1))

for ip in $ALL_IPS; do
    IP_ENTRIES="$IP_ENTRIES
IP.$IP_INDEX = $ip"
    IP_INDEX=$((IP_INDEX + 1))
done

# Create OpenSSL config with multiple SANs
cat > /tmp/openssl_chatapp.cnf << EOF
[req]
default_bits = 2048
prompt = no
default_md = sha256
distinguished_name = dn
x509_extensions = v3_req

[dn]
C = US
ST = State
L = City
O = ChatApp
CN = ChatApp

[v3_req]
basicConstraints = CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @alt_names

[alt_names]
DNS.1 = localhost
DNS.2 = *.local
DNS.3 = chatapp.local
DNS.4 = ChatApp.focus
$IP_ENTRIES
EOF

echo "📝 Generating certificate with SANs:"
echo "   DNS: localhost, *.local, chatapp.local, ChatApp.focus"
echo "   IP: 127.0.0.1"
for ip in $ALL_IPS; do
    echo "   IP: $ip"
done
echo ""

# Backup old certs
if [ -f "$CERT_DIR/cert.pem" ]; then
    echo "📦 Backing up old certificates..."
    mv "$CERT_DIR/cert.pem" "$CERT_DIR/cert.pem.backup.$(date +%Y%m%d_%H%M%S)"
    mv "$CERT_DIR/key.pem" "$CERT_DIR/key.pem.backup.$(date +%Y%m%d_%H%M%S)"
fi

# Generate new certificate
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout "$CERT_DIR/key.pem" \
    -out "$CERT_DIR/cert.pem" \
    -config /tmp/openssl_chatapp.cnf

# Set permissions
chmod 600 "$CERT_DIR/key.pem"
chmod 644 "$CERT_DIR/cert.pem"

# Copy to frontend certs too
mkdir -p "$PROJECT_DIR/frontend/certs"
cp "$CERT_DIR/cert.pem" "$PROJECT_DIR/frontend/certs/"
cp "$CERT_DIR/key.pem" "$PROJECT_DIR/frontend/certs/"

# Cleanup
rm /tmp/openssl_chatapp.cnf

echo ""
echo "✅ Certificates generated successfully!"
echo ""
echo "📁 Location: $CERT_DIR"
echo ""
echo "📋 Certificate details:"
openssl x509 -in "$CERT_DIR/cert.pem" -noout -subject -dates
echo ""
echo "🔍 Subject Alternative Names:"
openssl x509 -in "$CERT_DIR/cert.pem" -noout -text | grep -A1 "Subject Alternative Name"
echo ""
echo "⚠️  Note: Self-signed certificates will show browser warnings."
echo "   You can add the cert to your system's trusted certificates to avoid this."
echo ""

