export interface FileAttachment {
  filename: string;
  text: string;
  size: number;
  type: string;
  isImage?: boolean;
  imageData?: string; // base64 encoded image data (for images)
  fileData?: string; // base64 encoded file data (for documents - raw binary)
  mimeType?: string; // MIME type (e.g., 'image/jpeg', 'application/pdf')
  // RAG (Retrieval Augmented Generation) fields
  useRag?: boolean; // Whether this file should use RAG (large file)
  ragIndexed?: boolean; // Whether this file has been indexed for RAG
  ragDocId?: string; // The RAG document ID if indexed
  // Encryption fields
  isEncrypted?: boolean; // Whether the file is encrypted at rest
  encryptionAlgorithm?: string; // Encryption algorithm used (e.g., 'AES-256-GCM')
}

export interface TokenUsage {
  prompt_tokens: number;   // Input/context tokens
  completion_tokens: number; // Output/generated tokens
  total_tokens: number;    // Total tokens used
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
  attachments?: FileAttachment[];
  displayContent?: string; // Content to display in UI (without file content)
  thinking?: string; // AI's reasoning/thinking process (for assistant messages)
  isStreaming?: boolean; // Whether the message is currently being streamed
  tokenUsage?: TokenUsage; // Token usage statistics (for assistant messages)
  toolUsages?: ToolUsage[]; // Tool usage in agentic mode
  isAgentic?: boolean; // Whether this message was generated in agentic mode
}

export interface Conversation {
  id: string;
  title: string;
  messages: Message[];
  createdAt: number;
  updatedAt: number;
  isTemporary?: boolean; // If true, conversation won't be saved to backend
  isPendingSave?: boolean; // If true, conversation is new and shouldn't show in sidebar until first AI response
}

// RAG Juridique — LightRAG + Neo4j + Milvus app types
export type RagQueryMode = 'hybrid' | 'local' | 'global' | 'naive';

export interface RagJuridiqueMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
  isStreaming?: boolean;
  queryMode?: RagQueryMode;
  thinking?: string;
  statusSteps?: string[];
  keywords?: Record<string, string[]> | null;
}

export interface RagJuridiqueStatus {
  neo4j_connected: boolean;
  ollama_available: boolean;
  llm_binding: string;
  llm_model: string;
  embedding_model: string;
  files_count: number;
  preprocessing_status: string;
}

export interface RagJuridiqueFile {
  id: string;
  name: string;
  size: number;
  type: string;
  uploaded_at: string;
  status: 'uploaded' | 'processed';
}

export interface RagPreprocessingStatus {
  status: 'idle' | 'processing' | 'complete' | 'error';
  progress: number;
  message: string;
  files_processed: number;
  total_files: number;
  logs: string[];
}

// Global app view type — extended to include RAG Juridique views
export type AppView = 'chat' | 'fileManager' | 'miniVerseEditor' | 'ragJuridique' | 'ragJuridiqueAdmin';


export interface Settings {
  apiKey: string;
  baseUrl: string;
  model: string;
  theme?: 'light' | 'dark';
  language?: 'en' | 'fr'; // Interface language: English or French
  webSearch?: boolean;
  temperature?: number;
  agenticMode?: boolean; // Use Google ADK agentic mode with tool usage
  enableReasoning?: boolean; // Enable/disable reasoning/thinking capabilities
}

// System-wide admin settings for vision models
// Vision uses separate Ollama instance on 172.21.29.2:11434 (HTTP, no auth)
export interface VisionSettings {
  vision_base_url: string;   // Ollama server URL for vision (e.g., http://172.21.29.2:11434)
  vision_api_key: string;    // API key for vision Ollama server
  vision_model: string;      // Vision model for chat image processing (default: qwen3-vl:32b)
  pdf_image_model: string;   // Model for PDF image descriptions during RAG (default: qwen3-vl:4b)
}

// Global LLM settings (LLMVerse - fixed model, only temperature configurable)
export interface GlobalLLMSettings {
  model: string;               // Fixed LLMVerse model (Qwen3.5-35B-A3B-Q4_K_M.gguf)
  llmverse_base_url: string;   // LLMVerse server URL
  temperature: number;
  vision_model?: string;       // Ollama vision model for images
}

// Embedding configuration settings (admin configurable)
export interface EmbeddingSettings {
  embedding_base_url: string;  // Ollama server URL for embeddings (e.g., http://172.21.29.2:11434)
  embedding_model: string;     // Embedding model name (e.g., qwen3-embedding:0.6b)
  embedding_dimension: number; // Embedding dimension (e.g., 4096)
}

export interface ToolUsage {
  name: string;
  input?: Record<string, unknown>;
  result?: unknown;
  status: 'pending' | 'running' | 'complete';
}

export interface Model {
  name: string;
  size?: string;
  modified_at?: string;
  details?: {
    parameter_size?: string;
    family?: string;
    format?: string;
  };
}

export interface ModelCategory {
  name: string;
  description: string;
  icon: string;
  useCases: string[];
}

export interface StreamChunk {
  content: string;
  done: boolean;
}

