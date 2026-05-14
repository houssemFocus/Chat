# ChatApp Kubernetes Deployment Script
# Usage: .\deploy.ps1 [build|deploy|all|status|delete|delete-force|logs|restart|push]

param(
    [Parameter(Position = 0)]
    [ValidateSet("build", "deploy", "all", "status", "delete", "delete-force", "logs", "restart", "push")]
    [string]$Action = "all"
)

# ACR Configuration
$ACR_NAME = "hciacr.azurecr.io"
$ACR_USER = "monitoring"
$ACR_PASSWORD = "***REMOVED***"
$IMAGE_TAG = "latest"

$ErrorActionPreference = "Stop"
$NAMESPACE = "chatapp"

function Write-Header {
    param([string]$Message)
    Write-Host "`n========================================" -ForegroundColor Cyan
    Write-Host " $Message" -ForegroundColor Cyan
    Write-Host "========================================`n" -ForegroundColor Cyan
}

function Build-Images {
    Write-Header "Building Docker Images (Tag: $IMAGE_TAG)"

    # Build backend
    Write-Host "Building backend image..." -ForegroundColor Yellow
    docker build -t chatapp-backend:$IMAGE_TAG ./backend
    if ($LASTEXITCODE -ne 0) { throw "Backend build failed" }

    # Build frontend
    Write-Host "Building frontend image..." -ForegroundColor Yellow
    docker build -t chatapp-frontend:$IMAGE_TAG ./frontend
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }

    # Build websearch
    Write-Host "Building websearch image..." -ForegroundColor Yellow
    docker build -t chatapp-websearch:$IMAGE_TAG ./websearch
    if ($LASTEXITCODE -ne 0) { throw "Websearch build failed" }

    # Build nginx with certs
    Write-Host "Building nginx image with SSL certificates..." -ForegroundColor Yellow
    Build-NginxWithCerts

    Write-Host "Docker images built successfully!" -ForegroundColor Green
}

function Build-NginxWithCerts {
    # Get script directory for relative paths
    $scriptDir = $PSScriptRoot
    if (-not $scriptDir) { $scriptDir = "." }

    # Check for certificates
    $nginxDir = Join-Path $scriptDir "nginx"
    $certsDir = Join-Path $nginxDir "certs"

    # Verify certs exist
    if (-not (Test-Path "$certsDir/cert.pem") -or -not (Test-Path "$certsDir/key.pem")) {
        throw "SSL certificates not found. Please add cert.pem and key.pem to $certsDir"
    }

    Write-Host "Using SSL certificates from $certsDir" -ForegroundColor Green

    # Build nginx image
    Write-Host "Building chatapp-nginx image..." -ForegroundColor Yellow
    docker build -t chatapp-nginx:$IMAGE_TAG $nginxDir
    if ($LASTEXITCODE -ne 0) { throw "Nginx build failed" }

    Write-Host "Nginx image with SSL certificates built successfully!" -ForegroundColor Green
}

