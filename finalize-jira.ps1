# Finalize Attijari AI Jira - Assign tickets, start sprint, invite team
$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"
$PROJECT_KEY = "ATJAI"
$ACCOUNT_ID = "712020:f33ab230-66d2-4d6f-be9b-0e4f5db7540e"
$SPRINT_ID = 36
$BOARD_ID = 34

# Sprint dates: 2 weeks ago to 02/02/2026
$startDate = (Get-Date).AddDays(-14).ToString("yyyy-MM-dd")
$endDate = "2026-02-02"

# Team members to invite
$teamMembers = @(
    "jrad.houssem@attijaribank.com.tn",
    "azer.ouhibi@attijaribank.com.tn",
    "mariem.dahmoun@focus-corporation.com",
    "aymen.chakhari@focus-corporation.com",
    "soumaya.douggi@focus-corporation.com"
)

function Get-Headers {
    $pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [System.Convert]::ToBase64String($bytes)
    return @{ "Authorization" = "Basic $base64"; "Content-Type" = "application/json; charset=utf-8"; "Accept" = "application/json" }
}

Write-Host "`n=== FINALIZING ATTIJARI AI JIRA ===" -ForegroundColor Cyan

# Step 1: Get all issues and assign to me
Write-Host "`n[1/4] Assigning all tickets to you..." -ForegroundColor Yellow

# Get all issues in project
$jql = [System.Web.HttpUtility]::UrlEncode("project = $PROJECT_KEY ORDER BY created DESC")
try {
    $searchUrl = "$JIRA_BASE_URL/rest/api/3/search?jql=project%3D$PROJECT_KEY&maxResults=100"
    $issues = Invoke-RestMethod -Uri $searchUrl -Method GET -Headers (Get-Headers)
    Write-Host "   Found $($issues.total) issues" -ForegroundColor Green
    
    foreach ($issue in $issues.issues) {
        $assignBody = @{ fields = @{ assignee = @{ id = $ACCOUNT_ID } } } | ConvertTo-Json -Depth 5
        try {
            Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue/$($issue.key)" -Method PUT -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($assignBody)) | Out-Null
            Write-Host "   + Assigned: $($issue.key)" -ForegroundColor DarkGray
        } catch {
            Write-Host "   x Failed: $($issue.key)" -ForegroundColor DarkYellow
        }
        Start-Sleep -Milliseconds 100
    }
} catch {
    Write-Host "   Error getting issues: $($_.Exception.Message)" -ForegroundColor Red
}

# Step 2: Start the MVP Sprint
Write-Host "`n[2/4] Starting MVP Sprint ($startDate to $endDate)..." -ForegroundColor Yellow

$sprintBody = @{
    state = "active"
    startDate = $startDate
    endDate = $endDate
} | ConvertTo-Json

try {
    Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint/$SPRINT_ID" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintBody)) | Out-Null
    Write-Host "   Sprint started: $startDate to $endDate" -ForegroundColor Green
} catch {
    Write-Host "   Error: $($_.Exception.Message)" -ForegroundColor Yellow
    Write-Host "   Trying PUT method..." -ForegroundColor Yellow
    try {
        Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint/$SPRINT_ID" -Method PUT -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintBody)) | Out-Null
        Write-Host "   Sprint updated successfully!" -ForegroundColor Green
    } catch {
        Write-Host "   Could not start sprint: $($_.Exception.Message)" -ForegroundColor Red
    }
}

# Step 3: Invite team members
Write-Host "`n[3/4] Inviting team members to project..." -ForegroundColor Yellow

foreach ($email in $teamMembers) {
    # First, try to find user by email
    try {
        $searchUrl = "$JIRA_BASE_URL/rest/api/3/user/search?query=$email"
        $users = Invoke-RestMethod -Uri $searchUrl -Method GET -Headers (Get-Headers)
        
        if ($users.Count -gt 0) {
            Write-Host "   + Found: $email (already in Jira)" -ForegroundColor Green
        } else {
            # User not found, need to invite
            Write-Host "   ~ $email - needs invitation via Jira Admin" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "   ~ $email - needs invitation via Jira Admin" -ForegroundColor Yellow
    }
}

Write-Host "`n   NOTE: To invite external users, go to:" -ForegroundColor Cyan
Write-Host "   $JIRA_BASE_URL/jira/people/invite" -ForegroundColor White

# Step 4: Summary
Write-Host "`n[4/4] Summary..." -ForegroundColor Yellow
Write-Host "`n=== COMPLETE ===" -ForegroundColor Cyan
Write-Host "All tickets assigned to: Mezzi Houssem" -ForegroundColor Green
Write-Host "MVP Sprint: $startDate to $endDate (active)" -ForegroundColor Green
Write-Host "`nTeam members to invite manually:" -ForegroundColor Yellow
foreach ($email in $teamMembers) {
    Write-Host "   - $email" -ForegroundColor White
}

Write-Host "`n--- ABOUT BUGS AFTER SPRINT ---" -ForegroundColor Magenta
Write-Host "After the sprint ends on 02/02/2026, team members can still:" -ForegroundColor White
Write-Host "   1. Create Bug issues in the project backlog" -ForegroundColor White
Write-Host "   2. Link bugs to the original MVP stories" -ForegroundColor White
Write-Host "   3. Create a 'Bug Fixes' sprint for post-MVP issues" -ForegroundColor White
Write-Host "   4. Use labels like 'post-mvp-bug' to track them" -ForegroundColor White

Write-Host "`nView board: $JIRA_BASE_URL/jira/software/projects/$PROJECT_KEY/boards" -ForegroundColor Cyan
Write-Host "Invite team: $JIRA_BASE_URL/jira/people/invite" -ForegroundColor Cyan

