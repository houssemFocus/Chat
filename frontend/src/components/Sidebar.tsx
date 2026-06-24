import React, { ReactNode, useState, useEffect, useRef, useCallback } from 'react';
import { MessageSquarePlus, Trash2, Settings as SettingsIcon, Share2, Menu, X, PanelLeftClose, PanelLeft, Clock, ChevronDown, ChevronRight, Loader2, MessageSquare } from 'lucide-react';
import { useChat } from '../contexts/ChatContext';
import { useNotification } from '../contexts/NotificationContext';
import { useAuth } from '../contexts/AuthContext';
import { useMiniVerse } from '../contexts/MiniVerseContext';
import { useTranslation } from '../i18n';
import { useRagJuridique } from '../contexts/RagJuridiqueContext';

interface SidebarProps {
  onOpenSettings: () => void;
  onOpenFileManager: () => void;
  onCloseFileManager: () => void;
  miniVerseSection?: ReactNode;
  isNavigationBlocked?: boolean;
  currentView?: string;
  onSelectApp?: (view: 'chat' | 'fileManager' | 'miniVerseEditor' | 'ragJuridique' | 'ragJuridiqueAdmin') => void;
}

const MIN_SIDEBAR_WIDTH = 180;
const MAX_SIDEBAR_WIDTH = 500;
const DEFAULT_SIDEBAR_WIDTH = 260;
const COLLAPSED_WIDTH = 0;

