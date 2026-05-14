# Rollout All ChatApp Components
# Usage: .\rollout-all.ps1

$NAMESPACE = "chatapp"
$ErrorActionPreference = "Stop"

function Write-Header {
    param([string]$Message)
    Write-Host "`n========================================" -ForegroundColor Cyan
    Write-Host " $Message" -ForegroundColor Cyan
    Write-Host "========================================`n" -ForegroundColor Cyan
}

Write-Header "Starting Zero-Downtime Rollout for $NAMESPACE"

# List of deployments to restart
$deployments = @("backend", "frontend", "websearch", "nginx")

foreach ($dep in $deployments) {
    Write-Host "Restarting deployment: $dep..." -ForegroundColor Yellow
    kubectl rollout restart deployment/$dep -n $NAMESPACE
}

Write-Host "`nMonitoring rollout status..." -ForegroundColor Cyan

foreach ($dep in $deployments) {
    Write-Host "Waiting for $dep to complete rollout..." -ForegroundColor Yellow
    kubectl rollout status deployment/$dep -n $NAMESPACE
}

Write-Header "All components rolled out successfully with zero downtime!"
