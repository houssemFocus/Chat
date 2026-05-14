import React, { useState, useEffect } from 'react';
import { X, RefreshCw, Sun, Moon, LogOut, Users, Globe, Zap, AlertTriangle, Sparkles, CheckCircle2, Database, Shield } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { useAuth } from '../contexts/AuthContext';
import { useNotification } from '../contexts/NotificationContext';
import { GlobalLLMSettings, EmbeddingSettings } from '../types';
import { UserManagement } from './UserManagement';
import ADConfig from './ADConfig';
import { translations, Language } from '../i18n';

interface SettingsProps {
  isOpen: boolean;
  onClose: () => void;
}

export const Settings: React.FC<SettingsProps> = ({ isOpen, onClose }) => {
  const { settings, updateSettings } = useChat();
  const { user, isAdmin, logout } = useAuth();
  const { confirm, success: showSuccess, error: showError } = useNotification();
  const [localSettings, setLocalSettings] = useState(settings);
  const [activeTab, setActiveTab] = useState<'general' | 'users' | 'ad'>('general');

  // Global LLM settings (Ollama - fixed model, only temperature configurable)
  const [globalLLMSettings, setGlobalLLMSettings] = useState<GlobalLLMSettings>({
    model: 'qwen3.5:35b',
    temperature: 0.7,
    frequency_penalty: 0.1,
    presence_penalty: 0.1,
    max_tokens: 4096
  });
  const [loadingLLM, setLoadingLLM] = useState(false);
  const [savingLLM, setSavingLLM] = useState(false);

  // Embedding settings (admin only) - uses Ollama on 172.21.29.2:11434
  const [embeddingSettings, setEmbeddingSettings] = useState<EmbeddingSettings>({
    embedding_base_url: 'http://172.21.29.2:11434',
    embedding_model: 'qwen3-embedding:8b',
    embedding_dimension: 4096
  });
  const [loadingEmbedding, setLoadingEmbedding] = useState(false);
  const [savingEmbedding, setSavingEmbedding] = useState(false);



  // Get translations based on current localSettings (so it updates when user changes language in settings)
  const language: Language = localSettings.language || 'en';
  const t = translations[language];

  useEffect(() => {
    setLocalSettings(settings);
  }, [settings]);



  useEffect(() => {
    if (isOpen) {
      fetchGlobalLLMSettings(); // Fetch for all users
      if (isAdmin) {
        fetchEmbeddingSettings();
      }
    }
  }, [isOpen, isAdmin]);



  const fetchGlobalLLMSettings = async () => {
    setLoadingLLM(true);
    try {
      const response = await fetch('/api/settings/llm', {
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      if (response.ok) {
        const data = await response.json();
        setGlobalLLMSettings({
          model: data.model || 'qwen3.5:35b',
          temperature: data.temperature ?? 0.7,
          frequency_penalty: data.frequency_penalty ?? 0.1,
          presence_penalty: data.presence_penalty ?? 0.1,
          max_tokens: data.max_tokens ?? 4096,
          vision_model: data.vision_model
        });
        // Also update local settings to reflect global config
        updateSettings({
          model: data.model || 'qwen3.5:35b',
          temperature: data.temperature ?? 0.7,
          frequency_penalty: data.frequency_penalty ?? 0.1,
          presence_penalty: data.presence_penalty ?? 0.1,
          max_tokens: data.max_tokens ?? 4096
        });
      }
    } catch (err) {
      console.error('Error fetching global LLM settings:', err);
    } finally {
      setLoadingLLM(false);
    }
  };

  const saveGlobalLLMSettings = async () => {
    // Show confirmation popup for admin
    const confirmed = await confirm({
      title: t.globalSettingsWarningTitle || 'Global Settings Change',
      message: t.globalSettingsWarningMessage || 'This change will affect ALL users of the application. Are you sure you want to proceed?',
      confirmText: t.confirmChanges || 'Confirm Changes',
      cancelText: t.cancel,
      variant: 'warning',
    });

    if (!confirmed) return;

    setSavingLLM(true);
    try {
      const response = await fetch('/api/settings/llm', {
        method: 'PUT',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ 
          temperature: globalLLMSettings.temperature,
          frequency_penalty: globalLLMSettings.frequency_penalty,
          presence_penalty: globalLLMSettings.presence_penalty,
          max_tokens: globalLLMSettings.max_tokens
        }),
      });
      if (response.ok) {
        showSuccess(t.llmSettingsSaved || 'LLM settings saved successfully');
        // Update local settings to reflect the new global config
        updateSettings({
          model: globalLLMSettings.model,
          temperature: globalLLMSettings.temperature,
          frequency_penalty: globalLLMSettings.frequency_penalty,
          presence_penalty: globalLLMSettings.presence_penalty,
          max_tokens: globalLLMSettings.max_tokens
        });
      } else {
        showError('Failed to save LLM settings');
      }
    } catch (err) {
      console.error('Error saving LLM settings:', err);
      showError('Failed to save LLM settings');
    } finally {
      setSavingLLM(false);
    }
  };

  const fetchEmbeddingSettings = async () => {
    setLoadingEmbedding(true);
    try {
      const response = await fetch('/api/settings/embedding', {
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      if (response.ok) {
        const data = await response.json();
        setEmbeddingSettings({
          embedding_base_url: data.embedding_base_url || 'http://172.21.29.2:11434',
          embedding_model: data.embedding_model || 'qwen3-embedding:8b',
          embedding_dimension: parseInt(data.embedding_dimension) || 4096
        });
      }
    } catch (err) {
      console.error('Error fetching embedding settings:', err);
    } finally {
      setLoadingEmbedding(false);
    }
  };

  const saveEmbeddingSettings = async () => {
    // Show confirmation popup for admin
    const confirmed = await confirm({
      title: t.globalSettingsWarningTitle || 'Global Settings Change',
      message: t.globalSettingsWarningMessage || 'This change will affect ALL users of the application. Are you sure you want to proceed?',
      confirmText: t.confirmChanges || 'Confirm Changes',
      cancelText: t.cancel,
      variant: 'warning',
    });

    if (!confirmed) return;

    setSavingEmbedding(true);
    try {
      const response = await fetch('/api/settings/embedding', {
        method: 'PUT',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(embeddingSettings),
      });
      if (response.ok) {
        showSuccess('Embedding settings saved successfully. All services will use new settings.');
      } else {
        showError('Failed to save embedding settings');
      }
    } catch (err) {
      console.error('Error saving embedding settings:', err);
      showError('Failed to save embedding settings');
    } finally {
      setSavingEmbedding(false);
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

  const handleSave = async () => {
    // Show confirmation popup before saving local settings
    const confirmed = await confirm({
      title: t.confirmSaveSettingsTitle || 'Save Settings',
      message: t.confirmSaveSettingsMessage || 'Are you sure you want to save these changes?',
      confirmText: t.saveSettings,
      cancelText: t.cancel,
      variant: 'info',
    });

    if (!confirmed) return;

    updateSettings(localSettings);
    showSuccess(t.settingsSavedSuccess || 'Settings saved successfully');
    onClose();
  };

  // Model selection is no longer needed - Ollama uses fixed model

  if (!isOpen) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content settings-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-header-content">
            <div className="modal-icon">
              <Zap size={24} />
            </div>
            <div>
              <h2>{t.settings}</h2>
              <p className="modal-subtitle">
                {user?.display_name || user?.username} {isAdmin && '(Admin)'}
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
              className={`settings-tab ${activeTab === 'users' ? 'active' : ''}`}
              onClick={() => setActiveTab('users')}
            >
              <Users size={16} />
              {t.users}
            </button>
            <button
              className={`settings-tab ${activeTab === 'ad' ? 'active' : ''}`}
              onClick={() => setActiveTab('ad')}
            >
              <Shield size={16} />
              {t.adConfiguration}
            </button>
          </div>
        )}

        <div className="modal-body">
          {activeTab === 'users' && isAdmin ? (
            <UserManagement />
          ) : activeTab === 'ad' && isAdmin ? (
            <ADConfig />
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


              {/* Admin-only LLM Configuration Section */}
              {isAdmin && (
                <>
                  {/* Global LLM Settings Warning Banner */}
                  <div className="settings-section global-settings-banner">
                    <div className="global-settings-header">
                      <div className="global-settings-icon">
                        <AlertTriangle size={20} />
                      </div>
                      <div className="global-settings-text">
                        <h3>{t.globalLLMSettings || 'Global LLM Settings'}</h3>
                        <p>{t.globalLLMSettingsDesc || 'These settings apply to ALL users of the application'}</p>
                      </div>
                    </div>
                  </div>

                  {/* Embedding Settings Section (Admin Only) */}
                  <div className="settings-section">
                    <div className="section-header">
                      <Database size={18} />
                      <h3>{t.embeddingSettings || 'Embedding Settings'}</h3>
                    </div>
                    <div className="form-group">
                      <label>{t.embeddingBaseUrl || 'Embedding Server URL'}</label>
                      <input
                        type="text"
                        className="form-input"
                        value={embeddingSettings.embedding_base_url}
                        onChange={(e) => setEmbeddingSettings({ ...embeddingSettings, embedding_base_url: e.target.value })}
                        placeholder="http://172.21.29.2:11434"
                        disabled={loadingEmbedding}
                      />
                      <p className="form-hint">
                        {t.embeddingBaseUrlHint || 'URL of the Ollama server for embeddings (e.g., http://172.21.29.2:11434)'}
                      </p>
                    </div>
                    <div className="form-group">
                      <label>{t.embeddingModel || 'Embedding Model'}</label>
                      <input
                        type="text"
                        className="form-input"
                        value={embeddingSettings.embedding_model}
                        onChange={(e) => setEmbeddingSettings({ ...embeddingSettings, embedding_model: e.target.value })}
                        placeholder="qwen3-embedding:8b"
                        disabled={loadingEmbedding}
                      />
                      <p className="form-hint">
                        {t.embeddingModelHint || 'Name of the embedding model to use (e.g., qwen3-embedding:8b)'}
                      </p>
                    </div>
                    <div className="form-group">
                      <label>{t.embeddingDimension || 'Embedding Dimension'}</label>
                      <input
                        type="number"
                        className="form-input"
                        value={embeddingSettings.embedding_dimension}
                        onChange={(e) => setEmbeddingSettings({ ...embeddingSettings, embedding_dimension: parseInt(e.target.value) || 4096 })}
                        placeholder="1024"
                        disabled={loadingEmbedding}
                        min={1}
                      />
                      <p className="form-hint">
                        {t.embeddingDimensionHint || 'Dimension of the embedding vectors (must match the model, e.g., 1024)'}
                      </p>
                    </div>
                    <button
                      type="button"
                      className="button button-primary"
                      onClick={saveEmbeddingSettings}
                      disabled={savingEmbedding || loadingEmbedding}
                      style={{ marginTop: '8px' }}
                    >
                      {savingEmbedding ? <RefreshCw size={16} className="spinning" /> : <CheckCircle2 size={16} />}
                      {t.saveEmbeddingSettings || 'Save Embedding Settings'}
                    </button>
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
                          className={`temperature-button ${globalLLMSettings.temperature === 0.1 ? 'active' : ''}`}
                          onClick={() => setGlobalLLMSettings({ ...globalLLMSettings, temperature: 0.1 })}
                          title={t.precise}
                        >
                          <span className="temp-value">0.1</span>
                          <span className="temp-label">{t.precise}</span>
                        </button>
                        <button
                          type="button"
                          className={`temperature-button ${globalLLMSettings.temperature === 0.3 ? 'active' : ''}`}
                          onClick={() => setGlobalLLMSettings({ ...globalLLMSettings, temperature: 0.3 })}
                          title={t.focused}
                        >
                          <span className="temp-value">0.3</span>
                          <span className="temp-label">{t.focused}</span>
                        </button>
                        <button
                          type="button"
                          className={`temperature-button ${globalLLMSettings.temperature === 0.5 ? 'active' : ''}`}
                          onClick={() => setGlobalLLMSettings({ ...globalLLMSettings, temperature: 0.5 })}
                          title={t.balanced}
                        >
                          <span className="temp-value">0.5</span>
                          <span className="temp-label">{t.balanced}</span>
                        </button>
                        <button
                          type="button"
                          className={`temperature-button ${globalLLMSettings.temperature === 0.7 ? 'active' : ''}`}
                          onClick={() => setGlobalLLMSettings({ ...globalLLMSettings, temperature: 0.7 })}
                          title={t.creative}
                        >
                          <span className="temp-value">0.7</span>
                          <span className="temp-label">{t.creative}</span>
                        </button>
                        <button
                          type="button"
                          className={`temperature-button ${globalLLMSettings.temperature === 0.9 ? 'active' : ''}`}
                          onClick={() => setGlobalLLMSettings({ ...globalLLMSettings, temperature: 0.9 })}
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

                  {/* Penalty Settings Section (Discourage Loops) */}
                  <div className="settings-section">
                    <div className="section-header">
                      <Zap size={18} />
                      <h3>{t.repetitionPenalties || 'Repetition Penalties'}</h3>
                    </div>
                    <div className="form-group">
                      <label>{t.frequencyPenalty || 'Frequency Penalty'} ({globalLLMSettings.frequency_penalty})</label>
                      <input
                        type="range"
                        className="form-range"
                        min="0"
                        max="2"
                        step="0.1"
                        value={globalLLMSettings.frequency_penalty ?? 0.1}
                        onChange={(e) => setGlobalLLMSettings({ ...globalLLMSettings, frequency_penalty: parseFloat(e.target.value) })}
                      />
                      <p className="form-hint">
                        {t.frequencyPenaltyHint || 'Prevents the model from repeating words. Higher values (e.g., 0.5+) strongly discourage repeating the same phrases.'}
                      </p>
                    </div>
                    <div className="form-group">
                      <label>{t.presencePenalty || 'Presence Penalty'} ({globalLLMSettings.presence_penalty})</label>
                      <input
                        type="range"
                        className="form-range"
                        min="0"
                        max="2"
                        step="0.1"
                        value={globalLLMSettings.presence_penalty ?? 0.1}
                        onChange={(e) => setGlobalLLMSettings({ ...globalLLMSettings, presence_penalty: parseFloat(e.target.value) })}
                      />
                      <p className="form-hint">
                        {t.presencePenaltyHint || 'Encourages the model to introduce new topics. Helps break out of logical loops.'}
                      </p>
                    </div>
                  </div>

                  {/* Context Length / Max Tokens Section */}
                  <div className="settings-section">
                    <div className="section-header">
                      <Database size={18} />
                      <h3>{t.contextLength || 'Context & Response Length'}</h3>
                    </div>
                    <div className="form-group">
                      <label>{t.maxTokens || 'Max Response Tokens'} ({globalLLMSettings.max_tokens})</label>
                      <input
                        type="range"
                        className="form-range"
                        min="1024"
                        max="32768"
                        step="1024"
                        value={globalLLMSettings.max_tokens ?? 4096}
                        onChange={(e) => setGlobalLLMSettings({ ...globalLLMSettings, max_tokens: parseInt(e.target.value) })}
                      />
                      <p className="form-hint">
                        {t.maxTokensHint || 'Maximum tokens for AI response. Total context (including history) is up to 32k tokens.'}
                      </p>
                    </div>
                  </div>

                  {/* Save LLM Settings Button (only temperature is configurable) */}
                  <div className="settings-section">
                    <button
                      type="button"
                      className="button button-primary"
                      onClick={saveGlobalLLMSettings}
                      disabled={savingLLM || loadingLLM}
                      style={{ width: '100%' }}
                    >
                      {savingLLM ? <RefreshCw size={16} className="spinning" /> : <AlertTriangle size={16} />}
                      {savingLLM ? (t.savingLLMSettings || 'Saving...') : (t.saveLLMSettings || 'Save LLM Settings')}
                    </button>
                    <p className="form-hint" style={{ textAlign: 'center', color: 'var(--warning-text, #f59e0b)', marginTop: '8px' }}>
                      {t.affectsAllUsers || '⚠️ Changes affect all users'}
                    </p>
                  </div>


                </>
              )}
              {/* End of Admin-only LLM Configuration Section */}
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
    </div >
  );
};

