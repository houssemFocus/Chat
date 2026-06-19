import React, { useEffect, useState } from 'react';
import { Message } from '../types';
import { ChatMessage } from './ChatMessage';
import { formatNameFromEmail } from '../utils/formatters';

interface SharedConversationData {
  id: string;
  title: string;
  sharedBy: string;
  messages: Message[];
  createdAt: string;
  isMiniVerse?: boolean;
  miniVerse?: {
    name: string;
    icon: string;
    color: string;
  };
}

interface SharedConversationProps {
  shareToken: string;
}

export const SharedConversation: React.FC<SharedConversationProps> = ({ shareToken }) => {
  const [conversation, setConversation] = useState<SharedConversationData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchSharedConversation = async () => {
      try {
        const response = await fetch(`/api/shared/${shareToken}`);
        const data = await response.json();

        if (data.success) {
          setConversation(data.conversation);
        } else {
          setError(data.error || 'Failed to load shared conversation');
        }
      } catch (err: any) {
        console.error('Error fetching shared conversation:', err);
        setError('Failed to load shared conversation');
      } finally {
        setLoading(false);
      }
    };

    fetchSharedConversation();
  }, [shareToken]);

  if (loading) {
    return (
      <div className="shared-conversation-page">
        <div className="shared-loading">
          <div className="spinner"></div>
          <p>Loading shared conversation...</p>
        </div>
      </div>
    );
  }

  if (error || !conversation) {
    return (
      <div className="shared-conversation-page">
        <div className="shared-error">
          <h2>Unable to load conversation</h2>
          <p>{error || 'This shared link may have expired or been removed.'}</p>
          <a href="/" className="shared-home-link">Go to ChatApp</a>
        </div>
      </div>
    );
  }

  return (
    <div className="shared-conversation-page">
      <div className="shared-header" style={conversation.isMiniVerse ? { borderTop: `4px solid ${conversation.miniVerse?.color}` } : {}}>
        <div className="shared-header-content">
          <div className="shared-title-row">
            {conversation.isMiniVerse && (
              <span className="shared-mv-icon" style={{ backgroundColor: `${conversation.miniVerse?.color}20`, color: conversation.miniVerse?.color }}>
                {conversation.miniVerse?.icon}
              </span>
            )}
            <h1 className="shared-title">{conversation.title}</h1>
          </div>
          <div className="shared-metadata">
            <span className="shared-by">Shared by <strong>{conversation.sharedBy ? formatNameFromEmail(conversation.sharedBy) : 'user'}</strong></span>
            {conversation.isMiniVerse && conversation.miniVerse && (
              <span className="shared-mv-badge" style={{ backgroundColor: `${conversation.miniVerse.color}15`, color: conversation.miniVerse.color }}>
                Mini Verse: {conversation.miniVerse.name}
              </span>
            )}
          </div>
        </div>
        <a href="/" className="shared-home-link">
          Open ChatApp
        </a>
      </div>

      <div className="shared-messages-container">
        <div className="shared-messages">
          {conversation.messages.map((message) => (
            <ChatMessage
              key={message.id}
              message={message}
              model="qwen3-32b"
            />
          ))}
        </div>
      </div>

      <div className="shared-footer">
        <p>This is a read-only view of a shared conversation.</p>
        <p className="shared-footer-branding">Powered by <strong>FocusLLM</strong></p>
      </div>
    </div>
  );
};

