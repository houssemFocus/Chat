# ============================================================
# Push MVP User Stories to Jira - Attijari AI Chat Application
# ============================================================
# CONFIGURATION
# ============================================================
$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"
$PROJECT_KEY = "ATJAI"                                 # Attijari AI project key
$PROJECT_NAME = "Attijari AI"
$SPRINT_NAME = "MVP"
$ASSIGNEE_EMAIL = "houssem.mezzi@focus-corporation.com"  # Will lookup account ID

# ============================================================
# USER STORIES - MVP Features with Full Technical Details
# ============================================================
$userStories = @(
    # ==================== AUTHENTICATION ====================
    @{
        Epic        = "Authentication"
        Summary     = "User Registration with Token-Based Invite System"
        Description = @"
As a user, I can register and login to ChatABT using secure authentication.

**Technical Stack:**
- Flask backend with session-based auth (30-day persistent sessions)
- PostgreSQL database with bcrypt password hashing (pgcrypto extension)
- Support for both local accounts and Active Directory (AD) authentication
- Simulated AD integration ready for production AD/LDAP replacement

**Features:**
- Token-based registration (admin creates invite tokens)
- Secure session cookies (HttpOnly, SameSite=Lax)
- Password validation (min 6 characters)
- Last login tracking and token usage audit
"@
    },
    @{
        Epic        = "Authentication"
        Summary     = "Admin Registration Token Management"
        Description = @"
As an admin, I can create and manage registration tokens for new users.

**Technical Stack:**
- PostgreSQL registration_tokens table with foreign key constraints
- Token lifecycle: created_by, used_by, is_active, created_at, used_at
- Automatic token invalidation after use

**Features:**
- Generate unique registration tokens
- View all tokens with usage status
- Revoke unused tokens
- Track which admin created each token
"@
    },
    @{
        Epic        = "Authentication"
        Summary     = "User Management Dashboard"
        Description = @"
As an admin, I can manage all users in the system.

**Technical Stack:**
- PostgreSQL users table with admin flag
- Audit logging for all user management actions
- React UserManagement component

**Features:**
- View all registered users
- Promote/demote admin privileges
- View user statistics (token usage, last login)
- Delete user accounts with cascade cleanup
"@
    },
    @{
        Epic        = "Authentication"
        Summary     = "Active Directory SSO Integration"
        Description = @"
As a user, I can login using corporate Active Directory credentials.

**Technical Stack:**
- Flask Blueprint for AD authentication (/api/auth/oidc)
- Simulated AD service (Java adservice.jar) for development
- Environment-based AD configuration (AD_API_URL, AD_API_TIMEOUT)
- Configurable admin users via AD_ADMIN_USERS env var

**Features:**
- SSO with corporate AD/LDAP
- Automatic user provisioning on first AD login
- AD username mapping to local accounts
- Fallback to local auth if AD unavailable
"@
    },

    # ==================== LLM INFERENCE ====================
    @{
        Epic        = "LLM-Inference"
        Summary     = "Dual Backend LLM Support (Ollama + LLMVerse)"
        Description = @"
As a user, I can chat with AI using either Ollama or LLMVerse inference backends.

**Technical Stack:**
- Ollama: Local LLM server with LangChain integration (langchain-ollama)
- LLMVerse: High-performance inference via OpenAI-compatible API
- Centralized config in llm_config.py with environment variables
- Hot-swappable backend selection per request

**Ollama Config:**
- OLLAMA_BASE_URL, OLLAMA_DEFAULT_MODEL, OLLAMA_API_KEY
- SSL verification toggle (OLLAMA_VERIFY_SSL)
- Custom request headers for auth

**LLMVerse Config:**
- LLMVERSE_BASE_URL, LLMVERSE_MODEL, LLMVERSE_API_KEY
- Configurable timeout (LLMVERSE_TIMEOUT=120s)
- Support for AWQ quantized models (e.g., Qwen/Qwen3-32B-AWQ)
"@
    },
    @{
        Epic        = "LLM-Inference"
        Summary     = "Streaming Chat Responses"
        Description = @"
As a user, I can see AI responses stream in real-time token by token.

**Technical Stack:**
- Flask streaming responses with stream_with_context
- Server-Sent Events (SSE) for real-time updates
- Gevent monkey patching for async parallel streaming
- LangChain ChatOllama with streaming enabled

**Features:**
- Real-time token streaming
- Thinking block display (for reasoning models)
- Context window management (configurable 8K-128K)
- Temperature control (0.0-1.0)
"@
    },
    @{
        Epic        = "LLM-Inference"
        Summary     = "Dynamic Model Selection"
        Description = @"
As a user, I can select from available AI models with capability info.

**Technical Stack:**
- /api/models endpoint for Ollama models
- /api/LLMVerse/models endpoint for LLMVerse models
- Model categorization (General, Coding, Vision, Reasoning)
- modelInfo.ts utility for model metadata

**Features:**
- Live model list from inference server
- Model size and capability indicators
- Multimodal model detection (vision support)
- Auto-select optimal model for task
"@
    },
    @{
        Epic        = "LLM-Inference"
        Summary     = "Vision/Multimodal Model Support"
        Description = @"
As a user, I can upload images and have AI analyze them.

**Technical Stack:**
- Vision models: qwen3-vl, llava, minicpm-v, cogvlm
- Base64 image encoding for API transmission
- Automatic model switching when images attached
- OLLAMA_VISION_MODEL env var for default vision model

**Features:**
- Image upload in chat (drag & drop, paste, file picker)
- Multi-image analysis in single message
- Automatic vision model selection
- Image preview before sending
"@
    },

    # ==================== RAG SYSTEM ====================
    @{
        Epic        = "RAG"
        Summary     = "Qdrant Vector Database Integration"
        Description = @"
As a user, my documents are indexed in a production-grade vector database.

**Technical Stack:**
- Qdrant vector database (Docker: qdrant/qdrant:latest)
- LlamaIndex integration (llama-index-vector-stores-qdrant)
- Ollama embeddings (nomic-embed-text, mxbai-embed-large)
- Configurable embedding dimensions (768-1024)

**Config:**
- QDRANT_HOST, QDRANT_PORT (6333/6334 gRPC)
- OLLAMA_EMBEDDING_MODEL, OLLAMA_EMBEDDING_DIMENSION
- Support for LLMVerse embeddings (BAAI/bge-large-en-v1.5)
"@
    },
    @{
        Epic        = "RAG"
        Summary     = "Document Chunking and Indexing"
        Description = @"
As a user, my uploaded documents are intelligently chunked for retrieval.

**Technical Stack:**
- LlamaIndex SentenceSplitter for semantic chunking
- Configurable chunk size/overlap (RAG_CHUNK_SIZE=1000, RAG_CHUNK_OVERLAP=200)
- Page-aware chunking for PDFs
- Metadata preservation (filename, page number, section)

**Features:**
- Automatic chunking on upload
- RAG_SIZE_THRESHOLD (2000 chars) for auto-RAG
- Chunk count tracking per document
- Re-indexing support
"@
    },
    @{
        Epic        = "RAG"
        Summary     = "Semantic Document Search"
        Description = @"
As a user, I can query my documents using natural language.

**Technical Stack:**
- LlamaIndex VectorStoreIndex with Qdrant
- Top-K retrieval (RAG_TOP_K=5)
- Relevance scoring with similarity threshold
- Context building with source attribution

**Features:**
- Natural language queries
- Multi-document search
- Source citations in responses
- Conversation-scoped RAG filtering
"@
    },

    # ==================== DOCUMENT PROCESSING ====================
    @{
        Epic        = "Document-Processing"
        Summary     = "Multi-Format Document Support"
        Description = @"
As a user, I can upload documents in various formats for AI analysis.

**Technical Stack:**
- PDF: PyPDF2 + PyMuPDF (fitz) for text and image extraction
- DOCX: python-docx with table extraction
- XLSX: openpyxl + pandas for spreadsheet parsing
- PPTX: python-pptx for presentation slides
- CSV: pandas DataFrame processing

**Limits:**
- Max file size: 50MB
- Supported: .pdf, .docx, .xlsx, .pptx, .txt, .csv
"@
    },
    @{
        Epic        = "Document-Processing"
        Summary     = "PDF Image Extraction and AI Description"
        Description = @"
As a user, images in my PDFs are automatically described by AI.

**Technical Stack:**
- PyMuPDF (fitz) for image extraction
- Vision model for description generation (OLLAMA_PDF_IMAGE_MODEL)
- Base64 encoding for model API
- Fallback chain: gemma3:4b -> gemma2:4b -> llava

**Features:**
- Extract all images from PDF pages
- Generate AI descriptions for each image
- Embed descriptions in document text for RAG
- Page and position metadata
"@
    },
    @{
        Epic        = "Document-Processing"
        Summary     = "File Encryption at Rest (AES-256-GCM)"
        Description = @"
As a user, my uploaded files are encrypted for security.

**Technical Stack:**
- AES-256-GCM authenticated encryption
- PBKDF2 key derivation (600,000 iterations - OWASP 2023)
- Per-file unique salt and nonce
- Master key from ENCRYPTION_KEY env var

**Format:**
- Header (14 bytes) + Salt (16) + Nonce (12) + Ciphertext + Auth Tag
- Automatic encryption on upload
- Transparent decryption on download
"@
    },

    # ==================== MINI VERSES ====================
    @{
        Epic        = "Mini-Verses"
        Summary     = "Custom AI Assistant Creation"
        Description = @"
As a user, I can create specialized AI assistants (Mini Verses) for specific domains.

**Technical Stack:**
- PostgreSQL mini_verses table with full metadata
- Isolated Qdrant collections per Mini Verse
- Custom system prompts and personas
- Domain-specific RAG context

**Features:**
- Name, description, domain, icon, color customization
- Custom system prompt for personality
- Enable/disable web search per Mini Verse
- Enable/disable agentic mode per Mini Verse
"@
    },
    @{
        Epic        = "Mini-Verses"
        Summary     = "Mini Verse Document and URL Indexing"
        Description = @"
As a user, I can add documents and URLs to my Mini Verse knowledge base.

**Technical Stack:**
- miniverse_rag_service.py with isolated collections
- BeautifulSoup4 for URL content scraping
- Image extraction from web pages
- Separate chunk settings (MINIVERSE_CHUNK_SIZE=800, MINIVERSE_TOP_K=8)

**Features:**
- Upload PDFs, DOCX, etc. to Mini Verse
- Index web URLs with content extraction
- Track indexing status per URL
- View document/URL list with chunk counts
"@
    },
    @{
        Epic        = "Mini-Verses"
        Summary     = "Mini Verse Conversations"
        Description = @"
As a user, I can have separate conversation threads within each Mini Verse.

**Technical Stack:**
- PostgreSQL mini_verse_conversations and mini_verse_messages tables
- Dedicated inference model (MINIVERSE_INFERENCE_MODEL)
- RAG context injection per message
- Enhanced prompt with domain context

**Features:**
- Multiple conversations per Mini Verse
- Conversation history persistence
- Share Mini Verse conversations
- Favorite Mini Verses for quick access
"@
    },

    # ==================== AGENTIC AI ====================
    @{
        Epic        = "Agentic-AI"
        Summary     = "Autonomous AI Agent with Tool Usage"
        Description = @"
As a user, I can enable agentic mode for AI to use tools autonomously.

**Technical Stack:**
- Google ADK (Agent Development Kit) integration
- LiteLLM for local model tool calling
- Custom tool definitions with JSON schemas
- Streaming tool execution feedback

**Available Tools:**
1. web_search - Search the web via Tavily API
2. generate_document - Create PDF/DOCX/TXT files
3. search_documents - Query user's RAG documents
4. fetch_url_content - Scrape webpage content
5. select_model - Choose optimal model for task
"@
    },
    @{
        Epic        = "Agentic-AI"
        Summary     = "Web Search Tool (Tavily)"
        Description = @"
As a user, AI can search the web to answer my questions.

**Technical Stack:**
- Tavily API integration (tavily-python)
- WebSearchTool and WebSearchRAG classes
- Configurable max results and time limits
- Formatted context injection for LLM

**Features:**
- Real-time web search
- Result snippets with URLs
- Search context in AI responses
- Error handling with user-friendly messages
"@
    },
    @{
        Epic        = "Agentic-AI"
        Summary     = "Document Generation Tool"
        Description = @"
As a user, AI can generate downloadable documents for me.

**Technical Stack:**
- DocumentGenerator class with format support
- PDF: ReportLab for generation
- DOCX: python-docx with styling
- Markdown to document conversion

**Features:**
- Generate PDF, DOCX, TXT from AI content
- 24-hour download link expiration
- File registry with metadata
- Automatic cleanup of expired files
"@
    },

    # ==================== CONVERSATIONS ====================
    @{
        Epic        = "Conversations"
        Summary     = "Conversation History Management"
        Description = @"
As a user, I can manage my conversation history.

**Technical Stack:**
- PostgreSQL conversations and messages tables
- Cascade delete for cleanup
- Updated_at tracking for sorting
- Temporary conversation support

**Features:**
- View all conversations with timestamps
- Rename conversation titles
- Delete conversations
- Temporary (unsaved) chat mode
"@
    },
    @{
        Epic        = "Conversations"
        Summary     = "Shareable Conversation Links"
        Description = @"
As a user, I can share conversations via unique links.

**Technical Stack:**
- PostgreSQL shared_conversations table
- UUID-based share tokens
- Optional expiration dates
- Public access without auth

**Features:**
- Generate shareable link
- View shared conversation (read-only)
- Revoke shared links
- Track share creation date
"@
    },

    # ==================== FILE MANAGEMENT ====================
    @{
        Epic        = "Files"
        Summary     = "User File Storage and Management"
        Description = @"
As a user, I can manage my uploaded files.

**Technical Stack:**
- PostgreSQL files table with metadata
- FileStorage class for disk operations
- File hash tracking for deduplication
- Encryption status tracking

**Features:**
- View all uploaded files
- Download files (with decryption)
- Delete files (with cascade cleanup)
- File size and type display
"@
    },

    # ==================== SETTINGS ====================
    @{
        Epic        = "Settings"
        Summary     = "User Settings Configuration"
        Description = @"
As a user, I can configure my app preferences.

**Technical Stack:**
- React Settings component with tabs
- LocalStorage for client preferences
- API for server-side settings

**User Settings:**
- Theme (dark/light)
- Language (en/fr)
- Temperature (0.0-1.0)
- Default model selection
"@
    },
    @{
        Epic        = "Settings"
        Summary     = "Admin System Settings"
        Description = @"
As an admin, I can configure system-wide LLM settings.

**Technical Stack:**
- PostgreSQL system_settings table
- GlobalLLMSettings interface
- API endpoints for settings CRUD

**Admin Settings:**
- Inference backend (Ollama/LLMVerse)
- Default models for each backend
- Vision model configuration
- PDF image processing model
- LLMVerse base URL and API key
"@
    },

    # ==================== INTERNATIONALIZATION ====================
    @{
        Epic        = "Internationalization"
        Summary     = "Multi-Language Support with RTL"
        Description = @"
As a user, I can use the app in multiple languages.

**Technical Stack:**
- i18n module with translations.ts
- Language type: 'en' | 'fr' (extensible)
- RTL support for Arabic
- ArabicKeyboard component

**Features:**
- English and French translations
- Arabic keyboard input support
- RTL layout switching
- Language persistence in settings
"@
    },

    # ==================== INFRASTRUCTURE ====================
    @{
        Epic        = "Infrastructure"
        Summary     = "Docker Compose Deployment"
        Description = @"
As a DevOps engineer, I can deploy the full stack with Docker Compose.

**Services:**
1. postgres (PostgreSQL 16 Alpine)
2. qdrant (Qdrant vector DB)
3. backend (Flask Python app)
4. frontend (React + Vite + Nginx)
5. nginx (Reverse proxy with SSL)

**Features:**
- Health checks for all services
- Volume persistence for data
- Environment variable configuration
- Host network access for Ollama
"@
    },
    @{
        Epic        = "Infrastructure"
        Summary     = "Kubernetes (AKS) Deployment"
        Description = @"
As a DevOps engineer, I can deploy to Azure Kubernetes Service.

**K8s Resources:**
- Namespace isolation
- ConfigMaps and Secrets
- StatefulSets for Postgres and Qdrant
- Deployments for backend/frontend/nginx
- PersistentVolumeClaims for storage
- Horizontal Pod Autoscaler (HPA)

**Scripts:**
- deploy.ps1 for automated deployment
- generate-certs.ps1 for SSL certificates
- port-forward.ps1 for local access
"@
    },
    @{
        Epic        = "Infrastructure"
        Summary     = "PostgreSQL Database Schema"
        Description = @"
As a developer, the app uses a production-ready PostgreSQL schema.

**Tables:**
- users (with AD and local auth support)
- registration_tokens
- conversations, messages
- files, message_attachments
- rag_documents
- shared_conversations
- mini_verses, mini_verse_documents, mini_verse_urls
- mini_verse_conversations, mini_verse_messages
- mini_verse_favorites, mini_verse_shared_conversations
- audit_log (compliance logging)
- system_settings

**Extensions:**
- uuid-ossp for UUID generation
- pgcrypto for encryption
"@
    },
    @{
        Epic        = "Infrastructure"
        Summary     = "Audit Logging for Compliance"
        Description = @"
As a compliance officer, all user actions are logged for audit.

**Technical Stack:**
- PostgreSQL audit_log table
- JSONB details column for flexible data
- IP address and user agent tracking
- Timestamp with timezone

**Logged Actions:**
- LOGIN, LOGOUT
- User management (CREATE, UPDATE, DELETE)
- File operations
- Conversation sharing
- Admin actions
"@
    }
)

