import React, { useState } from 'react';
import { Plus, ChevronDown, ChevronRight, Trash2, Settings as SettingsIcon, MessageSquarePlus, Share2, Users, Star } from 'lucide-react';
import { useMiniVerse } from '../contexts/MiniVerseContext';
import { useNotification } from '../contexts/NotificationContext';
import { MiniVerse } from '../types';

interface MiniVerseSidebarProps {
  onOpenMiniVerseSettings: (miniVerse?: MiniVerse) => void;
  onCreateMiniVerse: () => void;
}

export const MiniVerseSidebar: React.FC<MiniVerseSidebarProps> = ({
  onOpenMiniVerseSettings,
  onCreateMiniVerse,
}) => {
  const {
    miniVerses,
    currentMiniVerse,
    selectMiniVerse,
    deleteMiniVerse,
    createConversation,
    toggleShare,
    toggleFavorite,
  } = useMiniVerse();
  const { confirm, success, error } = useNotification();
  const [expandedMiniVerses, setExpandedMiniVerses] = useState<Set<string>>(new Set());

  const toggleExpand = (id: string) => {
    setExpandedMiniVerses(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const handleSelectMiniVerse = async (mv: MiniVerse) => {
    await selectMiniVerse(mv.id);
    if (!expandedMiniVerses.has(mv.id)) {
      toggleExpand(mv.id);
    }
  };

  const handleDeleteMiniVerse = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    const confirmed = await confirm({
      title: 'Delete Mini Verse',
      message: 'Are you sure you want to delete this Mini Verse? All documents and conversations will be permanently deleted.',
      confirmText: 'Delete',
      cancelText: 'Cancel',
      variant: 'danger',
    });

    if (confirmed) {
      const deleted = await deleteMiniVerse(id);
      if (deleted) {
        success('Mini Verse deleted');
      } else {
        error('Failed to delete Mini Verse');
      }
    }
  };

  const handleNewChat = async (e: React.MouseEvent, miniVerseId: string) => {
    e.stopPropagation();
    const convId = await createConversation(miniVerseId);
    if (convId) {
      await selectMiniVerse(miniVerseId);
    }
  };

  const handleEditMiniVerse = (e: React.MouseEvent, mv: MiniVerse) => {
    e.stopPropagation();
    onOpenMiniVerseSettings(mv);
  };

  const handleToggleShare = async (e: React.MouseEvent, mv: MiniVerse) => {
    e.stopPropagation();
    const newShareStatus = !mv.is_shared;
    const message = newShareStatus
      ? 'Share this Mini Verse with all users?'
      : 'Make this Mini Verse private?';

    const confirmed = await confirm({
      title: newShareStatus ? 'Share Mini Verse' : 'Make Private',
      message,
      confirmText: newShareStatus ? 'Share' : 'Make Private',
      cancelText: 'Cancel',
      variant: 'info',
    });

    if (confirmed) {
      const shared = await toggleShare(mv.id, newShareStatus);
      if (shared) {
        success(newShareStatus ? 'Mini Verse shared with all users' : 'Mini Verse is now private');
      } else {
        error('Failed to update sharing settings');
      }
    }
  };

  const handleToggleFavorite = async (e: React.MouseEvent, mv: MiniVerse) => {
    e.stopPropagation();
    const toggled = await toggleFavorite(mv.id);
    if (toggled) {
      success(mv.is_favorited ? 'Removed from favorites' : 'Added to favorites');
    } else {
      error('Failed to update favorite status');
    }
  };

  return (
    <div className="miniverse-sidebar-section">
      <div className="miniverse-header">
        <h3>Mini Verses</h3>
        <button
          className="miniverse-add-button"
          onClick={onCreateMiniVerse}
          title="Create Mini Verse"
        >
          <Plus size={16} />
        </button>
      </div>

      <div className="miniverse-list">
        {miniVerses.map((mv) => {
          // is_owner comes as 1/0 from backend, convert to boolean properly
          const isOwner = Boolean(mv.is_owner);
          const isFavorited = !isOwner && mv.is_favorited;
          return (
          <div key={mv.id} className="miniverse-item-container">
            <div
              className={`miniverse-item ${currentMiniVerse?.id === mv.id ? 'active' : ''} ${mv.is_shared ? 'shared' : ''} ${!isOwner ? 'not-owner' : ''} ${isFavorited ? 'favorited' : ''}`}
              onClick={() => handleSelectMiniVerse(mv)}
              style={{ borderLeftColor: mv.color }}
            >
              <button
                className="miniverse-expand-button"
                onClick={(e) => { e.stopPropagation(); toggleExpand(mv.id); }}
              >
                {expandedMiniVerses.has(mv.id) ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              </button>
              <span className="miniverse-icon">{mv.icon}</span>
              <div className="miniverse-info">
                <div className="miniverse-name-row">
                  <span className="miniverse-name">{mv.name}</span>
                  {mv.is_shared && (
                    <span className="miniverse-shared-badge" title={isOwner ? "Shared with all users" : `Shared by ${mv.owner_username || 'another user'}`}>
                      <Users size={10} />
                    </span>
                  )}
                  {!isOwner && mv.is_favorited && (
                    <span className="miniverse-favorited-badge" title="Favorited">
                      <Star size={10} fill="currentColor" />
                    </span>
                  )}
                </div>
                <span className="miniverse-stats">
                  {mv.document_count || 0} docs
                  {!isOwner && mv.owner_username && <span className="owner-badge"> • by {mv.owner_username}</span>}
                </span>
              </div>
              <div className="miniverse-actions">
                <button
                  className="miniverse-action-button"
                  onClick={(e) => handleNewChat(e, mv.id)}
                  title="New Chat"
                >
                  <MessageSquarePlus size={14} />
                </button>
                {isOwner ? (
                  <>
                    {/* Owner actions: Share, Settings, Delete */}
                    <button
                      className={`miniverse-action-button ${mv.is_shared ? 'shared' : ''}`}
                      onClick={(e) => handleToggleShare(e, mv)}
                      title={mv.is_shared ? "Shared - Click to make private" : "Click to share with all users"}
                    >
                      <Share2 size={14} />
                    </button>
                    <button
                      className="miniverse-action-button"
                      onClick={(e) => handleEditMiniVerse(e, mv)}
                      title="Settings"
                    >
                      <SettingsIcon size={14} />
                    </button>
                    <button
                      className="miniverse-action-button danger"
                      onClick={(e) => handleDeleteMiniVerse(e, mv.id)}
                      title="Delete"
                    >
                      <Trash2 size={14} />
                    </button>
                  </>
                ) : (
                  <>
                    {/* Non-owner actions: Favorite only */}
                    <button
                      className={`miniverse-action-button favorite ${mv.is_favorited ? 'favorited' : ''}`}
                      onClick={(e) => handleToggleFavorite(e, mv)}
                      title={mv.is_favorited ? "Remove from favorites" : "Add to favorites"}
                    >
                      <Star size={14} fill={mv.is_favorited ? "currentColor" : "none"} />
                    </button>
                  </>
                )}
              </div>
            </div>

            {expandedMiniVerses.has(mv.id) && currentMiniVerse?.id === mv.id && (
              <div className="miniverse-conversations">
                {/* Conversations would be listed here */}
                <div className="miniverse-conversation-placeholder">
                  Click to start chatting with this Mini Verse
                </div>
              </div>
            )}
          </div>
        );
        })}

        {miniVerses.length === 0 && (
          <div className="miniverse-empty">
            <p>No Mini Verses yet</p>
            <button className="miniverse-create-button" onClick={onCreateMiniVerse}>
              <Plus size={16} />
              Create your first Mini Verse
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

