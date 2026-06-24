import React, { useState, useEffect, useCallback } from 'react';
import { Plus, ChevronDown, ChevronRight, Trash2, Settings as SettingsIcon, MessageSquarePlus, Share2, Users, Star, MessageSquare, Link, Loader2 } from 'lucide-react';
import { useMiniVerse } from '../contexts/MiniVerseContext';
import { useNotification } from '../contexts/NotificationContext';
import { useTranslation } from '../i18n/useTranslation';
import { MiniVerse, MiniVerseConversation, AppView } from '../types';
import { MiniVerseShareModal } from './MiniVerseShareModal';

interface MiniVerseSidebarProps {
  onOpenMiniVerseSettings: (miniVerse?: MiniVerse) => void;
  onCreateMiniVerse: () => void;
  isNavigationBlocked?: boolean;
  onSelectApp?: (view: AppView) => void;
}

export const MiniVerseSidebar: React.FC<MiniVerseSidebarProps> = ({
  onOpenMiniVerseSettings,
  onCreateMiniVerse,
  isNavigationBlocked,
  onSelectApp,
}) => {
  const {
    miniVerses,
    currentMiniVerse,
    currentConversation,
    conversations,
    selectMiniVerse,
    selectConversation,
    deleteMiniVerse,
    createConversation,
    deleteConversation,
    shareConversation,
    toggleFavorite,
    loadConversations,
  } = useMiniVerse();
  const { confirm, success, error } = useNotification();
  const { t } = useTranslation();
  const [expandedMiniVerses, setExpandedMiniVerses] = useState<Set<string>>(new Set());
  const [sharedConversations, setSharedConversations] = useState<Set<string>>(new Set());
  // Cache conversations per Mini Verse for expand/collapse functionality
  const [conversationsCache, setConversationsCache] = useState<Record<string, MiniVerseConversation[]>>({});

  const [shareModalOpen, setShareModalOpen] = useState(false);
  const [miniVerseToShare, setMiniVerseToShare] = useState<MiniVerse | null>(null);

  // Loading states for individual buttons to prevent double-clicks
  const [loadingStates, setLoadingStates] = useState<{
    newChat: Set<string>;
    delete: Set<string>;
    share: Set<string>;
    favorite: Set<string>;
    shareConv: Set<string>;
    deleteConv: Set<string>;
  }>({
    newChat: new Set(),
    delete: new Set(),
    share: new Set(),
    favorite: new Set(),
    shareConv: new Set(),
    deleteConv: new Set(),
  });

  // Helper to set loading state for a specific action and ID
  const setLoading = useCallback((action: keyof typeof loadingStates, id: string, loading: boolean) => {
    setLoadingStates(prev => {
      const newSet = new Set(prev[action]);
      if (loading) {
        newSet.add(id);
      } else {
        newSet.delete(id);
      }
      return { ...prev, [action]: newSet };
    });
  }, []);

  const isLoading = useCallback((action: keyof typeof loadingStates, id: string) => {
    return loadingStates[action].has(id);
  }, [loadingStates]);

  // Update cache when conversations change for the current Mini Verse
  // IMPORTANT: Only cache conversations that actually belong to this Mini Verse
  // to prevent cross-contamination between different Mini Verses
  useEffect(() => {
    if (currentMiniVerse && conversations) {
      // Filter to only include conversations that belong to this Mini Verse
      const filteredConversations = conversations.filter(
        conv => conv.mini_verse_id === currentMiniVerse.id
      );
      setConversationsCache(prev => ({
        ...prev,
        [currentMiniVerse.id]: filteredConversations
      }));
    }
  }, [currentMiniVerse, conversations]);

  // Load conversations for a Mini Verse when expanding (if not already in cache)
  const loadConversationsForMiniVerse = useCallback(async (miniVerseId: string) => {
    if (!conversationsCache[miniVerseId]) {
      const convs = await loadConversations(miniVerseId);
      setConversationsCache(prev => ({
        ...prev,
        [miniVerseId]: convs
      }));
    }
  }, [loadConversations, conversationsCache]);

  const toggleExpand = useCallback(async (id: string) => {
    const willExpand = !expandedMiniVerses.has(id);

    setExpandedMiniVerses(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });

    // If expanding, load conversations for this Mini Verse
    if (willExpand) {
      await loadConversationsForMiniVerse(id);
    }
  }, [expandedMiniVerses, loadConversationsForMiniVerse]);

  const handleSelectMiniVerse = async (mv: MiniVerse) => {
    if (isNavigationBlocked) return;
    await selectMiniVerse(mv.id);
    if (onSelectApp) onSelectApp('chat');

    // Always expand and load conversations when selecting a Mini Verse
    // This ensures the conversation history is visible immediately
    if (!expandedMiniVerses.has(mv.id)) {
      setExpandedMiniVerses(prev => {
        const next = new Set(prev);
        next.add(mv.id);
        return next;
      });
    }

    // Always load fresh conversations when selecting (don't rely on cache)
    // This ensures we have the latest data after selectMiniVerse clears the global state
    const convs = await loadConversations(mv.id);
    setConversationsCache(prev => ({
      ...prev,
      [mv.id]: convs
    }));
  };

  const handleDeleteMiniVerse = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    e.preventDefault();

    // Prevent double-clicks
    if (isLoading('delete', id)) return;

    const confirmed = await confirm({
      title: t.deleteMiniVerse,
      message: t.deleteMiniVerseMessage,
      confirmText: t.delete,
      cancelText: t.cancel,
      variant: 'danger',
    });

    if (confirmed) {
      setLoading('delete', id, true);
      try {
        const deleted = await deleteMiniVerse(id);
        if (deleted) {
          success(t.miniVerseDeleted);
        } else {
          error(t.failedToDeleteMiniVerse);
        }
      } finally {
        setLoading('delete', id, false);
      }
    }
  };

  const handleNewChat = async (e: React.MouseEvent, miniVerseId: string) => {
    e.stopPropagation();
    e.preventDefault();

    // Prevent double-clicks
    if (isLoading('newChat', miniVerseId)) return;

    setLoading('newChat', miniVerseId, true);
    try {
      await selectMiniVerse(miniVerseId);
      const convId = await createConversation(miniVerseId);
      if (convId) {
        if (onSelectApp) onSelectApp('chat');
        // Refresh the cache for this Mini Verse
        const convs = await loadConversations(miniVerseId);
        setConversationsCache(prev => ({
          ...prev,
          [miniVerseId]: convs
        }));
      }
    } finally {
      setLoading('newChat', miniVerseId, false);
    }
  };

  const handleEditMiniVerse = (e: React.MouseEvent, mv: MiniVerse) => {
    e.stopPropagation();
    e.preventDefault();
    onOpenMiniVerseSettings(mv);
  };

  const handleToggleShare = (e: React.MouseEvent, mv: MiniVerse) => {
    e.stopPropagation();
    e.preventDefault();
    setMiniVerseToShare(mv);
    setShareModalOpen(true);
  };

  const handleToggleFavorite = async (e: React.MouseEvent, mv: MiniVerse) => {
    e.stopPropagation();
    e.preventDefault();

    // Prevent double-clicks
    if (isLoading('favorite', mv.id)) return;

    setLoading('favorite', mv.id, true);
    try {
      const toggled = await toggleFavorite(mv.id);
      if (toggled) {
        success(mv.is_favorited ? t.removedFromFavorites : t.addedToFavorites);
      } else {
        error(t.failedToUpdateFavorite);
      }
    } finally {
      setLoading('favorite', mv.id, false);
    }
  };

  return (
    <div className={`miniverse-sidebar-section ${isNavigationBlocked ? 'navigation-blocked' : ''}`}>
      <div className="miniverse-header">
        <h3>{t.miniVerses}</h3>
        <button
          type="button"
          className="miniverse-add-button"
          onClick={() => { if (!isNavigationBlocked) onCreateMiniVerse(); }}
          title={t.createMiniVerse}
          aria-label={t.createMiniVerse}
          disabled={isNavigationBlocked}
        >
          <Plus size={16} />
        </button>
      </div>

      <div className="miniverse-list" role="list">
        {/* Filter out draft Mini Verses that are still being created in the wizard */}
        {(() => {
          const visibleMiniVerses = miniVerses.filter(mv => !mv.is_draft);

          if (visibleMiniVerses.length === 0) {
            return (
              <div className="miniverse-empty">
                <p>{t.noMiniVersesYet}</p>
                <button
                  type="button"
                  className="miniverse-create-button"
                  onClick={() => { if (!isNavigationBlocked) onCreateMiniVerse(); }}
                  aria-label={t.createMiniVerse}
                  disabled={isNavigationBlocked}
                >
                  <Plus size={16} />
                  {t.createMiniVerse}
                </button>
              </div>
            );
          }

          return visibleMiniVerses.map((mv) => {
            // is_owner comes as 1/0 from backend, convert to boolean properly
            const isOwner = Boolean(mv.is_owner);
            const isFavorited = !isOwner && mv.is_favorited;
            const isActive = currentMiniVerse?.id === mv.id;
            return (
              <div key={mv.id} className="miniverse-item-container" role="listitem">
                <div
                  className={`miniverse-item ${isActive ? 'active' : ''} ${mv.is_shared ? 'shared' : ''} ${!isOwner ? 'not-owner' : ''} ${isFavorited ? 'favorited' : ''}`}
                  onClick={() => handleSelectMiniVerse(mv)}
                  onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); handleSelectMiniVerse(mv); } }}
                  style={{ borderLeftColor: mv.color }}
                  role="button"
                  tabIndex={0}
                  aria-selected={isActive}
                  aria-expanded={expandedMiniVerses.has(mv.id)}
                >
                  <button
                    type="button"
                    className="miniverse-expand-button"
                    onClick={(e) => { e.stopPropagation(); e.preventDefault(); toggleExpand(mv.id); }}
                    aria-label={expandedMiniVerses.has(mv.id) ? t.collapseConversations : t.expandConversations}
                    aria-expanded={expandedMiniVerses.has(mv.id)}
                  >
                    {expandedMiniVerses.has(mv.id) ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                  </button>
                  <span className="miniverse-icon" aria-hidden="true">{mv.icon}</span>
                  <div className="miniverse-info">
                    <div className="miniverse-name-row">
                      <span className="miniverse-name">{mv.name}</span>
                      {mv.is_shared && (
                        <span className="miniverse-shared-badge" title={isOwner ? t.miniVerseShared : `${t.sharedByUser} ${mv.owner_username || 'user'}`} aria-label={t.shareMiniVerse}>
                          <Users size={10} />
                        </span>
                      )}
                      {!isOwner && mv.is_favorited && (
                        <span className="miniverse-favorited-badge" title={t.addedToFavorites} aria-label={t.addedToFavorites}>
                          <Star size={10} fill="currentColor" />
                        </span>
                      )}
                    </div>
                    <span className="miniverse-stats">
                      {mv.document_count || 0} {t.docs}
                      {!isOwner && mv.owner_username && <span className="owner-badge"> • {t.byOwner} {mv.owner_username}</span>}
                    </span>
                  </div>
                  <div className="miniverse-actions" role="group" aria-label={t.miniVerses}>
                    <button
                      type="button"
                      className={`miniverse-action-button ${isLoading('newChat', mv.id) ? 'loading' : ''}`}
                      onClick={(e) => { if (!isNavigationBlocked) handleNewChat(e, mv.id); }}
                      disabled={isLoading('newChat', mv.id) || isNavigationBlocked}
                      title={t.newChat}
                      aria-label={t.newChat}
                      aria-busy={isLoading('newChat', mv.id)}
                    >
                      {isLoading('newChat', mv.id) ? <Loader2 size={14} className="spinning" /> : <MessageSquarePlus size={14} />}
                    </button>
                    {isOwner ? (
                      <>
                        {/* Owner actions: Share, Settings, Delete */}
                        <button
                          type="button"
                          className={`miniverse-action-button ${mv.is_shared ? 'shared' : ''} ${isLoading('share', mv.id) ? 'loading' : ''}`}
                          onClick={(e) => { if (!isNavigationBlocked) handleToggleShare(e, mv); }}
                          disabled={isLoading('share', mv.id) || isNavigationBlocked}
                          title={mv.is_shared ? t.makePrivate : t.shareMiniVerse}
                          aria-label={mv.is_shared ? t.makePrivate : t.shareMiniVerse}
                          aria-pressed={mv.is_shared}
                          aria-busy={isLoading('share', mv.id)}
                        >
                          {isLoading('share', mv.id) ? <Loader2 size={14} className="spinning" /> : <Share2 size={14} />}
                        </button>
                        <button
                          type="button"
                          className="miniverse-action-button"
                          onClick={(e) => { if (!isNavigationBlocked) handleEditMiniVerse(e, mv); }}
                          title={t.settings}
                          aria-label={t.settings}
                          disabled={isNavigationBlocked}
                        >
                          <SettingsIcon size={14} />
                        </button>
                        <button
                          type="button"
                          className={`miniverse-action-button danger ${isLoading('delete', mv.id) ? 'loading' : ''}`}
                          onClick={(e) => { if (!isNavigationBlocked) handleDeleteMiniVerse(e, mv.id); }}
                          disabled={isLoading('delete', mv.id) || isNavigationBlocked}
                          title={t.delete}
                          aria-label={t.deleteMiniVerse}
                          aria-busy={isLoading('delete', mv.id)}
                        >
                          {isLoading('delete', mv.id) ? <Loader2 size={14} className="spinning" /> : <Trash2 size={14} />}
                        </button>
                      </>
                    ) : (
                      <>
                        {/* Non-owner actions: Favorite only */}
                        <button
                          type="button"
                          className={`miniverse-action-button favorite ${mv.is_favorited ? 'favorited' : ''} ${isLoading('favorite', mv.id) ? 'loading' : ''}`}
                          onClick={(e) => { if (!isNavigationBlocked) handleToggleFavorite(e, mv); }}
                          disabled={isLoading('favorite', mv.id) || isNavigationBlocked}
                          title={mv.is_favorited ? t.removeFromFavorites : t.addToFavorites}
                          aria-label={mv.is_favorited ? t.removeFromFavorites : t.addToFavorites}
                          aria-pressed={mv.is_favorited}
                          aria-busy={isLoading('favorite', mv.id)}
                        >
                          {isLoading('favorite', mv.id) ? <Loader2 size={14} className="spinning" /> : <Star size={14} fill={mv.is_favorited ? "currentColor" : "none"} />}
                        </button>
                      </>
                    )}
                  </div>
                </div>

                {expandedMiniVerses.has(mv.id) && (
                  <div className="miniverse-conversations" role="list" aria-label={t.conversations}>
                    {(() => {
                      // Use cached conversations, or fall back to global conversations if this is the current Mini Verse
                      // Filter out pending conversations that haven't received an AI response yet
                      const allConversations = conversationsCache[mv.id] || (currentMiniVerse?.id === mv.id ? conversations : []);
                      const mvConversations = allConversations.filter(conv => !conv.isPendingSave);
                      return mvConversations.length > 0 ? (
                        mvConversations.map((conv) => {
                          const isConvActive = currentConversation?.id === conv.id;
                          const isShareLoading = isLoading('shareConv', conv.id);
                          const isDeleteLoading = isLoading('deleteConv', conv.id);

                          return (
                            <div
                              key={conv.id}
                              className={`miniverse-conversation-item ${isConvActive ? 'active' : ''} ${isNavigationBlocked ? 'disabled' : ''}`}
                              onClick={(e) => { if (!isNavigationBlocked) { e.stopPropagation(); selectConversation(conv.id, mv.id); if (onSelectApp) onSelectApp('chat'); } }}
                              onKeyDown={(e) => { if (!isNavigationBlocked && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); e.stopPropagation(); selectConversation(conv.id, mv.id); if (onSelectApp) onSelectApp('chat'); } }}
                              role="listitem"
                              tabIndex={isNavigationBlocked ? -1 : 0}
                              aria-selected={isConvActive}
                            >
                              <MessageSquare size={12} aria-hidden="true" />
                              <span className="conversation-title">{conv.title}</span>
                              <div className="conversation-actions" role="group" aria-label="Conversation actions">
                                <button
                                  type="button"
                                  className={`conversation-action-button ${sharedConversations.has(conv.id) ? 'shared' : ''} ${isShareLoading ? 'loading' : ''}`}
                                  disabled={isShareLoading || isNavigationBlocked}
                                  onClick={async (e) => {
                                    e.stopPropagation();
                                    e.preventDefault();
                                    if (isShareLoading || isNavigationBlocked) return;

                                    setLoading('shareConv', conv.id, true);
                                    try {
                                      const shareUrl = await shareConversation(mv.id, conv.id);
                                      if (shareUrl) {
                                        const fullUrl = `${window.location.origin}${shareUrl}`;
                                        await navigator.clipboard.writeText(fullUrl);
                                        setSharedConversations(prev => new Set([...prev, conv.id]));
                                        success(t.shareLinkCopiedMiniVerse);
                                      } else {
                                        error(t.failedToShareConversation);
                                      }
                                    } finally {
                                      setLoading('shareConv', conv.id, false);
                                    }
                                  }}
                                  title={sharedConversations.has(conv.id) ? t.copyShareLink : t.shareConversationTooltip}
                                  aria-label={sharedConversations.has(conv.id) ? t.copyShareLink : t.shareConversationTooltip}
                                  aria-busy={isShareLoading}
                                >
                                  {isShareLoading ? <Loader2 size={10} className="spinning" /> : <Link size={10} />}
                                </button>
                                <button
                                  type="button"
                                  className={`conversation-action-button danger ${isDeleteLoading ? 'loading' : ''}`}
                                  disabled={isDeleteLoading || isNavigationBlocked}
                                  onClick={async (e) => {
                                    e.stopPropagation();
                                    e.preventDefault();
                                    if (isDeleteLoading || isNavigationBlocked) return;

                                    const confirmed = await confirm({
                                      title: t.deleteConversationTitle,
                                      message: t.deleteConversationMiniVerseMessage,
                                      variant: 'danger',
                                    });
                                    if (confirmed) {
                                      setLoading('deleteConv', conv.id, true);
                                      try {
                                        const deleted = await deleteConversation(mv.id, conv.id);
                                        if (deleted) {
                                          success(t.conversationDeleted);
                                          // Update the cache after deletion
                                          setConversationsCache(prev => ({
                                            ...prev,
                                            [mv.id]: (prev[mv.id] || []).filter(c => c.id !== conv.id)
                                          }));
                                        } else {
                                          error(t.failedToDeleteConversation);
                                        }
                                      } finally {
                                        setLoading('deleteConv', conv.id, false);
                                      }
                                    }
                                  }}
                                  title={t.deleteConversationTooltip}
                                  aria-label={t.deleteConversationTooltip}
                                  aria-busy={isDeleteLoading}
                                >
                                  {isDeleteLoading ? <Loader2 size={10} className="spinning" /> : <Trash2 size={10} />}
                                </button>
                              </div>
                            </div>
                          );
                        })
                      ) : null;
                    })()}
                  </div>
                )}
              </div>
            );
          });
        })()}
      </div>

      {miniVerseToShare && (
        <MiniVerseShareModal
          isOpen={shareModalOpen}
          miniVerse={miniVerseToShare}
          onClose={() => {
            setShareModalOpen(false);
            setMiniVerseToShare(null);
          }}
        />
      )}
    </div>
  );
};

