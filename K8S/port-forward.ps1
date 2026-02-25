# Port Forward Script for Local Development
# This script forwards Kubernetes services to localhost

param(
    [Parameter(Position=0)]
    [ValidateSet("all", "app", "backend", "frontend", "postgres", "qdrant", "stop")]
    [string]$Service = "all"
)

$NAMESPACE = "chatapp"
$jobs = @()

function Start-PortForward {
    param(
        [string]$Name,
        [string]$SvcName,
        [int]$LocalPort,
        [int]$RemotePort
    )
    
    Write-Host "Forwarding $Name -> localhost:$LocalPort" -ForegroundColor Green
    $job = Start-Job -ScriptBlock {
        param($ns, $svc, $lp, $rp)
        kubectl port-forward "svc/$svc" "${lp}:${rp}" -n $ns
    } -ArgumentList $NAMESPACE, $SvcName, $LocalPort, $RemotePort
    
    return $job
}

function Stop-AllForwards {
    Write-Host "Stopping all port forwards..." -ForegroundColor Yellow
    Get-Job | Where-Object { $_.Name -like "*kubectl*" -or $_.Command -like "*port-forward*" } | Stop-Job -PassThru | Remove-Job
    # Also kill any kubectl processes doing port-forward
    Get-Process -Name "kubectl" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Write-Host "All port forwards stopped." -ForegroundColor Green
}

Write-Host "`n=== ChatApp Port Forward ===" -ForegroundColor Cyan

switch ($Service) {
    "stop" {
        Stop-AllForwards
    }
    "all" {
        Write-Host "Starting all port forwards..." -ForegroundColor Yellow
        $jobs += Start-PortForward -Name "App (Nginx)" -SvcName "nginx-service" -LocalPort 8080 -RemotePort 80
        $jobs += Start-PortForward -Name "Backend API" -SvcName "backend-service" -LocalPort 7000 -RemotePort 7000
        $jobs += Start-PortForward -Name "PostgreSQL" -SvcName "postgres-service" -LocalPort 5432 -RemotePort 5432
        $jobs += Start-PortForward -Name "Qdrant" -SvcName "qdrant-service" -LocalPort 6333 -RemotePort 6333
        
        Write-Host "`n=== Access URLs ===" -ForegroundColor Cyan
        Write-Host "Application:  http://localhost:8080" -ForegroundColor Green
        Write-Host "Backend API:  http://localhost:7000/api" -ForegroundColor Green
        Write-Host "PostgreSQL:   localhost:5432" -ForegroundColor Green
        Write-Host "Qdrant:       http://localhost:6333" -ForegroundColor Green
        Write-Host "`nPress Ctrl+C to stop all forwards" -ForegroundColor Yellow
        
        # Wait for user to cancel
        try {
            while ($true) { Start-Sleep -Seconds 1 }
        } finally {
            Stop-AllForwards
        }
    }
    "app" {
        kubectl port-forward svc/nginx-service 8080:80 -n $NAMESPACE
    }
    "backend" {
        kubectl port-forward svc/backend-service 7000:7000 -n $NAMESPACE
    }
    "frontend" {
        kubectl port-forward svc/frontend-service 3000:80 -n $NAMESPACE
    }
    "postgres" {
        kubectl port-forward svc/postgres-service 5432:5432 -n $NAMESPACE
    }
    "qdrant" {
        kubectl port-forward svc/qdrant-service 6333:6333 -n $NAMESPACE
    }
}

