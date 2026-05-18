import React, { createContext, useContext, useState, useCallback, useEffect, useRef } from 'react';
import { useAuth } from './AuthContext';
import { MiniVerse, MiniVerseConversation, MiniVerseMessage, MiniVerseURL, MiniVerseDocument } from '../types';

interface TestConfigResult {
  success: boolean;
  test_query: string;
  response: string;
  error?: string;
  rag_context_used?: boolean;
  rag_chunk_count?: number;
}

interface MiniVerseContextType {
  miniVerses: MiniVerse[];
  currentMiniVerse: MiniVerse | null;
  currentConversation: MiniVerseConversation | null;
  conversations: MiniVerseConversation[];
  isLoading: boolean;
  loadMiniVerses: () => Promise<void>;
  selectMiniVerse: (id: string | null) => Promise<void>;
  createMiniVerse: (data: Partial<MiniVerse>) => Promise<string | null>;
  updateMiniVerse: (id: string, data: Partial<MiniVerse>) => Promise<boolean>;
  deleteMiniVerse: (id: string) => Promise<boolean>;
  toggleShare: (id: string, mode: string, userIds?: number[]) => Promise<boolean>;
  getUsersForSharing: () => Promise<{ id: number; username: string }[]>;
  getSharedUsers: (miniVerseId: string) => Promise<{ id: number; username: string }[]>;
  toggleFavorite: (id: string) => Promise<boolean>;  // Toggle favorite status for shared Mini Verses
  uploadDocument: (miniVerseId: string, file: File, model?: string) => Promise<MiniVerseDocument | null>;
  deleteDocument: (miniVerseId: string, docId: string) => Promise<boolean>;
  // URL Management
  addUrl: (miniVerseId: string, url: string) => Promise<MiniVerseURL | null>;
  deleteUrl: (miniVerseId: string, urlId: number) => Promise<boolean>;
  refreshUrl: (miniVerseId: string, urlId: number) => Promise<boolean>;
  // Conversations
  loadConversations: (miniVerseId: string) => Promise<MiniVerseConversation[]>;
  selectConversation: (id: string | null, miniVerseId?: string) => Promise<void>;
  createConversation: (miniVerseId: string, title?: string, initialMessages?: MiniVerseMessage[], saveToBackend?: boolean) => Promise<string | null>;
  deleteConversation: (miniVerseId: string, conversationId: string) => Promise<boolean>;
  shareConversation: (miniVerseId: string, conversationId: string) => Promise<string | null>;
  savePendingConversation: (pendingConvId: string, miniVerseId: string, title: string) => Promise<string | null>;
  addMessage: (message: MiniVerseMessage) => void;
  updateLastMessage: (content: string, conversationId?: string) => void;
  updateLastMessageThinking: (thinking: string, conversationId?: string) => void;
  finalizeLastMessage: (updates: Partial<MiniVerseMessage>, conversationId?: string) => void;
  enhancePrompt: (miniVerseId: string, prompt: string, model?: string) => Promise<string | null>;
  // Test/Preview - miniverse_id enables using actual RAG context from uploaded docs
  testConfig: (config: Partial<MiniVerse> & { test_query?: string; test_content?: string; miniverse_id?: string | null; model?: string }) => Promise<TestConfigResult | null>;
}

const MiniVerseContext = createContext<MiniVerseContextType | undefined>(undefined);

