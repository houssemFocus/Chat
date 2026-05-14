# Create Attijari AI Project and MVP Sprint with all stories
$ErrorActionPreference = "Stop"

$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"
$PROJECT_KEY = "ATJAI"
$PROJECT_NAME = "Attijari AI"
$ACCOUNT_ID = "712020:f33ab230-66d2-4d6f-be9b-0e4f5db7540e"

function Get-Headers {
    $pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [System.Convert]::ToBase64String($bytes)
    return @{
        "Authorization" = "Basic $base64"
        "Content-Type" = "application/json; charset=utf-8"
        "Accept" = "application/json"
    }
}

Write-Host "`n=== ATTIJARI AI - JIRA PROJECT SETUP ===" -ForegroundColor Cyan

# Step 1: Create Project
Write-Host "`n[1/4] Creating project '$PROJECT_NAME'..." -ForegroundColor Yellow

$projectBody = @{
    key = $PROJECT_KEY
    name = $PROJECT_NAME
    projectTypeKey = "software"
    projectTemplateKey = "com.pyxis.greenhopper.jira:gh-simplified-scrum-classic"
    description = "Attijari AI - Enterprise Chat Application with LLM, RAG, Mini Verses, and Agentic AI"
    leadAccountId = $ACCOUNT_ID
} | ConvertTo-Json

try {
    $project = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/project" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($projectBody))
    Write-Host "   Created: $($project.key)" -ForegroundColor Green
} catch {
    $errorMsg = $_.ErrorDetails.Message | ConvertFrom-Json -ErrorAction SilentlyContinue
    if ($errorMsg.errors.projectKey -match "already used") {
        Write-Host "   Project already exists, continuing..." -ForegroundColor Yellow
    } else {
        Write-Host "   Error: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host "   Details: $($_.ErrorDetails.Message)" -ForegroundColor Red
    }
}

Start-Sleep -Seconds 2

# Step 2: Get Board ID
Write-Host "`n[2/4] Getting board..." -ForegroundColor Yellow
$boardId = $null
try {
    $boards = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/board?projectKeyOrId=$PROJECT_KEY" -Method GET -Headers (Get-Headers)
    if ($boards.values.Count -gt 0) {
        $boardId = $boards.values[0].id
        Write-Host "   Found board: $($boards.values[0].name) (ID: $boardId)" -ForegroundColor Green
    }
} catch {
    Write-Host "   Could not get board: $($_.Exception.Message)" -ForegroundColor Yellow
}

# Step 3: Create Sprint
Write-Host "`n[3/4] Creating MVP sprint..." -ForegroundColor Yellow
$sprintId = $null
if ($boardId) {
    $sprintBody = @{
        name = "MVP"
        originBoardId = $boardId
        goal = "Deliver MVP features for Attijari AI Chat Application"
    } | ConvertTo-Json
    
    try {
        $sprint = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintBody))
        $sprintId = $sprint.id
        Write-Host "   Created sprint: MVP (ID: $sprintId)" -ForegroundColor Green
    } catch {
        Write-Host "   Could not create sprint: $($_.Exception.Message)" -ForegroundColor Yellow
    }
}

# Step 4: Create Stories
Write-Host "`n[4/4] Creating user stories..." -ForegroundColor Yellow

# Load stories from main script
. .\push-to-jira.ps1 -ErrorAction SilentlyContinue 2>$null

$created = 0
$failed = 0

foreach ($story in $userStories) {
    $issueBody = @{
        fields = @{
            project = @{ key = $PROJECT_KEY }
            summary = "[$($story.Epic)] $($story.Summary)"
            description = @{
                type = "doc"
                version = 1
                content = @(
                    @{
                        type = "paragraph"
                        content = @(@{ type = "text"; text = $story.Description })
                    }
                )
            }
            issuetype = @{ name = "Story" }
            assignee = @{ id = $ACCOUNT_ID }
            labels = @("MVP", "AttijariAI", $story.Epic.Replace(" ", "-"))
        }
    } | ConvertTo-Json -Depth 15
    
    try {
        $issue = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($issueBody))
        Write-Host "   + $($issue.key): [$($story.Epic)] $($story.Summary)" -ForegroundColor Green
        $created++
        
        # Add to sprint
        if ($sprintId) {
            try {
                $sprintIssueBody = @{ issues = @($issue.key) } | ConvertTo-Json
                Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint/$sprintId/issue" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintIssueBody)) | Out-Null
            } catch {}
        }
        
        Start-Sleep -Milliseconds 200
    } catch {
        Write-Host "   x FAILED: $($story.Summary) - $($_.Exception.Message)" -ForegroundColor Red
        $failed++
    }
}

Write-Host "`n=== COMPLETE ===" -ForegroundColor Cyan
Write-Host "Created: $created stories" -ForegroundColor Green
if ($failed -gt 0) { Write-Host "Failed: $failed stories" -ForegroundColor Red }
Write-Host "`nView your board: $JIRA_BASE_URL/jira/software/projects/$PROJECT_KEY/boards" -ForegroundColor Cyan

