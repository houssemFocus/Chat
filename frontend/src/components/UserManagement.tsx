import React, { useState, useEffect, useMemo } from 'react';
import { Trash2, Shield, ShieldOff, Users, Calendar, Clock, KeyRound, Zap, Search, X } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useNotification } from '../contexts/NotificationContext';
import '../styles/TokenManagement.css';

interface User {
    id: number;
    username: string;
    display_name: string | null;
    is_admin: boolean;
    created_at: string;
    last_login: string | null;
    total_prompt_tokens: number;
    total_completion_tokens: number;
    total_tokens: number;
}

export const UserManagement: React.FC = () => {
    const { user: currentUser } = useAuth();
    const { confirm } = useNotification();
    const [users, setUsers] = useState<User[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState('');
    const [resetPasswordUserId, setResetPasswordUserId] = useState<number | null>(null);
    const [newPassword, setNewPassword] = useState('');
    const [searchQuery, setSearchQuery] = useState('');

    const filteredUsers = useMemo(() => {
        if (!searchQuery.trim()) {
            return users;
        }
        const query = searchQuery.toLowerCase().trim();
        return users.filter(user =>
            user.username.toLowerCase().includes(query) ||
            (user.display_name && user.display_name.toLowerCase().includes(query))
        );
    }, [users, searchQuery]);

    useEffect(() => {
        fetchUsers();
    }, []);

    const fetchUsers = async () => {
        try {
            const response = await fetch('/api/users/list', {
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();

            if (response.ok) {
                setUsers(data.users);
            } else {
                setError(data.error || 'Failed to fetch users');
            }
        } catch (err: any) {
            setError('Failed to fetch users');
        } finally {
            setIsLoading(false);
        }
    };

    const deleteUser = async (userId: number, username: string) => {
        const confirmed = await confirm({
            title: 'Delete User',
            message: `Are you sure you want to delete user "${username}"? This will also delete all their conversations and data. This action cannot be undone.`,
            confirmText: 'Delete',
            cancelText: 'Cancel',
            variant: 'danger',
        });

        if (!confirmed) return;

        try {
            const response = await fetch(`/api/users/delete/${userId}`, {
                method: 'DELETE',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            if (response.ok) {
                await fetchUsers();
            } else {
                const data = await response.json();
                setError(data.error || 'Failed to delete user');
            }
        } catch (err: any) {
            setError('Failed to delete user');
        }
    };

    const toggleAdmin = async (userId: number, username: string, currentIsAdmin: boolean) => {
        const action = currentIsAdmin ? 'remove admin privileges from' : 'grant admin privileges to';
        const confirmed = await confirm({
            title: currentIsAdmin ? 'Remove Admin' : 'Make Admin',
            message: `Are you sure you want to ${action} "${username}"?`,
            confirmText: 'Confirm',
            cancelText: 'Cancel',
            variant: 'warning',
        });

        if (!confirmed) return;

        try {
            const response = await fetch(`/api/users/toggle-admin/${userId}`, {
                method: 'POST',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            if (response.ok) {
                await fetchUsers();
            } else {
                const data = await response.json();
                setError(data.error || 'Failed to toggle admin status');
            }
        } catch (err: any) {
            setError('Failed to toggle admin status');
        }
    };

    const resetPassword = async (userId: number) => {
        if (!newPassword || newPassword.length < 6) {
            setError('Password must be at least 6 characters');
            return;
        }

        try {
            const response = await fetch(`/api/users/reset-password/${userId}`, {
                method: 'POST',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ password: newPassword })
            });

            if (response.ok) {
                setResetPasswordUserId(null);
                setNewPassword('');
                setError('');
            } else {
                const data = await response.json();
                setError(data.error || 'Failed to reset password');
            }
        } catch (err: any) {
            setError('Failed to reset password');
        }
    };

    const formatDate = (dateString: string | null) => {
        if (!dateString) return 'Never';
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
                    <Users size={24} />
                    <div>
                        <h2>User Management</h2>
                        <p>Manage user accounts and permissions</p>
                    </div>
                </div>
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
                <div className="search-input-wrapper" style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px',
                    background: 'var(--bg-secondary)',
                    border: '1px solid var(--border-color)',
                    borderRadius: '8px',
                    padding: '8px 12px',
                    flex: 1,
                    maxWidth: '300px'
                }}>
                    <Search size={16} style={{ color: 'var(--text-secondary)' }} />
                    <input
                        type="text"
                        placeholder="Search users by username..."
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        style={{
                            border: 'none',
                            background: 'transparent',
                            color: 'var(--text-primary)',
                            outline: 'none',
                            flex: 1,
                            fontSize: '14px'
                        }}
                    />
                </div>
                <div className="token-stats">
                    <Users size={16} />
                    {filteredUsers.length} of {users.length} user{users.length !== 1 ? 's' : ''}
                </div>
            </div>

            <div className="token-list">
                {filteredUsers.length === 0 ? (
                    <div className="token-empty">
                        <Users size={48} />
                        <h3>No users found</h3>
                        <p>{searchQuery.trim() ? `No users matching "${searchQuery}"` : 'No user accounts found'}</p>
                    </div>
                ) : (
                    filteredUsers.map((user) => (
                        <div key={user.id} className={`token-item ${user.is_admin ? 'active' : ''}`}>
                            <div className="token-info">
                                <div className="token-value">
                                    <span style={{ fontWeight: 600, fontSize: '16px' }}>{user.display_name || user.username}</span>
                                    <span style={{ color: 'var(--text-tertiary)', fontSize: '12px', marginLeft: '8px' }}>({user.username})</span>
                                    {user.is_admin && (
                                        <span className="admin-badge" style={{
                                            background: 'var(--accent-primary)',
                                            color: 'white',
                                            padding: '2px 8px',
                                            borderRadius: '4px',
                                            fontSize: '12px',
                                            fontWeight: 600
                                        }}>
                                            Admin
                                        </span>
                                    )}
                                    {currentUser?.id === user.id && (
                                        <span style={{ color: 'var(--text-secondary)', fontSize: '12px' }}>(You)</span>
                                    )}
                                </div>
                                <div className="token-meta">
                                    <span className="token-meta-item">
                                        <Calendar size={14} />
                                        Joined {formatDate(user.created_at)}
                                    </span>
                                    <span className="token-meta-item">
                                        <Clock size={14} />
                                        Last login: {formatDate(user.last_login)}
                                    </span>
                                    <span className="token-meta-item" style={{
                                        background: 'var(--bg-tertiary)',
                                        padding: '4px 8px',
                                        borderRadius: '4px',
                                        border: '1px solid var(--border-color)'
                                    }}>
                                        <Zap size={14} style={{ color: 'var(--accent-color)' }} />
                                        <span style={{ fontWeight: 600 }}>{(user.total_tokens || 0).toLocaleString()}</span> tokens
                                        <span style={{ color: 'var(--text-tertiary)', fontSize: '11px', marginLeft: '4px' }}>
                                            ({(user.total_prompt_tokens || 0).toLocaleString()} in / {(user.total_completion_tokens || 0).toLocaleString()} out)
                                        </span>
                                    </span>
                                </div>

                                {resetPasswordUserId === user.id && (
                                    <div style={{ marginTop: '12px', display: 'flex', gap: '8px', alignItems: 'center' }}>
                                        <input
                                            type="password"
                                            placeholder="New password (min 6 chars)"
                                            value={newPassword}
                                            onChange={(e) => setNewPassword(e.target.value)}
                                            style={{
                                                padding: '8px 12px',
                                                borderRadius: '4px',
                                                border: '1px solid var(--border-color)',
                                                background: 'var(--bg-secondary)',
                                                color: 'var(--text-primary)',
                                                flex: 1,
                                                maxWidth: '200px'
                                            }}
                                        />
                                        <button
                                            onClick={() => resetPassword(user.id)}
                                            style={{
                                                padding: '8px 12px',
                                                background: 'var(--accent-primary)',
                                                color: 'white',
                                                border: 'none',
                                                borderRadius: '4px',
                                                cursor: 'pointer'
                                            }}
                                        >
                                            Save
                                        </button>
                                        <button
                                            onClick={() => { setResetPasswordUserId(null); setNewPassword(''); }}
                                            style={{
                                                padding: '8px 12px',
                                                background: 'var(--bg-tertiary)',
                                                color: 'var(--text-primary)',
                                                border: 'none',
                                                borderRadius: '4px',
                                                cursor: 'pointer'
                                            }}
                                        >
                                            Cancel
                                        </button>
                                    </div>
                                )}
                            </div>

                            {currentUser?.id !== user.id && (
                                <div style={{ display: 'flex', gap: '8px' }}>
                                    <button
                                        className="copy-button"
                                        onClick={() => setResetPasswordUserId(user.id)}
                                        title="Reset password"
                                        style={{ padding: '8px' }}
                                    >
                                        <KeyRound size={18} />
                                    </button>
                                    <button
                                        className="copy-button"
                                        onClick={() => toggleAdmin(user.id, user.username, user.is_admin)}
                                        title={user.is_admin ? 'Remove admin' : 'Make admin'}
                                        style={{ padding: '8px' }}
                                    >
                                        {user.is_admin ? <ShieldOff size={18} /> : <Shield size={18} />}
                                    </button>
                                    <button
                                        className="delete-button"
                                        onClick={() => deleteUser(user.id, user.username)}
                                        title="Delete user"
                                    >
                                        <Trash2 size={18} />
                                    </button>
                                </div>
                            )}
                        </div>
                    ))
                )}
            </div>
        </div>
    );
};