# ============================================================
# FUNCTIONS
# ============================================================
function Get-JiraAuthHeader {
    $pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [System.Convert]::ToBase64String($bytes)
    return @{
        "Authorization" = "Basic $base64"
        "Content-Type"  = "application/json; charset=utf-8"
        "Accept"        = "application/json"
    }
}

function Get-MyAccountId {
    # Get current user's account ID
    $url = "$JIRA_BASE_URL/rest/api/3/myself"
    try {
        $response = Invoke-RestMethod -Uri $url -Method GET -Headers (Get-JiraAuthHeader)
        Write-Host "✅ Found account: $($response.displayName) ($($response.accountId))" -ForegroundColor Green
        return $response.accountId
    }
    catch {
        Write-Host "❌ Failed to get account ID: $($_.Exception.Message)" -ForegroundColor Red
        return $null
    }
}

function Get-OrCreateProject {
    # Check if project exists, if not create it
    $url = "$JIRA_BASE_URL/rest/api/3/project/$PROJECT_KEY"
    try {
        $response = Invoke-RestMethod -Uri $url -Method GET -Headers (Get-JiraAuthHeader)
        Write-Host "✅ Project exists: $($response.name) ($($response.key))" -ForegroundColor Green
        return $response
    }
    catch {
        Write-Host "📁 Project not found, creating '$PROJECT_NAME'..." -ForegroundColor Yellow
        return Create-Project
    }
}

