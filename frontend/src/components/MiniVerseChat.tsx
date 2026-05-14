import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Send, Sparkles, Loader2, FileText, Upload, Link, ChevronDown, ChevronRight, Brain, Square } from 'lucide-react';
import { useMiniVerse } from '../contexts/MiniVerseContext';
import { useChat } from '../contexts/ChatContext';
import { useAuth } from '../contexts/AuthContext';
import { useTranslation } from '../i18n/useTranslation';
import { MiniVerseMessage, TokenUsage } from '../types';
import { ChatMessage } from './ChatMessage';

export const MiniVerseChat: React.FC = () => {
  const {
    currentMiniVerse,
    currentConversation,
    addMessage,
    updateLastMessage,
    updateLastMessageThinking,
    finalizeLastMessage,
    enhancePrompt,
    createConversation,
    savePendingConversation,
  } = useMiniVerse();
  const { settings, updateSettings } = useChat();
  const { } = useAuth();
  const { t } = useTranslation();

  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [isEnhancing, setIsEnhancing] = useState(false);
  const [showEnhanced, setShowEnhanced] = useState(false);
  const [enhancedPrompt, setEnhancedPrompt] = useState('');
  const [showKnowledgeBase, setShowKnowledgeBase] = useState(false);

  // Ref for debouncing to prevent double-clicks
  const lastSendRef = useRef<number>(0);
  const lastEnhanceRef = useRef<number>(0);
  const DEBOUNCE_MS = 300;

  const inputRef = useRef<HTMLTextAreaElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  // Track which conversation initiated the streaming to ensure conversation-independent state
  const streamingConversationIdRef = useRef<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const currentConvId = currentConversation?.id ?? null;
    const streamingConvId = streamingConversationIdRef.current;

    // Reset streaming state only if the user actually switched to a DIFFERENT conversation
    // Ignore cases where a 'pending_' ID turned into a real UUID (same conversation being saved)
    if (streamingConvId && currentConvId !== streamingConvId) {
      const isStillSameConv = streamingConvId.startsWith('pending_') && !currentConvId?.startsWith('pending_');

      if (!isStillSameConv) {
        console.log(`[MiniVerse Streaming] Switched from ${streamingConvId} to ${currentConvId}, resetting states`);
        setIsStreaming(false);
        // Abort on conversation switch if streaming
        if (abortControllerRef.current) {
          abortControllerRef.current.abort();
          abortControllerRef.current = null;
        }
      } else {
        // Just update the reference to the new ID to follow the conversation
        streamingConversationIdRef.current = currentConvId;
      }
    }
  }, [currentConversation?.id]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [currentConversation?.messages]);

  const handleEnhancePrompt = useCallback(async () => {
    // Debounce to prevent double-clicks
    const now = Date.now();
    if (now - lastEnhanceRef.current < DEBOUNCE_MS) return;
    lastEnhanceRef.current = now;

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
  }, [input, currentMiniVerse, isEnhancing, enhancePrompt, settings.model]);

  const handleUseEnhanced = useCallback(() => {
    setInput(enhancedPrompt);
    setShowEnhanced(false);
    setEnhancedPrompt('');
    inputRef.current?.focus();
  }, [enhancedPrompt]);

  const toggleReasoning = useCallback(() => {
    updateSettings({ enableReasoning: settings.enableReasoning === false });
  }, [settings.enableReasoning, updateSettings]);

  const handleStopGeneration = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
      setIsStreaming(false);
    }
  }, []);

  const handleSend = useCallback(async () => {
    // Debounce to prevent double-clicks
    const now = Date.now();
    if (now - lastSendRef.current < DEBOUNCE_MS) return;
    lastSendRef.current = now;

    if (!input.trim() || isStreaming || !currentMiniVerse) return;

    const userMessage: MiniVerseMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: input,
      timestamp: Date.now(),
    };

    // Add placeholder assistant message
    const assistantMessage: MiniVerseMessage = {
      id: crypto.randomUUID(),
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
      isStreaming: true,
    };

    // Create conversation if needed, passing initial messages so they're included immediately
    let convId: string | undefined = currentConversation?.id;
    let isNewPendingConversation = false;
    const conversationTitle = input.slice(0, 50);

    if (!convId) {
      // When creating a new conversation, include the messages upfront
      // This ensures they're part of the initial state and render immediately
      // saveToBackend is false by default, so conversation won't appear in sidebar yet
      const newConvId = await createConversation(
        currentMiniVerse.id,
        conversationTitle,
        [userMessage, assistantMessage],
        true // Save to backend immediately
      );
      convId = newConvId ?? undefined;
      isNewPendingConversation = false;  // Conversation is already saved
    } else {
      // For existing conversations, add messages normally
      addMessage(userMessage);
      addMessage(assistantMessage);
    }

    setInput('');
    setShowEnhanced(false);
    setEnhancedPrompt('');

    // Track which conversation initiated this streaming session
    // This ensures streaming indicators are conversation-specific
    streamingConversationIdRef.current = convId ?? null;
    setIsStreaming(true);

    // Initialize AbortController
    const abortController = new AbortController();
    abortControllerRef.current = abortController;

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
        },
        signal: abortController.signal,
        body: JSON.stringify({
          messages,
          model: settings.model,
          temperature: settings.temperature || 0.3,
          conversationId: convId,
          userMessageId: userMessage.id,  // Pass user message ID for persistence
          assistantMessageId: assistantMessage.id, // Pass assistant message ID to prevent duplicates
          useRag: true,
          enableReasoning: settings.enableReasoning !== false,
        }),
      });

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();

      // Track token usage from the stream
      let tokenUsage: TokenUsage | undefined;

      while (reader) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              // Handle thinking/reasoning content
              // Pass conversationId to ensure updates go to the correct conversation
              // even if user switches to a different conversation during streaming
              if (data.thinking) {
                updateLastMessageThinking(data.thinking, convId);
              }
              if (data.content) {
                updateLastMessage(data.content, convId);
              }
              // Capture token usage from the stream
              if (data.tokenUsage) {
                console.log('✓ DEBUG: Mini Verse received token usage:', data.tokenUsage);
                tokenUsage = data.tokenUsage;
              }
            } catch { }
          }
        }
      }

      // Finalize the message with token usage and mark streaming as complete
      // Pass conversationId to ensure the correct conversation is updated
      finalizeLastMessage({
        isStreaming: false,
        tokenUsage,
      }, convId);

      // If this was a new pending conversation, save it to the backend now that AI has responded
      // This makes the conversation appear in the sidebar
      if (isNewPendingConversation && convId) {
        console.log('Saving pending conversation after AI response:', convId);
        await savePendingConversation(convId, currentMiniVerse.id, conversationTitle);
      }
    } catch (error) {
      console.error('Chat error:', error);
      // Still finalize the message on error - pass convId to update correct conversation
      finalizeLastMessage({ isStreaming: false }, convId);
    } finally {
      setIsStreaming(false);
      // Clear the streaming conversation ID and abort controller when streaming completes
      streamingConversationIdRef.current = null;
      if (abortControllerRef.current === abortController) {
        abortControllerRef.current = null;
      }
    }
  }, [input, isStreaming, currentMiniVerse, currentConversation, createConversation, addMessage, updateLastMessage, updateLastMessageThinking, finalizeLastMessage, savePendingConversation, settings.model, settings.temperature, settings.enableReasoning]);

  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }, [handleSend]);

  if (!currentMiniVerse) {
    return (
      <div className="miniverse-chat-empty">
        <div className="miniverse-chat-empty-content">
          <span className="miniverse-chat-empty-icon">🌐</span>
          <h2>{t.selectMiniVerse}</h2>
          <p>{t.chooseMiniVerseFromSidebar}</p>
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
            <h2 title={currentMiniVerse.name} dir="auto">{currentMiniVerse.name}</h2>
            <span
              className="miniverse-chat-color-indicator"
              style={{ backgroundColor: currentMiniVerse.color }}
            />
          </div>
          <span className="miniverse-chat-domain">{currentMiniVerse.domain.replace(/_/g, ' ')}</span>
        </div>
        <div className="miniverse-chat-stats">
          {currentMiniVerse.documents && currentMiniVerse.documents.length > 0 && (
            <>
              <FileText size={14} />
              <span>{currentMiniVerse.documents.length} {t.docs}</span>
            </>
          )}
          {currentMiniVerse.urls && currentMiniVerse.urls.length > 0 && (
            <>
              {currentMiniVerse.documents && currentMiniVerse.documents.length > 0 && (
                <span className="stats-separator">•</span>
              )}
              <Link size={14} />
              <span>{currentMiniVerse.urls.length} {t.docCapabilityUrls}</span>
            </>
          )}
          {currentMiniVerse.enable_web_search && (
            <>
              <span className="stats-separator">•</span>
              <span className="web-search-badge">🌐 {t.docCapabilityWeb}</span>
            </>
          )}
        </div>
      </div>

      <div className="miniverse-chat-messages" role="log" aria-live="polite" aria-label="Chat messages">
        {messages.length === 0 ? (
          <div className="miniverse-chat-welcome">
            {/* Show knowledge base contents at the top */}
            {((currentMiniVerse.documents && currentMiniVerse.documents.length > 0) ||
              (currentMiniVerse.urls && currentMiniVerse.urls.length > 0)) && (
                <div className="miniverse-knowledge-base">
                  <button
                    type="button"
                    className="knowledge-base-toggle"
                    onClick={() => setShowKnowledgeBase(!showKnowledgeBase)}
                    aria-expanded={showKnowledgeBase}
                  >
                    {showKnowledgeBase ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                    <span>{t.indexedKnowledgeBase}</span>
                    <span className="knowledge-count">
                      {(currentMiniVerse.documents?.length || 0) + (currentMiniVerse.urls?.length || 0)} {t.items}
                    </span>
                  </button>
                  {showKnowledgeBase && (
                    <div className="knowledge-base-content">
                      {/* Documents list */}
                      {currentMiniVerse.documents && currentMiniVerse.documents.length > 0 && (
                        <div className="knowledge-section">
                          <div className="knowledge-section-header">
                            <FileText size={14} />
                            <span>{t.documentsCount} ({currentMiniVerse.documents.length})</span>
                          </div>
                          <ul className="knowledge-list">
                            {currentMiniVerse.documents.map((doc) => (
                              <li key={doc.doc_id} className="knowledge-item document-item">
                                <FileText size={12} />
                                <span className="item-name" title={doc.filename}>{doc.filename}</span>
                                <span className="item-meta">{doc.chunk_count} {t.chunks}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {/* URLs list */}
                      {currentMiniVerse.urls && currentMiniVerse.urls.length > 0 && (
                        <div className="knowledge-section">
                          <div className="knowledge-section-header">
                            <Link size={14} />
                            <span>{t.urlsCount} ({currentMiniVerse.urls.length})</span>
                          </div>
                          <ul className="knowledge-list">
                            {currentMiniVerse.urls.map((url) => (
                              <li key={url.id} className="knowledge-item url-item">
                                <Link size={12} />
                                <span className="item-name" title={url.url}>{url.title || url.url}</span>
                                <span className={`item-status ${url.status}`}>{url.status}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            <span className="welcome-icon" aria-hidden="true">{currentMiniVerse.icon}</span>
            <h3 dir="auto">{t.welcomeTo} {currentMiniVerse.name}</h3>
            <p dir="auto">{currentMiniVerse.description || t.askAboutKnowledgeBase}</p>
            {/* Show hints based on domain and current state */}
            {currentMiniVerse.domain === 'document_qa' && (!currentMiniVerse.documents || currentMiniVerse.documents.length === 0) && (
              <div className="welcome-hint">
                <Upload size={16} aria-hidden="true" />
                <span>{t.uploadDocToStart}</span>
              </div>
            )}
            {currentMiniVerse.domain === 'url_qa' && (!currentMiniVerse.urls || currentMiniVerse.urls.length === 0) && (
              <div className="welcome-hint">
                <span aria-hidden="true">🔗</span>
                <span>{t.addUrlToStart}</span>
              </div>
            )}
            {/* Show ready state */}
            {((currentMiniVerse.documents && currentMiniVerse.documents.length > 0) ||
              (currentMiniVerse.urls && currentMiniVerse.urls.length > 0)) && (
                <div className="welcome-ready">
                  <span aria-hidden="true">✨</span>
                  <span>{t.knowledgeBaseReady}</span>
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
                tokenUsage: msg.tokenUsage,
                thinking: msg.thinking,
              }}
              model={settings.model}
            />
          ))
        )}
        {/* Streaming indicator - typing animation */}
        {isStreaming && (
          <div className="miniverse-streaming-indicator">
            <div className="typing-dots">
              <span></span>
              <span></span>
              <span></span>
            </div>
            <span className="streaming-text">{t.generatingResponse}</span>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {showEnhanced && enhancedPrompt && (
        <div className="miniverse-enhanced-prompt" role="dialog" aria-label="Enhanced prompt suggestion">
          <div className="enhanced-prompt-header">
            <Sparkles size={14} aria-hidden="true" />
            <span>{t.enhancedPrompt}</span>
          </div>
          <p className="enhanced-prompt-text" dir="auto">{enhancedPrompt}</p>
          <div className="enhanced-prompt-actions" role="group" aria-label="Enhanced prompt actions">
            <button type="button" onClick={handleUseEnhanced} aria-label="Use enhanced prompt">
              {t.useEnhanced}
            </button>
            <button type="button" onClick={() => setShowEnhanced(false)} aria-label="Keep original prompt">
              {t.keepOriginal}
            </button>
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
            placeholder={t.askAboutKnowledgeBase}
            disabled={isStreaming}
            rows={1}
            aria-label="Message input"
            aria-describedby="chat-input-hint"
            dir="auto"
          />
          <span id="chat-input-hint" className="sr-only">Press Enter to send, Shift+Enter for new line</span>
          <div className="miniverse-chat-input-actions" role="group" aria-label="Message actions">
            <button
              type="button"
              className={`reasoning-toggle ${settings.enableReasoning !== false ? 'active' : ''}`}
              onClick={toggleReasoning}
              disabled={isStreaming}
              title={settings.enableReasoning !== false ? t.enabled : t.disabled}
            >
              <Brain size={18} />
            </button>
            <button
              type="button"
              className={`enhance-button ${isEnhancing ? 'loading' : ''}`}
              onClick={handleEnhancePrompt}
              disabled={!input.trim() || isEnhancing || isStreaming}
              title={t.enhancePromptTooltip}
              aria-label={t.enhancePromptTooltip}
              aria-busy={isEnhancing}
            >
              {isEnhancing ? <Loader2 size={18} className="spinning" /> : <Sparkles size={18} />}
            </button>
            {isStreaming ? (
              <button
                type="button"
                className="stop-button"
                onClick={handleStopGeneration}
                title={t.stopGeneration}
                aria-label={t.stopGeneration}
              >
                <Square size={16} fill="currentColor" />
              </button>
            ) : (
              <button
                type="button"
                className="send-button"
                onClick={handleSend}
                disabled={!input.trim()}
                title={t.sendMessageTooltip}
                aria-label={t.sendMessageTooltip}
              >
                <Send size={18} />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

