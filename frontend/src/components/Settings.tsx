import React, { useState, useEffect } from 'react';
import { X, RefreshCw, Sparkles, CheckCircle2, Search, Sun, Moon, Eye, LogOut, Key } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { useAuth } from '../contexts/AuthContext';
import { useNotification } from '../contexts/NotificationContext';
import { Model } from '../types';
import { getModelInfo, groupModelsByCategory, isMultimodalModel } from '../utils/modelInfo';
import { TokenManagement } from './TokenManagement';

interface SettingsProps {
  isOpen: boolean;
  onClose: () => void;
}

export const Settings: React.FC<SettingsProps> = ({ isOpen, onClose }) => {
  const { settings, updateSettings } = useChat();
  const { user, isAdmin, logout } = useAuth();
  const { confirm } = useNotification();
  const [localSettings, setLocalSettings] = useState(settings);
  const [models, setModels] = useState<Model[]>([]);
  const [loadingModels, setLoadingModels] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeTab, setActiveTab] = useState<'general' | 'tokens'>('general');

  useEffect(() => {
    setLocalSettings(settings);
  }, [settings]);

  useEffect(() => {
    if (isOpen) {
      fetchModels();
    }
  }, [isOpen]);

  const fetchModels = async () => {
    setLoadingModels(true);
    setError(null);
    try {
      const response = await fetch('/api/models', { credentials: 'include' });

      if (!response.ok) {
        throw new Error('Failed to fetch models');
      }

      const data = await response.json();
      setModels(data.models || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load models');
      console.error('Error fetching models:', err);
    } finally {
      setLoadingModels(false);
    }
  };

  const handleLogout = async () => {
    const confirmed = await confirm({
      title: 'Logout',
      message: 'Are you sure you want to logout?',
      confirmText: 'Logout',
      cancelText: 'Cancel',
      variant: 'warning',
    });

    if (confirmed) {
      await logout();
      onClose();
    }
  };

  const handleSave = () => {
    updateSettings(localSettings);
    onClose();
  };

  const handleModelSelect = (modelName: string) => {
    setLocalSettings({ ...localSettings, model: modelName });
  };

  // Filter models based on search query
  const filteredModels = models.filter(model =>
    model.name && model.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  // Group filtered models by category
  groupModelsByCategory(filteredModels);

  if (!isOpen) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content settings-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-header-content">
            <div className="modal-icon">
              <Sparkles size={24} />
            </div>
            <div>
              <h2>Settings</h2>
              <p className="modal-subtitle">
                {user?.username} {isAdmin && '(Admin)'}
              </p>
            </div>
          </div>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <button className="button button-secondary" onClick={handleLogout} style={{ padding: '8px 16px' }}>
              <LogOut size={16} />
              Logout
            </button>
            <button className="close-button" onClick={onClose}>
              <X size={20} />
            </button>
          </div>
        </div>

        {isAdmin && (
          <div className="settings-tabs">
            <button
              className={`settings-tab ${activeTab === 'general' ? 'active' : ''}`}
              onClick={() => setActiveTab('general')}
            >
              <Sparkles size={16} />
              General
            </button>
            <button
              className={`settings-tab ${activeTab === 'tokens' ? 'active' : ''}`}
              onClick={() => setActiveTab('tokens')}
            >
              <Key size={16} />
              Registration Tokens
            </button>
          </div>
        )}

        <div className="modal-body">
          {activeTab === 'tokens' && isAdmin ? (
            <TokenManagement />
          ) : (
            <>
          {/* Theme Section */}
          <div className="settings-section">
            <div className="section-header">
              {localSettings.theme === 'light' ? <Sun size={18} /> : <Moon size={18} />}
              <h3>Appearance</h3>
            </div>
            <div className="form-group">
              <label>Theme</label>
              <div className="theme-toggle-container">
                <button
                  type="button"
                  className={`theme-toggle-button ${localSettings.theme === 'dark' ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, theme: 'dark' })}
                  title="Dark theme"
                >
                  <Moon size={16} />
                  <span>Dark</span>
                </button>
                <button
                  type="button"
                  className={`theme-toggle-button ${localSettings.theme === 'light' ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, theme: 'light' })}
                  title="Light theme"
                >
                  <Sun size={16} />
                  <span>Light</span>
                </button>
              </div>
              <p className="form-hint">
                Choose your preferred color scheme
              </p>
            </div>
          </div>

          {/* Temperature Section */}
          <div className="settings-section">
            <div className="section-header">
              <Sparkles size={18} />
              <h3>Response Creativity</h3>
            </div>
            <div className="form-group">
              <label>Temperature</label>
              <div className="temperature-options">
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.1 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.1 })}
                  title="Most deterministic and focused responses"
                >
                  <span className="temp-value">0.1</span>
                  <span className="temp-label">Precise</span>
                </button>
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.3 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.3 })}
                  title="Focused and accurate responses"
                >
                  <span className="temp-value">0.3</span>
                  <span className="temp-label">Focused</span>
                </button>
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.5 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.5 })}
                  title="Balanced between accuracy and creativity"
                >
                  <span className="temp-value">0.5</span>
                  <span className="temp-label">Balanced</span>
                </button>
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.7 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.7 })}
                  title="Creative and varied responses"
                >
                  <span className="temp-value">0.7</span>
                  <span className="temp-label">Creative</span>
                </button>
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.9 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.9 })}
                  title="Most creative and diverse responses"
                >
                  <span className="temp-value">0.9</span>
                  <span className="temp-label">Inventive</span>
                </button>
              </div>
              <p className="form-hint">
                Lower values make responses more focused and deterministic, higher values increase creativity and randomness
              </p>
            </div>
          </div>

          {/* Model Selection Section */}
          <div className="settings-section">
            <div className="section-header">
              <Sparkles size={18} />
              <h3>Model Selection</h3>
              <button
                className="refresh-models-button-header"
                onClick={fetchModels}
                disabled={loadingModels}
                title="Refresh available models"
              >
                <RefreshCw size={16} className={loadingModels ? 'spinning' : ''} />
                Refresh
              </button>
            </div>

            {/* Search Bar */}
            <div className="model-search-container">
              <Search size={16} className="search-icon" />
              <input
                type="text"
                className="model-search-input"
                placeholder="Search models..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>

            {/* Status Messages */}
            {error && (
              <div className="form-error">
                {error}
              </div>
            )}
            {!error && models.length > 0 && filteredModels.length > 0 && (
              <div className="form-hint">
                {filteredModels.length === models.length
                  ? `${models.length} model${models.length !== 1 ? 's' : ''} available`
                  : `Showing ${filteredModels.length} of ${models.length} models`
                }
              </div>
            )}

            {/* Model List */}
            <div className="model-list-container">
              {loadingModels ? (
                <div className="loading-models">
                  <RefreshCw size={20} className="spinning" />
                  <p>Loading models...</p>
                </div>
              ) : filteredModels.length === 0 ? (
                <div className="no-models">
                  <p>{searchQuery ? `No models matching "${searchQuery}"` : 'No models available'}</p>
                </div>
              ) : (
                <div className="model-list">
                  {filteredModels.map((model) => {
                    const isSelected = localSettings.model === model.name;
                    const modelInfo = getModelInfo(model.name);
                    const supportsMultimodal = isMultimodalModel(model.name);

                    return (
                      <button
                        key={model.name}
                        className={`model-option ${isSelected ? 'selected' : ''}`}
                        onClick={() => handleModelSelect(model.name)}
                        title={`${modelInfo.description}${supportsMultimodal ? ' • Supports images' : ''}`}
                      >
                        <div className="model-option-content">
                          <span className="model-option-icon">{modelInfo.icon}</span>
                          <div className="model-option-text">
                            <span className="model-option-name">{model.name}</span>
                            {modelInfo.size && <span className="model-option-size">{modelInfo.size}</span>}
                          </div>
                          <div className="model-option-badges">
                            <span className="model-option-badge">{modelInfo.badge}</span>
                            {supportsMultimodal && (
                              <span className="model-option-badge multimodal-badge" title="Supports images">
                                <Eye size={12} /> Vision
                              </span>
                            )}
                          </div>
                        </div>
                        {isSelected && (
                          <CheckCircle2 size={16} className="selected-icon" />
                        )}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
          </>
          )}
        </div>

        {activeTab === 'general' && (
          <div className="modal-footer">
            <button className="button button-secondary" onClick={onClose}>
              Cancel
            </button>
            <button className="button button-primary" onClick={handleSave}>
              <CheckCircle2 size={16} />
              Save Settings
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