export const Sidebar: React.FC<SidebarProps> = ({ onOpenSettings, onCloseFileManager, miniVerseSection, isNavigationBlocked, currentView, onSelectApp }) => {
  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [isMobile, setIsMobile] = useState(false);
  const [sidebarWidth, setSidebarWidth] = useState(() => {
    const saved = localStorage.getItem('sidebarWidth');
    return saved ? parseInt(saved, 10) : DEFAULT_SIDEBAR_WIDTH;
  });
  const [isCollapsed, setIsCollapsed] = useState(() => {
    return localStorage.getItem('sidebarCollapsed') === 'true';
  });
  const [isResizing, setIsResizing] = useState(false);
  const sidebarRef = useRef<HTMLDivElement>(null);
  const { t } = useTranslation();

  const [isRagExpanded, setIsRagExpanded] = useState(false);
  const ragContext = useRagJuridique();

  // Save sidebar width to localStorage
  useEffect(() => {
    if (!isCollapsed) {
      localStorage.setItem('sidebarWidth', sidebarWidth.toString());
    }
  }, [sidebarWidth, isCollapsed]);

  // Save collapsed state to localStorage
  useEffect(() => {
    localStorage.setItem('sidebarCollapsed', isCollapsed.toString());
  }, [isCollapsed]);

  // Handle resize drag
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    setIsResizing(true);
  }, []);

  const handleMouseMove = useCallback((e: MouseEvent) => {
    if (!isResizing) return;

    const newWidth = e.clientX;
    if (newWidth >= MIN_SIDEBAR_WIDTH && newWidth <= MAX_SIDEBAR_WIDTH) {
      setSidebarWidth(newWidth);
      if (isCollapsed) setIsCollapsed(false);
    } else if (newWidth < MIN_SIDEBAR_WIDTH / 2) {
      // Collapse if dragged very small
      setIsCollapsed(true);
    }
  }, [isResizing, isCollapsed]);

  const handleMouseUp = useCallback(() => {
    setIsResizing(false);
  }, []);

  // Add/remove mouse event listeners for resizing
  useEffect(() => {
    if (isResizing) {
      document.addEventListener('mousemove', handleMouseMove);
      document.addEventListener('mouseup', handleMouseUp);
      document.body.style.cursor = 'ew-resize';
      document.body.style.userSelect = 'none';
    }

    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };
  }, [isResizing, handleMouseMove, handleMouseUp]);

  const toggleCollapse = () => {
    setIsCollapsed(!isCollapsed);
  };

  // Check if we're on mobile
  useEffect(() => {
    const checkMobile = () => {
      setIsMobile(window.innerWidth <= 768);
    };
    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  // Close sidebar when clicking outside on mobile
  useEffect(() => {
    if (isMobileOpen && isMobile) {
      const handleClickOutside = (e: MouseEvent) => {
        const sidebar = document.querySelector('.sidebar');
        const toggleBtn = document.querySelector('.mobile-menu-toggle');
        if (sidebar && !sidebar.contains(e.target as Node) && !toggleBtn?.contains(e.target as Node)) {
          setIsMobileOpen(false);
        }
      };
      document.addEventListener('click', handleClickOutside);
      return () => document.removeEventListener('click', handleClickOutside);
    }
  }, [isMobileOpen, isMobile]);

  const toggleMobileSidebar = () => {
    setIsMobileOpen(!isMobileOpen);
  };

  const closeMobileSidebar = () => {
    if (isMobile) {
      setIsMobileOpen(false);
    }
  };
  const {
    conversations,
    currentConversation,
    createNewConversation,
    createNewTemporaryConversation,
    selectConversation,
    deleteConversation,
  } = useChat();
  const { selectMiniVerse: clearMiniVerse } = useMiniVerse();
  const { confirm, success, error } = useNotification();
  const { user } = useAuth();
  const isAdmin = (user as { is_admin?: boolean } | null)?.is_admin === true;


  const handleDelete = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    const confirmed = await confirm({
      title: t.deleteConversation,
      message: t.deleteConversationMessage,
      confirmText: t.delete,
      cancelText: t.cancel,
      variant: 'danger',
    });

    if (confirmed) {
      deleteConversation(id);
    }
  };

  const handleSelectConversation = (id: string) => {
    if (isNavigationBlocked) return;
    onCloseFileManager(); // Close file manager when switching to a conversation
    clearMiniVerse(null); // Clear Mini Verse selection to show regular chat
    if (onSelectApp) onSelectApp('chat');
    selectConversation(id);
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

  const handleShare = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();

    try {
      const response = await fetch(`/api/conversations/${id}/share`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      const data = await response.json();

      if (data.success) {
        // Create the full URL
        const shareUrl = `${window.location.origin}${data.shareUrl}`;

        // Copy to clipboard with fallback
        const copied = await copyToClipboard(shareUrl);
        if (copied) {
          success(t.shareLinkCopied);
        } else {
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

  const actualWidth = isCollapsed ? COLLAPSED_WIDTH : sidebarWidth;

  return (
    <>
      {/* Mobile menu toggle button */}
      <button
        className="mobile-menu-toggle"
        onClick={toggleMobileSidebar}
        aria-label="Toggle menu"
      >
        {isMobileOpen ? <X size={24} /> : <Menu size={24} />}
      </button>

      {/* Overlay for mobile */}
      {isMobileOpen && isMobile && (
        <div className="sidebar-overlay" onClick={() => setIsMobileOpen(false)} />
      )}

      {/* Desktop collapse toggle button - shown when sidebar is collapsed */}
      {!isMobile && isCollapsed && (
        <button
          className="sidebar-expand-toggle"
          onClick={toggleCollapse}
          title="Expand sidebar"
        >
          <PanelLeft size={20} />
        </button>
      )}

      <div
        ref={sidebarRef}
        className={`sidebar ${isMobileOpen ? 'open' : ''} ${isCollapsed ? 'collapsed' : ''} ${isResizing ? 'resizing' : ''} ${isNavigationBlocked ? 'navigation-blocked' : ''}`}
        style={!isMobile ? { width: actualWidth } : undefined}
      >
        <div className="sidebar-header">
          <div className="sidebar-logo-container">
            <h1 className="sidebar-title">ChatABT</h1>
            {/* Close button for mobile inside sidebar */}
            {isMobile ? (
              <button
                className="sidebar-close-button"
                onClick={() => setIsMobileOpen(false)}
                aria-label="Close menu"
              >
                <X size={20} />
              </button>
            ) : (
              <button
                className="sidebar-collapse-button"
                onClick={toggleCollapse}
                title="Collapse sidebar"
              >
                <PanelLeftClose size={18} />
              </button>
            )}
          </div>
          <div className="new-chat-buttons">
            <button
              className="new-chat-button"
              onClick={() => { if (!isNavigationBlocked) { clearMiniVerse(null); createNewConversation(); if (onSelectApp) onSelectApp('chat'); closeMobileSidebar(); } }}
              title={t.newChat}
              disabled={isNavigationBlocked}
            >
              <MessageSquarePlus size={20} />
              <span>{t.newChat}</span>
            </button>
            <button
              className="new-temp-chat-button"
              onClick={() => { if (!isNavigationBlocked) { clearMiniVerse(null); createNewTemporaryConversation(); if (onSelectApp) onSelectApp('chat'); closeMobileSidebar(); } }}
              title={t.newTemporaryChat}
              disabled={isNavigationBlocked}
            >
              <Clock size={20} />
            </button>
          </div>
        </div>

        <div className="conversations-list">
          {/* Filter out pending conversations that haven't received an AI response yet */}
          {conversations.filter(conv => !conv.isPendingSave).map((conv) => (
            <div
              key={conv.id}
              className={`conversation-item ${currentConversation?.id === conv.id ? 'active' : ''
                } ${conv.isTemporary ? 'temporary' : ''}`}
              onClick={() => { handleSelectConversation(conv.id); closeMobileSidebar(); }}
            >
              <div className="conversation-content">
                <div className="conversation-title" dir="auto">
                  {conv.isTemporary && <Clock size={12} className="temporary-icon" />}
                  {conv.title}
                </div>
              </div>
              <div className="conversation-actions">
                {/* Hide share button for temporary conversations */}
                {!conv.isTemporary && (
                  <button
                    className="share-button"
                    onClick={(e) => handleShare(e, conv.id)}
                    title={t.shareConversation}
                  >
                    <Share2 size={16} />
                  </button>
                )}
                <button
                  className="delete-button"
                  onClick={(e) => handleDelete(e, conv.id)}
                  title={t.deleteConversation}
                >
                  <Trash2 size={16} />
                </button>
              </div>
            </div>
          ))}
          {conversations.filter(conv => !conv.isPendingSave).length === 0 && (
            <div className="empty-state">
              <p>{t.noConversationsYet}</p>
              <p className="empty-state-hint">{t.clickNewChatToStart}</p>
            </div>
          )}
        </div>

        {/* ── Applications Section ── */}
        <div className="sidebar-apps-section">
          <div className="sidebar-apps-title">Applications</div>
          <div className="miniverse-item-container" style={{ padding: '0 8px', marginBottom: '2px' }}>
            <div 
              className={`miniverse-item ${currentView === 'ragJuridique' ? 'active' : ''}`}
              onClick={() => {
                if (!isNavigationBlocked && onSelectApp) {
                  onSelectApp('ragJuridique');
                  closeMobileSidebar();
                }
              }}
              style={{ borderLeftColor: '#c9a96e' }}
            >
              <button
                type="button"
                className="miniverse-expand-button"
                onClick={(e) => { e.stopPropagation(); e.preventDefault(); setIsRagExpanded(!isRagExpanded); }}
              >
                {isRagExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              </button>
              <span className="miniverse-icon">⚖️</span>
              <div className="miniverse-info">
                <div className="miniverse-name-row">
                  <span className="miniverse-name">RAG Juridique</span>
                </div>
              </div>
              <div className="miniverse-actions">
                <button
                  type="button"
                  className="miniverse-action-button"
                  onClick={(e) => {
                    e.stopPropagation();
                    if (!isNavigationBlocked) {
                      ragContext.createConversation();
                      if (onSelectApp) onSelectApp('ragJuridique');
                      closeMobileSidebar();
                    }
                  }}
                  title={t.newChat}
                >
                  <MessageSquarePlus size={14} />
                </button>
              </div>
            </div>
            
            {isRagExpanded && (
              <div className="miniverse-conversations">
                {ragContext.conversations.length > 0 ? (
                  ragContext.conversations.map(conv => (
                    <div
                      key={conv.id}
                      className={`miniverse-conversation-item ${ragContext.activeConversationId === conv.id && currentView === 'ragJuridique' ? 'active' : ''}`}
                      onClick={(e) => {
                        e.stopPropagation();
                        ragContext.selectConversation(conv.id);
                        if (onSelectApp) onSelectApp('ragJuridique');
                        closeMobileSidebar();
                      }}
                    >
                      <MessageSquare size={12} />
                      <span className="conversation-title">{conv.title || 'Nouvelle conversation'}</span>
                      <div className="conversation-actions">
                        <button
                          type="button"
                          className="conversation-action-button danger"
                          onClick={async (e) => {
                            e.stopPropagation();
                            const confirmed = await confirm({
                              title: t.deleteConversation,
                              message: t.deleteConversationMessage,
                              confirmText: t.delete,
                              cancelText: t.cancel,
                              variant: 'danger',
                            });
                            if (confirmed) {
                              ragContext.deleteConversation(conv.id);
                            }
                          }}
                          disabled={ragContext.loadingDeleteId === conv.id}
                        >
                          {ragContext.loadingDeleteId === conv.id ? <Loader2 size={10} className="spinning" /> : <Trash2 size={10} />}
                        </button>
                      </div>
                    </div>
                  ))
                ) : (
                  <div style={{ padding: '8px 12px', fontSize: '12px', color: 'var(--text-tertiary)', textAlign: 'center' }}>
                    Aucune conversation
                  </div>
                )}
              </div>
            )}
          </div>
          {isAdmin && (
            <button
              className={`sidebar-app-item admin ${currentView === 'ragJuridiqueAdmin' ? 'active' : ''}`}
              onClick={() => {
                if (!isNavigationBlocked && onSelectApp) {
                  onSelectApp('ragJuridiqueAdmin');
                  closeMobileSidebar();
                }
              }}
              disabled={isNavigationBlocked}
            >
              <span className="sidebar-app-icon">🗂️</span>
              <span className="sidebar-app-label">Admin Ingestion</span>
            </button>
          )}
        </div>

        {miniVerseSection}

        <div className="sidebar-footer">
          {/* TEMPORARILY DISABLED FILE VIEW 
          <button className="settings-button" onClick={() => { if (!isNavigationBlocked) { onOpenFileManager(); closeMobileSidebar(); } }} disabled={isNavigationBlocked}>
            <FolderOpen size={20} />
            <span>{t.myFiles}</span>
          </button>
          */}
          <button className="settings-button" onClick={() => { if (!isNavigationBlocked) { onOpenSettings(); closeMobileSidebar(); } }} disabled={isNavigationBlocked}>
            <SettingsIcon size={20} />
            <span>{t.settings}</span>
          </button>
        </div>

        {/* Resize handle */}
        {!isMobile && !isCollapsed && (
          <div
            className="sidebar-resize-handle"
            onMouseDown={handleMouseDown}
            title="Drag to resize"
          />
        )}
      </div>
    </>
  );
};

