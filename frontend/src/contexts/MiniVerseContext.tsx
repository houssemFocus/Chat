import React, { createContext, useContext, useState, useCallback, useEffect } from 'react';
import { useAuth } from './AuthContext';
import { MiniVerse, MiniVerseConversation, MiniVerseMessage, MiniVerseURL } from '../types';

interface TestConfigResult {
  success: boolean;
  test_query: string;
  response: string;
  error?: string;
}

interface MiniVerseContextType {
  miniVerses: MiniVerse[];
  currentMiniVerse: MiniVerse | null;
  currentConversation: MiniVerseConversation | null;
  isLoading: boolean;
  loadMiniVerses: () => Promise<void>;
  selectMiniVerse: (id: string | null) => Promise<void>;
  createMiniVerse: (data: Partial<MiniVerse>) => Promise<string | null>;
  updateMiniVerse: (id: string, data: Partial<MiniVerse>) => Promise<boolean>;
  deleteMiniVerse: (id: string) => Promise<boolean>;
  toggleShare: (id: string, isShared: boolean) => Promise<boolean>;
  toggleFavorite: (id: string) => Promise<boolean>;  // Toggle favorite status for shared Mini Verses
  uploadDocument: (miniVerseId: string, file: File, model?: string) => Promise<boolean>;
  deleteDocument: (miniVerseId: string, docId: string) => Promise<boolean>;
  // URL Management
  addUrl: (miniVerseId: string, url: string) => Promise<MiniVerseURL | null>;
  deleteUrl: (miniVerseId: string, urlId: number) => Promise<boolean>;
  refreshUrl: (miniVerseId: string, urlId: number) => Promise<boolean>;
  // Conversations
  selectConversation: (id: string | null) => Promise<void>;
  createConversation: (miniVerseId: string, title?: string) => Promise<string | null>;
  addMessage: (message: MiniVerseMessage) => void;
  updateLastMessage: (content: string) => void;
  enhancePrompt: (miniVerseId: string, prompt: string, model?: string) => Promise<string | null>;
  // Test/Preview
  testConfig: (config: Partial<MiniVerse> & { test_query?: string; test_content?: string }) => Promise<TestConfigResult | null>;
}

const MiniVerseContext = createContext<MiniVerseContextType | undefined>(undefined);

export const MiniVerseProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { authToken } = useAuth();
  const [miniVerses, setMiniVerses] = useState<MiniVerse[]>([]);
  const [currentMiniVerse, setCurrentMiniVerse] = useState<MiniVerse | null>(null);
  const [currentConversation, setCurrentConversation] = useState<MiniVerseConversation | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const getFetchOptions = useCallback((options: RequestInit = {}): RequestInit => ({
    ...options,
    credentials: 'include',
    headers: {
      ...options.headers,
      'Authorization': `Bearer ${authToken}`,
      'Content-Type': 'application/json',
    },
  }), [authToken]);

  const loadMiniVerses = useCallback(async () => {
    if (!authToken) return;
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
  }, [authToken, getFetchOptions]);

  useEffect(() => {
    if (authToken) {
      loadMiniVerses();
    }
  }, [authToken, loadMiniVerses]);

  const selectMiniVerse = useCallback(async (id: string | null) => {
    if (!id) {
      setCurrentMiniVerse(null);
      setCurrentConversation(null);
      return;
    }
    try {
      const response = await fetch(`/api/miniverses/${id}`, getFetchOptions());
      if (response.ok) {
        const data = await response.json();
        setCurrentMiniVerse(data.miniverse);
        setCurrentConversation(null);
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

  const toggleShare = useCallback(async (id: string, isShared: boolean): Promise<boolean> => {
    try {
      const response = await fetch(`/api/miniverses/${id}/share`, {
        ...getFetchOptions(),
        method: 'POST',
        body: JSON.stringify({ is_shared: isShared }),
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

  const uploadDocument = useCallback(async (miniVerseId: string, file: File, model?: string): Promise<boolean> => {
    try {
      const formData = new FormData();
      formData.append('file', file);
      if (model) formData.append('model', model);

      const response = await fetch(`/api/miniverses/${miniVerseId}/documents`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Authorization': `Bearer ${authToken}` },
        body: formData,
      });
      if (response.ok) {
        if (currentMiniVerse?.id === miniVerseId) {
          await selectMiniVerse(miniVerseId);
        }
        return true;
      }
    } catch (error) {
      console.error('Error uploading document:', error);
    }
    return false;
  }, [authToken, currentMiniVerse, selectMiniVerse]);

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

  // Test/Preview configuration
  const testConfig = useCallback(async (config: Partial<MiniVerse> & { test_query?: string; test_content?: string }): Promise<TestConfigResult | null> => {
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

  const selectConversation = useCallback(async (id: string | null) => {
    if (!id || !currentMiniVerse) {
      setCurrentConversation(null);
      return;
    }
    try {
      const response = await fetch(
        `/api/miniverses/${currentMiniVerse.id}/conversations/${id}/messages`,
        getFetchOptions()
      );
      if (response.ok) {
        const data = await response.json();
        setCurrentConversation({
          id,
          mini_verse_id: currentMiniVerse.id,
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

  const createConversation = useCallback(async (miniVerseId: string, title?: string): Promise<string | null> => {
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
          messages: [],
        };
        setCurrentConversation(newConv);
        return data.conversation_id;
      }
    } catch (error) {
      console.error('Error creating conversation:', error);
    }
    return null;
  }, [getFetchOptions]);

  const addMessage = useCallback((message: MiniVerseMessage) => {
    setCurrentConversation(prev => {
      if (!prev) return prev;
      return {
        ...prev,
        messages: [...(prev.messages || []), message],
        updatedAt: Date.now(),
      };
    });
  }, []);

  const updateLastMessage = useCallback((content: string) => {
    setCurrentConversation(prev => {
      if (!prev || !prev.messages || prev.messages.length === 0) return prev;
      const messages = [...prev.messages];
      const lastMsg = messages[messages.length - 1];
      messages[messages.length - 1] = { ...lastMsg, content: lastMsg.content + content };
      return { ...prev, messages, updatedAt: Date.now() };
    });
  }, []);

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
        isLoading,
        loadMiniVerses,
        selectMiniVerse,
        createMiniVerse,
        updateMiniVerse,
        deleteMiniVerse,
        toggleShare,
        toggleFavorite,
        uploadDocument,
        deleteDocument,
        addUrl,
        deleteUrl,
        refreshUrl,
        selectConversation,
        createConversation,
        addMessage,
        updateLastMessage,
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

