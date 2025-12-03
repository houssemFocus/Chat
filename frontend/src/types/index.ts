export interface FileAttachment {
  filename: string;
  text: string;
  size: number;
  type: string;
  isImage?: boolean;
  imageData?: string; // base64 encoded image data (for images)
  fileData?: string; // base64 encoded file data (for documents - raw binary)
  mimeType?: string; // MIME type (e.g., 'image/jpeg', 'application/pdf')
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
  webSearch?: boolean;
  temperature?: number;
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

