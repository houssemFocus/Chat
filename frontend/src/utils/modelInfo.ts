import { Model } from '../types';

export interface ModelInfo {
  category: string;
  description: string;
  icon: string;
  badge?: string;
  size?: string; // Model size in billions (e.g., "7B", "13B")
  useCases: string[];
  capabilities?: string[];
}

// Extract parameter size from model name (simple version for display)
const extractModelSize = (modelName: string): string | undefined => {
  const name = modelName.toLowerCase();

  // Handle special format like "qwen3:30b-a3b" - extract the first size
  const specialMatch = name.match(/:(\d+\.?\d*)(b|m)/i);
  if (specialMatch) {
    const size = parseFloat(specialMatch[1]);
    const unit = specialMatch[2].toUpperCase();
    return `${size}${unit}`;
  }

  // Standard format like "model:7b" or "model-7b"
  const match = modelName.match(/(\d+\.?\d*)(b|m)/i);
  if (match) {
    const size = parseFloat(match[1]);
    const unit = match[2].toUpperCase();
    return `${size}${unit}`;
  }
  return undefined;
};

// Special constant for auto-select mode
export const AUTO_SELECT_MODEL = 'auto';

// Model categorization and information
export const getModelInfo = (modelName: string): ModelInfo => {
  const name = modelName.toLowerCase();
  const size = extractModelSize(modelName);

  // Auto-Select Model (special case)
  if (name === 'auto' || name === 'autoselect' || name === 'auto-select') {
    return {
      category: 'Smart Selection',
      description: 'Automatically selects the optimal model based on your prompt',
      icon: '✨',
      badge: 'Auto',
      size: undefined,
      useCases: ['Optimal model for each task', 'Coding tasks → coding models', 'Reasoning → reasoning models', 'Images → vision models'],
      capabilities: ['Prompt analysis', 'Task detection', 'Intelligent routing', 'Automatic optimization']
    };
  }

  // Reasoning Models
  if (name.includes('deepseek-r1') || name.includes('gpt-oss') || name.includes('thinking') || name.includes('k2-thinking')) {
    return {
      category: 'Reasoning',
      description: 'Advanced reasoning models for complex problem-solving',
      icon: '🧠',
      badge: 'Thinking',
      size,
      useCases: ['Complex math', 'Logic puzzles', 'Code debugging', 'Multi-step reasoning'],
      capabilities: ['Chain-of-thought', 'Step-by-step analysis', 'Problem decomposition']
    };
  }

  // Vision/Multimodal Models
  if (name.includes('vision') ||
    name.includes('llava') ||
    name.includes('minicpm-v') ||
    name.includes('qwen3-vl') ||
    name.includes('gemma2:12b') ||
    name.includes('gemma2:27b') ||
    name.includes('gemma-12b') ||
    name.includes('gemma-27b') ||
    name.includes('gemma3:4b') ||
    name.includes('gemma3-4b') ||
    name.includes('gemma3:12b') ||
    name.includes('gemma3:27b') ||
    name.includes('gemma3-12b') ||
    name.includes('gemma3-27b')) {
    return {
      category: 'Multimodal',
      description: 'Models that understand both text and images',
      icon: '👁️',
      badge: 'Vision',
      size,
      useCases: ['Image analysis', 'Visual Q&A', 'OCR', 'Chart interpretation', 'Document understanding'],
      capabilities: ['Image understanding', 'Visual reasoning', 'Text extraction', 'Multimodal processing']
    };
  }

  // Embedding Models
  if (name.includes('embed') || name.includes('embedding')) {
    return {
      category: 'Embedding',
      description: 'Convert text to vector representations for search and similarity',
      icon: '🔢',
      badge: 'Embedding',
      size,
      useCases: ['Semantic search', 'Document similarity', 'Clustering', 'RAG systems'],
      capabilities: ['Text vectorization', 'Similarity matching', 'Dense retrieval']
    };
  }

  // Code-Specialized Models
  if (name.includes('coder') || name.includes('code') || name.includes('deepseek-v')) {
    return {
      category: 'Coding',
      description: 'Specialized for code generation and programming tasks',
      icon: '💻',
      badge: 'Code',
      size,
      useCases: ['Code generation', 'Bug fixing', 'Code review', 'Documentation'],
      capabilities: ['Multi-language support', 'Code completion', 'Refactoring']
    };
  }

  // Large Context Models
  if (name.includes('llama3.1') || name.includes('qwen') || name.includes('gemini')) {
    return {
      category: 'Long Context',
      description: 'Handle large documents and extended conversations',
      icon: '📚',
      badge: 'Long Context',
      size,
      useCases: ['Document analysis', 'Long conversations', 'Book summarization', 'Research'],
      capabilities: ['128K+ tokens', 'Document understanding', 'Context retention']
    };
  }

  // Fast/Lightweight Models
  if (name.includes('flash') || name.includes('lite') || name.includes('gemma3') || name.match(/\d+b/) && parseInt(name.match(/(\d+)b/)?.[1] || '0') <= 3) {
    return {
      category: 'Fast & Efficient',
      description: 'Lightweight models optimized for speed and efficiency',
      icon: '⚡',
      badge: 'Fast',
      size,
      useCases: ['Quick responses', 'Edge devices', 'High throughput', 'Cost-effective'],
      capabilities: ['Low latency', 'Small footprint', 'Energy efficient']
    };
  }

  // Function Calling / Tool Use Models
  if (name.includes('command') || name.includes('firefunction') || name.includes('tool')) {
    return {
      category: 'Agentic',
      description: 'Models with function calling and tool use capabilities',
      icon: '🛠️',
      badge: 'Tools',
      size,
      useCases: ['API integration', 'Workflow automation', 'Data retrieval', 'Agent systems'],
      capabilities: ['Function calling', 'Structured output', 'Tool integration']
    };
  }

  // General Purpose / Chat Models
  return {
    category: 'General Purpose',
    description: 'Versatile models for general chat and text generation',
    icon: '💬',
    badge: 'Chat',
    size,
    useCases: ['General chat', 'Content writing', 'Q&A', 'Creative writing'],
    capabilities: ['Conversational AI', 'Text generation', 'General knowledge']
  };
};

