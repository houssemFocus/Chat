import React, { useState, useEffect } from 'react';
import { RefreshCw, Check, Plus, Minus, Sparkles } from 'lucide-react';
import { Model } from '../types';
import { getModelInfo } from '../utils/modelInfo';
import { useAuth } from '../contexts/AuthContext';

interface ModelComparisonSelectorProps {
  selectedModels: string[];
  onModelsChange: (models: string[]) => void;
  disabled?: boolean;
  maxModels?: number;
  minModels?: number;
}

export const ModelComparisonSelector: React.FC<ModelComparisonSelectorProps> = ({
  selectedModels,
  onModelsChange,
  disabled = false,
  maxModels = 4,
  minModels = 2,
}) => {
  const { authToken } = useAuth();
  const [models, setModels] = useState<Model[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchModels();
  }, [authToken]);

  const fetchModels = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch('/api/models', {
        credentials: 'include',
        headers: {
          'Authorization': `Bearer ${authToken}`,
        },
      });
      if (response.ok) {
        const data = await response.json();
        // Filter out embedding models
        const chatModels = (data.models || []).filter(
          (m: Model) => !m.name.toLowerCase().includes('embed')
        );
        setModels(chatModels);
      } else {
        setError('Failed to fetch models');
      }
    } catch (err) {
      setError('Error loading models');
      console.error('Error fetching models:', err);
    } finally {
      setLoading(false);
    }
  };

  const toggleModel = (modelName: string) => {
    if (disabled) return;

    if (selectedModels.includes(modelName)) {
      // Remove model (but keep minimum)
      if (selectedModels.length > minModels) {
        onModelsChange(selectedModels.filter(m => m !== modelName));
      }
    } else {
      // Add model (up to max)
      if (selectedModels.length < maxModels) {
        onModelsChange([...selectedModels, modelName]);
      }
    }
  };

  const isSelected = (modelName: string) => selectedModels.includes(modelName);
  const canAddMore = selectedModels.length < maxModels;
  const canRemove = selectedModels.length > minModels;

  return (
    <div className="model-comparison-selector">
      <div className="selector-header">
        <div className="selector-title">
          <Sparkles size={18} />
          <h3>Select Models to Compare</h3>
        </div>
        <div className="selector-info">
          <span className="selected-count">
            {selectedModels.length} of {maxModels} selected
          </span>
          <button
            className="refresh-btn"
            onClick={fetchModels}
            disabled={loading || disabled}
            title="Refresh models"
          >
            <RefreshCw size={14} className={loading ? 'spinning' : ''} />
          </button>
        </div>
      </div>

      {error && <div className="selector-error">{error}</div>}

      <div className="selector-hint">
        Select {minModels}-{maxModels} models to compare their responses side by side
      </div>

      <div className="models-grid">
        {loading && models.length === 0 ? (
          <div className="loading-state">
            <RefreshCw size={20} className="spinning" />
            <span>Loading models...</span>
          </div>
        ) : models.length === 0 ? (
          <div className="empty-state">No models available</div>
        ) : (
          models.map((model) => {
            const selected = isSelected(model.name);
            const modelInfo = getModelInfo(model.name);
            const canToggle = selected ? canRemove : canAddMore;

            return (
              <button
                key={model.name}
                className={`model-card ${selected ? 'selected' : ''} ${!canToggle && !selected ? 'disabled' : ''}`}
                onClick={() => toggleModel(model.name)}
                disabled={disabled || (!canToggle && !selected)}
                title={selected ? 'Click to remove' : canAddMore ? 'Click to add' : 'Maximum models selected'}
              >
                <div className="model-card-icon">{modelInfo.icon}</div>
                <div className="model-card-info">
                  <span className="model-card-name">{model.name.split(':')[0]}</span>
                  {modelInfo.size && <span className="model-card-size">{modelInfo.size}</span>}
                </div>
                <div className="model-card-action">
                  {selected ? (
                    <div className="selected-indicator">
                      <Check size={16} />
                    </div>
                  ) : canAddMore ? (
                    <Plus size={16} className="add-icon" />
                  ) : (
                    <Minus size={16} className="disabled-icon" />
                  )}
                </div>
              </button>
            );
          })
        )}
      </div>

      {selectedModels.length > 0 && (
        <div className="selected-models-preview">
          <span className="preview-label">Comparing:</span>
          <div className="preview-models">
            {selectedModels.map((modelName, index) => {
              const modelInfo = getModelInfo(modelName);
              return (
                <span key={modelName} className="preview-model">
                  {modelInfo.icon} {modelName.split(':')[0]}
                  {index < selectedModels.length - 1 && ' vs '}
                </span>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};

