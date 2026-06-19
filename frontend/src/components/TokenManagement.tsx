import React, { useState, useEffect } from 'react';
import { Plus, Trash2, Copy, Check, Key, Users, Calendar, MessageSquare, Clock, Shield, X } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useNotification } from '../contexts/NotificationContext';
import '../styles/TokenManagement.css';

interface Token {
    id: number;
    token: string;
    created_at: string;
    created_by_username: string;
    used_by: number | null;
    used_by_username: string | null;
    used_at: string | null;
    is_active: boolean;
    // User statistics (when token is used)
    user_last_login: string | null;
    user_created_at: string | null;
    user_is_admin: boolean | null;
    user_conversation_count: number | null;
    user_message_count: number | null;
}

export const TokenManagement: React.FC = () => {
    const { } = useAuth();
    const { confirm } = useNotification();
    const [tokens, setTokens] = useState<Token[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState('');
    const [copiedToken, setCopiedToken] = useState<string | null>(null);
    const [showUsed, setShowUsed] = useState(false);

    useEffect(() => {
        fetchTokens();
    }, [showUsed]);

    const fetchTokens = async () => {
        try {
            const response = await fetch(`/api/tokens/list?include_used=${showUsed}`, {
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();

            if (response.ok) {
                setTokens(data.tokens);
            } else {
                setError(data.error || 'Failed to fetch tokens');
            }
        } catch (err: any) {
            setError('Failed to fetch tokens');
        } finally {
            setIsLoading(false);
        }
    };

    const createToken = async () => {
        try {
            const response = await fetch('/api/tokens/create', {
                method: 'POST',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();

            if (response.ok) {
                await fetchTokens();
                // Auto-copy the new token
                copyToClipboard(data.token);
            } else {
                setError(data.error || 'Failed to create token');
            }
        } catch (err: any) {
            setError('Failed to create token');
        }
    };

    const deleteToken = async (tokenId: number) => {
        const confirmed = await confirm({
            title: 'Delete Token',
            message: 'Are you sure you want to delete this registration token? Users will no longer be able to use it to register.',
            confirmText: 'Delete',
            cancelText: 'Cancel',
            variant: 'danger',
        });

        if (!confirmed) {
            return;
        }

        try {
            const response = await fetch(`/api/tokens/delete/${tokenId}`, {
                method: 'DELETE',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            if (response.ok) {
                await fetchTokens();
            } else {
                const data = await response.json();
                setError(data.error || 'Failed to delete token');
            }
        } catch (err: any) {
            setError('Failed to delete token');
        }
    };

    const copyToClipboard = (token: string) => {
        navigator.clipboard.writeText(token);
        setCopiedToken(token);
        setTimeout(() => setCopiedToken(null), 2000);
    };

    const formatDate = (dateString: string) => {
        return new Date(dateString).toLocaleString();
    };

    if (isLoading) {
        return (
            <div className="token-management-loading">
                <div className="spinner"></div>
            </div>
        );
    }

    return (
        <div className="token-management">
            <div className="token-header">
                <div className="token-header-left">
                    <Key size={24} />
                    <div>
                        <h2>Registration Tokens</h2>
                        <p>Manage access to your chat platform</p>
                    </div>
                </div>
                <button className="create-token-button" onClick={createToken}>
                    <Plus size={18} />
                    Create New Token
                </button>
            </div>

            {error && (
                <div className="token-error">
                    <span className="error-message">{error}</span>
                    <button className="error-close-button" onClick={() => setError('')}>
                        <X size={14} />
                    </button>
                </div>
            )}

            <div className="token-filters">
                <label className="filter-checkbox">
                    <input
                        type="checkbox"
                        checked={showUsed}
                        onChange={(e) => setShowUsed(e.target.checked)}
                    />
                    Show used tokens
                </label>
                <div className="token-stats">
                    <Users size={16} />
                    {tokens.length} token{tokens.length !== 1 ? 's' : ''}
                </div>
            </div>

            <div className="token-list">
                {tokens.length === 0 ? (
                    <div className="token-empty">
                        <Key size={48} />
                        <h3>No tokens yet</h3>
                        <p>Create a registration token to allow new users to sign up</p>
                    </div>
                ) : (
                    tokens.map((token) => (
                        <div key={token.id} className={`token-item ${token.used_by ? 'used' : 'active'}`}>
                            <div className="token-info">
                                <div className="token-value">
                                    <code>{token.token}</code>
                                    <button
                                        className="copy-button"
                                        onClick={() => copyToClipboard(token.token)}
                                        title="Copy token"
                                    >
                                        {copiedToken === token.token ? (
                                            <Check size={16} />
                                        ) : (
                                            <Copy size={16} />
                                        )}
                                    </button>
                                </div>
                                <div className="token-meta">
                                    <span className="token-meta-item">
                                        <Calendar size={14} />
                                        Created {formatDate(token.created_at)}
                                    </span>
                                    {token.created_by_username && (
                                        <span className="token-meta-item">
                                            by {token.created_by_username}
                                        </span>
                                    )}
                                </div>

                                {/* User info section when token is used */}
                                {token.used_by && (
                                    <div className="token-user-info" style={{
                                        marginTop: '12px',
                                        padding: '12px',
                                        background: 'var(--bg-secondary)',
                                        borderRadius: '8px',
                                        border: '1px solid var(--border-color)'
                                    }}>
                                        <div style={{
                                            display: 'flex',
                                            alignItems: 'center',
                                            gap: '8px',
                                            marginBottom: '8px',
                                            fontWeight: 600,
                                            color: 'var(--text-primary)'
                                        }}>
                                            <Users size={16} />
                                            <span>{token.used_by_username}</span>
                                            {token.user_is_admin && (
                                                <span style={{
                                                    background: 'var(--accent-primary)',
                                                    color: 'white',
                                                    padding: '2px 6px',
                                                    borderRadius: '4px',
                                                    fontSize: '11px'
                                                }}>
                                                    <Shield size={10} style={{ marginRight: '4px', verticalAlign: 'middle' }} />
                                                    Admin
                                                </span>
                                            )}
                                        </div>
                                        <div style={{
                                            display: 'flex',
                                            flexWrap: 'wrap',
                                            gap: '16px',
                                            fontSize: '13px',
                                            color: 'var(--text-secondary)'
                                        }}>
                                            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                                                <Calendar size={14} />
                                                Registered: {formatDate(token.used_at!)}
                                            </span>
                                            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                                                <Clock size={14} />
                                                Last login: {token.user_last_login ? formatDate(token.user_last_login) : 'Never'}
                                            </span>
                                            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                                                <MessageSquare size={14} />
                                                {token.user_conversation_count || 0} conversations
                                            </span>
                                            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                                                <MessageSquare size={14} />
                                                {token.user_message_count || 0} messages
                                            </span>
                                        </div>
                                    </div>
                                )}
                            </div>
                            {!token.used_by && (
                                <button
                                    className="delete-button"
                                    onClick={() => deleteToken(token.id)}
                                    title="Delete token"
                                >
                                    <Trash2 size={18} />
                                </button>
                            )}
                        </div>
                    ))
                )}
            </div>
        </div>
    );
};

