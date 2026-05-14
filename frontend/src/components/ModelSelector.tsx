import React from 'react';
import { Zap } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';

// Extract a friendly display name from model name
// e.g., "Qwen3-32B-Q4_K_M" → "Qwen3-32B"
const getDisplayName = (modelName: string): string => {
  if (!modelName) return modelName;

  // Handle names like "Qwen3-32B-Q4_K_M" - show base model name
  if (modelName.includes('-Q')) {
    return modelName.split('-Q')[0];
  }

  return modelName;
};

// ModelSelector now just displays the fixed Ollama model
// Model selection is no longer available since we use a fixed model
export const ModelSelector: React.FC = () => {
  const { settings } = useChat();
  const displayName = getDisplayName(settings.model || 'Qwen3-32B-Q4_K_M');

  return (
    <div className="model-selector">
      <div
        className="model-selector-trigger model-selector-fixed"
        title={`Current model: ${settings.model || 'Qwen3-32B-Q4_K_M'} (ChatFocus Intelligence)`}
      >
        <span className="model-selector-icon">
          <Zap size={14} />
        </span>
        <span className="model-selector-name">{displayName}</span>
        <span className="model-selector-badge">ChatFocus</span>
      </div>
    </div>
  );
};

