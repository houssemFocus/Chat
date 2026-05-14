# Push MVP1.1 Script
# usage: .\push_mvp1.1.ps1

$ACR_NAME = "hciacr.azurecr.io"
$ACR_USER = "monitoring"
$ACR_PASSWORD = "***REMOVED***"
$IMAGE_TAG = "MVP1.1"

$ErrorActionPreference = "Stop"

function Write-Header {
    param([string]$Message)
    Write-Host "`n========================================" -ForegroundColor Cyan
    Write-Host " $Message" -ForegroundColor Cyan
    Write-Host "========================================`n" -ForegroundColor Cyan
}

Write-Header "Starting MVP1.1 Build and Push Process"

# 1. Login to ACR
Write-Header "Logging in to ACR ($ACR_NAME)..."
docker login -u $ACR_USER -p $ACR_PASSWORD $ACR_NAME
if ($LASTEXITCODE -ne 0) { throw "ACR login failed" }

# 2. Backend
Write-Header "Building and Pushing Backend..."
docker build -t $ACR_NAME/chatapp-backend:$IMAGE_TAG ./backend
if ($LASTEXITCODE -ne 0) { throw "Backend build failed" }
docker push $ACR_NAME/chatapp-backend:$IMAGE_TAG
if ($LASTEXITCODE -ne 0) { throw "Backend push failed" }

# 3. Frontend
Write-Header "Building and Pushing Frontend..."
docker build -t $ACR_NAME/chatapp-frontend:$IMAGE_TAG ./frontend
if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
docker push $ACR_NAME/chatapp-frontend:$IMAGE_TAG
if ($LASTEXITCODE -ne 0) { throw "Frontend push failed" }

# 4. Nginx
Write-Header "Building and Pushing Nginx..."
# User specified ./K8S/nginx
docker build -t $ACR_NAME/chatapp-nginx:$IMAGE_TAG ./K8S/nginx
if ($LASTEXITCODE -ne 0) { throw "Nginx build failed" }
docker push $ACR_NAME/chatapp-nginx:$IMAGE_TAG
if ($LASTEXITCODE -ne 0) { throw "Nginx push failed" }

# 5. Websearch (New)
Write-Header "Building and Pushing Websearch..."
docker build -t $ACR_NAME/chatapp-websearch:$IMAGE_TAG ./websearch
if ($LASTEXITCODE -ne 0) { throw "Websearch build failed" }
docker push $ACR_NAME/chatapp-websearch:$IMAGE_TAG
if ($LASTEXITCODE -ne 0) { throw "Websearch push failed" }

# 6. Qdrant
Write-Header "Pulling and Pushing Qdrant..."
docker pull qdrant/qdrant:latest
docker tag qdrant/qdrant:latest $ACR_NAME/qdrant:$IMAGE_TAG
docker push $ACR_NAME/qdrant:$IMAGE_TAG
if ($LASTEXITCODE -ne 0) { throw "Qdrant push failed" }

# 7. Postgres (Custom Build)
Write-Header "Building and Pushing Custom Postgres..."
# Using custom Dockerfile to include init scripts
docker build -t $ACR_NAME/postgres:$IMAGE_TAG -f backend/postgres/Dockerfile backend/
if ($LASTEXITCODE -ne 0) { throw "Postgres build failed" }
docker push $ACR_NAME/postgres:$IMAGE_TAG
if ($LASTEXITCODE -ne 0) { throw "Postgres push failed" }

Write-Header "All MVP1.1 images pushed successfully!"