function Create-Project {
    # Create a new Scrum project
    $url = "$JIRA_BASE_URL/rest/api/3/project"

    $body = @{
        key                = $PROJECT_KEY
        name               = $PROJECT_NAME
        projectTypeKey     = "software"
        projectTemplateKey = "com.pyxis.greenhopper.jira:gh-simplified-scrum-classic"
        description        = "Attijari AI - Enterprise Chat Application with LLM, RAG, and Agentic AI capabilities"
        leadAccountId      = $script:ACCOUNT_ID
    } | ConvertTo-Json -Depth 5

    try {
        $response = Invoke-RestMethod -Uri $url -Method POST -Headers (Get-JiraAuthHeader) -Body ([System.Text.Encoding]::UTF8.GetBytes($body))
        Write-Host "✅ Created project: $PROJECT_NAME ($PROJECT_KEY)" -ForegroundColor Green
        return $response
    }
    catch {
        Write-Host "❌ Failed to create project: $($_.Exception.Message)" -ForegroundColor Red
        if ($_.ErrorDetails.Message) {
            $errorDetail = $_.ErrorDetails.Message | ConvertFrom-Json
            Write-Host "   Details: $($errorDetail.errors | ConvertTo-Json)" -ForegroundColor DarkRed
        }
        return $null
    }
}

