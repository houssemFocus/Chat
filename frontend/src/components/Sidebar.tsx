import React from 'react';
import { MessageSquarePlus, Trash2, Settings as SettingsIcon, FolderOpen } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { useNotification } from '../contexts/NotificationContext';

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
  const { confirm } = useNotification();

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
            <button
              className="delete-button"
              onClick={(e) => handleDelete(e, conv.id)}
              title="Delete conversation"
            >
              <Trash2 size={16} />
            </button>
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

