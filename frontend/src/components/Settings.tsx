import React, { useState, useEffect } from 'react';
import { X, RefreshCw, Sparkles, CheckCircle2, Search, Sun, Moon, Eye, LogOut, Key, Users, Globe, Server, Zap } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { useAuth } from '../contexts/AuthContext';
import { useNotification } from '../contexts/NotificationContext';
import { Model } from '../types';
import { getModelInfo, groupModelsByCategory, isMultimodalModel, AUTO_SELECT_MODEL } from '../utils/modelInfo';
import { TokenManagement } from './TokenManagement';
import { UserManagement } from './UserManagement';
import { translations, Language } from '../i18n';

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
  const [activeTab, setActiveTab] = useState<'general' | 'tokens' | 'users'>('general');

  // Get translations based on current localSettings (so it updates when user changes language in settings)
  const language: Language = localSettings.language || 'en';
  const t = translations[language];

  useEffect(() => {
    setLocalSettings(settings);
  }, [settings]);

  useEffect(() => {
    if (isOpen) {
      fetchModels();
    }
  }, [isOpen]);

  // Refetch models when backend changes
  useEffect(() => {
    if (isOpen) {
      fetchModels();
    }
  }, [localSettings.inferenceBackend]);

  const fetchModels = async () => {
    setLoadingModels(true);
    setError(null);
    try {
      // Choose endpoint based on backend setting
      const endpoint = localSettings.inferenceBackend === 'vllm' ? '/api/vllm/models' : '/api/models';
      const response = await fetch(endpoint, { credentials: 'include' });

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
      title: t.confirmLogout,
      message: t.logoutMessage,
      confirmText: t.logout,
      cancelText: t.cancel,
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
              <h2>{t.settings}</h2>
              <p className="modal-subtitle">
                {user?.username} {isAdmin && '(Admin)'}
              </p>
            </div>
          </div>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <button className="button button-secondary" onClick={handleLogout} style={{ padding: '8px 16px' }}>
              <LogOut size={16} />
              {t.logout}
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
              {t.general}
            </button>
            <button
              className={`settings-tab ${activeTab === 'tokens' ? 'active' : ''}`}
              onClick={() => setActiveTab('tokens')}
            >
              <Key size={16} />
              {t.registrationTokens}
            </button>
            <button
              className={`settings-tab ${activeTab === 'users' ? 'active' : ''}`}
              onClick={() => setActiveTab('users')}
            >
              <Users size={16} />
              {t.users}
            </button>
          </div>
        )}

        <div className="modal-body">
          {activeTab === 'tokens' && isAdmin ? (
            <TokenManagement />
          ) : activeTab === 'users' && isAdmin ? (
            <UserManagement />
          ) : (
            <>
          {/* Theme Section */}
          <div className="settings-section">
            <div className="section-header">
              {localSettings.theme === 'light' ? <Sun size={18} /> : <Moon size={18} />}
              <h3>{t.appearance}</h3>
            </div>
            <div className="form-group">
              <label>{t.theme}</label>
              <div className="theme-toggle-container">
                <button
                  type="button"
                  className={`theme-toggle-button ${localSettings.theme === 'dark' ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, theme: 'dark' })}
                  title={t.dark}
                >
                  <Moon size={16} />
                  <span>{t.dark}</span>
                </button>
                <button
                  type="button"
                  className={`theme-toggle-button ${localSettings.theme === 'light' ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, theme: 'light' })}
                  title={t.light}
                >
                  <Sun size={16} />
                  <span>{t.light}</span>
                </button>
              </div>
              <p className="form-hint">
                {t.chooseColorScheme}
              </p>
            </div>
          </div>

          {/* Language Section */}
          <div className="settings-section">
            <div className="section-header">
              <Globe size={18} />
              <h3>{t.language}</h3>
            </div>
            <div className="form-group">
              <label>{t.interfaceLanguage}</label>
              <div className="theme-toggle-container">
                <button
                  type="button"
                  className={`theme-toggle-button ${localSettings.language === 'en' ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, language: 'en' })}
                  title="English"
                >
                  <span>🇬🇧</span>
                  <span>English</span>
                </button>
                <button
                  type="button"
                  className={`theme-toggle-button ${localSettings.language === 'fr' ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, language: 'fr' })}
                  title="Français"
                >
                  <span>🇫🇷</span>
                  <span>Français</span>
                </button>
              </div>
              <p className="form-hint">
                {t.chooseLanguage}
              </p>
            </div>
          </div>

          {/* Inference Backend Section */}
          <div className="settings-section">
            <div className="section-header">
              <Server size={18} />
              <h3>{t.inferenceBackend || 'Inference Backend'}</h3>
            </div>
            <div className="form-group">
              <label>{t.selectBackend || 'Select Backend'}</label>
              <div className="theme-toggle-container">
                <button
                  type="button"
                  className={`theme-toggle-button ${(localSettings.inferenceBackend || 'ollama') === 'ollama' ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, inferenceBackend: 'ollama' })}
                  title="Ollama - Local LLM server"
                >
                  <Server size={16} />
                  <span>Ollama</span>
                </button>
                <button
                  type="button"
                  className={`theme-toggle-button ${localSettings.inferenceBackend === 'vllm' ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, inferenceBackend: 'vllm' })}
                  title="vLLM - High-performance inference"
                >
                  <Zap size={16} />
                  <span>vLLM</span>
                </button>
              </div>
              <p className="form-hint">
                {t.backendHint || 'Ollama for local models, vLLM for high-performance inference with quantized models'}
              </p>
            </div>

            {/* vLLM Settings - Only show when vLLM is selected */}
            {localSettings.inferenceBackend === 'vllm' && (
              <>
                <div className="form-group">
                  <label>{t.vllmServerUrl || 'vLLM Server URL'}</label>
                  <input
                    type="text"
                    className="form-input"
                    value={localSettings.vllmBaseUrl || 'http://localhost:8000/v1'}
                    onChange={(e) => setLocalSettings({ ...localSettings, vllmBaseUrl: e.target.value })}
                    placeholder="http://localhost:8000/v1"
                  />
                </div>
                <div className="form-group">
                  <label>{t.vllmModel || 'vLLM Model'}</label>
                  <input
                    type="text"
                    className="form-input"
                    value={localSettings.vllmModel || 'Qwen/Qwen3-32B-AWQ'}
                    onChange={(e) => setLocalSettings({ ...localSettings, vllmModel: e.target.value })}
                    placeholder="Qwen/Qwen3-32B-AWQ"
                  />
                  <p className="form-hint">
                    {t.vllmModelHint || 'Model name as loaded in vLLM server (e.g., Qwen/Qwen3-32B-AWQ)'}
                  </p>
                </div>
              </>
            )}
          </div>

          {/* Temperature Section */}
          <div className="settings-section">
            <div className="section-header">
              <Sparkles size={18} />
              <h3>{t.responseCreativity}</h3>
            </div>
            <div className="form-group">
              <label>{t.temperature}</label>
              <div className="temperature-options">
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.1 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.1 })}
                  title={t.precise}
                >
                  <span className="temp-value">0.1</span>
                  <span className="temp-label">{t.precise}</span>
                </button>
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.3 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.3 })}
                  title={t.focused}
                >
                  <span className="temp-value">0.3</span>
                  <span className="temp-label">{t.focused}</span>
                </button>
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.5 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.5 })}
                  title={t.balanced}
                >
                  <span className="temp-value">0.5</span>
                  <span className="temp-label">{t.balanced}</span>
                </button>
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.7 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.7 })}
                  title={t.creative}
                >
                  <span className="temp-value">0.7</span>
                  <span className="temp-label">{t.creative}</span>
                </button>
                <button
                  type="button"
                  className={`temperature-button ${(localSettings.temperature ?? 0.3) === 0.9 ? 'active' : ''}`}
                  onClick={() => setLocalSettings({ ...localSettings, temperature: 0.9 })}
                  title={t.inventive}
                >
                  <span className="temp-value">0.9</span>
                  <span className="temp-label">{t.inventive}</span>
                </button>
              </div>
              <p className="form-hint">
                {t.temperatureHint}
              </p>
            </div>
          </div>

          {/* Model Selection Section */}
          <div className="settings-section">
            <div className="section-header">
              <Sparkles size={18} />
              <h3>{t.modelSelection}</h3>
              <button
                className="refresh-models-button-header"
                onClick={fetchModels}
                disabled={loadingModels}
                title={t.refresh}
              >
                <RefreshCw size={16} className={loadingModels ? 'spinning' : ''} />
                {t.refresh}
              </button>
            </div>

            {/* Search Bar */}
            <div className="model-search-container">
              <Search size={16} className="search-icon" />
              <input
                type="text"
                className="model-search-input"
                placeholder={t.searchModels}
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
                  ? `${models.length} ${t.modelsAvailable}`
                  : `${t.showingModels} ${filteredModels.length} / ${models.length}`
                }
              </div>
            )}

            {/* Model List */}
            <div className="model-list-container">
              {/* Auto-Select Option - Only available when agentic mode is OFF */}
              {!localSettings.agenticMode && (
                <>
                  <div className="model-list">
                    <button
                      className={`model-option auto-select-option ${localSettings.model === AUTO_SELECT_MODEL ? 'selected' : ''}`}
                      onClick={() => handleModelSelect(AUTO_SELECT_MODEL)}
                      title="Automatically selects the optimal model based on your prompt (not available in Agentic mode)"
                    >
                      <div className="model-option-content">
                        <span className="model-option-icon auto-icon"><Sparkles size={16} /></span>
                        <div className="model-option-text">
                          <span className="model-option-name">Auto-Select Model</span>
                          <span className="model-option-description">Optimal model chosen for each prompt</span>
                        </div>
                        <div className="model-option-badges">
                          <span className="model-option-badge auto-badge">Smart</span>
                        </div>
                      </div>
                      {localSettings.model === AUTO_SELECT_MODEL && (
                        <CheckCircle2 size={16} className="selected-icon" />
                      )}
                    </button>
                  </div>

                  <div className="model-list-divider" />
                </>
              )}

              {loadingModels ? (
                <div className="loading-models">
                  <RefreshCw size={20} className="spinning" />
                  <p>{t.loadingModels}</p>
                </div>
              ) : filteredModels.length === 0 ? (
                <div className="no-models">
                  <p>{searchQuery ? `${t.noModelsMatching} "${searchQuery}"` : t.noModelsAvailable}</p>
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
                        title={`${modelInfo.description}${supportsMultimodal ? ' • ' + t.vision : ''}`}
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
                              <span className="model-option-badge multimodal-badge" title={t.vision}>
                                <Eye size={12} /> {t.vision}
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
              {t.cancel}
            </button>
            <button className="button button-primary" onClick={handleSave}>
              <CheckCircle2 size={16} />
              {t.saveSettings}
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

