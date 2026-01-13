import React, { useState, useEffect, useRef } from 'react';
import { ChevronDown, Check, RefreshCw, Sparkles, Server } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { Model } from '../types';
import { getModelInfo, isMultimodalModel, AUTO_SELECT_MODEL } from '../utils/modelInfo';

export const ModelSelector: React.FC = () => {
  const { settings, updateSettings } = useChat();
  const [isOpen, setIsOpen] = useState(false);
  const [models, setModels] = useState<Model[]>([]);
  const [loading, setLoading] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Fetch models on mount and when backend changes
  useEffect(() => {
    fetchModels();
  }, [settings.inferenceBackend]);

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const fetchModels = async () => {
    setLoading(true);
    try {
      // Choose endpoint based on backend setting
      const endpoint = settings.inferenceBackend === 'vllm' ? '/api/vllm/models' : '/api/models';
      const response = await fetch(endpoint, { credentials: 'include' });
      if (response.ok) {
        const data = await response.json();
        setModels(data.models || []);
      }
    } catch (error) {
      console.error('Error fetching models:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleSelectModel = (modelName: string) => {
    updateSettings({ model: modelName });
    setIsOpen(false);
  };

  const isVllm = settings.inferenceBackend === 'vllm';
  const currentModelInfo = getModelInfo(settings.model);
  const isAutoSelect = settings.model === AUTO_SELECT_MODEL;
  const displayName = isAutoSelect ? 'Auto' : (settings.model.split(':')[0] || settings.model);

  return (
    <div className="model-selector" ref={dropdownRef}>
      <button
        className="model-selector-trigger"
        onClick={() => setIsOpen(!isOpen)}
        title={isAutoSelect ? 'Auto-select: Optimal model chosen for each prompt' : `Current model: ${settings.model} (${isVllm ? 'vLLM' : 'Ollama'})`}
      >
        <span className="model-selector-icon">
          {isVllm ? <Server size={14} /> : (isAutoSelect ? <Sparkles size={14} /> : currentModelInfo.icon)}
        </span>
        <span className="model-selector-name">{displayName}</span>
        <ChevronDown size={16} className={`model-selector-chevron ${isOpen ? 'open' : ''}`} />
      </button>

      {isOpen && (
        <div className="model-selector-dropdown">
          <div className="model-selector-header">
            <span>{isVllm ? 'vLLM Models' : 'Select model'}</span>
            <button
              className="model-selector-refresh"
              onClick={fetchModels}
              disabled={loading}
              title="Refresh models"
            >
              <RefreshCw size={14} className={loading ? 'spinning' : ''} />
            </button>
          </div>

          <div className="model-selector-list">
            {/* Auto-Select Option - Only available in regular chat mode with Ollama, not agentic or vLLM */}
            {!settings.agenticMode && !isVllm && (
              <>
                <button
                  className={`model-selector-item auto-select-item ${settings.model === AUTO_SELECT_MODEL ? 'selected' : ''}`}
                  onClick={() => handleSelectModel(AUTO_SELECT_MODEL)}
                >
                  <span className="model-item-icon auto-icon"><Sparkles size={14} /></span>
                  <div className="model-item-info">
                    <span className="model-item-name">Auto-Select</span>
                    <span className="model-item-description">Best model for your task</span>
                  </div>
                  <span className="model-item-badge auto-badge">Smart</span>
                  {settings.model === AUTO_SELECT_MODEL && <Check size={16} className="model-item-check" />}
                </button>

                <div className="model-selector-divider" />
              </>
            )}

            {loading && models.length === 0 ? (
              <div className="model-selector-loading">
                <RefreshCw size={16} className="spinning" />
                <span>Loading models...</span>
              </div>
            ) : models.length === 0 ? (
              <div className="model-selector-empty">No models available</div>
            ) : (
              models.map((model) => {
                const isSelected = settings.model === model.name;
                const modelInfo = getModelInfo(model.name);
                // For vLLM, use supports_vision from API; for Ollama, use local check
                const supportsVision = isVllm
                  ? (model as any).supports_vision
                  : isMultimodalModel(model.name);
                const shortName = model.name.split(':')[0] || model.name;

                return (
                  <button
                    key={model.name}
                    className={`model-selector-item ${isSelected ? 'selected' : ''}`}
                    onClick={() => handleSelectModel(model.name)}
                  >
                    <span className="model-item-icon">{modelInfo.icon}</span>
                    <div className="model-item-info">
                      <span className="model-item-name">{shortName}</span>
                      {modelInfo.size && <span className="model-item-size">{modelInfo.size}</span>}
                    </div>
                    {supportsVision && <span className="model-item-badge">Vision</span>}
                    {isSelected && <Check size={16} className="model-item-check" />}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
};

