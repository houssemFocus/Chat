import React, { useState, useEffect } from 'react';
import { useChat } from '../contexts/ChatContext';
import { translations, Language } from '../i18n';
import { Eye, EyeOff, Save, Trash2, Shield, RefreshCw, Server, Lock, Search, AlertCircle, CheckCircle2, X } from 'lucide-react';
import '../styles/ADConfig.css';

interface ADConfigData {
    server_url: string;
    server_port: number;
    use_tls: boolean;
    bind_dn: string;
    password?: string;
    has_password?: boolean;
    base_dn: string;
    user_filter: string;
    admin_usernames?: string;
}

const DEFAULT_CONFIG: ADConfigData = {
    server_url: '',
    server_port: 389,
    use_tls: false,
    bind_dn: '',
    password: '',
    base_dn: '',
    user_filter: '(sAMAccountName={username})',
    admin_usernames: ''
};

const ADConfig: React.FC = () => {
    const { settings } = useChat();
    const language: Language = settings?.language || 'en';
    const t = translations[language];
    const [config, setConfig] = useState<ADConfigData>(DEFAULT_CONFIG);
    const [originalConfig, setOriginalConfig] = useState<ADConfigData | null>(null);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [deleting, setDeleting] = useState(false);
    const [message, setMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null);
    const [showPassword, setShowPassword] = useState(false);

    useEffect(() => {
        fetchConfig();
    }, []);

    const fetchConfig = async () => {
        setLoading(true);
        try {
            const response = await fetch('/api/admin/ad-config', {
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                }
            });

            if (response.ok) {
                const data = await response.json();
                if (data.success && data.config) {
                    setConfig({ ...data.config, password: '' });
                    setOriginalConfig(data.config);
                } else {
                    setConfig(DEFAULT_CONFIG);
                    setOriginalConfig(null);
                }
            } else {
                throw new Error('Failed to fetch AD configuration');
            }
        } catch (error) {
            console.error('Error fetching AD config:', error);
            showMessage('Failed to load AD configuration', 'error');
        } finally {
            setLoading(false);
        }
    };

    const showMessage = (text: string, type: 'success' | 'error') => {
        setMessage({ text, type });
        setTimeout(() => setMessage(null), 5000);
    };

    const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
        const { name, value } = e.target;

        setConfig(prev => ({
            ...prev,
            [name]: name === 'server_port' ? parseInt(value) || 0 : value
        }));
    };

    const toggleTls = () => {
        const newUseTls = !config.use_tls;
        let newPort = config.server_port;
        if (newUseTls && config.server_port === 389) newPort = 636;
        if (!newUseTls && config.server_port === 636) newPort = 389;

        setConfig(prev => ({
            ...prev,
            use_tls: newUseTls,
            server_port: newPort
        }));
    };

    const handleSave = async (e: React.FormEvent) => {
        e.preventDefault();
        setSaving(true);
        setMessage(null);

        // Validate
        if (!config.server_url || !config.bind_dn || !config.base_dn || !config.user_filter) {
            showMessage('Please fill all required fields', 'error');
            setSaving(false);
            return;
        }

        if (!originalConfig?.has_password && !config.password) {
            showMessage(t.adPasswordHint, 'error');
            setSaving(false);
            return;
        }

        try {
            const response = await fetch('/api/admin/ad-config', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                },
                body: JSON.stringify(config)
            });

            const data = await response.json();

            if (response.ok && data.success) {
                showMessage(t.adSettingsSaved, 'success');
                fetchConfig(); // Refresh data to update has_password state
            } else {
                throw new Error(data.error || 'Failed to save configuration');
            }
        } catch (error: any) {
            console.error('Error saving AD config:', error);
            showMessage(error.message || 'Error saving configuration', 'error');
        } finally {
            setSaving(false);
        }
    };

    const handleDelete = async () => {
        if (!window.confirm('Are you sure you want to delete the AD configuration? Users will no longer be able to log in using AD until reconfigured.')) {
            return;
        }

        setDeleting(true);
        setMessage(null);

        try {
            const response = await fetch('/api/admin/ad-config', {
                method: 'DELETE',
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                }
            });

            const data = await response.json();

            if (response.ok && data.success) {
                showMessage(t.adSettingsDeleted, 'success');
                setConfig(DEFAULT_CONFIG);
                setOriginalConfig(null);
            } else {
                throw new Error(data.error || 'Failed to delete configuration');
            }
        } catch (error: any) {
            console.error('Error deleting AD config:', error);
            showMessage(error.message || 'Error deleting configuration', 'error');
        } finally {
            setDeleting(false);
        }
    };

    if (loading) {
        return (
            <div className="flex justify-center items-center h-64">
                <RefreshCw className="w-8 h-8 text-yellow-500 animate-spin" />
            </div>
        );
    }

    return (
        <div className="ad-config-container">
            <div className="ad-config-header">
                <h2>
                    <Shield size={24} />
                    {t.adConfiguration}
                </h2>
                <p>
                    {t.adConfigurationDesc}
                </p>
            </div>

            {message && (
                <div className={`ad-config-message ${message.type}`}>
                    {message.type === 'success' ? <CheckCircle2 size={18} /> : <AlertCircle size={18} />}
                    <div className="message-content">{message.text}</div>
                    <button 
                        type="button" 
                        className="message-close-button"
                        onClick={() => setMessage(null)}
                    >
                        <X size={16} />
                    </button>
                </div>
            )}

            <form onSubmit={handleSave} className="ad-config-form">

                {/* Server Information */}
                <div className="ad-config-section">
                    <h3>
                        <Server size={18} />
                        Server Settings
                    </h3>

                    <div className="ad-grid">
                        <div className="ad-col-full">
                            <div className="ad-input-group">
                                <label htmlFor="server_url">
                                    {t.adServerUrl} <span className="ad-required">*</span>
                                </label>
                                <input
                                    id="server_url"
                                    name="server_url"
                                    type="text"
                                    required
                                    value={config.server_url}
                                    onChange={handleChange}
                                    placeholder="ldaps://ad.example.com"
                                    className="ad-input-field"
                                />
                                <p className="ad-hint">{t.adServerUrlHint}</p>
                            </div>
                        </div>

                        <div>
                            <div className="ad-input-group">
                                <label htmlFor="server_port">
                                    {t.adServerPort} <span className="ad-required">*</span>
                                </label>
                                <input
                                    id="server_port"
                                    name="server_port"
                                    type="number"
                                    required
                                    min="1"
                                    max="65535"
                                    value={config.server_port}
                                    onChange={handleChange}
                                    className="ad-input-field"
                                />
                                <p className="ad-hint">{t.adServerPortHint}</p>
                            </div>
                        </div>

                        <div style={{ display: 'flex', alignItems: 'flex-start', paddingTop: '32px' }}>
                            <div className="ad-switch-container" onClick={toggleTls}>
                                <div className={`ad-switch ${config.use_tls ? 'active' : ''}`}>
                                    <div className="ad-switch-handle"></div>
                                </div>
                                <span className="ad-switch-label">{t.adUseTls}</span>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Binding Credentials */}
                <div className="ad-config-section">
                    <h3>
                        <Lock size={18} />
                        Service Account Binding
                    </h3>

                    <div className="ad-grid">
                        <div className="ad-col-full">
                            <div className="ad-input-group">
                                <label htmlFor="bind_dn">
                                    {t.adBindDn} <span className="ad-required">*</span>
                                </label>
                                <input
                                    id="bind_dn"
                                    name="bind_dn"
                                    type="text"
                                    required
                                    value={config.bind_dn}
                                    onChange={handleChange}
                                    placeholder="DOMAIN\ServiceUser or CN=Service,OU=Users..."
                                    className="ad-input-field"
                                />
                                <p className="ad-hint">{t.adBindDnHint}</p>
                            </div>
                        </div>

                        <div className="ad-col-full">
                            <div className="ad-input-group">
                                <label htmlFor="password">
                                    {t.adPassword} {originalConfig?.has_password ? '' : <span className="ad-required">*</span>}
                                </label>
                                <div className="ad-password-wrapper">
                                    <input
                                        id="password"
                                        name="password"
                                        type={showPassword ? "text" : "password"}
                                        required={!originalConfig?.has_password}
                                        value={config.password}
                                        onChange={handleChange}
                                        placeholder={originalConfig?.has_password ? '••••••••••••••••' : 'Enter service account password'}
                                        className="ad-input-field"
                                    />
                                    <button
                                        type="button"
                                        onClick={() => setShowPassword(!showPassword)}
                                        className="ad-password-toggle"
                                    >
                                        {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                                    </button>
                                </div>
                                <p className="ad-hint">
                                    {originalConfig?.has_password
                                        ? t.adPasswordHint
                                        : 'Requires password for new configuration'}
                                </p>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Administrative Access */}
                <div className="ad-config-section">
                    <h3>
                        <Shield size={18} />
                        Administrative Access
                    </h3>

                    <div className="ad-grid">
                        <div className="ad-col-full">
                            <div className="ad-input-group">
                                <label htmlFor="admin_usernames">
                                    {t.adAdminUsernames}
                                </label>
                                <input
                                    id="admin_usernames"
                                    name="admin_usernames"
                                    type="text"
                                    value={config.admin_usernames || ''}
                                    onChange={handleChange}
                                    placeholder="USER1, USER2, USER3"
                                    className="ad-input-field"
                                />
                                <p className="ad-hint">{t.adAdminUsernamesHint}</p>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Directory Search */}
                <div className="ad-config-section">
                    <h3>
                        <Search size={18} />
                        Directory Search
                    </h3>

                    <div className="ad-grid">
                        <div className="ad-col-full">
                            <div className="ad-input-group">
                                <label htmlFor="base_dn">
                                    {t.adBaseDn} <span className="ad-required">*</span>
                                </label>
                                <input
                                    id="base_dn"
                                    name="base_dn"
                                    type="text"
                                    required
                                    value={config.base_dn}
                                    onChange={handleChange}
                                    placeholder="DC=example,DC=com"
                                    className="ad-input-field"
                                />
                                <p className="ad-hint">{t.adBaseDnHint}</p>
                            </div>
                        </div>

                        <div className="ad-col-full">
                            <div className="ad-input-group">
                                <label htmlFor="user_filter">
                                    {t.adUserFilter} <span className="ad-required">*</span>
                                </label>
                                <input
                                    id="user_filter"
                                    name="user_filter"
                                    type="text"
                                    required
                                    value={config.user_filter}
                                    onChange={handleChange}
                                    placeholder="(sAMAccountName={username})"
                                    className="ad-input-field font-mono"
                                />
                                <p className="ad-hint">{t.adUserFilterHint}</p>
                            </div>
                        </div>
                    </div>
                </div>

                <div className="ad-footer-actions">
                    {originalConfig ? (
                        <button
                            type="button"
                            onClick={handleDelete}
                            disabled={deleting}
                            className="ad-btn ad-btn-delete"
                        >
                            {deleting ? (
                                <RefreshCw size={18} className="spinning" />
                            ) : (
                                <Trash2 size={18} />
                            )}
                            {t.deleteAdSettings}
                        </button>
                    ) : (
                        <div></div>
                    )}

                    <button
                        type="submit"
                        disabled={saving}
                        className="ad-btn ad-btn-save"
                    >
                        {saving ? (
                            <RefreshCw size={18} className="spinning" />
                        ) : (
                            <Save size={18} />
                        )}
                        {t.saveAdSettings}
                    </button>
                </div>
            </form>
        </div>
    );
};

export default ADConfig;
