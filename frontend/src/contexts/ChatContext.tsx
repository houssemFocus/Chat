import React, { createContext, useContext, useState, useEffect, useRef, ReactNode } from 'react';
import { Conversation, Message, Settings, TokenUsage, ToolUsage } from '../types';
import { useAuth } from './AuthContext';

interface ChatContextType {
  conversations: Conversation[];
  currentConversation: Conversation | null;
  settings: Settings;
  isLoading: boolean;
  createNewConversation: () => void;
  createNewTemporaryConversation: () => void;
  selectConversation: (id: string) => void;
  deleteConversation: (id: string) => void;
  addMessage: (message: Message) => void;
  addMessages: (messages: Message[]) => void;
  updateLastMessage: (content: string) => void;
  updateMessageById: (messageId: string, updates: { content?: string; thinking?: string; isStreaming?: boolean; tokenUsage?: TokenUsage; toolUsages?: ToolUsage[]; isAgentic?: boolean }, conversationId?: string) => void;
  saveCompletedMessage: (conversationId: string, message: Message) => Promise<void>;
  updateSettings: (settings: Partial<Settings>) => void;
  clearCurrentConversation: () => void;
  loadConversations: () => Promise<void>;
}

export const ChatContext = createContext<ChatContextType | undefined>(undefined);

const STORAGE_KEYS = {
  SETTINGS: 'chatapp_settings',
};

const DEFAULT_SETTINGS: Settings = {
  apiKey: '',  // No API key needed for local Ollama
  baseUrl: 'http://localhost:11434',
  model: 'Qwen3.5-35B-A3B-Q4_K_M.gguf',  // Fixed LLMVerse model
  theme: 'light',
  language: 'fr', // Default: French
  webSearch: false,
  temperature: 0.3, // Default: Focused
  agenticMode: false, // Use Google ADK agentic mode
};

// Helper function to get auth headers
const getAuthHeaders = () => {
  return {
    'Content-Type': 'application/json',
  };
};

// Helper function to get fetch options with credentials
const getFetchOptions = (options: RequestInit = {}) => {
  return {
    ...options,
    credentials: 'include' as RequestCredentials,
    headers: {
      ...getAuthHeaders(),
      ...(options.headers || {}),
    },
  };
};