function Deploy-App {
    Write-Header "Deploying to Kubernetes"

    # Get script directory for relative paths
    $scriptDir = $PSScriptRoot
    if (-not $scriptDir) { $scriptDir = "." }

    # Create namespace
    Write-Host "Creating namespace..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/namespace.yaml"

    # Apply StorageClass
    Write-Host "Applying StorageClass..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/storageclass.yaml"

    # Apply secrets and configmaps
    Write-Host "Applying secrets and configmaps..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/secrets.yaml"
    kubectl apply -f "$scriptDir/configmap.yaml"

    # Deploy PostgreSQL (Init ConfigMap -> PV -> PVC -> StatefulSet -> Service)
    Write-Host "Deploying PostgreSQL..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/postgres/init-configmap.yaml"
    kubectl apply -f "$scriptDir/postgres/pv.yaml"
    kubectl apply -f "$scriptDir/postgres/pvc.yaml"
    kubectl apply -f "$scriptDir/postgres/statefulset.yaml"
    kubectl apply -f "$scriptDir/postgres/service.yaml"

    # Wait for PostgreSQL
    Write-Host "Waiting for PostgreSQL to be ready..." -ForegroundColor Yellow
    kubectl wait --for=condition=ready pod -l app=postgres -n $NAMESPACE --timeout=120s

    # Deploy Qdrant (PV -> PVC -> StatefulSet -> Service)
    Write-Host "Deploying Qdrant..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/qdrant/pv.yaml"
    kubectl apply -f "$scriptDir/qdrant/pvc.yaml"
    kubectl apply -f "$scriptDir/qdrant/statefulset.yaml"
    kubectl apply -f "$scriptDir/qdrant/service.yaml"

    # Wait for Qdrant
    Write-Host "Waiting for Qdrant to be ready..." -ForegroundColor Yellow
    kubectl wait --for=condition=ready pod -l app=qdrant -n $NAMESPACE --timeout=120s

    # Deploy Websearch (Deployment -> Service)
    Write-Host "Deploying Websearch..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/websearch/deployment.yaml"
    kubectl apply -f "$scriptDir/websearch/service.yaml"

    # Deploy Backend (PV -> PVC -> Deployment -> Service)
    Write-Host "Deploying Backend..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/backend/pv.yaml"
    kubectl apply -f "$scriptDir/backend/pvc.yaml"
    kubectl apply -f "$scriptDir/backend/deployment.yaml"
    kubectl apply -f "$scriptDir/backend/service.yaml"

    # Deploy Frontend (ConfigMap -> Deployment -> Service)
    Write-Host "Deploying Frontend..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/frontend/configmap.yaml"
    kubectl apply -f "$scriptDir/frontend/deployment.yaml"
    kubectl apply -f "$scriptDir/frontend/service.yaml"

    # Deploy Nginx (uses custom image with certs baked in)
    Write-Host "Deploying Nginx (with SSL certs in Docker image)..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/nginx/deployment.yaml"
    kubectl apply -f "$scriptDir/nginx/service.yaml"

    # Apply HPA (optional)
    Write-Host "Applying Horizontal Pod Autoscaler..." -ForegroundColor Yellow
    kubectl apply -f "$scriptDir/hpa.yaml"

    Write-Host "`nDeployment complete!" -ForegroundColor Green
    Get-Status
}

function Get-Status {
    Write-Header "Deployment Status"

    Write-Host "Pods:" -ForegroundColor Yellow
    kubectl get pods -n $NAMESPACE -o wide

    Write-Host "`nServices:" -ForegroundColor Yellow
    kubectl get services -n $NAMESPACE

    Write-Host "`nPersistent Volume Claims:" -ForegroundColor Yellow
    kubectl get pvc -n $NAMESPACE

    Write-Host "`nPersistent Volumes (bound to chatapp):" -ForegroundColor Yellow
    kubectl get pv | Select-String -Pattern "chatapp"

    # Get LoadBalancer IP
    $nginx = kubectl get svc nginx-service -n $NAMESPACE -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>$null
    if ($nginx) {
        Write-Host "`nApplication URL: http://$nginx" -ForegroundColor Green
    }
    else {
        Write-Host "`nNote: LoadBalancer IP pending. For local, use: kubectl port-forward svc/nginx-service 8080:80 -n $NAMESPACE" -ForegroundColor Yellow
    }
}