export const MiniVerseProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const [miniVerses, setMiniVerses] = useState<MiniVerse[]>([]);
  const [currentMiniVerse, setCurrentMiniVerse] = useState<MiniVerse | null>(null);
  const [currentConversation, setCurrentConversation] = useState<MiniVerseConversation | null>(null);
  const [conversations, setConversations] = useState<MiniVerseConversation[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  // Ref to track the latest values to avoid stale closure issues
  const conversationsRef = useRef<MiniVerseConversation[]>([]);

  useEffect(() => {
    conversationsRef.current = conversations;
  }, [conversations]);

  const getFetchOptions = useCallback((options: RequestInit = {}): RequestInit => ({
    ...options,
    credentials: 'include',
    headers: {
      ...options.headers,
      'Content-Type': 'application/json',
    },
  }), []);

  const loadMiniVerses = useCallback(async () => {
    if (!isAuthenticated) return;
    setIsLoading(true);
    try {
      const response = await fetch('/api/miniverses', getFetchOptions());
      if (response.ok) {
        const data = await response.json();
        setMiniVerses(data.miniverses || []);
      }
    } catch (error) {
      console.error('Error loading Mini Verses:', error);
    } finally {
      setIsLoading(false);
    }
  }, [isAuthenticated, getFetchOptions]);

  useEffect(() => {
    if (isAuthenticated) {
      loadMiniVerses();
    }
  }, [isAuthenticated, loadMiniVerses]);

  const loadConversations = useCallback(async (miniVerseId: string) => {
    if (!isAuthenticated) return [];
    try {
      setIsLoading(true);
      const response = await fetch(`/api/miniverses/${miniVerseId}/conversations`, getFetchOptions());
      if (response.ok) {
        const data = await response.json();
        const incoming = data.conversations || [];
        
        // Merge seamlessly: keep conversations from other MiniVerses, keep pending saves,
        // and ALWAYS prefer local messages if local state has more than the database 
        // (which happens during active stream generation)
        setConversations(prev => {
          const merged = [...prev];
          
          for (const newConv of incoming) {
            const idx = merged.findIndex(c => c.id === newConv.id);
            if (idx >= 0) {
              // Local array has it. Compare message counts to protect active streams.
              const localCount = merged[idx].messages?.length || 0;
              const newCount = newConv.messages?.length || 0;
              
              if (localCount >= newCount && localCount > 0) {
                // Keep local streaming messages, but update metadata
                merged[idx] = { ...newConv, messages: merged[idx].messages, isPendingSave: merged[idx].isPendingSave };
              } else {
                merged[idx] = newConv;
              }
            } else {
              merged.push(newConv);
            }
          }
          
          return merged;
        });
        
        return incoming;
      }
      return [];
    } catch (error) {
      console.error('Error loading conversations:', error);
      return [];
    } finally {
      setIsLoading(false);
    }
  }, [isAuthenticated, getFetchOptions]);

  const selectMiniVerse = useCallback(async (id: string | null) => {
    if (!id) {
      setCurrentMiniVerse(null);
      setCurrentConversation(null);
      // Removed setConversations([]) to preserve background states globally
      return;
    }
    try {
      const response = await fetch(`/api/miniverses/${id}`, getFetchOptions());
      if (response.ok) {
        const data = await response.json();
        setCurrentMiniVerse(data.miniverse);
        setCurrentConversation(null);
        // Removed setConversations([]) to preserve background states across Verses
      }
    } catch (error) {
      console.error('Error selecting Mini Verse:', error);
    }
  }, [getFetchOptions]);

  const createMiniVerse = useCallback(async (data: Partial<MiniVerse>): Promise<string | null> => {
    try {
      const response = await fetch('/api/miniverses', {
        ...getFetchOptions(),
        method: 'POST',
        body: JSON.stringify(data),
      });
      if (response.ok) {
        const result = await response.json();
        await loadMiniVerses();
        return result.miniverse_id;
      }
    } catch (error) {
      console.error('Error creating Mini Verse:', error);
    }
    return null;
  }, [getFetchOptions, loadMiniVerses]);

  const updateMiniVerse = useCallback(async (id: string, data: Partial<MiniVerse>): Promise<boolean> => {
    try {
      const response = await fetch(`/api/miniverses/${id}`, {
        ...getFetchOptions(),
        method: 'PUT',
        body: JSON.stringify(data),
      });
      if (response.ok) {
        await loadMiniVerses();
        if (currentMiniVerse?.id === id) {
          await selectMiniVerse(id);
        }
        return true;
      }
    } catch (error) {
      console.error('Error updating Mini Verse:', error);
    }
    return false;
  }, [getFetchOptions, loadMiniVerses, currentMiniVerse, selectMiniVerse]);

  const deleteMiniVerse = useCallback(async (id: string): Promise<boolean> => {
    try {
      const response = await fetch(`/api/miniverses/${id}`, {
        ...getFetchOptions(),
        method: 'DELETE',
      });
      if (response.ok) {
        await loadMiniVerses();
        if (currentMiniVerse?.id === id) {
          setCurrentMiniVerse(null);
          setCurrentConversation(null);
        }
        return true;
      }
    } catch (error) {
      console.error('Error deleting Mini Verse:', error);
    }
    return false;
  }, [getFetchOptions, loadMiniVerses, currentMiniVerse]);

  const toggleShare = useCallback(async (id: string, mode: string, userIds: number[] = []): Promise<boolean> => {
    try {
      const response = await fetch(`/api/miniverses/${id}/share`, {
        ...getFetchOptions(),
        method: 'POST',
        body: JSON.stringify({
          share_mode: mode,
          user_ids: userIds
        }),
      });
      if (response.ok) {
        await loadMiniVerses();
        return true;
      }
    } catch (error) {
      console.error('Error toggling Mini Verse share:', error);
    }
    return false;
  }, [getFetchOptions, loadMiniVerses]);

  const getUsersForSharing = useCallback(async (): Promise<{ id: number; username: string }[]> => {
    try {
      const response = await fetch('/api/users/sharing-list', getFetchOptions());
      if (response.ok) {
        const data = await response.json();
        return data.users || [];
      }
    } catch (error) {
      console.error('Error fetching users for sharing:', error);
    }
    return [];
  }, [getFetchOptions]);

  const getSharedUsers = useCallback(async (miniVerseId: string): Promise<{ id: number; username: string }[]> => {
    try {
      const response = await fetch(`/api/miniverses/${miniVerseId}/shared-users`, getFetchOptions());
      if (response.ok) {
        const data = await response.json();
        return data.shared_users || [];
      }
    } catch (error) {
      console.error('Error fetching shared users:', error);
    }
    return [];
  }, [getFetchOptions]);

  const toggleFavorite = useCallback(async (id: string): Promise<boolean> => {
    try {
      const response = await fetch(`/api/miniverses/${id}/favorite`, {
        ...getFetchOptions(),
        method: 'POST',
      });
      if (response.ok) {
        await loadMiniVerses();
        return true;
      }
    } catch (error) {
      console.error('Error toggling Mini Verse favorite:', error);
    }
    return false;
  }, [getFetchOptions, loadMiniVerses]);

  const uploadDocument = useCallback(async (miniVerseId: string, file: File, model?: string): Promise<MiniVerseDocument | null> => {
    try {
      const formData = new FormData();
      formData.append('file', file);
      if (model) formData.append('model', model);

      const response = await fetch(`/api/miniverses/${miniVerseId}/documents`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          // Authorization header removed - using session cookies
        },
        body: formData,
      });
      if (response.ok) {
        const data = await response.json();
        if (currentMiniVerse?.id === miniVerseId) {
          await selectMiniVerse(miniVerseId);
        }
        // Return the uploaded document info
        return {
          id: 0, // Will be assigned by DB
          doc_id: data.doc_id,
          filename: data.filename || file.name,
          file_size: file.size,
          content_length: data.content_length || 0,
          chunk_count: data.chunks || 0,
          has_images: data.has_images || false,
          created_at: new Date().toISOString(),
        };
      }
    } catch (error) {
      console.error('Error uploading document:', error);
    }
    return null;
  }, [currentMiniVerse, selectMiniVerse]);

  const deleteDocument = useCallback(async (miniVerseId: string, docId: string): Promise<boolean> => {
    try {
      const response = await fetch(`/api/miniverses/${miniVerseId}/documents/${docId}`, {
        ...getFetchOptions(),
        method: 'DELETE',
      });
      if (response.ok) {
        if (currentMiniVerse?.id === miniVerseId) {
          await selectMiniVerse(miniVerseId);
        }
        return true;
      }
    } catch (error) {
      console.error('Error deleting document:', error);
    }
    return false;
  }, [getFetchOptions, currentMiniVerse, selectMiniVerse]);

  // URL Management
  const addUrl = useCallback(async (miniVerseId: string, url: string): Promise<MiniVerseURL | null> => {
    try {
      const response = await fetch(`/api/miniverses/${miniVerseId}/urls`, {
        ...getFetchOptions(),
        method: 'POST',
        body: JSON.stringify({ url }),
      });
      if (response.ok) {
        const data = await response.json();
        if (currentMiniVerse?.id === miniVerseId) {
          await selectMiniVerse(miniVerseId);
        }
        return data.url_data;
      }
    } catch (error) {
      console.error('Error adding URL:', error);
    }
    return null;
  }, [getFetchOptions, currentMiniVerse, selectMiniVerse]);

  const deleteUrl = useCallback(async (miniVerseId: string, urlId: number): Promise<boolean> => {
    try {
      const response = await fetch(`/api/miniverses/${miniVerseId}/urls/${urlId}`, {
        ...getFetchOptions(),
        method: 'DELETE',
      });
      if (response.ok) {
        if (currentMiniVerse?.id === miniVerseId) {
          await selectMiniVerse(miniVerseId);
        }
        return true;
      }
    } catch (error) {
      console.error('Error deleting URL:', error);
    }
    return false;
  }, [getFetchOptions, currentMiniVerse, selectMiniVerse]);

  const refreshUrl = useCallback(async (miniVerseId: string, urlId: number): Promise<boolean> => {
    try {
      const response = await fetch(`/api/miniverses/${miniVerseId}/urls/${urlId}/refresh`, {
        ...getFetchOptions(),
        method: 'POST',
      });
      if (response.ok) {
        if (currentMiniVerse?.id === miniVerseId) {
          await selectMiniVerse(miniVerseId);
        }
        return true;
      }
    } catch (error) {
      console.error('Error refreshing URL:', error);
    }
    return false;
  }, [getFetchOptions, currentMiniVerse, selectMiniVerse]);

  // Test/Preview configuration - miniverse_id enables using actual RAG context from uploaded docs
  const testConfig = useCallback(async (config: Partial<MiniVerse> & { test_query?: string; test_content?: string; miniverse_id?: string | null }): Promise<TestConfigResult | null> => {
    try {
      const response = await fetch('/api/miniverses/test', {
        ...getFetchOptions(),
        method: 'POST',
        body: JSON.stringify(config),
      });
      if (response.ok) {
        return await response.json();
      }
    } catch (error) {
      console.error('Error testing config:', error);
    }
    return null;
  }, [getFetchOptions]);
  const selectConversation = useCallback(async (id: string | null, miniVerseId?: string) => {
    if (!id) {
      setCurrentConversation(null);
      return;
    }
    const mvId = miniVerseId || currentMiniVerse?.id;
    if (!mvId) {
      setCurrentConversation(null);
      return;
    }
    // If a different miniverse, select it first
    if (miniVerseId && miniVerseId !== currentMiniVerse?.id) {
      await selectMiniVerse(miniVerseId);
    }

    // Check if conversation is already loaded (use current state via ref, not stale closure)
    const localConv = conversationsRef.current.find(c => c.id === id);

    // If the target conversation is pending, just select it from local state
    if (localConv?.isPendingSave) {
      setCurrentConversation(localConv);
      return;
    }

    // If conversation is already loaded with messages, use it directly!
    // This perfectly preserves any background streaming state that hasn't been saved to DB yet.
    if (localConv && localConv.messages && localConv.messages.length > 0) {
      setCurrentConversation(localConv);
      return;
    }

    try {
      const response = await fetch(
        `/api/miniverses/${mvId}/conversations/${id}/messages`,
        getFetchOptions()
      );
      if (response.ok) {
        const data = await response.json();
        setCurrentConversation({
          id,
          mini_verse_id: mvId,
          title: 'Chat',
          createdAt: Date.now(),
          updatedAt: Date.now(),
          messages: data.messages || [],
        });
      }
    } catch (error) {
      console.error('Error selecting conversation:', error);
    }
  }, [getFetchOptions, currentMiniVerse]);

  const createConversation = useCallback(async (miniVerseId: string, title?: string, initialMessages?: MiniVerseMessage[], saveToBackend: boolean = false): Promise<string | null> => {
    // Generate a local ID for the conversation
    const localConvId = `pending_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;

    // If saveToBackend is true, save immediately
    // Otherwise, defer saving until first AI response (for delayed sidebar feature)
    if (saveToBackend) {
      // Save to backend immediately (for existing behavior where needed)
      try {
        const response = await fetch(`/api/miniverses/${miniVerseId}/conversations`, {
          ...getFetchOptions(),
          method: 'POST',
          body: JSON.stringify({ title: title || 'New Chat' }),
        });
        if (response.ok) {
          const data = await response.json();
          const newConv: MiniVerseConversation = {
            id: data.conversation_id,
            mini_verse_id: miniVerseId,
            title: title || 'New Chat',
            createdAt: Date.now(),
            updatedAt: Date.now(),
            messages: initialMessages || [],
            isPendingSave: false,
          };
          setCurrentConversation(newConv);
          // Only add to global conversations list if this is for the current Mini Verse
          if (currentMiniVerse?.id === miniVerseId) {
            setConversations(prev => [newConv, ...prev]);
          }
          return data.conversation_id;
        }
      } catch (error) {
        console.error('Error creating conversation:', error);
      }
      return null;
    } else {
      // Create a pending conversation (not saved to backend yet)
      // This will appear in the chat area but NOT in the sidebar
      const newConv: MiniVerseConversation = {
        id: localConvId,
        mini_verse_id: miniVerseId,
        title: title || 'New Chat',
        createdAt: Date.now(),
        updatedAt: Date.now(),
        messages: initialMessages || [],
        isPendingSave: true,  // Mark as pending until first AI response
      };
      setCurrentConversation(newConv);
      // Add to conversations list (will be filtered out in sidebar until isPendingSave is false)
      if (currentMiniVerse?.id === miniVerseId) {
        setConversations(prev => [newConv, ...prev]);
      }
      return localConvId;
    }
  }, [getFetchOptions, currentMiniVerse?.id]);

  const deleteConversation = useCallback(async (miniVerseId: string, conversationId: string): Promise<boolean> => {
    try {
      const response = await fetch(`/api/miniverses/${miniVerseId}/conversations/${conversationId}`, {
        ...getFetchOptions(),
        method: 'DELETE',
      });
      if (response.ok) {
        // Remove from conversations list
        setConversations(prev => prev.filter(c => c.id !== conversationId));
        // Clear current conversation if it was deleted
        if (currentConversation?.id === conversationId) {
          setCurrentConversation(null);
        }
        return true;
      }
    } catch (error) {
      console.error('Error deleting conversation:', error);
    }
    return false;
  }, [getFetchOptions, currentConversation]);

  const shareConversation = useCallback(async (miniVerseId: string, conversationId: string): Promise<string | null> => {
    try {
      const response = await fetch(`/api/miniverses/${miniVerseId}/conversations/${conversationId}/share`, {
        ...getFetchOptions(),
        method: 'POST',
      });
      if (response.ok) {
        const data = await response.json();
        return data.shareUrl || data.share_url || null;
      }
    } catch (error) {
      console.error('Error sharing conversation:', error);
    }
    return null;
  }, [getFetchOptions]);

  const addMessage = useCallback((message: MiniVerseMessage) => {
    // Always update currentConversation
    setCurrentConversation(prev => {
      if (!prev) return prev;
      const updatedMessages = [...(prev.messages || []), message];
      return {
        ...prev,
        messages: updatedMessages,
        updatedAt: Date.now(),
      };
    });

    // Also update the global conversations list to prevent stale state regressions
    setConversations(prev => {
      const convId = currentConversation?.id;
      if (!convId) return prev;
      return prev.map(c => {
        if (c.id === convId) {
          return {
            ...c,
            messages: [...(c.messages || []), message],
            updatedAt: Date.now()
          };
        }
        return c;
      });
    });
  }, [currentConversation?.id]);

  const updateLastMessage = useCallback((content: string, conversationId?: string) => {
    // If a specific conversationId is provided, update that conversation even if it's not current
    // This allows streaming to continue in the background when user switches conversations
    if (conversationId) {
      // First update currentConversation directly if it matches to ensure immediate UI feedback
      setCurrentConversation(prev => {
        if (prev && prev.id === conversationId) {
          const messages = [...(prev.messages || [])];
          if (messages.length === 0) return prev;
          const lastMsg = { ...messages[messages.length - 1] };
          lastMsg.content = (lastMsg.content || '') + content;
          messages[messages.length - 1] = lastMsg;
          return { ...prev, messages, updatedAt: Date.now() };
        }
        return prev;
      });

      // Then update the global list
      setConversations(prevConversations => {
        return prevConversations.map(c => {
          if (c.id === conversationId && c.messages && c.messages.length > 0) {
            const messages = [...c.messages];
            const lastMsg = { ...messages[messages.length - 1] };
            lastMsg.content = (lastMsg.content || '') + content;
            messages[messages.length - 1] = lastMsg;
            return { ...c, messages, updatedAt: Date.now() };
          }
          return c;
        });
      });
      return;
    }

    // Original behavior: update current conversation
    setCurrentConversation(prev => {
      if (!prev || !prev.messages || prev.messages.length === 0) return prev;
      const messages = [...prev.messages];
      const lastMsg = messages[messages.length - 1];
      messages[messages.length - 1] = { ...lastMsg, content: lastMsg.content + content };
      return { ...prev, messages, updatedAt: Date.now() };
    });
  }, []);

  const updateLastMessageThinking = useCallback((thinking: string, conversationId?: string) => {
    // If a specific conversationId is provided, update that conversation even if it's not current
    if (conversationId) {
      // Update currentConversation directly for immediate feedback
      setCurrentConversation(prev => {
        if (prev && prev.id === conversationId) {
          const messages = [...(prev.messages || [])];
          if (messages.length === 0) return prev;
          const lastMsg = { ...messages[messages.length - 1] };
          lastMsg.thinking = (lastMsg.thinking || '') + thinking;
          messages[messages.length - 1] = lastMsg;
          return { ...prev, messages, updatedAt: Date.now() };
        }
        return prev;
      });

      setConversations(prevConversations => {
        return prevConversations.map(c => {
          if (c.id === conversationId && c.messages && c.messages.length > 0) {
            const messages = [...c.messages];
            const lastMsg = { ...messages[messages.length - 1] };
            lastMsg.thinking = (lastMsg.thinking || '') + thinking;
            messages[messages.length - 1] = lastMsg;
            return { ...c, messages, updatedAt: Date.now() };
          }
          return c;
        });
      });
      return;
    }

    // Original behavior: update current conversation
    setCurrentConversation(prev => {
      if (!prev || !prev.messages || prev.messages.length === 0) return prev;
      const messages = [...prev.messages];
      const lastMsg = messages[messages.length - 1];
      messages[messages.length - 1] = {
        ...lastMsg,
        thinking: (lastMsg.thinking || '') + thinking
      };
      return { ...prev, messages, updatedAt: Date.now() };
    });
  }, []);

  const finalizeLastMessage = useCallback((updates: Partial<MiniVerseMessage>, conversationId?: string) => {
    if (conversationId) {
      // Update currentConversation directly
      setCurrentConversation(prev => {
        if (prev && prev.id === conversationId) {
          const messages = [...(prev.messages || [])];
          if (messages.length === 0) return prev;
          messages[messages.length - 1] = { ...messages[messages.length - 1], ...updates };
          return { ...prev, messages, updatedAt: Date.now() };
        }
        return prev;
      });

      // Update global list
      setConversations(prevConversations => {
        return prevConversations.map(c => {
          if (c.id === conversationId && c.messages && c.messages.length > 0) {
            const messages = [...c.messages];
            messages[messages.length - 1] = { ...messages[messages.length - 1], ...updates };
            return { ...c, messages, updatedAt: Date.now() };
          }
          return c;
        });
      });
      return;
    }

    // Original behavior: update current conversation
    setCurrentConversation(prev => {
      if (!prev || !prev.messages || prev.messages.length === 0) return prev;
      const messages = [...prev.messages];
      messages[messages.length - 1] = { ...messages[messages.length - 1], ...updates };
      return { ...prev, messages, updatedAt: Date.now() };
    });
  }, []);

  // Save a pending conversation to the backend when first AI response is received
  // This is called from MiniVerseChat when streaming is complete
  const savePendingConversation = useCallback(async (pendingConvId: string, miniVerseId: string, title: string): Promise<string | null> => {
    try {
      // Create the conversation in the backend
      const response = await fetch(`/api/miniverses/${miniVerseId}/conversations`, {
        ...getFetchOptions(),
        method: 'POST',
        body: JSON.stringify({ id: pendingConvId, title }),
      });

      if (response.ok) {
        const data = await response.json();
        const newConvId = data.conversation_id;

        // Update the current conversation with the real ID from the backend
        setCurrentConversation(prev => {
          if (!prev || prev.id !== pendingConvId) return prev;
          return {
            ...prev,
            id: newConvId,
            isPendingSave: false,
          };
        });

        // Update the conversations list
        setConversations(prev => prev.map(conv =>
          conv.id === pendingConvId
            ? { ...conv, id: newConvId, isPendingSave: false }
            : conv
        ));

        console.log('Saved pending conversation to backend:', pendingConvId, '->', newConvId);
        return newConvId;
      }
    } catch (error) {
      console.error('Error saving pending conversation:', error);
    }
    return null;
  }, [getFetchOptions]);

  const enhancePrompt = useCallback(async (miniVerseId: string, prompt: string, model?: string): Promise<string | null> => {
    try {
      const response = await fetch(`/api/miniverses/${miniVerseId}/enhance-prompt`, {
        ...getFetchOptions(),
        method: 'POST',
        body: JSON.stringify({ prompt, model }),
      });
      if (response.ok) {
        const data = await response.json();
        return data.enhanced_prompt;
      }
    } catch (error) {
      console.error('Error enhancing prompt:', error);
    }
    return null;
  }, [getFetchOptions]);

  return (
    <MiniVerseContext.Provider
      value={{
        miniVerses,
        currentMiniVerse,
        currentConversation,
        conversations,
        isLoading,
        loadMiniVerses,
        selectMiniVerse,
        createMiniVerse,
        updateMiniVerse,
        deleteMiniVerse,
        toggleShare,
        getUsersForSharing,
        getSharedUsers,
        toggleFavorite,
        uploadDocument,
        deleteDocument,
        addUrl,
        deleteUrl,
        refreshUrl,
        loadConversations,
        selectConversation,
        createConversation,
        deleteConversation,
        shareConversation,
        savePendingConversation,
        addMessage,
        updateLastMessage,
        updateLastMessageThinking,
        finalizeLastMessage,
        enhancePrompt,
        testConfig,
      }}
    >
      {children}
    </MiniVerseContext.Provider>
  );
};

export const useMiniVerse = () => {
  const context = useContext(MiniVerseContext);
  if (!context) {
    throw new Error('useMiniVerse must be used within MiniVerseProvider');
  }
  return context;
};