function Get-BoardId {
    # Get the board ID for the project (needed for sprints)
    $url = "$JIRA_BASE_URL/rest/agile/1.0/board?projectKeyOrId=$PROJECT_KEY"
    try {
        $response = Invoke-RestMethod -Uri $url -Method GET -Headers (Get-JiraAuthHeader)
        if ($response.values.Count -gt 0) {
            $boardId = $response.values[0].id
            Write-Host "✅ Found board: $($response.values[0].name) (ID: $boardId)" -ForegroundColor Green
            return $boardId
        }
        Write-Host "⚠️ No board found for project" -ForegroundColor Yellow
        return $null
    }
    catch {
        Write-Host "❌ Failed to get board: $($_.Exception.Message)" -ForegroundColor Red
        return $null
    }
}

function Get-OrCreateSprint {
    param ([int]$BoardId)

    # Check for existing sprint
    $url = "$JIRA_BASE_URL/rest/agile/1.0/board/$BoardId/sprint?state=active,future"
    try {
        $response = Invoke-RestMethod -Uri $url -Method GET -Headers (Get-JiraAuthHeader)
        $existingSprint = $response.values | Where-Object { $_.name -eq $SPRINT_NAME }
        if ($existingSprint) {
            Write-Host "✅ Sprint exists: $($existingSprint.name) (ID: $($existingSprint.id))" -ForegroundColor Green
            return $existingSprint.id
        }
    }
    catch {
        # Sprint endpoint might fail, continue to create
    }

    # Create new sprint
    Write-Host "🏃 Creating sprint '$SPRINT_NAME'..." -ForegroundColor Yellow
    $url = "$JIRA_BASE_URL/rest/agile/1.0/sprint"

    $body = @{
        name          = $SPRINT_NAME
        originBoardId = $BoardId
        goal          = "Deliver MVP features for Attijari AI Chat Application"
    } | ConvertTo-Json -Depth 5

    try {
        $response = Invoke-RestMethod -Uri $url -Method POST -Headers (Get-JiraAuthHeader) -Body ([System.Text.Encoding]::UTF8.GetBytes($body))
        Write-Host "✅ Created sprint: $SPRINT_NAME (ID: $($response.id))" -ForegroundColor Green
        return $response.id
    }
    catch {
        Write-Host "⚠️ Could not create sprint (may need manual creation): $($_.Exception.Message)" -ForegroundColor Yellow
        return $null
    }
}

