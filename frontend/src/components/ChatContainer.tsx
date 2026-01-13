import React, { useEffect, useRef, useState } from 'react';
import { Trash2, Clock, Share2 } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { ChatMessage } from './ChatMessage';
import { ChatInput } from './ChatInput';
import { ModelSelector } from './ModelSelector';
import { Message, FileAttachment, Model, TokenUsage, ToolUsage } from '../types';
import { ToastContainer, ToastType } from './Toast';
import { isMultimodalModel, getDefaultMultimodalModel } from '../utils/modelInfo';
import { useNotification } from '../contexts/NotificationContext';
import { useAuth } from '../contexts/AuthContext';

export const ChatContainer: React.FC = () => {
  const { currentConversation, addMessages, updateMessageById, saveCompletedMessage, clearCurrentConversation, settings, updateSettings, toggleTemporaryMode } = useChat();
  const { confirm, success, error } = useNotification();
  const { authToken } = useAuth();
  const [isStreaming, setIsStreaming] = useState(false);
  const [isSearching, setIsSearching] = useState(false);
  const [isAgenticProcessing, setIsAgenticProcessing] = useState(false);
  const [currentToolUsages, setCurrentToolUsages] = useState<ToolUsage[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const [toasts, setToasts] = useState<Array<{ id: string; message: string; type: ToastType }>>([]);
  const shouldAutoScrollRef = useRef(true); // Track if we should auto-scroll
  const scrollTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  const addToast = (message: string, type: ToastType = 'info') => {
    const id = Date.now().toString();
    setToasts(prev => [...prev, { id, message, type }]);
  };

  const removeToast = (id: string) => {
    setToasts(prev => prev.filter(toast => toast.id !== id));
  };

  // Check if user is near the bottom of the scroll container
  const isNearBottom = () => {
    const container = messagesContainerRef.current;
    if (!container) return true;

    const threshold = 150; // pixels from bottom
    const position = container.scrollHeight - container.scrollTop - container.clientHeight;
    return position < threshold;
  };

  // Handle scroll events to detect if user scrolled up manually
  const handleScroll = () => {
    shouldAutoScrollRef.current = isNearBottom();
  };

  useEffect(() => {
    // Only auto-scroll if user hasn't scrolled up manually
    if (shouldAutoScrollRef.current) {
      // Debounce scroll calls during streaming to prevent conflicts
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }

      scrollTimeoutRef.current = setTimeout(() => {
        scrollToBottom();
      }, isStreaming ? 100 : 0); // Small delay during streaming
    }

    return () => {
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }
    };
  }, [currentConversation?.messages, isStreaming]);

  const scrollToBottom = () => {
    // Always use smooth scroll for better UX
    messagesEndRef.current?.scrollIntoView({
      behavior: 'smooth',
      block: 'end'
    });
  };

  const handleSendMessage = async (content: string, attachments?: FileAttachment[]) => {
    if (!currentConversation) return;

    // Check if there are any image attachments
    const hasImages = attachments?.some(file => file.isImage) || false;
    let modelToUse = settings.model;

    // If there are images and current model is not multimodal, switch to a multimodal model
    if (hasImages && !isMultimodalModel(settings.model)) {
      // Fetch available models to find a multimodal one
      try {
        const response = await fetch('/api/models', { credentials: 'include' });
        if (response.ok) {
          const data = await response.json();
          const models: Model[] = data.models || [];
          const multimodalModel = getDefaultMultimodalModel(models);

          if (multimodalModel) {
            modelToUse = multimodalModel;
            // Update settings to use the multimodal model
            updateSettings({ model: multimodalModel });
            // Show notification to user
            addToast(
              `Switched to ${multimodalModel} because images require a multimodal model`,
              'info'
            );
          } else {
            // No multimodal model available
            addToast(
              'No multimodal model available. Images may not be processed correctly.',
              'warning'
            );
          }
        }
      } catch (error) {
        console.error('Error fetching models for multimodal check:', error);
      }
    }

    // Build the message content with file attachments for API
    let messageContent = content;
    let displayContent = content; // Content to show in UI (without file content)

    // RAG (Retrieval Augmented Generation) - for large files
    let useRag = false;
    let ragDocIds: string[] = [];

    if (attachments && attachments.length > 0) {
      // Debug: Log all attachments and their RAG status
      console.log('=== ATTACHMENT DEBUG ===');
      attachments.forEach((file, idx) => {
        console.log(`Attachment ${idx}: ${file.filename}`, {
          isImage: file.isImage,
          hasText: !!file.text,
          textLength: file.text?.length || 0,
          useRag: file.useRag,
          ragIndexed: file.ragIndexed,
          ragDocId: file.ragDocId,
        });
      });

      // Separate document attachments from image attachments
      const documentAttachments = attachments.filter(file => !file.isImage && file.text);

      // Check if any files should use RAG (must have useRag=true, ragIndexed=true, and ragDocId)
      const ragAttachments = documentAttachments.filter(file => file.useRag && file.ragIndexed && file.ragDocId);
      // Normal files = files that don't use RAG OR files where RAG was requested but failed to index
      const normalAttachments = documentAttachments.filter(file => !file.useRag || (file.useRag && !file.ragIndexed));

      console.log(`RAG attachments: ${ragAttachments.length}, Normal attachments: ${normalAttachments.length}`);
      if (normalAttachments.length > 0 && normalAttachments.some(f => f.useRag)) {
        console.warn('⚠️ Some files requested RAG but were not indexed - falling back to full text');
      }

      if (ragAttachments.length > 0) {
        useRag = true;
        ragDocIds = ragAttachments.map(file => file.ragDocId!);
        console.log(`📚 Using RAG for ${ragAttachments.length} document(s):`, ragDocIds);
      }

      // For normal (small) files, include full content in message
      if (normalAttachments.length > 0) {
        const fileContents = normalAttachments.map((file, index) => {
          return `\n\n══════════════════════════════════════════════════════════════
FILE ${index + 1} OF ${normalAttachments.length}: ${file.filename}
══════════════════════════════════════════════════════════════
${file.text}
══════════════════════════════════════════════════════════════
END OF FILE ${index + 1}: ${file.filename}
══════════════════════════════════════════════════════════════`;
        }).join('\n');

        // Add instruction prefix with explicit multi-file handling for the model
        const isMultipleFiles = normalAttachments.length > 1;
        const fileList = normalAttachments.map((f, i) => `${i + 1}. ${f.filename}`).join('\n');

        const documentPrefix = isMultipleFiles
          ? `\n\n[IMPORTANT: The user has uploaded ${normalAttachments.length} files. You MUST analyze and address ALL of them in your response:\n${fileList}\n\nFor each file, provide relevant insights and clearly indicate which information comes from which file. Do not focus on just one file - cover all of them.]`
          : "\n\n[Use the following provided document information to answer the user's request accurately:]";

        // Full content for API (includes file content with instruction)
        messageContent = content
          ? `${content}${documentPrefix}${fileContents}`
          : `Please analyze the following ${isMultipleFiles ? normalAttachments.length + ' documents' : 'document'} and provide insights:${documentPrefix}${fileContents}`;
      }

      // For RAG files, just mention them in the prompt (context will be injected by backend)
      if (ragAttachments.length > 0 && normalAttachments.length === 0) {
        const ragFileNames = ragAttachments.map(f => f.filename).join(', ');
        const isMultipleRag = ragAttachments.length > 1;
        const ragFileList = ragAttachments.map((f, i) => `${i + 1}. ${f.filename}`).join('\n');

        const ragInstruction = isMultipleRag
          ? `\n\n[IMPORTANT: The user has uploaded ${ragAttachments.length} indexed documents:\n${ragFileList}\n\nYou MUST reference and analyze ALL of these files in your response. Clearly indicate which information comes from which file.]`
          : `\n\n[Reference the following indexed document: ${ragFileNames}]`;

        messageContent = content
          ? `${content}${ragInstruction}`
          : `Please analyze and answer questions about the following indexed document(s): ${ragFileNames}${ragInstruction}`;
      }

      // Display content for UI (only user's text, files shown as chips)
      displayContent = content || '';
    }

    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: messageContent,
      timestamp: Date.now(),
      attachments,
      displayContent, // Store what to display in UI
    };

    const assistantMessage: Message = {
      id: (Date.now() + 1).toString(),
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
      isStreaming: true,
    };

    // Capture the messages before adding them
    const messagesToSend = [...currentConversation.messages, userMessage];

    // Store the assistant message ID for updating
    const assistantMessageId = assistantMessage.id;

    // Add both messages in a single state update
    console.log('Adding user and assistant messages...');
    addMessages([userMessage, assistantMessage]);

    // Enable auto-scroll when starting a new message
    shouldAutoScrollRef.current = true;

    // Determine if agentic mode should be used - vLLM does not support agentic mode
    const useAgenticMode = settings.agenticMode && settings.inferenceBackend !== 'vllm';

    setIsStreaming(true);
    if (settings.webSearch && !useAgenticMode) {
      setIsSearching(true);
    }
    if (useAgenticMode) {
      setIsAgenticProcessing(true);
      setCurrentToolUsages([]);
    }

    // Create a new AbortController for this request
    abortControllerRef.current = new AbortController();

    // Variables to track accumulated content (declared outside try block for catch access)
    let accumulatedContent = '';
    let accumulatedThinking = '';
    let tokenUsage: TokenUsage | undefined = undefined;
    let toolUsages: ToolUsage[] = [];

    try {
      console.log('=== FRONTEND DEBUG: Sending message ===');
      console.log('Messages to send:', messagesToSend);
      console.log('Model:', modelToUse);
      console.log('Agentic mode:', useAgenticMode, '(setting:', settings.agenticMode, ', backend:', settings.inferenceBackend, ')');
      console.log('RAG enabled:', useRag, 'Doc IDs:', ragDocIds);
      const endpoint = useAgenticMode ? '/api/chat/agentic/stream' : '/api/chat/stream';
      const requestBody = useAgenticMode
        ? {
            messages: messagesToSend,
            model: modelToUse, // Use the selected model for agentic mode
            conversationId: currentConversation?.id,
          }
        : {
            messages: messagesToSend,
            model: modelToUse,
            webSearch: settings.webSearch || false,
            temperature: settings.temperature ?? 0.3,
            ragEnabled: useRag,
            ragDocIds: ragDocIds,
            conversationId: currentConversation?.id,
            // Inference backend settings
            inferenceBackend: settings.inferenceBackend || 'ollama',
            vllmBaseUrl: settings.vllmBaseUrl || 'http://localhost:8000/v1',
            vllmModel: settings.vllmModel || 'Qwen/Qwen3-32B-AWQ',
          };

      const response = await fetch(endpoint, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody),
        signal: abortControllerRef.current.signal,
      });

      console.log('Response status:', response.status);
      console.log('Response ok:', response.ok);

      if (!response.ok) {
        throw new Error('Failed to get response');
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      let chunkCount = 0;

      console.log('Starting to read stream...');

      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) {
            console.log('Stream done, total chunks:', chunkCount);
            break;
          }

          const chunk = decoder.decode(value);
          console.log('Raw chunk:', chunk);
          const lines = chunk.split('\n');

          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const data = line.slice(6);
              console.log('Data line:', data);

              if (data === '[DONE]') {
                console.log('Received [DONE] signal');
                continue;
              }

              try {
                const parsed = JSON.parse(data);
                console.log('=== DEBUG: Parsed data ===', parsed);

                // Handle auto-selected model notification (both modes)
                if (parsed.modelSelected && parsed.autoSelected) {
                  console.log('🤖 Auto-selected model:', parsed.modelSelected);
                  addToast(
                    `Auto-selected model: ${parsed.modelSelected}`,
                    'info'
                  );
                }

                // Handle agentic mode events
                if (useAgenticMode) {
                  // Handle tool usage notification
                  if (parsed.toolUse) {
                    console.log('🔧 Tool being used:', parsed.toolUse.name);
                    const newToolUsage: ToolUsage = {
                      name: parsed.toolUse.name,
                      input: parsed.toolUse.input,
                      status: 'running'
                    };
                    toolUsages = [...toolUsages, newToolUsage];
                    setCurrentToolUsages([...toolUsages]);
                    setIsSearching(true); // Show searching indicator
                  }

                  // Handle tool result
                  if (parsed.toolResult) {
                    console.log('✓ Tool result received:', parsed.toolResult.name);
                    toolUsages = toolUsages.map(t =>
                      t.name === parsed.toolResult.name && t.status === 'running'
                        ? { ...t, result: parsed.toolResult.result, status: 'complete' as const }
                        : t
                    );
                    setCurrentToolUsages([...toolUsages]);
                    setIsSearching(false); // Stop searching indicator
                  }

                  // Handle content in agentic mode
                  if (parsed.content) {
                    chunkCount++;
                    accumulatedContent += parsed.content;
                    updateMessageById(assistantMessageId, {
                      content: accumulatedContent,
                      toolUsages: toolUsages.length > 0 ? toolUsages : undefined,
                      isAgentic: true
                    });
                  }

                  // Handle done signal in agentic mode
                  if (parsed.done) {
                    console.log('Agentic mode: Stream complete');
                    setIsAgenticProcessing(false);
                  }
                } else {
                  // Standard mode handling
                  console.log('DEBUG: Has thinking?', 'thinking' in parsed, 'Value:', parsed.thinking);
                  console.log('DEBUG: Has content?', 'content' in parsed, 'Value:', parsed.content);

                  // Handle search results - just stop the search animation
                  if (parsed.searchResults) {
                    console.log('Received search results:', parsed.searchResults);
                    setIsSearching(false);
                  }

                  // Handle thinking/reasoning content
                  if (parsed.thinking) {
                    accumulatedThinking += parsed.thinking;
                    console.log('✓ DEBUG: Received thinking chunk:', parsed.thinking);
                    console.log('✓ DEBUG: Accumulated thinking so far:', accumulatedThinking);
                    // Update UI with thinking content
                    updateMessageById(assistantMessageId, {
                      content: accumulatedContent,
                      thinking: accumulatedThinking
                    });
                    console.log('✓ DEBUG: Updated message with thinking');
                  }

                  if (parsed.content) {
                    chunkCount++;
                    accumulatedContent += parsed.content;
                    console.log(`Chunk ${chunkCount}: "${parsed.content}"`);
                    console.log('Accumulated content:', accumulatedContent);
                    // Update UI only - do NOT save to backend yet
                    updateMessageById(assistantMessageId, {
                      content: accumulatedContent,
                      thinking: accumulatedThinking
                    });
                  }

                  // Handle token usage data
                  if (parsed.tokenUsage) {
                    console.log('✓ DEBUG: Received token usage:', parsed.tokenUsage);
                    tokenUsage = parsed.tokenUsage;
                  }
                }

                if (parsed.error) {
                  console.error('Server error:', parsed.error);
                  updateMessageById(assistantMessageId, { content: `Error: ${parsed.error}` });
                  setIsSearching(false);
                  setIsAgenticProcessing(false);
                }
              } catch (e) {
                console.error('Error parsing chunk:', e, 'Data:', data);
              }
            }
          }
        }
      } else {
        console.error('No reader available');
      }

      console.log('=== FRONTEND DEBUG: Complete ===');
      console.log('Final accumulated content:', accumulatedContent);
      console.log('Final accumulated thinking:', accumulatedThinking);
      console.log('Token usage:', tokenUsage);
      console.log('Tool usages:', toolUsages);

      // Mark streaming as complete and update with token usage
      updateMessageById(assistantMessageId, {
        isStreaming: false,
        tokenUsage,
        toolUsages: toolUsages.length > 0 ? toolUsages : undefined,
        isAgentic: useAgenticMode || undefined
      });

      // Save the complete assistant message to backend ONCE after streaming is done
      if (currentConversation && accumulatedContent.length > 0) {
        const completedMessage: Message = {
          id: assistantMessageId,
          role: 'assistant',
          content: accumulatedContent,
          timestamp: Date.now(),
          thinking: accumulatedThinking || undefined,
          isStreaming: false,
          tokenUsage,
          toolUsages: toolUsages.length > 0 ? toolUsages : undefined,
          isAgentic: useAgenticMode || undefined,
        };
        console.log('Saving completed assistant message to backend...');
        await saveCompletedMessage(currentConversation.id, completedMessage);
      }
    } catch (error) {
      // Check if this was an abort (user stopped generation)
      if (error instanceof Error && error.name === 'AbortError') {
        console.log('Generation stopped by user');
        // Mark streaming as complete
        updateMessageById(assistantMessageId, { isStreaming: false });

        // Save the partial content if there's any
        if (currentConversation && accumulatedContent.length > 0) {
          const partialMessage: Message = {
            id: assistantMessageId,
            role: 'assistant',
            content: accumulatedContent,
            timestamp: Date.now(),
            thinking: accumulatedThinking || undefined,
            isStreaming: false,
            toolUsages: toolUsages.length > 0 ? toolUsages : undefined,
            isAgentic: useAgenticMode || undefined,
          };
          console.log('Saving partial assistant message to backend...');
          await saveCompletedMessage(currentConversation.id, partialMessage);
        }
      } else {
        console.error('Error sending message:', error);
        updateMessageById(assistantMessageId, {
          content: 'Sorry, there was an error processing your request.',
          isStreaming: false
        });
      }
    } finally {
      setIsStreaming(false);
      setIsSearching(false);
      setIsAgenticProcessing(false);
      setCurrentToolUsages([]);
      abortControllerRef.current = null;
    }
  };

  const handleStopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  };

  const handleClearChat = async () => {
    const confirmed = await confirm({
      title: 'Clear Conversation',
      message: 'Are you sure you want to clear this conversation? This action cannot be undone.',
      confirmText: 'Clear',
      cancelText: 'Cancel',
      variant: 'danger',
    });

    if (confirmed) {
      clearCurrentConversation();
    }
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

  const handleShare = async () => {
    if (!currentConversation) return;

    try {
      const response = await fetch(`/api/conversations/${currentConversation.id}/share`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`,
        },
      });

      const data = await response.json();

      if (data.success) {
        const shareUrl = `${window.location.origin}${data.shareUrl}`;
        const copied = await copyToClipboard(shareUrl);
        if (copied) {
          success('Share link copied to clipboard!');
        } else {
          // If copy failed, show the URL in the message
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

  if (!currentConversation) {
    return (
      <div className="chat-container">
        <div className="empty-chat">
          <h2>Welcome to ChatApp</h2>
          <p>Start a new conversation to begin chatting</p>
        </div>
      </div>
    );
  }

  return (
    <>
      <div className="chat-container">
        <div className="chat-header">
          <div className="chat-header-left">
            <ModelSelector />
          </div>
          <div className="chat-header-actions">
            <button
              className={`temporary-mode-button ${currentConversation.isTemporary ? 'active' : ''}`}
              onClick={toggleTemporaryMode}
              title={currentConversation.isTemporary ? 'Temporary mode (not saved)' : 'Click to enable temporary mode'}
            >
              <Clock size={18} />
              <span>{currentConversation.isTemporary ? 'Temporary' : 'Saved'}</span>
            </button>
            <button
              className="share-header-button"
              onClick={handleShare}
              title="Share conversation"
              disabled={currentConversation.messages.length === 0}
            >
              <Share2 size={18} />
              <span>Share</span>
            </button>
            <button
              className="clear-button"
              onClick={handleClearChat}
              title="Clear conversation"
            >
              <Trash2 size={18} />
              <span>Clear</span>
            </button>
          </div>
        </div>

        <div className="messages-container" ref={messagesContainerRef} onScroll={handleScroll}>
          {currentConversation.messages.length === 0 ? (
            <div className="empty-messages">
              <p>No messages yet. Start the conversation!</p>
            </div>
          ) : (
            currentConversation.messages.map((message) => (
              <ChatMessage
                key={message.id}
                message={message}
                model={settings.model}
                conversationId={currentConversation.id}
              />
            ))
          )}
          {isAgenticProcessing && (
            <div className="agentic-indicator">
              <div className="agentic-animation">
                <div className="agentic-spinner"></div>
                <div className="agentic-status">
                  {currentToolUsages.length === 0 ? (
                    <span className="agentic-label">🤔 Agent thinking...</span>
                  ) : (
                    <>
                      <span className="agentic-label">Agent working...</span>
                      {currentToolUsages.map((tool, idx) => (
                        <div key={idx} className={`tool-status ${tool.status}`}>
                          <span className="tool-name">🔧 {tool.name}</span>
                          <span className="tool-status-text">
                            {tool.status === 'running' ? 'Running...' : '✓ Complete'}
                          </span>
                        </div>
                      ))}
                    </>
                  )}
                </div>
              </div>
            </div>
          )}
          {isSearching && !isAgenticProcessing && (
            <div className="web-search-indicator">
              <div className="search-animation">
                <div className="search-spinner"></div>
                <span>Searching the web...</span>
              </div>
            </div>
          )}
          {isStreaming && !isSearching && !isAgenticProcessing && (
            <div className="streaming-indicator">
              <div className="typing-dots">
                <span></span>
                <span></span>
                <span></span>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <ChatInput
          onSend={handleSendMessage}
          disabled={isStreaming}
          conversationId={currentConversation.id}
          isStreaming={isStreaming}
          onStop={handleStopGeneration}
        />
      </div>
      <ToastContainer toasts={toasts} onRemove={removeToast} />
    </>
  );
};

