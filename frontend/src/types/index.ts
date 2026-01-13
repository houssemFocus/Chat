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
}

export interface Settings {
  apiKey: string;
  baseUrl: string;
  model: string;
  theme?: 'light' | 'dark';
  language?: 'en' | 'fr'; // Interface language: English or French
  webSearch?: boolean;
  temperature?: number;
  agenticMode?: boolean; // Use Google ADK agentic mode with tool usage
  inferenceBackend?: 'ollama' | 'vllm'; // Inference backend: Ollama (default) or vLLM
  vllmBaseUrl?: string; // vLLM server URL (default: http://localhost:8000/v1)
  vllmModel?: string; // vLLM model name (default: Qwen/Qwen3-32B-AWQ)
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
}

// Domain presets for Mini Verse creation
export interface MiniVerseDomainPreset {
  domain: string;
  name: string;
  description: string;
  icon: string;
  color: string;
  system_prompt: string;
}

// ═══════════════════════════════════════════════════════════════════════════════
// MODEL COMPARISON TYPES
// ═══════════════════════════════════════════════════════════════════════════════

export interface ModelComparisonMetrics {
  total_time: number;         // Total response time in seconds
  time_to_first_token: number; // Time to first token in seconds
  token_count: number;         // Number of tokens generated
  tokens_per_second: number;   // Tokens per second
  response_length: number;     // Character length of response
}

export interface ModelComparisonResult {
  model: string;              // Model name
  content: string;            // Full response content
  status: 'pending' | 'streaming' | 'complete' | 'error';
  metrics?: ModelComparisonMetrics;
  error?: string;
  startTime?: number;
  endTime?: number;
}

export interface ModelComparisonState {
  prompt: string;
  models: string[];
  results: Record<string, ModelComparisonResult>;
  isRunning: boolean;
  startedAt?: number;
  completedAt?: number;
}

export interface ModelComparisonStreamEvent {
  model: string;
  type: 'start' | 'content' | 'complete' | 'error' | 'done';
  content?: string;
  metrics?: ModelComparisonMetrics;
  error?: string;
  timestamp: number;
  models?: string[];
}

export interface SavedComparison {
  id: string;
  prompt: string;
  models: string[];
  results: ModelComparisonResult[];
  createdAt: number;
}

export const MINIVERSE_DOMAIN_PRESETS: MiniVerseDomainPreset[] = [
  {
    domain: 'document_qa',
    name: 'Document QA',
    description: 'Upload documents (PDFs, regulations, manuals) and chat with them',
    icon: '📄',
    color: '#6366f1',
    system_prompt: 'You are an intelligent document assistant. Answer questions based on the uploaded documents. Provide accurate, detailed responses with references to specific sections when possible. If information is not found in the documents, clearly state that.'
  },
  {
    domain: 'url_qa',
    name: 'URL QA',
    description: 'Add URLs to fetch and index their content for Q&A',
    icon: '🔗',
    color: '#10b981',
    system_prompt: 'You are a web content assistant. Answer questions based on the content fetched from the provided URLs. Provide accurate information and cite the source URL when relevant. If information is not found in the indexed content, clearly state that.'
  },
  {
    domain: 'custom',
    name: 'Custom',
    description: 'Full control: enable/disable RAG, web search, agentic mode',
    icon: '⚡',
    color: '#8b5cf6',
    system_prompt: ''
  }
];