function Delete-App {
    Write-Header "Deleting ChatApp from Kubernetes"

    Write-Host "This will delete:" -ForegroundColor Red
    Write-Host "  - All Deployments, StatefulSets, Services" -ForegroundColor Red
    Write-Host "  - All ConfigMaps and Secrets" -ForegroundColor Red
    Write-Host "  - All PersistentVolumeClaims (PVCs)" -ForegroundColor Red
    Write-Host "  - All PersistentVolumes (PVs)" -ForegroundColor Red
    Write-Host "  - The namespace '$NAMESPACE'" -ForegroundColor Red
    Write-Host "  - HPA and StorageClass" -ForegroundColor Red
    Write-Host ""

    $confirm = Read-Host "Are you sure you want to delete ALL ChatApp resources including data? (yes/no)"
    if ($confirm -ne "yes") {
        Write-Host "Cancelled." -ForegroundColor Yellow
        return
    }

    $scriptDir = $PSScriptRoot
    if (-not $scriptDir) { $scriptDir = "." }

    Write-Host "`nStep 1: Deleting Deployments and StatefulSets..." -ForegroundColor Yellow
    kubectl delete deployment nginx frontend backend websearch -n $NAMESPACE --ignore-not-found
    kubectl delete statefulset postgres qdrant -n $NAMESPACE --ignore-not-found

    Write-Host "`nStep 2: Deleting Services..." -ForegroundColor Yellow
    kubectl delete service nginx-service frontend-service backend-service websearch-service postgres-service qdrant-service -n $NAMESPACE --ignore-not-found

    Write-Host "`nStep 3: Deleting HPA..." -ForegroundColor Yellow
    kubectl delete hpa --all -n $NAMESPACE --ignore-not-found

    Write-Host "`nStep 4: Deleting ConfigMaps and Secrets..." -ForegroundColor Yellow
    kubectl delete configmap chatapp-config frontend-nginx-config -n $NAMESPACE --ignore-not-found
    kubectl delete secret chatapp-secrets -n $NAMESPACE --ignore-not-found

    Write-Host "`nStep 5: Deleting PersistentVolumeClaims (PVCs)..." -ForegroundColor Yellow
    kubectl delete pvc --all -n $NAMESPACE --ignore-not-found

    Write-Host "`nStep 6: Deleting Namespace..." -ForegroundColor Yellow
    kubectl delete namespace $NAMESPACE --ignore-not-found

    Write-Host "`nStep 7: Deleting PersistentVolumes (PVs)..." -ForegroundColor Yellow
    # Delete PVs by name (they are cluster-scoped, not namespace-scoped)
    kubectl delete pv postgres-pv --ignore-not-found
    kubectl delete pv qdrant-pv --ignore-not-found
    kubectl delete pv backend-user-files-pv --ignore-not-found
    kubectl delete pv backend-generated-files-pv --ignore-not-found
    kubectl delete pv backend-miniverse-pv --ignore-not-found
    kubectl delete pv backend-vector-store-pv --ignore-not-found
    kubectl delete pv backend-saved-responses-pv --ignore-not-found

    Write-Host "`nStep 8: Deleting StorageClass..." -ForegroundColor Yellow
    kubectl delete storageclass chatapp-local-storage --ignore-not-found

    Write-Host "`n========================================" -ForegroundColor Green
    Write-Host " ChatApp completely deleted!" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Green

    Write-Host "`nVerifying cleanup..." -ForegroundColor Yellow
    Write-Host "`nRemaining PVs (should be empty):" -ForegroundColor Yellow
    kubectl get pv 2>$null | Select-String -Pattern "chatapp|postgres|qdrant|backend"

    Write-Host "`nRemaining namespaces:" -ForegroundColor Yellow
    kubectl get namespace $NAMESPACE 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Namespace '$NAMESPACE' successfully deleted." -ForegroundColor Green
    }
}

function Delete-Force {
    Write-Header "Force Deleting ChatApp from Kubernetes (No Confirmation)"

    $scriptDir = $PSScriptRoot
    if (-not $scriptDir) { $scriptDir = "." }

    Write-Host "Deleting all resources..." -ForegroundColor Red

    # Delete deployments and statefulsets
    kubectl delete deployment nginx frontend backend websearch -n $NAMESPACE --ignore-not-found 2>$null
    kubectl delete statefulset postgres qdrant -n $NAMESPACE --ignore-not-found 2>$null

    # Delete services
    kubectl delete service nginx-service frontend-service backend-service websearch-service postgres-service qdrant-service -n $NAMESPACE --ignore-not-found 2>$null

    # Delete HPA
    kubectl delete hpa --all -n $NAMESPACE --ignore-not-found 2>$null

    # Delete ConfigMaps and Secrets
    kubectl delete configmap chatapp-config frontend-nginx-config -n $NAMESPACE --ignore-not-found 2>$null
    kubectl delete secret chatapp-secrets -n $NAMESPACE --ignore-not-found 2>$null

    # Delete PVCs
    kubectl delete pvc --all -n $NAMESPACE --ignore-not-found 2>$null

    # Delete Namespace
    kubectl delete namespace $NAMESPACE --ignore-not-found 2>$null

    # Delete PVs (cluster-scoped)
    kubectl delete pv postgres-pv qdrant-pv backend-user-files-pv backend-generated-files-pv backend-miniverse-pv backend-vector-store-pv backend-saved-responses-pv --ignore-not-found 2>$null

    # Delete StorageClass
    kubectl delete storageclass chatapp-local-storage chatapp-storage --ignore-not-found 2>$null

    Write-Host "`nChatApp force deleted!" -ForegroundColor Green
}