function Add-IssueToSprint {
    param (
        [int]$SprintId,
        [string]$IssueKey
    )

    $url = "$JIRA_BASE_URL/rest/agile/1.0/sprint/$SprintId/issue"
    $body = @{
        issues = @($IssueKey)
    } | ConvertTo-Json -Depth 5

    try {
        Invoke-RestMethod -Uri $url -Method POST -Headers (Get-JiraAuthHeader) -Body ([System.Text.Encoding]::UTF8.GetBytes($body))
        return $true
    }
    catch {
        return $false
    }
}

function Convert-ToADF {
    # Convert markdown-like text to Atlassian Document Format (ADF)
    param ([string]$Text)

    $content = @()
    $lines = $Text -split "`n"
    $inCodeBlock = $false
    $codeLines = @()

    foreach ($line in $lines) {
        # Skip empty lines but add paragraph break
        if ([string]::IsNullOrWhiteSpace($line)) {
            continue
        }

        # Handle headers (** bold **)
        if ($line -match '^\*\*(.+?)\*\*$') {
            $content += @{
                type    = "heading"
                attrs   = @{ level = 3 }
                content = @(
                    @{ type = "text"; text = $Matches[1] }
                )
            }
        }
        # Handle list items (- item)
        elseif ($line -match '^- (.+)$') {
            $content += @{
                type    = "bulletList"
                content = @(
                    @{
                        type    = "listItem"
                        content = @(
                            @{
                                type    = "paragraph"
                                content = @(
                                    @{ type = "text"; text = $Matches[1] }
                                )
                            }
                        )
                    }
                )
            }
        }
        # Handle numbered items (1. item)
        elseif ($line -match '^\d+\. (.+)$') {
            $content += @{
                type    = "orderedList"
                content = @(
                    @{
                        type    = "listItem"
                        content = @(
                            @{
                                type    = "paragraph"
                                content = @(
                                    @{ type = "text"; text = $Matches[1] }
                                )
                            }
                        )
                    }
                )
            }
        }
        # Regular paragraph
        else {
            $content += @{
                type    = "paragraph"
                content = @(
                    @{ type = "text"; text = $line }
                )
            }
        }
    }

    return @{
        type    = "doc"
        version = 1
        content = $content
    }
}