export const ChatProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [currentConversation, setCurrentConversation] = useState<Conversation | null>(null);
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [isLoading, setIsLoading] = useState(false);

  // Refs to track the latest values to avoid stale closure issues
  // This is critical for functions like addMessages that are called asynchronously
  const currentConversationRef = useRef<Conversation | null>(null);
  const conversationsRef = useRef<Conversation[]>([]);

  // Keep refs in sync with state
  useEffect(() => {
    currentConversationRef.current = currentConversation;
  }, [currentConversation]);

  useEffect(() => {
    conversationsRef.current = conversations;
  }, [conversations]);

  // Load conversations from backend when user is authenticated
  useEffect(() => {
    if (isAuthenticated) {
      loadConversations();
    } else {
      // Clear conversations when not authenticated
      setConversations([]);
      setCurrentConversation(null);
    }
  }, [isAuthenticated]);

  // Cleanup temporary conversations on page unload/refresh
  // This is a safety measure - temporary conversations won't be loaded from backend anyway
  // since they were never saved, but this ensures clean state on page visibility changes
  useEffect(() => {
    const handleBeforeUnload = () => {
      // Note: Can't reliably update React state in beforeunload
      // The temporary conversation will simply not exist on reload since it was never saved
      console.log('Page unloading - temporary conversations will be lost (as expected)');
    };

    const handleVisibilityChange = () => {
      // If the page becomes hidden and there's a temporary conversation,
      // we could optionally remove it, but for now we let it persist until
      // the user explicitly navigates away or creates a new conversation
      if (document.visibilityState === 'hidden') {
        console.log('Page hidden - temporary conversations still in memory');
      }
    };

    window.addEventListener('beforeunload', handleBeforeUnload);
    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, []);

  // Load settings from localStorage and fetch global LLM settings from backend
  useEffect(() => {
    const loadSettings = async () => {
      // First load user preferences (theme, language) from localStorage
      const savedSettings = localStorage.getItem(STORAGE_KEYS.SETTINGS);
      if (savedSettings) {
        const parsed = JSON.parse(savedSettings);
        // Only load user preferences (theme, language, etc.) - not LLM settings
        setSettings(prev => ({
          ...prev,
          theme: parsed.theme || prev.theme,
          language: parsed.language || prev.language,
          webSearch: parsed.webSearch ?? prev.webSearch,
          agenticMode: parsed.agenticMode ?? prev.agenticMode,
        }));
      }

      // Fetch global LLM settings from backend (LLMVerse - fixed model)
      try {
        const response = await fetch('/api/settings/llm', getFetchOptions());
        if (response.ok) {
          const data = await response.json();
          // Apply global LLM settings to local settings
          setSettings(prev => ({
            ...prev,
            model: data.model || 'Qwen3.5-35B-A3B-Q4_K_M.gguf',
            temperature: data.temperature ?? 0.3
          }));
        }
      } catch (error) {
        console.error('Error fetching global LLM settings:', error);
        // Fallback to defaults if backend is unreachable
      }
    };

    if (isAuthenticated) {
      loadSettings();
    }
  }, [isAuthenticated]);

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
    if (!isAuthenticated) return;

    try {
      setIsLoading(true);
      const response = await fetch('/api/conversations', getFetchOptions());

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

  // Helper function to remove temporary conversation from state
  const removeTemporaryConversation = (tempConvId: string) => {
    console.log('Removing temporary conversation:', tempConvId);
    setConversations(prev => prev.filter(c => c.id !== tempConvId));
  };

  const createNewConversation = async () => {
    if (!isAuthenticated) return;

    // Use ref to get the LATEST conversation state to avoid stale closure issues
    const latestConversation = currentConversationRef.current;

    // Only remove if the current conversation is STILL temporary (check ref, not closure)
    // Also remove pending conversations that were never used
    const convIdToRemove = (latestConversation?.isTemporary || latestConversation?.isPendingSave)
      ? latestConversation.id : null;

    console.log('createNewConversation - current conv:', latestConversation?.id,
      'isTemporary:', latestConversation?.isTemporary,
      'isPendingSave:', latestConversation?.isPendingSave,
      'will remove:', convIdToRemove);

    const newConv: Conversation = {
      id: Date.now().toString(),
      title: 'New Chat',
      messages: [],
      createdAt: Date.now(),
      updatedAt: Date.now(),
      isTemporary: false, // Start as non-temporary by default
      isPendingSave: true, // Don't show in sidebar until first AI response
    };

    // Update ref SYNCHRONOUSLY before setting state to avoid race conditions
    currentConversationRef.current = newConv;

    // Remove temporary/pending conversation and add new one in a single update to avoid race conditions
    if (convIdToRemove) {
      console.log('Removing temporary/pending conversation:', convIdToRemove);
      setConversations(prev => {
        const updated = [newConv, ...prev.filter(c => c.id !== convIdToRemove)];
        conversationsRef.current = updated;
        return updated;
      });
    } else {
      setConversations(prev => {
        const updated = [newConv, ...prev];
        conversationsRef.current = updated;
        return updated;
      });
    }

    // Set the new conversation as current
    setCurrentConversation(newConv);
  };

  // Create a new TEMPORARY conversation - like ChatGPT's temporary chat mode
  // These conversations are never saved to the backend and disappear on navigation/refresh
  const createNewTemporaryConversation = async () => {
    if (!isAuthenticated) return;

    // Use ref to get the LATEST conversation state
    const latestConversation = currentConversationRef.current;

    // If current conversation is also temporary or pending, remove it first
    const convIdToRemove = (latestConversation?.isTemporary || latestConversation?.isPendingSave)
      ? latestConversation.id : null;

    console.log('createNewTemporaryConversation - current conv:', latestConversation?.id,
      'isTemporary:', latestConversation?.isTemporary,
      'isPendingSave:', latestConversation?.isPendingSave,
      'will remove:', convIdToRemove);

    const newConv: Conversation = {
      id: `temp_${Date.now()}`, // Prefix with temp_ to make it obvious
      title: 'Temporary Chat',
      messages: [],
      createdAt: Date.now(),
      updatedAt: Date.now(),
      isTemporary: true, // This is a temporary conversation!
      isPendingSave: false, // Temporary conversations don't need this flag - they're never saved
    };

    // Update ref SYNCHRONOUSLY before setting state
    currentConversationRef.current = newConv;

    // Remove old temporary/pending conversation and add new one
    if (convIdToRemove) {
      console.log('Removing old temporary/pending conversation:', convIdToRemove);
      setConversations(prev => {
        const updated = [newConv, ...prev.filter(c => c.id !== convIdToRemove)];
        conversationsRef.current = updated;
        return updated;
      });
    } else {
      setConversations(prev => {
        const updated = [newConv, ...prev];
        conversationsRef.current = updated;
        return updated;
      });
    }

    // Set the new temporary conversation as current
    setCurrentConversation(newConv);

    console.log('Created new temporary conversation:', newConv.id);
  };

  const selectConversation = async (id: string) => {
    if (!isAuthenticated) return;

    // Capture the temporary/pending conversation ID before any state changes
    // This prevents stale closure issues
    const convIdToRemove = ((currentConversation?.isTemporary || currentConversation?.isPendingSave) && currentConversation.id !== id)
      ? currentConversation.id
      : null;

    // Remove temporary/pending conversation immediately if switching away from it
    if (convIdToRemove) {
      removeTemporaryConversation(convIdToRemove);
    }

    // Check if conversation is already loaded (use current state, not stale)
    const localConv = conversations.find(c => c.id === id);

    // If the target conversation is temporary or pending, just select it from local state
    if (localConv?.isTemporary || localConv?.isPendingSave) {
      setCurrentConversation(localConv);
      return;
    }

    // If conversation is already loaded with messages, use it
    if (localConv && localConv.messages && localConv.messages.length > 0) {
      setCurrentConversation(localConv);
      return;
    }

    // Otherwise, fetch from backend
    try {
      setIsLoading(true);
      const response = await fetch(`/api/conversations/${id}`, getFetchOptions());

      if (response.ok) {
        const data = await response.json();
        const fullConv = data.conversation;

        // Update conversations list with full data (and remove temp conv if any)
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
    if (!isAuthenticated) return;

    // Check if this is a temporary or pending conversation - skip backend delete
    const conversation = conversations.find(c => c.id === id);
    if (conversation?.isTemporary || conversation?.isPendingSave) {
      console.log('Removing temporary/pending conversation from UI only:', id);
      setConversations(prev => prev.filter(c => c.id !== id));
      if (currentConversation?.id === id) {
        setCurrentConversation(null);
      }
      return;
    }

    try {
      const response = await fetch(`/api/conversations/${id}`, getFetchOptions({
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
    if (!isAuthenticated) {
      return fallbackTitle;
    }

    try {
      const response = await fetch('/api/conversations/generate-title', getFetchOptions({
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
    if (!isAuthenticated) return;

    try {
      await fetch(`/api/conversations/${conversationId}`, getFetchOptions({
        method: 'PUT',
        body: JSON.stringify({ title }),
      }));
    } catch (error) {
      console.error('Error updating conversation title:', error);
    }
  };

  const addMessage = async (message: Message) => {
    console.log('addMessage called:', message.role, message.content.substring(0, 50));

    // Use ref to get the LATEST conversation state to avoid stale closure issues
    // This is critical when user toggles temporary mode and immediately sends a message
    const latestConversation = currentConversationRef.current;

    // First, add the message immediately with a temporary title
    const isFirstMessage = latestConversation && latestConversation.messages.length === 0;
    const isTemporary = latestConversation?.isTemporary || false;
    const isPendingSave = latestConversation?.isPendingSave || false;

    // Check if this is the first assistant message - this is when we save to backend
    const isFirstAssistantMessage = message.role === 'assistant' &&
      latestConversation &&
      !latestConversation.messages.some(m => m.role === 'assistant');

    console.log('addMessage - isTemporary:', isTemporary, 'isPendingSave:', isPendingSave,
      'isFirstAssistantMessage:', isFirstAssistantMessage, 'conversationId:', latestConversation?.id);

    // Create conversation in backend when first ASSISTANT message is received (not user message)
    // This ensures conversation only appears in sidebar after AI has responded
    if (isFirstAssistantMessage && latestConversation && !isTemporary && isPendingSave && isAuthenticated) {
      try {
        console.log('Creating conversation in backend after first AI response:', latestConversation.id);
        await fetch('/api/conversations', getFetchOptions({
          method: 'POST',
          body: JSON.stringify({
            id: latestConversation.id,
            title: latestConversation.title,
          }),
        }));

        // Also save the first user message that was waiting
        const firstUserMessage = latestConversation.messages.find(m => m.role === 'user');
        if (firstUserMessage) {
          saveMessageToBackend(latestConversation.id, firstUserMessage);
        }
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
        // Clear isPendingSave when first assistant message is added
        isPendingSave: isFirstAssistantMessage ? false : prev.isPendingSave,
      };

      console.log('Updated conversation, message count:', updatedConv.messages.length);

      // Update in conversations list
      setConversations(convs =>
        convs.map(c => c.id === updatedConv.id ? updatedConv : c)
      );

      // Save message to backend (async, don't wait)
      // Skip if temporary OR if isPendingSave (conversation not yet in backend)
      // Use the captured values from ref to avoid stale closure
      if (isAuthenticated && !isTemporary && !isPendingSave && (message.role === 'user' || message.role === 'assistant')) {
        saveMessageToBackend(prev.id, message);
      } else if (isAuthenticated && !isTemporary && isFirstAssistantMessage) {
        // Save the assistant message after creating conversation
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

      // Update title in backend - use ref to get latest state since conversation
      // may have been created by saveCompletedMessage while we were generating the title
      const latestConvNow = currentConversationRef.current;
      if (latestConvNow && !isTemporary) {
        // Always try to update - the conversation may have been created by now
        updateConversationTitle(latestConvNow.id, newTitle);
      }
    }
  };

  const addMessages = async (messages: Message[]) => {
    console.log('addMessages called with', messages.length, 'messages');

    // Use ref to get the LATEST conversation state to avoid stale closure issues
    // This is critical when user toggles temporary mode and immediately sends a message
    const latestConversation = currentConversationRef.current;

    const isFirstMessage = latestConversation && latestConversation.messages.length === 0;
    const firstUserMessage = messages.find(m => m.role === 'user');
    const firstAssistantMessage = messages.find(m => m.role === 'assistant');
    const isTemporary = latestConversation?.isTemporary || false;
    const isPendingSave = latestConversation?.isPendingSave || false;

    // Check if this batch contains the first assistant message
    const hasFirstAssistantMessage = firstAssistantMessage &&
      latestConversation &&
      !latestConversation.messages.some(m => m.role === 'assistant');

    console.log('addMessages - isTemporary:', isTemporary, 'isPendingSave:', isPendingSave,
      'hasFirstAssistantMessage:', hasFirstAssistantMessage, 'conversationId:', latestConversation?.id);

    // Create conversation in backend when first ASSISTANT message is received
    // This ensures conversation only appears in sidebar after AI has responded
    if (hasFirstAssistantMessage && latestConversation && !isTemporary && isPendingSave && isAuthenticated) {
      try {
        console.log('Creating conversation in backend after first AI response:', latestConversation.id);
        await fetch('/api/conversations', getFetchOptions({
          method: 'POST',
          body: JSON.stringify({
            id: latestConversation.id,
            title: latestConversation.title,
          }),
        }));

        // Also save the first user message that was waiting
        const existingUserMessage = latestConversation.messages.find(m => m.role === 'user');
        if (existingUserMessage) {
          saveMessageToBackend(latestConversation.id, existingUserMessage);
        }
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
        // Clear isPendingSave when first assistant message is added
        isPendingSave: hasFirstAssistantMessage ? false : prev.isPendingSave,
      };

      console.log('Updated conversation, message count:', updatedConv.messages.length);

      // Update in conversations list
      setConversations(convs =>
        convs.map(c => c.id === updatedConv.id ? updatedConv : c)
      );

      // Save messages to backend (async, don't wait)
      // Skip if temporary OR if isPendingSave (conversation not yet in backend)
      if (isAuthenticated && !isTemporary && !isPendingSave) {
        messages.forEach(msg => {
          if (msg.role === 'user' || msg.role === 'assistant') {
            saveMessageToBackend(prev.id, msg);
          }
        });
      } else if (isAuthenticated && !isTemporary && hasFirstAssistantMessage) {
        // Save all messages after creating conversation
        messages.forEach(msg => {
          if (msg.role === 'user' || msg.role === 'assistant') {
            saveMessageToBackend(prev.id, msg);
          }
        });
      } else if (isTemporary || isPendingSave) {
        console.log('Skipping backend save - conversation is temporary or pending');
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

      // Update title in backend - use ref to get latest state since conversation
      // may have been created by saveCompletedMessage while we were generating the title
      const latestConvNow = currentConversationRef.current;
      if (latestConvNow && !isTemporary) {
        updateConversationTitle(latestConvNow.id, newTitle);
      }
    }
  };

  const saveMessageToBackend = async (conversationId: string, message: Message) => {
    if (!isAuthenticated) return;

    // Validate required fields before sending to backend
    // Backend requires: id, role, content (non-empty), timestamp
    if (!message.id || !message.role || !message.content || !message.timestamp) {
      console.warn('Skipping backend save - missing required fields:', {
        id: !!message.id,
        role: !!message.role,
        content: !!message.content,
        timestamp: !!message.timestamp,
      });
      return;
    }

    // Check if the conversation is temporary - if so, skip saving to backend
    // Use ref to get the LATEST conversations state to avoid stale closure issues
    const latestConversations = conversationsRef.current;
    const conversation = latestConversations.find(c => c.id === conversationId);
    if (conversation?.isTemporary) {
      console.log('Skipping backend save - conversation is temporary:', conversationId);
      return;
    }

    try {
      await fetch(`/api/conversations/${conversationId}/messages`, getFetchOptions({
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

    // Save assistant message to backend when streaming is complete (skip if temporary)
    saveMessageToBackend(currentConversation.id, updatedMessage);

    console.log('Message updated successfully');
  };

  const updateMessageById = (messageId: string, updates: { content?: string; thinking?: string; isStreaming?: boolean; tokenUsage?: TokenUsage; toolUsages?: ToolUsage[]; isAgentic?: boolean }, conversationId?: string) => {
    console.log('updateMessageById called:', messageId, 'updates:', updates, 'conversationId:', conversationId);

    // If a specific conversationId is provided, update that conversation even if it's not current
    // This allows streaming to continue in the background when user switches conversations
    if (conversationId) {
      setConversations(prevConversations => {
        const targetConv = prevConversations.find(c => c.id === conversationId);
        if (!targetConv) {
          console.error('Target conversation not found:', conversationId);
          return prevConversations;
        }

        const messageFound = targetConv.messages.find(msg => msg.id === messageId);
        if (!messageFound) {
          console.error('Message not found with ID:', messageId, 'in conversation:', conversationId);
          return prevConversations;
        }

        console.log('Message found in target conversation, updating:', updates);

        const updatedMessages = targetConv.messages.map(msg =>
          msg.id === messageId ? { ...msg, ...updates } : msg
        );

        const updatedConv = {
          ...targetConv,
          messages: updatedMessages,
          updatedAt: Date.now(),
        };

        // Also update currentConversation if it matches
        setCurrentConversation(prev => {
          if (prev && prev.id === conversationId) {
            return updatedConv;
          }
          return prev;
        });

        return prevConversations.map(c => c.id === conversationId ? updatedConv : c);
      });
      return;
    }

    // Original behavior: update current conversation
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
    if (!isAuthenticated) return;

    // Validate required fields before sending to backend
    // Backend requires: id, role, content (non-empty), timestamp
    if (!message.id || !message.role || !message.content || !message.timestamp) {
      console.warn('Skipping backend save - missing required fields:', {
        id: !!message.id,
        role: !!message.role,
        content: !!message.content,
        timestamp: !!message.timestamp,
      });
      return;
    }

    // Check if the conversation is temporary - if so, skip saving to backend
    // Use ref to get the LATEST conversations state to avoid stale closure issues
    const latestConversations = conversationsRef.current;
    const conversation = latestConversations.find(c => c.id === conversationId);
    if (conversation?.isTemporary) {
      console.log('Skipping backend save - conversation is temporary:', conversationId);
      return;
    }

    // If conversation is pending save and this is the first assistant message,
    // create conversation in backend first
    if (conversation?.isPendingSave && message.role === 'assistant') {
      console.log('Creating conversation in backend before saving completed message:', conversationId);
      try {
        // Use the latest title from the ref to ensure we get the AI-generated title
        const latestConv = conversationsRef.current.find(c => c.id === conversationId);
        const titleToSave = latestConv?.title || conversation.title;
        await fetch('/api/conversations', getFetchOptions({
          method: 'POST',
          body: JSON.stringify({
            id: conversation.id,
            title: titleToSave,
          }),
        }));

        // Save any existing user messages first
        for (const existingMsg of conversation.messages) {
          if (existingMsg.role === 'user') {
            await fetch(`/api/conversations/${conversationId}/messages`, getFetchOptions({
              method: 'POST',
              body: JSON.stringify({
                id: existingMsg.id,
                role: existingMsg.role,
                content: existingMsg.content,
                timestamp: existingMsg.timestamp,
                displayContent: existingMsg.displayContent,
                attachments: existingMsg.attachments || [],
              }),
            }));
          }
        }

        // Mark conversation as no longer pending
        setConversations(prev => prev.map(c =>
          c.id === conversationId ? { ...c, isPendingSave: false } : c
        ));
        setCurrentConversation(prev =>
          prev?.id === conversationId ? { ...prev, isPendingSave: false } : prev
        );
      } catch (error) {
        console.error('Error creating conversation in backend:', error);
        return;
      }
    } else if (conversation?.isPendingSave) {
      // Skip saving if still pending and not an assistant message
      console.log('Skipping backend save - conversation is pending:', conversationId);
      return;
    }

    try {
      await fetch(`/api/conversations/${conversationId}/messages`, getFetchOptions({
        method: 'POST',
        body: JSON.stringify({
          id: message.id,
          role: message.role,
          content: message.content,
          timestamp: message.timestamp,
          displayContent: message.displayContent,
          attachments: message.attachments || [],
          thinking: message.thinking,
          toolUsages: message.toolUsages,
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

  return (
    <ChatContext.Provider
      value={{
        conversations,
        currentConversation,
        settings,
        isLoading,
        createNewConversation,
        createNewTemporaryConversation,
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

