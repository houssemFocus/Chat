# Test Jira API Connection
$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"

$pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
$bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
$base64 = [System.Convert]::ToBase64String($bytes)
$headers = @{
    "Authorization" = "Basic $base64"
    "Content-Type" = "application/json"
    "Accept" = "application/json"
}

Write-Host "Testing Jira API connection..." -ForegroundColor Cyan

# Test 1: Get myself
Write-Host "`n1. Getting account info..." -ForegroundColor Yellow
try {
    $response = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/myself" -Method GET -Headers $headers
    Write-Host "   SUCCESS: $($response.displayName) - $($response.accountId)" -ForegroundColor Green
    $accountId = $response.accountId
} catch {
    Write-Host "   FAILED: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# Test 2: List projects
Write-Host "`n2. Listing projects..." -ForegroundColor Yellow
try {
    $response = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/project" -Method GET -Headers $headers
    Write-Host "   Found $($response.Count) projects:" -ForegroundColor Green
    foreach ($proj in $response) {
        Write-Host "   - $($proj.key): $($proj.name)" -ForegroundColor White
    }
} catch {
    Write-Host "   FAILED: $($_.Exception.Message)" -ForegroundColor Red
}

# Test 3: Check if ATJAI project exists
Write-Host "`n3. Checking for ATJAI project..." -ForegroundColor Yellow
try {
    $response = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/project/ATJAI" -Method GET -Headers $headers
    Write-Host "   Project exists: $($response.name)" -ForegroundColor Green
} catch {
    Write-Host "   Project ATJAI not found - will need to create" -ForegroundColor Yellow
}

Write-Host "`nAPI connection test complete!" -ForegroundColor Cyan