function Create-JiraIssue {
    param (
        [string]$Summary,
        [string]$Description,
        [string]$Epic
    )

    $adfDescription = Convert-ToADF -Text $Description

    $body = @{
        fields = @{
            project     = @{ key = $PROJECT_KEY }
            summary     = "[$Epic] $Summary"
            description = $adfDescription
            issuetype   = @{ name = "Story" }
            labels      = @("MVP", "AttijariAI", $Epic.Replace(" ", "-"))
        }
    }

    # Add assignee if we have account ID
    if ($script:ACCOUNT_ID) {
        $body.fields.assignee = @{ id = $script:ACCOUNT_ID }
    }

    $jsonBody = $body | ConvertTo-Json -Depth 15

    $url = "$JIRA_BASE_URL/rest/api/3/issue"

    try {
        $response = Invoke-RestMethod -Uri $url -Method POST -Headers (Get-JiraAuthHeader) -Body ([System.Text.Encoding]::UTF8.GetBytes($jsonBody))
        Write-Host "✅ Created: $($response.key) - [$Epic] $Summary" -ForegroundColor Green
        return $response.key
    }
    catch {
        Write-Host "❌ Failed: [$Epic] $Summary" -ForegroundColor Red
        Write-Host "   Error: $($_.Exception.Message)" -ForegroundColor DarkRed
        if ($_.ErrorDetails.Message) {
            Write-Host "   Details: $($_.ErrorDetails.Message)" -ForegroundColor DarkRed
        }
        return $null
    }
}

