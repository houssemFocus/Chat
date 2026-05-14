# Mark all MVP tickets as Done
$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"
$PROJECT_KEY = "ATJAI"

function Get-Headers {
    $pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [System.Convert]::ToBase64String($bytes)
    return @{ "Authorization" = "Basic $base64"; "Content-Type" = "application/json; charset=utf-8"; "Accept" = "application/json" }
}

Write-Host "`n=== MARKING MVP TICKETS AS DONE ===" -ForegroundColor Cyan

# MVP tickets: ATJAI-1 to ATJAI-38 (30 stories + 8 epics)
$mvpTickets = 1..38 | ForEach-Object { "ATJAI-$_" }

# First, get available transitions for a ticket to find "Done" transition ID
Write-Host "`n[1/2] Getting 'Done' transition ID..." -ForegroundColor Yellow
$doneTransitionId = $null

try {
    $transitions = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue/ATJAI-1/transitions" -Method GET -Headers (Get-Headers)
    foreach ($t in $transitions.transitions) {
        Write-Host "   Available: $($t.name) (ID: $($t.id))" -ForegroundColor DarkGray
        if ($t.name -match "Done|Complete|Closed|Terminé") {
            $doneTransitionId = $t.id
            Write-Host "   Using: $($t.name) (ID: $($t.id))" -ForegroundColor Green
        }
    }
} catch {
    Write-Host "   Error getting transitions: $($_.Exception.Message)" -ForegroundColor Red
}

if (-not $doneTransitionId) {
    Write-Host "   Could not find 'Done' transition. Trying common IDs..." -ForegroundColor Yellow
    $doneTransitionId = "31"  # Common Done transition ID
}

# Mark all MVP tickets as Done
Write-Host "`n[2/2] Transitioning MVP tickets to Done..." -ForegroundColor Yellow

$completed = 0
$failed = 0

foreach ($key in $mvpTickets) {
    $transitionBody = @{
        transition = @{ id = $doneTransitionId }
    } | ConvertTo-Json -Depth 5
    
    try {
        Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue/$key/transitions" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($transitionBody)) | Out-Null
        Write-Host "   + Done: $key" -ForegroundColor Green
        $completed++
    } catch {
        # Try to get specific transitions for this issue
        try {
            $issueTransitions = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue/$key/transitions" -Method GET -Headers (Get-Headers)
            $doneTrans = $issueTransitions.transitions | Where-Object { $_.name -match "Done|Complete|Closed" } | Select-Object -First 1
            if ($doneTrans) {
                $retryBody = @{ transition = @{ id = $doneTrans.id } } | ConvertTo-Json -Depth 5
                Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue/$key/transitions" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($retryBody)) | Out-Null
                Write-Host "   + Done: $key" -ForegroundColor Green
                $completed++
            } else {
                Write-Host "   x Failed: $key (no Done transition)" -ForegroundColor Yellow
                $failed++
            }
        } catch {
            Write-Host "   x Failed: $key" -ForegroundColor Yellow
            $failed++
        }
    }
    Start-Sleep -Milliseconds 100
}

Write-Host "`n=== MVP COMPLETE ===" -ForegroundColor Cyan
Write-Host "Completed: $completed tickets" -ForegroundColor Green
if ($failed -gt 0) { Write-Host "Failed: $failed tickets" -ForegroundColor Yellow }
Write-Host "`nView board: $JIRA_BASE_URL/jira/software/projects/$PROJECT_KEY/boards" -ForegroundColor Cyan

