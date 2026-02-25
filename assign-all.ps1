# Assign all tickets to Houssem
$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"
$PROJECT_KEY = "ATJAI"
$ACCOUNT_ID = "712020:f33ab230-66d2-4d6f-be9b-0e4f5db7540e"

function Get-Headers {
    $pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [System.Convert]::ToBase64String($bytes)
    return @{ "Authorization" = "Basic $base64"; "Content-Type" = "application/json; charset=utf-8"; "Accept" = "application/json" }
}

Write-Host "`n=== ASSIGNING ALL TICKETS ===" -ForegroundColor Cyan

# All known issue keys (ATJAI-1 to ATJAI-38)
$issueKeys = 1..38 | ForEach-Object { "ATJAI-$_" }

$assigned = 0
$failed = 0

foreach ($key in $issueKeys) {
    $assignBody = @{ fields = @{ assignee = @{ id = $ACCOUNT_ID } } } | ConvertTo-Json -Depth 5
    try {
        Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue/$key" -Method PUT -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($assignBody)) | Out-Null
        Write-Host "   + Assigned: $key" -ForegroundColor Green
        $assigned++
    } catch {
        Write-Host "   x Failed: $key - $($_.Exception.Message)" -ForegroundColor DarkYellow
        $failed++
    }
    Start-Sleep -Milliseconds 100
}

Write-Host "`n=== COMPLETE ===" -ForegroundColor Cyan
Write-Host "Assigned: $assigned tickets" -ForegroundColor Green
if ($failed -gt 0) { Write-Host "Failed: $failed tickets" -ForegroundColor Yellow }

