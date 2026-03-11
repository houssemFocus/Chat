import React, { useState, useEffect, useCallback } from 'react';
import { X, RefreshCw, Sun, Moon, LogOut, Users, Globe, Server, Zap, AlertTriangle, Sparkles, CheckCircle2, Database, Cpu, AlertCircle } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { useAuth } from '../contexts/AuthContext';
import { useNotification } from '../contexts/NotificationContext';
import { GlobalLLMSettings, EmbeddingSettings, VMStatus, GPUStatusResponse } from '../types';
import { UserManagement } from './UserManagement';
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
  const [activeTab, setActiveTab] = useState<'general' | 'users'>('general');

  // Global LLM settings (LLMVerse - fixed model, only temperature configurable)
  const [globalLLMSettings, setGlobalLLMSettings] = useState<GlobalLLMSettings>({
    model: 'Qwen3.5-35B-A3B-Q4_K_M.gguf',
    llmverse_base_url: 'http://172.21.29.3:8000',
    temperature: 0.3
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

  // GPU Status (admin only)
  const [gpuVms, setGpuVms] = useState<VMStatus[]>([]);
  const [loadingGpu, setLoadingGpu] = useState(false);
  const [gpuError, setGpuError] = useState<string | null>(null);
  const [gpuLastUpdate, setGpuLastUpdate] = useState<string | null>(null);

  // Get translations based on current localSettings (so it updates when user changes language in settings)
  const language: Language = localSettings.language || 'en';
  const t = translations[language];

  useEffect(() => {
    setLocalSettings(settings);
  }, [settings]);

  // GPU Status fetch function (admin only)
  const fetchGPUStatus = useCallback(async () => {
    if (!isAdmin) return;
    setLoadingGpu(true);
    setGpuError(null);
    try {
      const response = await fetch('/api/gpu-status', {
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      if (response.ok) {
        const data: GPUStatusResponse = await response.json();
        setGpuVms(data.vms);
        setGpuLastUpdate(new Date(data.timestamp).toLocaleTimeString());
      } else {
        setGpuError('Failed to fetch GPU status');
      }
    } catch (err) {
      setGpuError('Connection error');
    } finally {
      setLoadingGpu(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    if (isOpen) {
      fetchGlobalLLMSettings(); // Fetch for all users
      if (isAdmin) {
        fetchEmbeddingSettings();
        fetchGPUStatus();
      }
    }
  }, [isOpen, isAdmin]);

  // Auto-refresh GPU status every 10 seconds when settings are open (admin only)
  useEffect(() => {
    if (isOpen && isAdmin) {
      const interval = setInterval(fetchGPUStatus, 10000);
      return () => clearInterval(interval);
    }
  }, [isOpen, isAdmin, fetchGPUStatus]);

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
          model: data.model || 'Qwen3.5-35B-A3B-Q4_K_M.gguf',
          llmverse_base_url: data.llmverse_base_url || 'http://172.21.29.3:8000',
          temperature: data.temperature ?? 0.3,
          vision_model: data.vision_model
        });
        // Also update local settings to reflect global config
        updateSettings({
          model: data.model || 'Qwen3.5-35B-A3B-Q4_K_M.gguf',
          temperature: data.temperature ?? 0.3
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
        body: JSON.stringify({ temperature: globalLLMSettings.temperature }),
      });
      if (response.ok) {
        showSuccess(t.llmSettingsSaved || 'LLM settings saved successfully');
        // Update local settings to reflect the new global config
        updateSettings({
          model: globalLLMSettings.model,
          temperature: globalLLMSettings.temperature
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

  // Model selection is no longer needed - LLMVerse uses fixed model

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
              className={`settings-tab ${activeTab === 'users' ? 'active' : ''}`}
              onClick={() => setActiveTab('users')}
            >
              <Users size={16} />
              {t.users}
            </button>
          </div>
        )}

        <div className="modal-body">
          {activeTab === 'users' && isAdmin ? (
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

                  {/* GPU Status Section (Admin Only) */}
                  <div className="settings-section">
                    <div className="section-header">
                      <Cpu size={18} />
                      <h3>{t.gpuStatus || 'GPU Status'}</h3>
                      <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '8px' }}>
                        {gpuLastUpdate && (
                          <span className="form-hint" style={{ margin: 0, fontSize: '11px' }}>
                            Updated: {gpuLastUpdate}
                          </span>
                        )}
                        <button
                          type="button"
                          onClick={fetchGPUStatus}
                          disabled={loadingGpu}
                          className="button button-secondary"
                          style={{ padding: '4px 8px', fontSize: '12px' }}
                        >
                          <RefreshCw size={14} className={loadingGpu ? 'spinning' : ''} />
                        </button>
                      </div>
                    </div>

                    {gpuError && (
                      <div className="form-group" style={{ padding: '12px', backgroundColor: 'var(--error-bg, #fef2f2)', borderRadius: '8px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <AlertCircle size={16} style={{ color: 'var(--error-text, #dc2626)' }} />
                        <span style={{ color: 'var(--error-text, #dc2626)' }}>{gpuError}</span>
                      </div>
                    )}

                    <div className="gpu-status-list" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                      {gpuVms.map((vm, index) => (
                        <div
                          key={index}
                          className="gpu-vm-card"
                          style={{
                            border: '1px solid var(--border-color, #e5e7eb)',
                            borderRadius: '8px',
                            padding: '12px',
                            backgroundColor: 'var(--card-bg, #f9fafb)'
                          }}
                        >
                          {/* VM Header */}
                          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                              <Server size={16} style={{ color: 'var(--text-secondary, #6b7280)' }} />
                              <span style={{ fontWeight: 500, color: 'var(--text-primary, #111827)' }}>{vm.name}</span>
                            </div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                              {vm.online ? (
                                <span style={{ display: 'flex', alignItems: 'center', gap: '4px', color: 'var(--success-text, #16a34a)', fontSize: '12px' }}>
                                  <CheckCircle2 size={14} /> Online
                                </span>
                              ) : (
                                <span style={{ display: 'flex', alignItems: 'center', gap: '4px', color: 'var(--error-text, #dc2626)', fontSize: '12px' }}>
                                  <AlertCircle size={14} /> Offline
                                </span>
                              )}
                              {vm.version && (
                                <span style={{ fontSize: '10px', padding: '2px 6px', backgroundColor: 'var(--badge-bg, #e5e7eb)', borderRadius: '4px', color: 'var(--text-secondary, #6b7280)' }}>
                                  v{vm.version}
                                </span>
                              )}
                            </div>
                          </div>

                          {/* URL */}
                          <div style={{ fontSize: '11px', color: 'var(--text-secondary, #6b7280)', fontFamily: 'monospace', marginBottom: '8px' }}>
                            {vm.url}
                          </div>

                          {/* Raw GPU Output (Hidden per user request, only showing parsed data) */}
                          {!vm.raw_gpu_output && vm.online && (
                            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', fontStyle: 'italic', padding: '8px' }}>
                              Waiting for GPU monitor data...
                            </div>
                          )}

                          {/* VRAM and Models */}
                          {vm.online && (
                            <>
                              {/* GPU Error Display */}
                              {vm.gpu_processes_error && (
                                <div style={{ marginBottom: '12px', marginTop: '8px', padding: '8px 12px', backgroundColor: 'var(--error-bg, #fef2f2)', borderRadius: '6px', border: '1px solid #fecaca', display: 'flex', alignItems: 'center', gap: '8px' }}>
                                  <AlertCircle size={14} style={{ color: '#dc2626', flexShrink: 0 }} />
                                  <span style={{ fontSize: '12px', color: '#dc2626', lineHeight: 1.4 }}>
                                    {vm.gpu_processes_error}
                                  </span>
                                </div>
                              )}

                              {/* Real-time Nvidia Stats */}
                              {vm.memory_total_mb !== undefined && vm.memory_total_mb > 0 && vm.memory_used_mb !== undefined && (
                                <div style={{ marginBottom: '12px', marginTop: '8px' }}>
                                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '4px' }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                      <Zap size={14} style={{ color: 'var(--success-text, #16a34a)' }} />
                                      <span style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary, #374151)' }}>
                                        GPU Memory
                                      </span>
                                    </div>
                                    <span style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary, #374151)' }}>
                                      {(vm.memory_used_mb! / 1024).toFixed(1)} / {(vm.memory_total_mb! / 1024).toFixed(1)} GB
                                    </span>
                                  </div>

                                  {/* Progress Bar */}
                                  <div style={{ width: '100%', height: '8px', backgroundColor: '#e5e7eb', borderRadius: '4px', overflow: 'hidden' }}>
                                    <div
                                      style={{
                                        width: `${Math.min(100, (vm.memory_used_mb! / vm.memory_total_mb!) * 100)}%`,
                                        height: '100%',
                                        backgroundColor: (vm.memory_used_mb! / vm.memory_total_mb!) > 0.9 ? '#ef4444' : '#16a34a',
                                        transition: 'width 0.5s ease-in-out, background-color 0.5s'
                                      }}
                                    />
                                  </div>

                                  {/* Utilization */}
                                  {vm.gpu_util_percent !== undefined && (
                                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '6px' }}>
                                      <span style={{ fontSize: '11px', color: 'var(--text-secondary, #6b7280)' }}>GPU Utilization</span>
                                      <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                                        <div style={{ width: '60px', height: '4px', backgroundColor: '#e5e7eb', borderRadius: '2px', overflow: 'hidden' }}>
                                          <div style={{ width: `${vm.gpu_util_percent}%`, height: '100%', backgroundColor: '#3b82f6' }} />
                                        </div>
                                        <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-primary, #374151)' }}>{vm.gpu_util_percent}%</span>
                                      </div>
                                    </div>
                                  )}
                                </div>
                              )}

                              {/* Active GPU Processes (Physical) */}
                              {vm.gpu_processes && vm.gpu_processes.length > 0 && (
                                <div style={{ marginBottom: '12px', marginTop: '8px' }}>
                                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '6px' }}>
                                    <Cpu size={14} style={{ color: 'var(--text-secondary, #6b7280)' }} />
                                    <span style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-secondary, #4b5563)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                                      Active GPU Processes
                                    </span>
                                  </div>
                                  <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                                    {vm.gpu_processes.map((proc, idx) => (
                                      <div
                                        key={idx}
                                        style={{
                                          display: 'flex',
                                          alignItems: 'center',
                                          justifyContent: 'space-between',
                                          padding: '6px 8px',
                                          backgroundColor: 'var(--bg-secondary, #f3f4f6)',
                                          borderRadius: '4px',
                                          borderLeft: '2px solid var(--success-text, #16a34a)'
                                        }}
                                      >
                                        <div style={{ display: 'flex', flexDirection: 'column' }}>
                                          <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-primary, #1f2937)' }}>
                                            PID: {proc.pid}
                                          </span>
                                          <span style={{ fontSize: '10px', color: 'var(--text-secondary, #6b7280)', fontFamily: 'monospace' }}>
                                            {proc.process_name}
                                          </span>
                                        </div>
                                        <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-primary, #374151)' }}>
                                          {proc.gpu_memory_mb} MiB
                                        </span>
                                      </div>
                                    ))}
                                  </div>
                                </div>
                              )}


                            </>
                          )}
                        </div>
                      ))}
                      {gpuVms.length === 0 && !loadingGpu && !gpuError && (
                        <div style={{ textAlign: 'center', padding: '20px', color: 'var(--text-secondary, #6b7280)' }}>
                          No GPU data available
                        </div>
                      )}
                    </div>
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

