# PowerShell script to create ChatApp package

Write-Host "[PACKAGE] Creating ChatApp package..." -ForegroundColor Cyan

# 1. Build Docker images
Write-Host "[BUILD] Building images..." -ForegroundColor Yellow
docker-compose build

# 2. Export custom Docker images (as .tar, then compress)
# Note: Only exporting custom-built images. Base images (postgres, qdrant, nginx)
# will be pulled automatically when running docker-compose
Write-Host "[EXPORT] Exporting Docker images..." -ForegroundColor Yellow
docker save chatapp-backend:latest chatapp-frontend:latest -o chatapp-images.tar

# Compress using PowerShell
Write-Host "[COMPRESS] Compressing Docker images..." -ForegroundColor Yellow
Compress-Archive -Path chatapp-images.tar -DestinationPath chatapp-images.zip -Force
Remove-Item chatapp-images.tar

# 3. Create project files archive
Write-Host "[ARCHIVE] Archiving project files..." -ForegroundColor Yellow
$filesToInclude = @(
    "docker-compose.yml",
    "backend",
    "frontend",
    ".env.example",
    "docker-manage.ps1",
    "docker-manage.sh",
    "start.bat",
    "stop.bat",
    "README_DOCKER.md"
)

# Create a temp folder for files to archive
$tempDir = "chatapp-temp-files"
if (Test-Path $tempDir) { Remove-Item $tempDir -Recurse -Force }
New-Item -ItemType Directory -Path $tempDir | Out-Null

foreach ($item in $filesToInclude) {
    if (Test-Path $item) {
        $dest = Join-Path $tempDir $item
        if (Test-Path $item -PathType Container) {
            Copy-Item $item $dest -Recurse -Exclude @(
                "node_modules", "__pycache__", "*.pyc", ".git",
                "chatapp.db", "user_files", "vector_store",
                "miniverse_stores", "generated_files"
            )
            Get-ChildItem -Path $dest -Recurse -Directory -Include @(
                "node_modules", "__pycache__", ".git",
                "user_files", "vector_store", "miniverse_stores", "generated_files"
            ) -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        } else {
            Copy-Item $item $dest
        }
    }
}

Compress-Archive -Path "$tempDir\*" -DestinationPath chatapp-files.zip -Force
Remove-Item $tempDir -Recurse -Force

# 4. Create final ZIP
Write-Host "[FINAL] Creating final package..." -ForegroundColor Yellow
Compress-Archive -Path @("chatapp-images.zip", "chatapp-files.zip") -DestinationPath chatapp-complete.zip -Force

# 5. Cleanup temporary files
Remove-Item chatapp-images.zip
Remove-Item chatapp-files.zip

Write-Host ""
Write-Host "[SUCCESS] Package created: chatapp-complete.zip" -ForegroundColor Green
$size = (Get-Item chatapp-complete.zip).Length / 1MB
Write-Host ("[SIZE] " + "{0:N2}" -f $size + " MB") -ForegroundColor Green
Write-Host ""
Write-Host "Share this file with others!" -ForegroundColor Cyan

