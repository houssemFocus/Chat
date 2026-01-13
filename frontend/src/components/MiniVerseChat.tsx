import React, { useState, useRef, useEffect } from 'react';
import { Send, Sparkles, Loader2, FileText, Upload } from 'lucide-react';
import { useMiniVerse } from '../contexts/MiniVerseContext';
import { useChat } from '../contexts/ChatContext';
import { useAuth } from '../contexts/AuthContext';
import { MiniVerseMessage } from '../types';
import { ChatMessage } from './ChatMessage';

export const MiniVerseChat: React.FC = () => {
  const {
    currentMiniVerse,
    currentConversation,
    addMessage,
    updateLastMessage,
    enhancePrompt,
    createConversation,
    uploadDocument,
  } = useMiniVerse();
  const { settings } = useChat();
  const { authToken } = useAuth();
  
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [isEnhancing, setIsEnhancing] = useState(false);
  const [showEnhanced, setShowEnhanced] = useState(false);
  const [enhancedPrompt, setEnhancedPrompt] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [currentConversation?.messages]);

  const handleEnhancePrompt = async () => {
    if (!input.trim() || !currentMiniVerse || isEnhancing) return;
    
    setIsEnhancing(true);
    try {
      const enhanced = await enhancePrompt(currentMiniVerse.id, input, settings.model);
      if (enhanced) {
        setEnhancedPrompt(enhanced);
        setShowEnhanced(true);
      }
    } finally {
      setIsEnhancing(false);
    }
  };

  const handleUseEnhanced = () => {
    setInput(enhancedPrompt);
    setShowEnhanced(false);
    setEnhancedPrompt('');
    inputRef.current?.focus();
  };

  const handleSend = async () => {
    if (!input.trim() || isStreaming || !currentMiniVerse) return;
    
    const userMessage: MiniVerseMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: input,
      timestamp: Date.now(),
    };
    
    // Create conversation if needed
    let convId: string | undefined = currentConversation?.id;
    if (!convId) {
      const newConvId = await createConversation(currentMiniVerse.id, input.slice(0, 50));
      convId = newConvId ?? undefined;
    }
    
    addMessage(userMessage);
    setInput('');
    setShowEnhanced(false);
    setEnhancedPrompt('');
    setIsStreaming(true);
    
    // Add placeholder assistant message
    const assistantMessage: MiniVerseMessage = {
      id: crypto.randomUUID(),
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
      isStreaming: true,
    };
    addMessage(assistantMessage);
    
    try {
      const messages = currentConversation?.messages?.map(m => ({
        role: m.role,
        content: m.content,
      })) || [];
      messages.push({ role: 'user', content: userMessage.content });
      
      const response = await fetch(`/api/miniverses/${currentMiniVerse.id}/chat/stream`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`,
        },
        body: JSON.stringify({
          messages,
          model: settings.model,
          temperature: settings.temperature || 0.3,
          conversationId: convId,
          useRag: true,
        }),
      });
      
      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      
      while (reader) {
        const { done, value } = await reader.read();
        if (done) break;
        
        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');
        
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              if (data.content) {
                updateLastMessage(data.content);
              }
            } catch {}
          }
        }
      }
    } catch (error) {
      console.error('Chat error:', error);
    } finally {
      setIsStreaming(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !currentMiniVerse) return;
    
    setIsUploading(true);
    try {
      await uploadDocument(currentMiniVerse.id, file, settings.model);
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  if (!currentMiniVerse) {
    return (
      <div className="miniverse-chat-empty">
        <div className="miniverse-chat-empty-content">
          <span className="miniverse-chat-empty-icon">🌐</span>
          <h2>Select a Mini Verse</h2>
          <p>Choose a Mini Verse from the sidebar to start chatting</p>
        </div>
      </div>
    );
  }

  const messages = currentConversation?.messages || [];

  return (
    <div className="miniverse-chat">
      <div
        className="miniverse-chat-header"
        style={{
          borderBottomColor: currentMiniVerse.color,
          '--miniverse-color': currentMiniVerse.color
        } as React.CSSProperties}
      >
        <div className="miniverse-chat-icon-wrapper" style={{ backgroundColor: `${currentMiniVerse.color}20` }}>
          <span className="miniverse-chat-icon">{currentMiniVerse.icon}</span>
        </div>
        <div className="miniverse-chat-info">
          <div className="miniverse-chat-name-container">
            <h2 title={currentMiniVerse.name}>{currentMiniVerse.name}</h2>
            <span
              className="miniverse-chat-color-indicator"
              style={{ backgroundColor: currentMiniVerse.color }}
            />
          </div>
          <span className="miniverse-chat-domain">{currentMiniVerse.domain.replace(/_/g, ' ')}</span>
        </div>
        <div className="miniverse-chat-stats">
          {(currentMiniVerse.document_count || 0) > 0 && (
            <>
              <FileText size={14} />
              <span>{currentMiniVerse.document_count} doc{currentMiniVerse.document_count !== 1 ? 's' : ''}</span>
            </>
          )}
          {currentMiniVerse.urls && currentMiniVerse.urls.length > 0 && (
            <>
              <span className="stats-separator">•</span>
              <span>🔗 {currentMiniVerse.urls.length} URL{currentMiniVerse.urls.length !== 1 ? 's' : ''}</span>
            </>
          )}
          {currentMiniVerse.enable_web_search && (
            <>
              <span className="stats-separator">•</span>
              <span className="web-search-badge">🌐 Web</span>
            </>
          )}
        </div>
        <input
          type="file"
          ref={fileInputRef}
          onChange={handleFileUpload}
          style={{ display: 'none' }}
          accept=".pdf,.txt,.md,.doc,.docx"
        />
        <button
          className="miniverse-upload-button"
          onClick={() => fileInputRef.current?.click()}
          disabled={isUploading}
          title="Upload document"
        >
          {isUploading ? <Loader2 size={16} className="spinning" /> : <Upload size={16} />}
        </button>
      </div>

      <div className="miniverse-chat-messages">
        {messages.length === 0 ? (
          <div className="miniverse-chat-welcome">
            <span className="welcome-icon">{currentMiniVerse.icon}</span>
            <h3>Welcome to {currentMiniVerse.name}</h3>
            <p>{currentMiniVerse.description || `Ask questions about your ${currentMiniVerse.domain} knowledge base`}</p>
            {/* Show hints based on domain and current state */}
            {currentMiniVerse.domain === 'document_qa' && (currentMiniVerse.document_count || 0) === 0 && (
              <div className="welcome-hint">
                <Upload size={16} />
                <span>Upload a PDF or document to get started</span>
              </div>
            )}
            {currentMiniVerse.domain === 'url_qa' && (!currentMiniVerse.urls || currentMiniVerse.urls.length === 0) && (
              <div className="welcome-hint">
                <span>🔗</span>
                <span>Add a URL in settings to get started</span>
              </div>
            )}
            {/* Show ready state */}
            {((currentMiniVerse.document_count || 0) > 0 || (currentMiniVerse.urls?.length || 0) > 0) && (
              <div className="welcome-ready">
                <span>✨</span>
                <span>Your knowledge base is ready! Ask a question below.</span>
              </div>
            )}
          </div>
        ) : (
          messages.map((msg) => (
            <ChatMessage
              key={msg.id}
              message={{
                id: msg.id,
                role: msg.role,
                content: msg.content,
                timestamp: msg.timestamp,
                isStreaming: msg.isStreaming,
              }}
            />
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {showEnhanced && enhancedPrompt && (
        <div className="miniverse-enhanced-prompt">
          <div className="enhanced-prompt-header">
            <Sparkles size={14} />
            <span>Enhanced Prompt</span>
          </div>
          <p className="enhanced-prompt-text">{enhancedPrompt}</p>
          <div className="enhanced-prompt-actions">
            <button onClick={handleUseEnhanced}>Use Enhanced</button>
            <button onClick={() => setShowEnhanced(false)}>Keep Original</button>
          </div>
        </div>
      )}

      <div className="miniverse-chat-input-container">
        <div className="miniverse-chat-input-wrapper">
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={`Ask about your ${currentMiniVerse.domain} documents...`}
            disabled={isStreaming}
            rows={1}
          />
          <div className="miniverse-chat-input-actions">
            <button
              className="enhance-button"
              onClick={handleEnhancePrompt}
              disabled={!input.trim() || isEnhancing || isStreaming}
              title="Enhance prompt with AI"
            >
              {isEnhancing ? <Loader2 size={18} className="spinning" /> : <Sparkles size={18} />}
            </button>
            <button
              className="send-button"
              onClick={handleSend}
              disabled={!input.trim() || isStreaming}
              title="Send message"
            >
              {isStreaming ? <Loader2 size={18} className="spinning" /> : <Send size={18} />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

