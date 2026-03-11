# Create V2 Epics and link stories
$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"
$PROJECT_KEY = "ATJAI"
$ACCOUNT_ID = "712020:f33ab230-66d2-4d6f-be9b-0e4f5db7540e"
$SPRINT_ID = 69

function Get-Headers {
    $pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [System.Convert]::ToBase64String($bytes)
    return @{ "Authorization" = "Basic $base64"; "Content-Type" = "application/json; charset=utf-8"; "Accept" = "application/json" }
}

Write-Host "`n=== ORGANIZING V2 EPICS ===" -ForegroundColor Cyan

$v2Epics = @(
    @{ Name = "Frontend Adaptation V2"; Desc = "V2 Frontend updates: UI/UX improvements, performance optimization, and new component integration"; Stories = @("ATJAI-39", "ATJAI-40", "ATJAI-41") }
    @{ Name = "Agentic Mode V2"; Desc = "Enhanced autonomous AI agent with improved tool usage, memory management, and multi-step reasoning"; Stories = @("ATJAI-42", "ATJAI-43", "ATJAI-44") }
    @{ Name = "GPU Optimization"; Desc = "GPU inference optimization for LLMVerse: multi-GPU support, memory management, and performance tuning"; Stories = @("ATJAI-45", "ATJAI-46", "ATJAI-47") }
    @{ Name = "RAG Architecture V2"; Desc = "Advanced RAG with Graph RAG, Hybrid search, and Banque Centrale circulaire integration"; Stories = @("ATJAI-48", "ATJAI-49", "ATJAI-50", "ATJAI-51", "ATJAI-52") }
)

foreach ($epic in $v2Epics) {
    Write-Host "`nCreating Epic: $($epic.Name)..." -ForegroundColor Yellow
    
    $epicBody = @{
        fields = @{
            project = @{ key = $PROJECT_KEY }
            summary = $epic.Name
            description = @{ type = "doc"; version = 1; content = @(@{ type = "paragraph"; content = @(@{ type = "text"; text = $epic.Desc }) }) }
            issuetype = @{ name = "Epic" }
            assignee = @{ id = $ACCOUNT_ID }
            labels = @("V2", "AttijariAI")
        }
    } | ConvertTo-Json -Depth 10
    
    try {
        $createdEpic = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($epicBody))
        Write-Host "   + Created: $($createdEpic.key) - $($epic.Name)" -ForegroundColor Green
        
        # Add epic to V2 sprint
        $sprintBody = @{ issues = @($createdEpic.key) } | ConvertTo-Json
        Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint/$SPRINT_ID/issue" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintBody)) | Out-Null
        
        # Link stories to epic
        foreach ($storyKey in $epic.Stories) {
            try {
                $linkBody = @{ fields = @{ parent = @{ key = $createdEpic.key } } } | ConvertTo-Json -Depth 5
                Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue/$storyKey" -Method PUT -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($linkBody)) | Out-Null
                Write-Host "     -> Linked $storyKey" -ForegroundColor DarkGray
            } catch {
                Write-Host "     x Could not link $storyKey" -ForegroundColor DarkYellow
            }
        }
        
        Start-Sleep -Milliseconds 300
    } catch {
        Write-Host "   x Failed: $($epic.Name) - $($_.Exception.Message)" -ForegroundColor Red
    }
}

Write-Host "`n=== V2 EPICS ORGANIZED ===" -ForegroundColor Cyan
Write-Host "View board: $JIRA_BASE_URL/jira/software/projects/$PROJECT_KEY/boards" -ForegroundColor Cyan

