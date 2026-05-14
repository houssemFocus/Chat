# ChatApp Docker Management Script for Windows
# Usage: .\docker-manage.ps1 [command]

param(
    [Parameter(Position = 0)]
    [string]$Command = "help"
)

$ErrorActionPreference = "Stop"

function Show-Help {
    Write-Host ""
    Write-Host "ChatApp Docker Management Script" -ForegroundColor Cyan
    Write-Host "=================================" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Usage: .\docker-manage.ps1 [command]" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Commands:" -ForegroundColor Green
    Write-Host "  start       - Build and start all services"
    Write-Host "  stop        - Stop all services"
    Write-Host "  restart     - Restart all services"
    Write-Host "  logs        - View logs from all services"
    Write-Host "  logs-backend - View backend logs only"
    Write-Host "  logs-frontend - View frontend logs only"
    Write-Host "  status      - Show status of all services"
    Write-Host "  rebuild     - Rebuild and restart all services"
    Write-Host "  clean       - Stop and remove all containers and volumes"
    Write-Host "  shell-backend - Open shell in backend container"
    Write-Host "  shell-frontend - Open shell in frontend container"
    Write-Host "  check-ollama - Check if Ollama is running on host"
    Write-Host "  help        - Show this help message"
    Write-Host ""
}

function Check-Docker {
    try {
        $null = docker --version
        $null = docker-compose --version
    }
    catch {
        Write-Host "Error: Docker or Docker Compose not found!" -ForegroundColor Red
        Write-Host "Please install Docker Desktop from https://www.docker.com/products/docker-desktop" -ForegroundColor Yellow
        exit 1
    }
}

function Check-Ollama {
    Write-Host "Checking Ollama status..." -ForegroundColor Cyan
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -UseBasicParsing -TimeoutSec 5
        Write-Host "✓ Ollama is running on localhost:11434" -ForegroundColor Green

        $models = ($response.Content | ConvertFrom-Json).models
        Write-Host "Available models:" -ForegroundColor Yellow
        foreach ($model in $models) {
            Write-Host "  - $($model.name)" -ForegroundColor White
        }
    }
    catch {
        Write-Host "✗ Ollama is not running or not accessible!" -ForegroundColor Red
        Write-Host "Please start Ollama with: ollama serve" -ForegroundColor Yellow
        exit 1
    }
}

function Start-Services {
    Write-Host "Starting ChatApp services..." -ForegroundColor Cyan
    Check-Ollama
    docker-compose up -d --build
    Write-Host ""
    Write-Host "✓ Services started successfully!" -ForegroundColor Green
    Write-Host "Frontend: http://localhost" -ForegroundColor Yellow
    Write-Host "Backend: http://localhost:7000" -ForegroundColor Yellow
}

function Stop-Services {
    Write-Host "Stopping ChatApp services..." -ForegroundColor Cyan
    docker-compose down
    Write-Host "✓ Services stopped" -ForegroundColor Green
}

function Restart-Services {
    Write-Host "Restarting ChatApp services..." -ForegroundColor Cyan
    docker-compose restart
    Write-Host "✓ Services restarted" -ForegroundColor Green
}

function Show-Logs {
    docker-compose logs -f
}

function Show-BackendLogs {
    docker-compose logs -f backend
}

function Show-FrontendLogs {
    docker-compose logs -f frontend
}

function Show-Status {
    docker-compose ps
}

function Rebuild-Services {
    Write-Host "Rebuilding ChatApp services..." -ForegroundColor Cyan
    docker-compose down
    docker-compose up -d --build
    Write-Host "✓ Services rebuilt and started" -ForegroundColor Green
}

function Clean-All {
    Write-Host "WARNING: This will remove all containers, volumes, and data!" -ForegroundColor Red
    $confirmation = Read-Host "Are you sure? (yes/no)"
    if ($confirmation -eq "yes") {
        docker-compose down -v
        Write-Host "✓ All containers and volumes removed" -ForegroundColor Green
    }
    else {
        Write-Host "Cancelled" -ForegroundColor Yellow
    }
}

function Open-BackendShell {
    docker-compose exec backend /bin/bash
}

function Open-FrontendShell {
    docker-compose exec frontend /bin/sh
}

# Main script logic
Check-Docker

switch ($Command.ToLower()) {
    "start" { Start-Services }
    "stop" { Stop-Services }
    "restart" { Restart-Services }
    "logs" { Show-Logs }
    "logs-backend" { Show-BackendLogs }
    "logs-frontend" { Show-FrontendLogs }
    "status" { Show-Status }
    "rebuild" { Rebuild-Services }
    "clean" { Clean-All }
    "shell-backend" { Open-BackendShell }
    "shell-frontend" { Open-FrontendShell }
    "check-ollama" { Check-Ollama }
    "help" { Show-Help }
    default {
        Write-Host "Unknown command: $Command" -ForegroundColor Red
        Show-Help
        exit 1
    }
}

