# Generate Self-Signed Certificates for Nginx TLS
# Creates a Kubernetes secret with the certificates

$NAMESPACE = "chatapp"
$CERT_DIR = "$PSScriptRoot\certs"

Write-Host "=== Generating Self-Signed Certificates ===" -ForegroundColor Cyan

# Create certs directory
if (-not (Test-Path $CERT_DIR)) {
    New-Item -ItemType Directory -Path $CERT_DIR | Out-Null
}

# Generate self-signed certificate using OpenSSL (if available)
$opensslPath = Get-Command openssl -ErrorAction SilentlyContinue

if ($opensslPath) {
    Write-Host "Using OpenSSL to generate certificates..." -ForegroundColor Yellow
    
    # Generate private key and certificate
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 `
        -keyout "$CERT_DIR\key.pem" `
        -out "$CERT_DIR\cert.pem" `
        -subj "/CN=chatapp.local/O=ChatApp/C=US" `
        -addext "subjectAltName=DNS:chatapp.local,DNS:localhost,IP:127.0.0.1"
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Certificates generated successfully!" -ForegroundColor Green
        
        # Create Kubernetes secret
        Write-Host "Creating Kubernetes TLS secret..." -ForegroundColor Yellow
        kubectl create secret tls nginx-tls-secret `
            --cert="$CERT_DIR\cert.pem" `
            --key="$CERT_DIR\key.pem" `
            -n $NAMESPACE `
            --dry-run=client -o yaml | kubectl apply -f -
        
        Write-Host "TLS secret created!" -ForegroundColor Green
    }
} else {
    Write-Host "OpenSSL not found. Creating secret from existing certs..." -ForegroundColor Yellow
    
    # Check if certs exist in backend/certs
    $backendCerts = "..\backend\certs"
    if (Test-Path "$backendCerts\cert.pem") {
        kubectl create secret tls nginx-tls-secret `
            --cert="$backendCerts\cert.pem" `
            --key="$backendCerts\key.pem" `
            -n $NAMESPACE `
            --dry-run=client -o yaml | kubectl apply -f -
        
        Write-Host "TLS secret created from existing certs!" -ForegroundColor Green
    } else {
        Write-Host "No certificates found. Nginx will run without TLS." -ForegroundColor Red
        Write-Host "Install OpenSSL or copy cert.pem and key.pem to backend\certs\" -ForegroundColor Yellow
    }
}

Write-Host "`nDone!" -ForegroundColor Cyan