// Extract parameter size from model name
export const getParameterSize = (modelName: string): string | null => {
  const match = modelName.match(/(\d+\.?\d*)(b|m)/i);
  if (match) {
    const size = parseFloat(match[1]);
    const unit = match[2].toLowerCase();
    if (unit === 'b') {
      return size >= 100 ? `${size}B (Large)` : size >= 10 ? `${size}B (Medium)` : `${size}B (Small)`;
    } else {
      return `${size}M (Tiny)`;
    }
  }
  return null;
};

// Group models by category
export const groupModelsByCategory = (models: Model[]): Map<string, Model[]> => {
  const grouped = new Map<string, Model[]>();

  models.forEach(model => {
    const info = getModelInfo(model.name);
    const category = info.category;

    if (!grouped.has(category)) {
      grouped.set(category, []);
    }
    grouped.get(category)!.push(model);
  });

  return grouped;
};

// Sort categories by priority
export const categoryOrder = [
  'Reasoning',
  'Multimodal',
  'Coding',
  'Agentic',
  'Long Context',
  'Fast & Efficient',
  'Embedding',
  'General Purpose'
];

// Check if a model supports multimodal inputs (text + images)
export const isMultimodalModel = (modelName: string): boolean => {
  const name = modelName.toLowerCase();

  // Check if model is in the Multimodal category
  return name.includes('vision') ||
    name.includes('llava') ||
    name.includes('minicpm-v') ||
    name.includes('qwen3-vl') ||
    name.includes('gemma2:12b') ||
    name.includes('gemma2:27b') ||
    name.includes('gemma-12b') ||
    name.includes('gemma-27b') ||
    name.includes('gemma3:4b') ||
    name.includes('gemma3-4b') ||
    name.includes('gemma3:12b') ||
    name.includes('gemma3:27b') ||
    name.includes('gemma3-12b') ||
    name.includes('gemma3-27b');
};

// Get a default multimodal model from available models
export const getDefaultMultimodalModel = (models: Model[]): string | null => {
  // Priority order for multimodal models
  // qwen3-vl:32b is the preferred vision model for chat image processing
  const preferredModels = [
    'qwen3-vl:32b',
    'qwen3-vl:8b',
    'qwen3-vl',
    'gemma3:4b',
    'llava',
    'minicpm-v',
    'gemma3:12b',
    'gemma3:27b',
    'gemma2:12b',
    'gemma2:27b',
    'vision'
  ];

  // First, try to find a preferred model
  for (const preferred of preferredModels) {
    const found = models.find(m => m.name.toLowerCase().includes(preferred));
    if (found) return found.name;
  }

  // If no preferred model found, return any multimodal model
  const multimodalModel = models.find(m => isMultimodalModel(m.name));
  return multimodalModel ? multimodalModel.name : null;
};

