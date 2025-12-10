import React from 'react';
import { MessageSquarePlus, Trash2, Settings as SettingsIcon, FolderOpen, Share2 } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { useNotification } from '../contexts/NotificationContext';
import { useAuth } from '../contexts/AuthContext';

interface SidebarProps {
  onOpenSettings: () => void;
  onOpenFileManager: () => void;
  onCloseFileManager: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ onOpenSettings, onOpenFileManager, onCloseFileManager }) => {
  const {
    conversations,
    currentConversation,
    createNewConversation,
    selectConversation,
    deleteConversation,
  } = useChat();
  const { confirm, success, error } = useNotification();
  const { authToken } = useAuth();

  const formatDate = (timestamp: number) => {
    const date = new Date(timestamp);
    const now = new Date();
    const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));

    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    return date.toLocaleDateString();
  };

  const handleDelete = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    const confirmed = await confirm({
      title: 'Delete Conversation',
      message: 'Are you sure you want to delete this conversation? This action cannot be undone.',
      confirmText: 'Delete',
      cancelText: 'Cancel',
      variant: 'danger',
    });

    if (confirmed) {
      deleteConversation(id);
    }
  };

  const handleSelectConversation = (id: string) => {
    onCloseFileManager(); // Close file manager when switching to a conversation
    selectConversation(id);
  };

  const copyToClipboard = async (text: string): Promise<boolean> => {
    // Try using the Clipboard API first
    if (navigator.clipboard && navigator.clipboard.writeText) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch {
        // Fall through to fallback
      }
    }

    // Fallback: create a temporary textarea
    try {
      const textarea = document.createElement('textarea');
      textarea.value = text;
      textarea.style.position = 'fixed';
      textarea.style.left = '-9999px';
      textarea.style.top = '-9999px';
      document.body.appendChild(textarea);
      textarea.focus();
      textarea.select();
      const result = document.execCommand('copy');
      document.body.removeChild(textarea);
      return result;
    } catch {
      return false;
    }
  };

  const handleShare = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();

    try {
      const response = await fetch(`/api/conversations/${id}/share`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`,
        },
      });

      const data = await response.json();

      if (data.success) {
        // Create the full URL
        const shareUrl = `${window.location.origin}${data.shareUrl}`;

        // Copy to clipboard with fallback
        const copied = await copyToClipboard(shareUrl);
        if (copied) {
          success('Share link copied to clipboard!');
        } else {
          success(`Share link: ${shareUrl}`);
        }
      } else {
        error(data.error || 'Failed to share conversation');
      }
    } catch (err) {
      console.error('Error sharing conversation:', err);
      error('Failed to share conversation');
    }
  };

  return (
    <div className="sidebar">
      <div className="sidebar-header">
        <div className="sidebar-logo-container">
          <h1 className="sidebar-title">ChatApp</h1>
        </div>
        <button
          className="new-chat-button"
          onClick={createNewConversation}
          title="New Chat"
        >
          <MessageSquarePlus size={20} />
          <span>New Chat</span>
        </button>
      </div>

      <div className="conversations-list">
        {conversations.map((conv) => (
          <div
            key={conv.id}
            className={`conversation-item ${
              currentConversation?.id === conv.id ? 'active' : ''
            }`}
            onClick={() => handleSelectConversation(conv.id)}
          >
            <div className="conversation-content">
              <div className="conversation-title">{conv.title}</div>
              <div className="conversation-date">{formatDate(conv.updatedAt)}</div>
            </div>
            <div className="conversation-actions">
              <button
                className="share-button"
                onClick={(e) => handleShare(e, conv.id)}
                title="Share conversation"
              >
                <Share2 size={16} />
              </button>
              <button
                className="delete-button"
                onClick={(e) => handleDelete(e, conv.id)}
                title="Delete conversation"
              >
                <Trash2 size={16} />
              </button>
            </div>
          </div>
        ))}
        {conversations.length === 0 && (
          <div className="empty-state">
            <p>No conversations yet</p>
            <p className="empty-state-hint">Click "New Chat" to start</p>
          </div>
        )}
      </div>

      <div className="sidebar-footer">
        <button className="settings-button" onClick={onOpenFileManager}>
          <FolderOpen size={20} />
          <span>My Files</span>
        </button>
        <button className="settings-button" onClick={onOpenSettings}>
          <SettingsIcon size={20} />
          <span>Settings</span>
        </button>
      </div>
    </div>
  );
};

