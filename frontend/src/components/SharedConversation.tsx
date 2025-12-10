import React, { useEffect, useState } from 'react';
import { Message } from '../types';
import { ChatMessage } from './ChatMessage';

interface SharedConversationData {
  id: string;
  title: string;
  sharedBy: string;
  messages: Message[];
  createdAt: string;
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
      } catch (err) {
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
      <div className="shared-header">
        <div className="shared-header-content">
          <h1 className="shared-title">{conversation.title}</h1>
          <p className="shared-by">Shared by {conversation.sharedBy}</p>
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
            />
          ))}
        </div>
      </div>
      
      <div className="shared-footer">
        <p>This is a read-only view of a shared conversation.</p>
      </div>
    </div>
  );
};

