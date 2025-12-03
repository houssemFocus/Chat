import React, { useState, useEffect, useRef } from 'react';
import { ChevronDown, Check, RefreshCw } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { Model } from '../types';
import { getModelInfo, isMultimodalModel } from '../utils/modelInfo';

export const ModelSelector: React.FC = () => {
  const { settings, updateSettings } = useChat();
  const [isOpen, setIsOpen] = useState(false);
  const [models, setModels] = useState<Model[]>([]);
  const [loading, setLoading] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Fetch models on mount
  useEffect(() => {
    fetchModels();
  }, []);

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
      const response = await fetch('/api/models', { credentials: 'include' });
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

  const currentModelInfo = getModelInfo(settings.model);
  const displayName = settings.model.split(':')[0] || settings.model;

  return (
    <div className="model-selector" ref={dropdownRef}>
      <button 
        className="model-selector-trigger"
        onClick={() => setIsOpen(!isOpen)}
        title={`Current model: ${settings.model}`}
      >
        <span className="model-selector-icon">{currentModelInfo.icon}</span>
        <span className="model-selector-name">{displayName}</span>
        <ChevronDown size={16} className={`model-selector-chevron ${isOpen ? 'open' : ''}`} />
      </button>

      {isOpen && (
        <div className="model-selector-dropdown">
          <div className="model-selector-header">
            <span>Select model</span>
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
                const supportsVision = isMultimodalModel(model.name);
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

