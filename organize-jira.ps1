# Organize Attijari AI Jira - Create Epics and link stories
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

Write-Host "`n=== ORGANIZING ATTIJARI AI JIRA ===" -ForegroundColor Cyan

# Step 1: Get all existing issues
Write-Host "`n[1/4] Getting existing issues..." -ForegroundColor Yellow
$issues = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/search?jql=project=$PROJECT_KEY&maxResults=100" -Method GET -Headers (Get-Headers)
Write-Host "   Found $($issues.total) issues" -ForegroundColor Green

# Step 2: Get sprint info
Write-Host "`n[2/4] Getting sprint info..." -ForegroundColor Yellow
$boards = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/board?projectKeyOrId=$PROJECT_KEY" -Method GET -Headers (Get-Headers)
$boardId = $boards.values[0].id
$sprints = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/board/$boardId/sprint" -Method GET -Headers (Get-Headers)
$mvpSprint = $sprints.values | Where-Object { $_.name -eq "MVP" } | Select-Object -First 1
Write-Host "   MVP Sprint ID: $($mvpSprint.id), State: $($mvpSprint.state)" -ForegroundColor Green

# Step 3: Add ALL issues to MVP sprint
Write-Host "`n[3/4] Adding all issues to MVP sprint..." -ForegroundColor Yellow
$issueKeys = $issues.issues | ForEach-Object { $_.key }
$sprintBody = @{ issues = $issueKeys } | ConvertTo-Json
try {
    Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint/$($mvpSprint.id)/issue" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintBody)) | Out-Null
    Write-Host "   Added $($issueKeys.Count) issues to MVP sprint" -ForegroundColor Green
} catch {
    Write-Host "   Issues already in sprint or error: $($_.Exception.Message)" -ForegroundColor Yellow
}

# Step 4: Create Epics and link stories
Write-Host "`n[4/4] Creating Epics..." -ForegroundColor Yellow

$epics = @(
    @{ Name = "Authentication & Security"; Color = "purple"; Stories = @("ATJAI-1", "ATJAI-2", "ATJAI-3", "ATJAI-4", "ATJAI-14") }
    @{ Name = "LLM & AI Inference"; Color = "blue"; Stories = @("ATJAI-5", "ATJAI-6", "ATJAI-7", "ATJAI-8") }
    @{ Name = "RAG & Document Intelligence"; Color = "green"; Stories = @("ATJAI-9", "ATJAI-10", "ATJAI-11", "ATJAI-12", "ATJAI-13") }
    @{ Name = "Mini Verses (Custom AI Assistants)"; Color = "yellow"; Stories = @("ATJAI-15", "ATJAI-16", "ATJAI-17") }
    @{ Name = "Agentic AI & Tools"; Color = "orange"; Stories = @("ATJAI-18", "ATJAI-19", "ATJAI-20") }
    @{ Name = "Chat & Collaboration"; Color = "teal"; Stories = @("ATJAI-21", "ATJAI-22", "ATJAI-23") }
    @{ Name = "Settings & Internationalization"; Color = "pink"; Stories = @("ATJAI-24", "ATJAI-25", "ATJAI-26") }
    @{ Name = "Infrastructure & DevOps"; Color = "dark_blue"; Stories = @("ATJAI-27", "ATJAI-28", "ATJAI-29", "ATJAI-30") }
)

foreach ($epic in $epics) {
    # Create Epic
    $epicBody = @{
        fields = @{
            project = @{ key = $PROJECT_KEY }
            summary = $epic.Name
            description = @{ type = "doc"; version = 1; content = @(@{ type = "paragraph"; content = @(@{ type = "text"; text = "MVP Epic: $($epic.Name)" }) }) }
            issuetype = @{ name = "Epic" }
            assignee = @{ id = $ACCOUNT_ID }
            labels = @("MVP", "AttijariAI")
        }
    } | ConvertTo-Json -Depth 10
    
    try {
        $createdEpic = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($epicBody))
        Write-Host "   + Created Epic: $($createdEpic.key) - $($epic.Name)" -ForegroundColor Green
        
        # Link stories to epic using parent field
        foreach ($storyKey in $epic.Stories) {
            try {
                $linkBody = @{ fields = @{ parent = @{ key = $createdEpic.key } } } | ConvertTo-Json -Depth 5
                Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue/$storyKey" -Method PUT -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($linkBody)) | Out-Null
                Write-Host "     -> Linked $storyKey" -ForegroundColor DarkGray
            } catch {
                Write-Host "     x Could not link $storyKey" -ForegroundColor DarkYellow
            }
        }
        
        # Add epic to sprint too
        $epicSprintBody = @{ issues = @($createdEpic.key) } | ConvertTo-Json
        Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint/$($mvpSprint.id)/issue" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($epicSprintBody)) | Out-Null
        
        Start-Sleep -Milliseconds 300
    } catch {
        Write-Host "   x Failed to create epic: $($epic.Name) - $($_.Exception.Message)" -ForegroundColor Red
    }
}

Write-Host "`n=== COMPLETE ===" -ForegroundColor Cyan
Write-Host "View your organized board: $JIRA_BASE_URL/jira/software/projects/$PROJECT_KEY/boards" -ForegroundColor Cyan

