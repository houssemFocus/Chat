import React, { useState, useEffect } from 'react';
import { X, Globe, Lock, Users, Search, Check, Loader2 } from 'lucide-react';
import { useMiniVerse } from '../contexts/MiniVerseContext';
import { useNotification } from '../contexts/NotificationContext';
import { useTranslation } from '../i18n/useTranslation';
import { MiniVerse } from '../types';
import { formatNameFromEmail } from '../utils/formatters';

interface MiniVerseShareModalProps {
    isOpen: boolean;
    onClose: () => void;
    miniVerse: MiniVerse;
}

export const MiniVerseShareModal: React.FC<MiniVerseShareModalProps> = ({
    isOpen,
    onClose,
    miniVerse,
}) => {
    const { toggleShare, getUsersForSharing, getSharedUsers } = useMiniVerse();
    const { success, error } = useNotification();
    const { t } = useTranslation();

    const [mode, setMode] = useState<'all' | 'selected' | 'private'>(
        miniVerse.is_shared ? 'all' : 'private'
    );
    const [availableUsers, setAvailableUsers] = useState<{ id: number; username: string; email?: string }[]>([]);
    const [selectedUserIds, setSelectedUserIds] = useState<number[]>([]);
    const [searchQuery, setSearchQuery] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [isSaving, setIsSaving] = useState(false);

    // Initialize selected users if in 'selected' mode
    useEffect(() => {
        if (isOpen) {
            // Determine initial mode
            // If miniVerse.is_shared is true, it means it's shared with ALL
            // If it's shared with SELECTED, we need to know that.
            // For now, let's assume if it has shared users, it's 'selected' mode.
            // But our MiniVerse type might not have that info yet.

            const loadInitialData = async () => {
                setIsLoading(true);
                try {
                    const [users, shared] = await Promise.all([
                        getUsersForSharing(),
                        getSharedUsers(miniVerse.id)
                    ]);
                    setAvailableUsers(users);

                    if (shared && shared.length > 0) {
                        setMode('selected');
                        setSelectedUserIds(shared.map(u => u.id));
                    } else if (miniVerse.is_shared) {
                        setMode('all');
                    } else {
                        setMode('private');
                    }
                } catch (err) {
                    console.error('Error loading sharing data:', err);
                } finally {
                    setIsLoading(false);
                }
            };

            loadInitialData();
        }
    }, [isOpen, miniVerse.id, miniVerse.is_shared, getUsersForSharing, getSharedUsers]);

    const handleToggleUser = (userId: number) => {
        setSelectedUserIds(prev =>
            prev.includes(userId)
                ? prev.filter(id => id !== userId)
                : [...prev, userId]
        );
    };

    const handleSave = async () => {
        setIsSaving(true);
        try {
            const ok = await toggleShare(miniVerse.id, mode, mode === 'selected' ? selectedUserIds : []);
            if (ok) {
                success(t.miniVerseSharedStatusUpdated || 'Sharing settings updated');
                onClose();
            } else {
                error(t.failedToUpdateSharing);
            }
        } finally {
            setIsSaving(false);
        }
    };

    if (!isOpen) return null;

    const filteredUsers = availableUsers.filter(u =>
        formatNameFromEmail((u.email || u.username) as string).toLowerCase().includes(searchQuery.toLowerCase()) ||
        u.username.toLowerCase().includes(searchQuery.toLowerCase())
    );

    return (
        <div className="confirm-dialog-overlay" onClick={onClose}>
            <div className="confirm-dialog share-modal" onClick={e => e.stopPropagation()} style={{ maxWidth: '500px' }}>
                <div className="confirm-dialog-header">
                    <div className="confirm-dialog-title-row">
                        <Users size={20} />
                        <h3>{t.shareMiniVerse || 'Share Mini Verse'}</h3>
                    </div>
                    <button className="confirm-dialog-close" onClick={onClose}>
                        <X size={20} />
                    </button>
                </div>

                <div className="confirm-dialog-content">
                    <p className="share-modal-subtitle">{miniVerse.name}</p>

                    <div className="share-mode-options">
                        <button
                            className={`share-mode-card ${mode === 'private' ? 'active' : ''}`}
                            onClick={() => setMode('private')}
                        >
                            <Lock size={18} />
                            <div className="share-mode-info">
                                <span className="mode-name">{t.private || 'Private'}</span>
                                <span className="mode-desc">{t.privateDesc || 'Only you can see this'}</span>
                            </div>
                            {mode === 'private' && <Check size={16} className="mode-check" />}
                        </button>

                        <button
                            className={`share-mode-card ${mode === 'all' ? 'active' : ''}`}
                            onClick={() => setMode('all')}
                        >
                            <Globe size={18} />
                            <div className="share-mode-info">
                                <span className="mode-name">{t.allUsers || 'All Users'}</span>
                                <span className="mode-desc">{t.allUsersDesc || 'Anyone in the app can see this'}</span>
                            </div>
                            {mode === 'all' && <Check size={16} className="mode-check" />}
                        </button>

                        <button
                            className={`share-mode-card ${mode === 'selected' ? 'active' : ''}`}
                            onClick={() => setMode('selected')}
                        >
                            <Users size={18} />
                            <div className="share-mode-info">
                                <span className="mode-name">{t.selectedUsers || 'Selected Users'}</span>
                                <span className="mode-desc">{t.selectedUsersDesc || 'Share with specific people'}</span>
                            </div>
                            {mode === 'selected' && <Check size={16} className="mode-check" />}
                        </button>
                    </div>

                    {mode === 'selected' && (
                        <div className="user-selection-area">
                            <div className="user-search-box">
                                <Search size={16} />
                                <input
                                    type="text"
                                    placeholder={t.searchUsers || 'Search users...'}
                                    value={searchQuery}
                                    onChange={e => setSearchQuery(e.target.value)}
                                />
                            </div>

                            <div className="users-list-scroll">
                                {isLoading ? (
                                    <div className="loading-spinner">
                                        <Loader2 size={24} className="spinning" />
                                    </div>
                                ) : filteredUsers.length > 0 ? (
                                    filteredUsers.map(u => (
                                        <div
                                            key={u.id}
                                            className={`user-list-item ${selectedUserIds.includes(u.id) ? 'selected' : ''}`}
                                            onClick={() => handleToggleUser(u.id)}
                                        >
                                            <div className="user-avatar-small">
                                                {formatNameFromEmail((u.email || u.username) as string).charAt(0).toUpperCase()}
                                            </div>
                                            <span className="user-name">{formatNameFromEmail((u.email || u.username) as string)}</span>
                                            <div className="user-checkbox">
                                                {selectedUserIds.includes(u.id) && <Check size={14} />}
                                            </div>
                                        </div>
                                    ))
                                ) : (
                                    <div className="no-users-found">{t.noUsersFound || 'No users found'}</div>
                                )}
                            </div>
                        </div>
                    )}
                </div>

                <div className="confirm-dialog-actions">
                    <button className="confirm-dialog-button confirm-dialog-button-cancel" onClick={onClose}>
                        {t.cancel}
                    </button>
                    <button
                        className="confirm-dialog-button confirm-dialog-button-confirm confirm-dialog-button-info"
                        onClick={handleSave}
                        disabled={isSaving || (mode === 'selected' && selectedUserIds.length === 0)}
                    >
                        {isSaving ? <Loader2 size={16} className="spinning" /> : <Check size={16} />}
                        {t.save || 'Save Changes'}
                    </button>
                </div>

                <style>{`
          .share-modal-subtitle {
            font-size: 14px;
            color: var(--text-secondary);
            margin-bottom: 20px;
          }
          .share-mode-options {
            display: flex;
            flex-direction: column;
            gap: 10px;
            margin-bottom: 20px;
          }
          .share-mode-card {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 12px 16px;
            background: var(--bg-secondary);
            border: 1px solid var(--border-color);
            border-radius: 10px;
            cursor: pointer;
            text-align: left;
            transition: all 0.2s ease;
            position: relative;
            color: var(--text-primary);
          }
          .share-mode-card:hover {
            background: var(--bg-hover);
            border-color: var(--primary-color);
          }
          .share-mode-card.active {
            border-color: var(--primary-color);
            background: rgba(16, 163, 127, 0.05);
          }
          .share-mode-info {
            display: flex;
            flex-direction: column;
            flex: 1;
          }
          .mode-name {
            font-weight: 600;
            font-size: 14px;
          }
          .mode-desc {
            font-size: 12px;
            color: var(--text-tertiary);
          }
          .mode-check {
            color: var(--primary-color);
          }
          .user-selection-area {
            border: 1px solid var(--border-color);
            border-radius: 10px;
            overflow: hidden;
            display: flex;
            flex-direction: column;
            max-height: 300px;
          }
          .user-search-box {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 10px 16px;
            border-bottom: 1px solid var(--border-color);
            background: var(--bg-tertiary);
          }
          .user-search-box input {
            background: transparent;
            border: none;
            color: var(--text-primary);
            font-size: 14px;
            width: 100%;
            outline: none;
          }
          .users-list-scroll {
            overflow-y: auto;
            flex: 1;
          }
          .user-list-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 10px 16px;
            cursor: pointer;
            transition: background 0.15s ease;
          }
          .user-list-item:hover {
            background: var(--bg-hover);
          }
          .user-list-item.selected {
            background: rgba(16, 163, 127, 0.1);
          }
          .user-avatar-small {
            width: 28px;
            height: 28px;
            border-radius: 50%;
            background: var(--primary-color);
            color: white;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 600;
          }
          .user-name {
            flex: 1;
            font-size: 14px;
          }
          .user-checkbox {
            width: 18px;
            height: 18px;
            border: 1px solid var(--border-color);
            border-radius: 4px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--primary-color);
          }
          .user-list-item.selected .user-checkbox {
            border-color: var(--primary-color);
            background: rgba(16, 163, 127, 0.1);
          }
          .loading-spinner, .no-users-found {
            padding: 20px;
            text-align: center;
            color: var(--text-tertiary);
            font-size: 14px;
          }
          .confirm-dialog-title-row {
            display: flex;
            align-items: center;
            gap: 10px;
          }
          .confirm-dialog-title-row h3 {
            margin: 0;
            font-size: 18px;
            font-weight: 600;
          }
        `}</style>
            </div>
        </div>
    );
};
