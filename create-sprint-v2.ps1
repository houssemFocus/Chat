# Create Sprint V2 for Attijari AI
$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"
$PROJECT_KEY = "ATJAI"
$ACCOUNT_ID = "712020:f33ab230-66d2-4d6f-be9b-0e4f5db7540e"
$BOARD_ID = 34

function Get-Headers {
    $pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [System.Convert]::ToBase64String($bytes)
    return @{ "Authorization" = "Basic $base64"; "Content-Type" = "application/json; charset=utf-8"; "Accept" = "application/json" }
}

Write-Host "`n=== CREATING SPRINT V2 ===" -ForegroundColor Cyan

# Step 1: Create Sprint V2
Write-Host "`n[1/3] Creating Sprint V2..." -ForegroundColor Yellow
$sprintBody = @{
    name = "V2"
    originBoardId = $BOARD_ID
    goal = "V2 Release: Frontend Adaptation, Agentic Mode, GPU Optimization, Advanced RAG Architecture"
} | ConvertTo-Json

$sprintId = $null
try {
    $sprint = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintBody))
    $sprintId = $sprint.id
    Write-Host "   Created Sprint V2 (ID: $sprintId)" -ForegroundColor Green
} catch {
    Write-Host "   Error: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# Step 2: Define V2 User Stories
Write-Host "`n[2/3] Creating V2 User Stories..." -ForegroundColor Yellow

$v2Stories = @(
    # Epic: Frontend Adaptation
    @{ Epic = "Frontend-Adaptation"; Summary = "Adapt Frontend Content for V2 Release"; Description = "Refactor and enhance the React frontend to support V2 features including new UI components, improved UX flows, and responsive design updates for the chat interface, Mini Verses, and agentic mode panels." }
    @{ Epic = "Frontend-Adaptation"; Summary = "V2 UI/UX Design System Update"; Description = "Update the design system with new components, color schemes, and typography for V2. Ensure consistency across all pages and mobile responsiveness." }
    @{ Epic = "Frontend-Adaptation"; Summary = "Frontend Performance Optimization"; Description = "Optimize React bundle size, implement code splitting, lazy loading, and improve initial load time for V2 release." }
    
    # Epic: Agentic Mode
    @{ Epic = "Agentic-Mode"; Summary = "Enhanced Agentic Mode Architecture"; Description = "Redesign the agentic AI architecture using Google ADK and LiteLLM for improved autonomous task execution, multi-step reasoning, and tool orchestration." }
    @{ Epic = "Agentic-Mode"; Summary = "Agentic Mode Tool Expansion"; Description = "Add new tools for agentic mode: code execution, database queries, API integrations, and custom function calling capabilities." }
    @{ Epic = "Agentic-Mode"; Summary = "Agentic Mode Memory and Context Management"; Description = "Implement long-term memory and context window management for agentic conversations, allowing agents to remember previous interactions and maintain state." }
    
    # Epic: GPU Optimization
    @{ Epic = "GPU-Optimization"; Summary = "GPU Inference Optimization for LLMVerse"; Description = "Optimize LLMVerse configuration for maximum GPU utilization including batch processing, tensor parallelism, and memory management for NVIDIA GPUs." }
    @{ Epic = "GPU-Optimization"; Summary = "Multi-GPU Load Balancing"; Description = "Implement load balancing across multiple GPUs for high-throughput inference, with automatic failover and resource allocation." }
    @{ Epic = "GPU-Optimization"; Summary = "GPU Memory Management and Caching"; Description = "Implement KV-cache optimization, memory pooling, and dynamic batch sizing to maximize GPU memory efficiency and reduce latency." }
    
    # Epic: RAG Architecture (User Story with sub-tasks)
    @{ Epic = "RAG-Architecture"; Summary = "RAG Architecture Definition and Design"; Description = "Define the advanced RAG architecture for V2 including hybrid search (dense + sparse), graph-based retrieval, and integration with Banque Centrale circulaires." }
    @{ Epic = "RAG-Architecture"; Summary = "Graph RAG Implementation"; Description = "Implement Graph RAG using knowledge graphs for document relationships, entity extraction, and semantic connections between banking documents and circulaires." }
    @{ Epic = "RAG-Architecture"; Summary = "Hybrid RAG with Circulaire Banque Centrale"; Description = "Build hybrid retrieval system combining vector search (Qdrant) with BM25 sparse retrieval, optimized for Banque Centrale regulatory documents and circulaires." }
    @{ Epic = "RAG-Architecture"; Summary = "RAG Evaluation and Quality Metrics"; Description = "Implement RAG evaluation pipeline with metrics: retrieval accuracy, answer relevance, faithfulness, and context precision for banking domain." }
    @{ Epic = "RAG-Architecture"; Summary = "Circulaire Document Ingestion Pipeline"; Description = "Build specialized ingestion pipeline for Banque Centrale circulaires: PDF parsing, metadata extraction, versioning, and regulatory classification." }
)

$createdIssues = @()

foreach ($story in $v2Stories) {
    $issueBody = @{
        fields = @{
            project = @{ key = $PROJECT_KEY }
            summary = "[$($story.Epic)] $($story.Summary)"
            description = @{
                type = "doc"; version = 1
                content = @(@{ type = "paragraph"; content = @(@{ type = "text"; text = $story.Description }) })
            }
            issuetype = @{ name = "Story" }
            assignee = @{ id = $ACCOUNT_ID }
            labels = @("V2", "AttijariAI", $story.Epic)
        }
    } | ConvertTo-Json -Depth 15
    
    try {
        $issue = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/issue" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($issueBody))
        Write-Host "   + $($issue.key): $($story.Summary)" -ForegroundColor Green
        $createdIssues += $issue.key
        
        # Add to V2 sprint
        $sprintIssueBody = @{ issues = @($issue.key) } | ConvertTo-Json
        Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/agile/1.0/sprint/$sprintId/issue" -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($sprintIssueBody)) | Out-Null
        
        Start-Sleep -Milliseconds 200
    } catch {
        Write-Host "   x Failed: $($story.Summary) - $($_.Exception.Message)" -ForegroundColor Red
    }
}

# Step 3: Create Epics for V2
Write-Host "`n[3/3] Creating V2 Epics..." -ForegroundColor Yellow

$v2Epics = @(
    @{ Name = "Frontend Adaptation V2"; Stories = $createdIssues | Where-Object { $_ -match "ATJAI-" } | Select-Object -First 3 }
    @{ Name = "Agentic Mode V2"; Stories = @() }
    @{ Name = "GPU Optimization"; Stories = @() }
    @{ Name = "RAG Architecture V2"; Stories = @() }
)

Write-Host "`n=== SPRINT V2 CREATED ===" -ForegroundColor Cyan
Write-Host "Sprint: V2 (ID: $sprintId)" -ForegroundColor Green
Write-Host "Stories created: $($createdIssues.Count)" -ForegroundColor Green
Write-Host "Issues: $($createdIssues -join ', ')" -ForegroundColor White
Write-Host "`nView board: $JIRA_BASE_URL/jira/software/projects/$PROJECT_KEY/boards" -ForegroundColor Cyan

