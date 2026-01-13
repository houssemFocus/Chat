import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { Conversation, Message, Settings, TokenUsage, ToolUsage } from '../types';
import { useAuth } from './AuthContext';

interface ChatContextType {
  conversations: Conversation[];
  currentConversation: Conversation | null;
  settings: Settings;
  isLoading: boolean;
  createNewConversation: () => void;
  selectConversation: (id: string) => void;
  deleteConversation: (id: string) => void;
  addMessage: (message: Message) => void;
  addMessages: (messages: Message[]) => void;
  updateLastMessage: (content: string) => void;
  updateMessageById: (messageId: string, updates: { content?: string; thinking?: string; isStreaming?: boolean; tokenUsage?: TokenUsage; toolUsages?: ToolUsage[]; isAgentic?: boolean }) => void;
  saveCompletedMessage: (conversationId: string, message: Message) => Promise<void>;
  updateSettings: (settings: Partial<Settings>) => void;
  clearCurrentConversation: () => void;
  loadConversations: () => Promise<void>;
  toggleTemporaryMode: () => void;
}

const ChatContext = createContext<ChatContextType | undefined>(undefined);

const STORAGE_KEYS = {
  SETTINGS: 'chatapp_settings',
};

const DEFAULT_SETTINGS: Settings = {
  apiKey: '',  // No API key needed for local Ollama
  baseUrl: 'http://localhost:11434',
  model: 'gpt-oss:latest',
  theme: 'light',
  language: 'en', // Default: English
  webSearch: false,
  temperature: 0.3, // Default: Focused
  agenticMode: false, // Use Google ADK agentic mode
  inferenceBackend: 'ollama', // Default: Ollama
  vllmBaseUrl: 'http://localhost:8000/v1', // Default vLLM server URL
  vllmModel: 'Qwen/Qwen3-32B-AWQ', // Default vLLM model
};

// Helper function to get auth headers
const getAuthHeaders = (token: string | null) => {
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
};

// Helper function to get fetch options with credentials
const getFetchOptions = (token: string | null, options: RequestInit = {}) => {
  return {
    ...options,
    credentials: 'include' as RequestCredentials,
    headers: {
      ...getAuthHeaders(token),
      ...(options.headers || {}),
    },
  };
};

