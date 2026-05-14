param(
    [Parameter(Mandatory = $true)]
    [string]$NewTag
)

$ErrorActionPreference = "Stop"
$k8sDir = Join-Path $PSScriptRoot "K8S"

Write-Host "Updating K8S manifest tags to $NewTag..." -ForegroundColor Cyan

# Define the files to update
$manifestFiles = @(
    "backend/deployment.yaml",
    "frontend/deployment.yaml",
    "nginx/deployment.yaml",
    "postgres/statefulset.yaml",
    "qdrant/statefulset.yaml",
    "websearch/deployment.yaml"
)

foreach ($fileRelPath in $manifestFiles) {
    $filePath = Join-Path $k8sDir $fileRelPath
    if (Test-Path $filePath) {
        Write-Host "Processing $fileRelPath..." -ForegroundColor Yellow
        $content = Get-Content $filePath -Raw
        
        # Pattern to match the ACR image tag: image: hciacr.azurecr.io/repository:TAG
        $updatedContent = $content -replace '(image:\s*hciacr\.azurecr\.io/[^:]+:)\S+', "`$1$NewTag"
        
        Set-Content $filePath $updatedContent
        Write-Host "Successfully updated $fileRelPath" -ForegroundColor Green
    }
    else {
        Write-Warning "File not found: $filePath"
    }
}

# Update the deployment script IMAGE_TAG variable
$deployScript = Join-Path $k8sDir "deploy.ps1"
if (Test-Path $deployScript) {
    Write-Host "Updating IMAGE_TAG in deploy.ps1..." -ForegroundColor Yellow
    $content = Get-Content $deployScript -Raw
    $updatedContent = $content -replace '(\$IMAGE_TAG\s*=\s*")[^"]+(")', "`$1$NewTag`$2"
    Set-Content $deployScript $updatedContent
    Write-Host "Successfully updated deploy.ps1" -ForegroundColor Green
}

Write-Host "`nAll tags updated to $NewTag successfully!" -ForegroundColor Green
