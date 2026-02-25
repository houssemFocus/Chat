# Start V2 Sprint
$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"
$SPRINT_ID = 69

function Get-Headers {
    $pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [System.Convert]::ToBase64String($bytes)
    return @{ "Authorization" = "Basic $base64"; "Content-Type" = "application/json; charset=utf-8"; "Accept" = "application/json" }
}

Write-Host "`n=== STARTING V2 SPRINT ===" -ForegroundColor Cyan

# Start date: today, End date: 4 weeks from now
$startDate = (Get-Date).ToString("yyyy-MM-dd")
$endDate = (Get-Date).AddDays(28).ToString("yyyy-MM-dd")

$sprintBody = @{
    state = "active"
    startDate = $startDate
    endDate = $endDate
} | ConvertTo-Json

Write-Host "Starting Sprint V2: $startDate to $endDate" -ForegroundColor Yellow

try {
    Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint/$SPRINT_ID" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintBody)) | Out-Null
    Write-Host "Sprint V2 started successfully!" -ForegroundColor Green
} catch {
    Write-Host "Trying PUT method..." -ForegroundColor Yellow
    try {
        Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint/$SPRINT_ID" -Method PUT -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintBody)) | Out-Null
        Write-Host "Sprint V2 started successfully!" -ForegroundColor Green
    } catch {
        Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host "Details: $($_.ErrorDetails.Message)" -ForegroundColor Red
    }
}

Write-Host "`n=== SPRINT V2 SUMMARY ===" -ForegroundColor Cyan
Write-Host "Sprint: V2 (ID: $SPRINT_ID)" -ForegroundColor White
Write-Host "Start: $startDate" -ForegroundColor White
Write-Host "End: $endDate" -ForegroundColor White
Write-Host "`nView board: $JIRA_BASE_URL/jira/software/projects/ATJAI/boards" -ForegroundColor Cyan