function Show-StorySummary {
    Write-Host "`n📋 USER STORIES SUMMARY" -ForegroundColor Cyan
    Write-Host "========================" -ForegroundColor Cyan

    $epics = $userStories | Group-Object -Property Epic
    foreach ($epic in $epics) {
        Write-Host "`n🏷️  $($epic.Name) ($($epic.Count) stories)" -ForegroundColor Yellow
        foreach ($story in $epic.Group) {
            Write-Host "   • $($story.Summary)" -ForegroundColor White
        }
    }
    Write-Host "`n"
}

# ============================================================
# MAIN EXECUTION
# ============================================================
Write-Host @"

╔═══════════════════════════════════════════════════════════════╗
║          Attijari AI - MVP Sprint Jira Setup Script           ║
╠═══════════════════════════════════════════════════════════════╣
║  Tech Stack: Flask, React, PostgreSQL, Qdrant, Ollama, LLMVerse   ║
╚═══════════════════════════════════════════════════════════════╝

"@ -ForegroundColor Cyan

# Step 1: Get Account ID
Write-Host "🔐 Step 1: Authenticating..." -ForegroundColor Cyan
$script:ACCOUNT_ID = Get-MyAccountId
if (-not $script:ACCOUNT_ID) {
    Write-Host "❌ Authentication failed. Check your credentials." -ForegroundColor Red
    exit 1
}