export const ChatProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const { authToken, isAuthenticated } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [currentConversation, setCurrentConversation] = useState<Conversation | null>(null);
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [isLoading, setIsLoading] = useState(false);

  // Load conversations from backend when user is authenticated
  useEffect(() => {
    if (isAuthenticated && authToken) {
      loadConversations();
    } else {
      // Clear conversations when not authenticated
      setConversations([]);
      setCurrentConversation(null);
    }
  }, [isAuthenticated, authToken]);

  // Load settings from localStorage
  useEffect(() => {
    const savedSettings = localStorage.getItem(STORAGE_KEYS.SETTINGS);
    if (savedSettings) {
      setSettings(JSON.parse(savedSettings));
    }
  }, []);

  // Save settings to localStorage
  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.SETTINGS, JSON.stringify(settings));
  }, [settings]);

  // Apply theme to document
  useEffect(() => {
    const theme = settings.theme || 'dark';
    document.documentElement.setAttribute('data-theme', theme);
  }, [settings.theme]);

  const loadConversations = async () => {
    if (!authToken) return;

    try {
      setIsLoading(true);
      const response = await fetch('/api/conversations', getFetchOptions(authToken));

      if (response.ok) {
        const data = await response.json();
        setConversations(data.conversations || []);
      } else {
        console.error('Failed to load conversations');
      }
    } catch (error) {
      console.error('Error loading conversations:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const createNewConversation = async () => {
    if (!authToken) return;

    const newConv: Conversation = {
      id: Date.now().toString(),
      title: 'New Chat',
      messages: [],
      createdAt: Date.now(),
      updatedAt: Date.now(),
      isTemporary: false, // Start as non-temporary by default
    };

    // Don't save to backend yet - will be saved when first message is sent
    // This allows users to toggle temporary mode before sending messages
    setConversations(prev => [newConv, ...prev]);
    setCurrentConversation(newConv);
  };

  const selectConversation = async (id: string) => {
    if (!authToken) return;

    // Check if conversation is already loaded
    const localConv = conversations.find(c => c.id === id);
    if (localConv && localConv.messages && localConv.messages.length > 0) {
      setCurrentConversation(localConv);
      return;
    }

    try {
      setIsLoading(true);
      const response = await fetch(`/api/conversations/${id}`, getFetchOptions(authToken));

      if (response.ok) {
        const data = await response.json();
        const fullConv = data.conversation;

        // Update conversations list with full data
        setConversations(prev =>
          prev.map(c => c.id === id ? fullConv : c)
        );
        setCurrentConversation(fullConv);
      } else {
        console.error('Failed to load conversation');
      }
    } catch (error) {
      console.error('Error loading conversation:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const deleteConversation = async (id: string) => {
    if (!authToken) return;

    try {
      const response = await fetch(`/api/conversations/${id}`, getFetchOptions(authToken, {
        method: 'DELETE',
      }));

      // Remove from UI regardless of response status
      // This handles: success, 404 (already deleted/never existed), etc.
      if (response.ok || response.status === 404) {
        setConversations(prev => prev.filter(c => c.id !== id));
        if (currentConversation?.id === id) {
          setCurrentConversation(null);
        }
      } else {
        console.error('Failed to delete conversation:', response.status);
      }
    } catch (error) {
      console.error('Error deleting conversation:', error);
      // Still try to remove from UI on network errors for better UX
      setConversations(prev => prev.filter(c => c.id !== id));
      if (currentConversation?.id === id) {
        setCurrentConversation(null);
      }
    }
  };

  // Helper function to generate conversation title from first user message using AI
  const generateTitle = async (message: Message): Promise<string> => {
    // Use displayContent if available (excludes file content), otherwise use content
    const textContent = message.displayContent !== undefined ? message.displayContent : message.content;

    // Only use user messages for title
    if (message.role !== 'user') {
      return 'New Chat';
    }

    // Clean up the text
    const cleanText = textContent.trim();
    if (cleanText.length === 0) {
      return 'New Chat';
    }

    // Fallback title (truncated message)
    const fallbackTitle = cleanText.length > 50 ? cleanText.slice(0, 50) + '...' : cleanText;

    // Try to generate AI title
    if (!authToken) {
      return fallbackTitle;
    }

    try {
      const response = await fetch('/api/conversations/generate-title', getFetchOptions(authToken, {
        method: 'POST',
        body: JSON.stringify({
          message: cleanText,
          model: settings.model,
        }),
      }));

      if (response.ok) {
        const data = await response.json();
        return data.title || fallbackTitle;
      } else {
        console.error('Failed to generate AI title, using fallback');
        return fallbackTitle;
      }
    } catch (error) {
      console.error('Error generating AI title:', error);
      return fallbackTitle;
    }
  };

  // Update conversation title in backend
  const updateConversationTitle = async (conversationId: string, title: string) => {
    if (!authToken) return;

    try {
      await fetch(`/api/conversations/${conversationId}`, getFetchOptions(authToken, {
        method: 'PUT',
        body: JSON.stringify({ title }),
      }));
    } catch (error) {
      console.error('Error updating conversation title:', error);
    }
  };

  const addMessage = async (message: Message) => {
    console.log('addMessage called:', message.role, message.content.substring(0, 50));

    // First, add the message immediately with a temporary title
    const isFirstMessage = currentConversation && currentConversation.messages.length === 0;

    // If this is the first message and conversation is not temporary, create it in backend
    if (isFirstMessage && currentConversation && !currentConversation.isTemporary && authToken) {
      try {
        await fetch('/api/conversations', getFetchOptions(authToken, {
          method: 'POST',
          body: JSON.stringify({
            id: currentConversation.id,
            title: currentConversation.title,
          }),
        }));
      } catch (error) {
        console.error('Error creating conversation in backend:', error);
      }
    }

    setCurrentConversation(prev => {
      if (!prev) {
        console.error('No current conversation in addMessage');
        return prev;
      }

      const updatedConv = {
        ...prev,
        messages: [...prev.messages, message],
        updatedAt: Date.now(),
        // Keep existing title for now, will update if needed
        title: prev.title,
      };

      console.log('Updated conversation, message count:', updatedConv.messages.length);

      // Update in conversations list
      setConversations(convs =>
        convs.map(c => c.id === updatedConv.id ? updatedConv : c)
      );

      // Save message to backend (async, don't wait)
      // Save both user and assistant messages (skip if temporary)
      if (authToken && !prev.isTemporary && (message.role === 'user' || message.role === 'assistant')) {
        saveMessageToBackend(prev.id, message);
      }

      return updatedConv;
    });

    // Generate and update title asynchronously if this is the first user message
    if (isFirstMessage && message.role === 'user') {
      const newTitle = await generateTitle(message);

      setCurrentConversation(prev => {
        if (!prev) return prev;

        const updatedConv = {
          ...prev,
          title: newTitle,
        };

        // Update in conversations list
        setConversations(convs =>
          convs.map(c => c.id === updatedConv.id ? updatedConv : c)
        );

        return updatedConv;
      });

      // Update title in backend (only if not temporary)
      if (currentConversation && !currentConversation.isTemporary) {
        updateConversationTitle(currentConversation.id, newTitle);
      }
    }
  };

  const addMessages = async (messages: Message[]) => {
    console.log('addMessages called with', messages.length, 'messages');

    const isFirstMessage = currentConversation && currentConversation.messages.length === 0;
    const firstUserMessage = messages.find(m => m.role === 'user');

    // If this is the first message and conversation is not temporary, create it in backend
    if (isFirstMessage && currentConversation && !currentConversation.isTemporary && authToken) {
      try {
        await fetch('/api/conversations', getFetchOptions(authToken, {
          method: 'POST',
          body: JSON.stringify({
            id: currentConversation.id,
            title: currentConversation.title,
          }),
        }));
      } catch (error) {
        console.error('Error creating conversation in backend:', error);
      }
    }

    setCurrentConversation(prev => {
      if (!prev) {
        console.error('No current conversation in addMessages');
        return prev;
      }

      const updatedConv = {
        ...prev,
        messages: [...prev.messages, ...messages],
        updatedAt: Date.now(),
        // Keep existing title for now, will update if needed
        title: prev.title,
      };

      console.log('Updated conversation, message count:', updatedConv.messages.length);

      // Update in conversations list
      setConversations(convs =>
        convs.map(c => c.id === updatedConv.id ? updatedConv : c)
      );

      // Save messages to backend (async, don't wait)
      // Save both user and assistant messages (skip if temporary)
      if (authToken && !prev.isTemporary) {
        messages.forEach(msg => {
          if (msg.role === 'user' || msg.role === 'assistant') {
            saveMessageToBackend(prev.id, msg);
          }
        });
      }

      return updatedConv;
    });

    // Generate and update title asynchronously if this is the first user message
    if (isFirstMessage && firstUserMessage) {
      const newTitle = await generateTitle(firstUserMessage);

      setCurrentConversation(prev => {
        if (!prev) return prev;

        const updatedConv = {
          ...prev,
          title: newTitle,
        };

        // Update in conversations list
        setConversations(convs =>
          convs.map(c => c.id === updatedConv.id ? updatedConv : c)
        );

        return updatedConv;
      });

      // Update title in backend (only if not temporary)
      if (currentConversation && !currentConversation.isTemporary) {
        updateConversationTitle(currentConversation.id, newTitle);
      }
    }
  };

  const saveMessageToBackend = async (conversationId: string, message: Message) => {
    if (!authToken) return;

    try {
      await fetch(`/api/conversations/${conversationId}/messages`, getFetchOptions(authToken, {
        method: 'POST',
        body: JSON.stringify({
          id: message.id,
          role: message.role,
          content: message.content,
          timestamp: message.timestamp,
          displayContent: message.displayContent,
          attachments: message.attachments || [],
        }),
      }));
    } catch (error) {
      console.error('Error saving message to backend:', error);
    }
  };

  const updateLastMessage = (content: string) => {
    console.log('updateLastMessage called with content length:', content.length);

    if (!currentConversation) {
      console.error('No current conversation');
      return;
    }

    if (currentConversation.messages.length === 0) {
      console.error('No messages in conversation');
      return;
    }

    const messages = [...currentConversation.messages];
    const lastMessage = messages[messages.length - 1];
    console.log('Updating last message. Old content length:', lastMessage.content.length, 'New:', content.length);
    const updatedMessage = { ...lastMessage, content };
    messages[messages.length - 1] = updatedMessage;

    const updatedConv = {
      ...currentConversation,
      messages,
      updatedAt: Date.now(),
    };

    setCurrentConversation(updatedConv);
    setConversations(prev =>
      prev.map(c => c.id === updatedConv.id ? updatedConv : c)
    );

    // Save assistant message to backend when streaming is complete
    if (authToken && lastMessage.role === 'assistant' && content.length > 0) {
      saveMessageToBackend(currentConversation.id, updatedMessage);
    }

    console.log('Message updated successfully');
  };

  const updateMessageById = (messageId: string, updates: { content?: string; thinking?: string; isStreaming?: boolean; tokenUsage?: TokenUsage; toolUsages?: ToolUsage[]; isAgentic?: boolean }) => {
    console.log('updateMessageById called:', messageId, 'updates:', updates);

    setCurrentConversation(prev => {
      if (!prev) {
        console.error('No current conversation in updateMessageById');
        return prev;
      }

      console.log('Current messages count:', prev.messages.length);
      console.log('Looking for message ID:', messageId);

      const messageFound = prev.messages.find(msg => msg.id === messageId);
      if (!messageFound) {
        console.error('Message not found with ID:', messageId);
        console.log('Available message IDs:', prev.messages.map(m => m.id));
      } else {
        console.log('Message found, updating:', updates);
      }

      const messages = prev.messages.map(msg =>
        msg.id === messageId ? { ...msg, ...updates } : msg
      );

      const updatedConv = {
        ...prev,
        messages,
        updatedAt: Date.now(),
      };

      console.log('Updated conversation, message count:', updatedConv.messages.length);

      // Also update in conversations list
      setConversations(convs =>
        convs.map(c => c.id === updatedConv.id ? updatedConv : c)
      );

      // NOTE: Do NOT save on every chunk update - only update UI state
      // The message will be saved once when streaming is complete
      // via saveCompletedMessage() function

      return updatedConv;
    });
  };

  const saveCompletedMessage = async (conversationId: string, message: Message) => {
    if (!authToken) return;

    try {
      await fetch(`/api/conversations/${conversationId}/messages`, getFetchOptions(authToken, {
        method: 'POST',
        body: JSON.stringify({
          id: message.id,
          role: message.role,
          content: message.content,
          timestamp: message.timestamp,
          displayContent: message.displayContent,
          attachments: message.attachments || [],
          thinking: message.thinking,
        }),
      }));
      console.log('Message saved to backend:', message.id);
    } catch (error) {
      console.error('Error saving message to backend:', error);
    }
  };

  const updateSettings = (newSettings: Partial<Settings>) => {
    setSettings(prev => ({ ...prev, ...newSettings }));
  };

  const clearCurrentConversation = () => {
    if (!currentConversation) return;

    const updatedConv = {
      ...currentConversation,
      messages: [],
      updatedAt: Date.now(),
    };

    setCurrentConversation(updatedConv);
    setConversations(prev =>
      prev.map(c => c.id === updatedConv.id ? updatedConv : c)
    );
  };

  const toggleTemporaryMode = async () => {
    if (!currentConversation) return;

    const newTemporaryState = !currentConversation.isTemporary;

    const updatedConv = {
      ...currentConversation,
      isTemporary: newTemporaryState,
      updatedAt: Date.now(),
    };

    setCurrentConversation(updatedConv);
    setConversations(prev =>
      prev.map(c => c.id === updatedConv.id ? updatedConv : c)
    );

    // If switching from temporary to permanent, save the conversation to backend
    if (!newTemporaryState && authToken && updatedConv.messages.length > 0) {
      try {
        // Create conversation in backend (backend will handle if it already exists)
        const response = await fetch('/api/conversations', getFetchOptions(authToken, {
          method: 'POST',
          body: JSON.stringify({
            id: updatedConv.id,
            title: updatedConv.title,
          }),
        }));

        if (response.ok) {
          console.log('Conversation saved to backend');

          // Save all existing messages to backend
          for (const msg of updatedConv.messages) {
            if (msg.role === 'user' || msg.role === 'assistant') {
              await saveMessageToBackend(updatedConv.id, msg);
            }
          }
          console.log('All messages saved to backend');
        } else {
          console.error('Failed to save conversation:', response.status);
        }
      } catch (error) {
        console.error('Error saving temporary conversation:', error);
      }
    }
  };

  return (
    <ChatContext.Provider
      value={{
        conversations,
        currentConversation,
        settings,
        isLoading,
        createNewConversation,
        selectConversation,
        deleteConversation,
        addMessage,
        addMessages,
        updateLastMessage,
        updateMessageById,
        saveCompletedMessage,
        updateSettings,
        clearCurrentConversation,
        loadConversations,
        toggleTemporaryMode,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
};

export const useChat = () => {
  const context = useContext(ChatContext);
  if (!context) {
    throw new Error('useChat must be used within ChatProvider');
  }
  return context;
};