// Mini Verse Types
export interface MiniVerse {
  id: string;
  name: string;
  description?: string;
  domain: string;
  system_prompt?: string;
  is_draft?: boolean; // If true, Mini Verse is being created in wizard and shouldn't show in sidebar
  icon: string;
  color: string;
  created_at?: string;
  updated_at?: string;
  document_count?: number;
  chunk_count?: number;
  documents?: MiniVerseDocument[];
  urls?: MiniVerseURL[];
  stats?: MiniVerseStats;
  // Feature flags based on domain
  enable_web_search?: boolean;
  enable_agentic?: boolean;
  // Sharing
  is_shared?: boolean;
  is_owner?: boolean;  // true if current user owns this Mini Verse
  owner_username?: string;  // username of owner (for shared Mini Verses)
  is_favorited?: boolean;  // true if current user has favorited this shared Mini Verse
}

export interface MiniVerseDocument {
  id: number;
  doc_id: string;
  filename: string;
  file_size: number;
  content_length: number;
  chunk_count: number;
  has_images: boolean;
  image_descriptions?: string;
  created_at: string;
}

export interface MiniVerseURL {
  id: number;
  url: string;
  title?: string;
  content_length: number;
  chunk_count: number;
  last_fetched?: string;
  status: 'pending' | 'indexed' | 'error';
  error_message?: string;
  created_at: string;
}

export interface MiniVerseStats {
  document_count: number;
  chunk_count: number;
  documents: string[];
}

export interface MiniVerseConversation {
  id: string;
  mini_verse_id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  messages?: MiniVerseMessage[];
  isPendingSave?: boolean; // If true, conversation is new and shouldn't show in sidebar until first AI response
}

export interface MiniVerseMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
  display_content?: string;
  thinking?: string;
  enhanced_prompt?: string;
  isStreaming?: boolean;
  tokenUsage?: TokenUsage;
}

// Domain presets for Mini Verse creation
export interface MiniVerseDomainCapabilities {
  documents: boolean;
  urls: boolean;
  webSearch: boolean;
  agentic: boolean;
}

export interface MiniVerseDomainHints {
  contentLabel: string;
  contentDescription: string;
  featureExplanation?: string;
}

export interface MiniVerseDomainPreset {
  domain: string;
  name: string;
  description: string;
  icon: string;
  color: string;
  system_prompt: string;
  capabilities: MiniVerseDomainCapabilities;
  hints: MiniVerseDomainHints;
}

export const MINIVERSE_DOMAIN_PRESETS: MiniVerseDomainPreset[] = [
  {
    domain: 'document_qa',
    name: 'QA Documents',
    description: 'Téléchargez des documents (PDF, rapports, manuels) et discutez avec eux',
    icon: '📄',
    color: '#6366f1',
    system_prompt: 'Vous êtes un assistant documentaire intelligent. Répondez aux questions en vous basant sur les documents fournis. Fournissez des réponses précises et détaillées avec des références à des sections spécifiques lorsque cela est possible. Si l\'information ne se trouve pas dans les documents, indiquez-le clairement.',
    capabilities: { documents: true, urls: false, webSearch: false, agentic: false },
    hints: { contentLabel: 'Documents', contentDescription: 'Téléchargez des PDF, documents Word ou fichiers texte pour construire votre base de connaissances.' }
  },
  {
    domain: 'url_qa',
    name: 'QA URL',
    description: 'Ajoutez des URLs pour extraire et indexer leur contenu pour une session de Q&R',
    icon: '🔗',
    color: '#10b981',
    system_prompt: 'Vous êtes un assistant de contenu web. Répondez aux questions en vous basant sur le contenu extrait des URLs fournies. Fournissez des informations précises et citez l\'URL source lorsque cela est pertinent. Si l\'information ne se trouve pas dans le contenu indexé, indiquez-le clairement.',
    capabilities: { documents: false, urls: true, webSearch: false, agentic: false },
    hints: { contentLabel: 'URLs', contentDescription: 'Ajoutez des URLs web pour extraire et indexer leur contenu.' }
  },
  {
    domain: 'custom',
    name: 'Personnalisé',
    description: 'Contrôle total : activez/désactivez le RAG, la recherche web, le mode agentique',
    icon: '⚡',
    color: '#8b5cf6',
    system_prompt: '',
    capabilities: { documents: true, urls: true, webSearch: true, agentic: true },
    hints: { contentLabel: 'Contenu', contentDescription: 'Ajoutez des documents, des URLs ou configurez des fonctionnalités avancées.' }
  }
];

// GPU/VM Status types
export interface RunningModel {
  name: string;
  size_gb: number;
  vram_gb: number;
}

// nvidia-smi process info
export interface GPUProcess {
  gpu: number;           // GPU ID (0, 1, etc.)
  gi_id: string;         // GPU Instance ID (N/A or number)
  ci_id: string;         // Compute Instance ID (N/A or number)
  pid: number;           // Process ID
  type: string;          // G=Graphics, C=Compute, M=Mixed
  process_name: string;  // Full path to process
  gpu_memory_mb: number; // GPU memory usage in MiB
}

export interface VMStatus {
  name: string;
  url: string;
  online: boolean;
  version: string | null;
  running_models: RunningModel[];
  total_vram_gb: number;
  available_models: string[];
  error?: string;
  raw_gpu_output?: string;
  gpu_processes?: GPUProcess[];
  gpu_processes_error?: string | null;
  // Real-time metrics from nvidia-smi
  memory_used_mb?: number;
  memory_total_mb?: number;
  gpu_util_percent?: number;
}

export interface GPUStatusResponse {
  success: boolean;
  vms: VMStatus[];
  timestamp: string;
}