# Step 2: Get or Create Project
Write-Host "`n📁 Step 2: Setting up project '$PROJECT_NAME'..." -ForegroundColor Cyan
$project = Get-OrCreateProject
if (-not $project) {
    Write-Host "⚠️ Could not create project. You may need to create it manually in Jira." -ForegroundColor Yellow
    Write-Host "   Go to: $JIRA_BASE_URL and create project with key: $PROJECT_KEY" -ForegroundColor Yellow
    $continue = Read-Host "Continue anyway? (y/N)"
    if ($continue -ne 'y' -and $continue -ne 'Y') {
        exit 1
    }
}

# Step 3: Get Board and Create Sprint
Write-Host "`n🏃 Step 3: Setting up sprint '$SPRINT_NAME'..." -ForegroundColor Cyan
$script:BOARD_ID = Get-BoardId
$script:SPRINT_ID = $null
if ($script:BOARD_ID) {
    $script:SPRINT_ID = Get-OrCreateSprint -BoardId $script:BOARD_ID
}

# Show summary
Show-StorySummary

Write-Host "🎯 Target: $JIRA_BASE_URL" -ForegroundColor Yellow
Write-Host "📁 Project: $PROJECT_NAME ($PROJECT_KEY)" -ForegroundColor Yellow
Write-Host "🏃 Sprint: $SPRINT_NAME" -ForegroundColor Yellow
Write-Host "📝 Stories to create: $($userStories.Count)" -ForegroundColor Yellow
Write-Host ""

$confirm = Read-Host "Do you want to push these stories to Jira? (y/N)"
if ($confirm -ne 'y' -and $confirm -ne 'Y') {
    Write-Host "❌ Cancelled by user" -ForegroundColor Red
    exit 0
}

Write-Host "`n🚀 Creating user stories...`n" -ForegroundColor Cyan

$createdIssues = @()
$failedIssues = @()

foreach ($story in $userStories) {
    $issueKey = Create-JiraIssue -Summary $story.Summary -Description $story.Description -Epic $story.Epic
    if ($issueKey) {
        $createdIssues += $issueKey

        # Add to sprint if we have one
        if ($script:SPRINT_ID) {
            $added = Add-IssueToSprint -SprintId $script:SPRINT_ID -IssueKey $issueKey
            if ($added) {
                Write-Host "   ↳ Added to sprint '$SPRINT_NAME'" -ForegroundColor DarkGray
            }
        }
    }
    else {
        $failedIssues += $story.Summary
    }
    Start-Sleep -Milliseconds 300  # Rate limiting
}

Write-Host "`n" -NoNewline
Write-Host ("=" * 60) -ForegroundColor Cyan
Write-Host "📊 RESULTS" -ForegroundColor Cyan
Write-Host ("=" * 60) -ForegroundColor Cyan
Write-Host "✅ Created: $($createdIssues.Count)/$($userStories.Count) issues" -ForegroundColor Green

if ($createdIssues.Count -gt 0) {
    Write-Host "🔗 Issues: $($createdIssues -join ', ')" -ForegroundColor Gray
}

if ($failedIssues.Count -gt 0) {
    Write-Host "`n❌ Failed ($($failedIssues.Count)):" -ForegroundColor Red
    foreach ($failed in $failedIssues) {
        Write-Host "   • $failed" -ForegroundColor DarkRed
    }
}

Write-Host "`n🌐 View your board: $JIRA_BASE_URL/jira/software/projects/$PROJECT_KEY/boards" -ForegroundColor Cyan
Write-Host "✨ Done!" -ForegroundColor Green

