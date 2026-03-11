import React from 'react';
import { Zap } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';

// Extract a friendly display name from model name
// e.g., "Qwen3.5-35B-A3B-Q4_K_M.gguf" → "Qwen3.5-35B-A3B"
const getDisplayName = (modelName: string): string => {
  if (!modelName) return modelName;

  // Handle names like "Qwen3.5-35B-A3B-Q4_K_M.gguf" - show base model name
  if (modelName.includes('-Q')) {
    return modelName.split('-Q')[0];
  }

  return modelName;
};

// ModelSelector now just displays the fixed LLMVerse model
// Model selection is no longer available since we use a fixed model
export const ModelSelector: React.FC = () => {
  const { settings } = useChat();
  const displayName = getDisplayName(settings.model || 'Qwen3.5-35B-A3B-Q4_K_M.gguf');

  return (
    <div className="model-selector">
      <div
        className="model-selector-trigger model-selector-fixed"
        title={`Current model: ${settings.model || 'Qwen3.5-35B-A3B-Q4_K_M.gguf'} (ChatABT Intelligence)`}
      >
        <span className="model-selector-icon">
          <Zap size={14} />
        </span>
        <span className="model-selector-name">{displayName}</span>
        <span className="model-selector-badge">ChatABT</span>
      </div>
    </div>
  );
};

