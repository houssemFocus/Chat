import React, { createContext, useContext, useState, useCallback, ReactNode, useEffect } from 'react';
export interface RagConversation {
  id: string;
  title: string;
  timestamp?: number;
}

export interface RagJuridiqueContextType {
  conversations: RagConversation[];
  activeConversationId: string | null;
  sidebarLoading: boolean;
  loadingDeleteId: string | null;
  loadConversations: () => Promise<void>;
  selectConversation: (id: string | null) => void;
  deleteConversation: (id: string) => Promise<boolean>;
  createConversation: () => void;
}

const RagJuridiqueContext = createContext<RagJuridiqueContextType | undefined>(undefined);

export const RagJuridiqueProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [conversations, setConversations] = useState<RagConversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [sidebarLoading, setSidebarLoading] = useState(false);
  const [loadingDeleteId, setLoadingDeleteId] = useState<string | null>(null);

  const loadConversations = useCallback(async () => {
    setSidebarLoading(true);
    try {
      const res = await fetch('/api/rag-juridique/conversations', { credentials: 'include' });
      if (res.ok) {
        const data = await res.json();
        setConversations(data.conversations || []);
      }
    } catch (e) {
      console.error('Failed to load RAG conversations', e);
    } finally {
      setSidebarLoading(false);
    }
  }, []);

  const selectConversation = useCallback((id: string | null) => {
    setActiveConversationId(id);
  }, []);

  const createConversation = useCallback(() => {
    setActiveConversationId(null);
  }, []);

  const deleteConversation = useCallback(async (id: string) => {
    setLoadingDeleteId(id);
    try {
      const res = await fetch(`/api/rag-juridique/conversations/${id}`, {
        method: 'DELETE',
        credentials: 'include'
      });
      if (res.ok) {
        setConversations(prev => prev.filter(c => c.id !== id));
        if (activeConversationId === id) {
          setActiveConversationId(null);
        }
        return true;
      }
    } catch (e) {
      console.error('Failed to delete RAG conversation', e);
    } finally {
      setLoadingDeleteId(null);
    }
    return false;
  }, [activeConversationId]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  return (
    <RagJuridiqueContext.Provider
      value={{
        conversations,
        activeConversationId,
        sidebarLoading,
        loadingDeleteId,
        loadConversations,
        selectConversation,
        deleteConversation,
        createConversation,
      }}
    >
      {children}
    </RagJuridiqueContext.Provider>
  );
};

export const useRagJuridique = () => {
  const context = useContext(RagJuridiqueContext);
  if (context === undefined) {
    throw new Error('useRagJuridique must be used within a RagJuridiqueProvider');
  }
  return context;
};