function Push-Images {
    Write-Header "Pushing Images to ACR ($ACR_NAME) with tag: $IMAGE_TAG"

    # Login to ACR
    Write-Host "Logging in to ACR..." -ForegroundColor Yellow
    docker login -u $ACR_USER -p $ACR_PASSWORD $ACR_NAME
    if ($LASTEXITCODE -ne 0) { throw "ACR login failed" }

    # Push chatapp-backend
    Write-Host "`nPushing chatapp-backend:$IMAGE_TAG..." -ForegroundColor Yellow
    docker tag chatapp-backend:$IMAGE_TAG "$ACR_NAME/chatapp-backend:$IMAGE_TAG"
    docker push "$ACR_NAME/chatapp-backend:$IMAGE_TAG"
    if ($LASTEXITCODE -ne 0) { throw "Backend push failed" }

    # Push chatapp-frontend
    Write-Host "`nPushing chatapp-frontend:$IMAGE_TAG..." -ForegroundColor Yellow
    docker tag chatapp-frontend:$IMAGE_TAG "$ACR_NAME/chatapp-frontend:$IMAGE_TAG"
    docker push "$ACR_NAME/chatapp-frontend:$IMAGE_TAG"
    if ($LASTEXITCODE -ne 0) { throw "Frontend push failed" }

    # Push chatapp-websearch
    Write-Host "`nPushing chatapp-websearch:$IMAGE_TAG..." -ForegroundColor Yellow
    docker tag chatapp-websearch:$IMAGE_TAG "$ACR_NAME/chatapp-websearch:$IMAGE_TAG"
    docker push "$ACR_NAME/chatapp-websearch:$IMAGE_TAG"
    if ($LASTEXITCODE -ne 0) { throw "Websearch push failed" }

    # Push chatapp-nginx
    Write-Host "`nPushing chatapp-nginx:$IMAGE_TAG..." -ForegroundColor Yellow
    docker tag chatapp-nginx:$IMAGE_TAG "$ACR_NAME/chatapp-nginx:$IMAGE_TAG"
    docker push "$ACR_NAME/chatapp-nginx:$IMAGE_TAG"
    if ($LASTEXITCODE -ne 0) { throw "Nginx push failed" }

    # Pull and push qdrant
    Write-Host "`nPushing qdrant:$IMAGE_TAG..." -ForegroundColor Yellow
    docker pull qdrant/qdrant:latest 2>$null
    docker tag qdrant/qdrant:latest "$ACR_NAME/qdrant:$IMAGE_TAG"
    docker push "$ACR_NAME/qdrant:$IMAGE_TAG"

    # Build and push custom postgres with init scripts (includes ChatFocusAdmin admin user)
    Write-Host "`nBuilding and pushing postgres:$IMAGE_TAG with init scripts..." -ForegroundColor Yellow
    docker build -t chatapp-postgres:$IMAGE_TAG -f backend/postgres/Dockerfile backend/
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL build failed" }
    docker tag chatapp-postgres:$IMAGE_TAG "$ACR_NAME/postgres:$IMAGE_TAG"
    docker push "$ACR_NAME/postgres:$IMAGE_TAG"
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL push failed" }

    Write-Host "`n========================================" -ForegroundColor Green
    Write-Host " All images pushed to ACR with tag: $IMAGE_TAG" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Green
}

function Get-Logs {
    param([string]$Component = "backend")
    Write-Header "Logs for $Component"
    kubectl logs -l app=$Component -n $NAMESPACE --tail=100 -f
}

function Restart-Component {
    param([string]$Component = "backend")
    Write-Header "Restarting $Component"
    kubectl rollout restart deployment/$Component -n $NAMESPACE
    kubectl rollout status deployment/$Component -n $NAMESPACE
}

function Restart-All {
    Write-Header "Restarting All Deployments"
    kubectl rollout restart deployment/frontend -n $NAMESPACE
    kubectl rollout restart deployment/backend -n $NAMESPACE
    kubectl rollout restart deployment/websearch -n $NAMESPACE
    kubectl rollout restart deployment/nginx -n $NAMESPACE

    Write-Host "`nWaiting for rollouts to complete..." -ForegroundColor Yellow
    kubectl rollout status deployment/frontend -n $NAMESPACE
    kubectl rollout status deployment/backend -n $NAMESPACE
    kubectl rollout status deployment/websearch -n $NAMESPACE
    kubectl rollout status deployment/nginx -n $NAMESPACE

    Write-Host "`nAll deployments restarted!" -ForegroundColor Green
}

# Main
switch ($Action) {
    "build" { Build-Images }
    "deploy" { Deploy-App }
    "all" { Build-Images; Deploy-App }
    "status" { Get-Status }
    "delete" { Delete-App }
    "delete-force" { Delete-Force }
    "push" { Push-Images }
    "logs" { Get-Logs }
    "restart" { Restart-All }
}






