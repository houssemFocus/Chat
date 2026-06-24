import { useState, useEffect } from 'react';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { ChatProvider } from './contexts/ChatContext';
import { NotificationProvider } from './contexts/NotificationContext';
import { MiniVerseProvider, useMiniVerse } from './contexts/MiniVerseContext';
import { RagJuridiqueProvider } from './contexts/RagJuridiqueContext';
import { Sidebar } from './components/Sidebar';
import { ChatContainer } from './components/ChatContainer';
import { Settings } from './components/Settings';
import { FileManager } from './components/FileManager';
import { Login } from './components/Login';
import { SharedConversation } from './components/SharedConversation';
import { MiniVerseSidebar } from './components/MiniVerseSidebar';
import { MiniVerseChat } from './components/MiniVerseChat';
import { MiniVerseEditor } from './components/MiniVerseEditor';
import { RagJuridiqueChat } from './components/RagJuridiqueChat';
import { RagJuridiqueAdmin } from './components/RagJuridiqueAdmin';
import { MiniVerse, AppView } from './types';
import './styles/App.css';

// Simple router to check if we're on a shared conversation page
function useRouter() {
  const [path, setPath] = useState(window.location.pathname);

  useEffect(() => {
    const handlePopState = () => setPath(window.location.pathname);
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  const isSharedPage = path.startsWith('/shared/');
  const shareToken = isSharedPage ? path.split('/shared/')[1] : null;

  return { path, isSharedPage, shareToken };
}

function MainApp() {
  const { currentMiniVerse, selectMiniVerse } = useMiniVerse();
  const [settingsOpen, setSettingsOpen] = useState(false);

  const [currentView, setCurrentView] = useState<AppView>('chat');
  const [editingMiniVerse, setEditingMiniVerse] = useState<MiniVerse | null>(null);
  const [isNavigationBlocked, setIsNavigationBlocked] = useState(false);

  const handleOpenMiniVerseEditor = (mv?: MiniVerse) => {
    setEditingMiniVerse(mv || null);
    setCurrentView('miniVerseEditor');
  };

  const handleCloseMiniVerseEditor = () => {
    setCurrentView('chat');
    setEditingMiniVerse(null);
    setIsNavigationBlocked(false);
  };

  const handleMiniVerseComplete = async (miniVerseId: string) => {
    await selectMiniVerse(miniVerseId);
    setCurrentView('chat');
    setEditingMiniVerse(null);
    setIsNavigationBlocked(false);
  };

  const handleSelectApp = (view: AppView) => {
    if (isNavigationBlocked) return;
    setCurrentView(view);
  };

  const renderMainContent = () => {
    switch (currentView) {
      case 'fileManager':
        return <FileManager onClose={() => setCurrentView('chat')} />;
      case 'miniVerseEditor':
        return (
          <MiniVerseEditor
            editMiniVerse={editingMiniVerse}
            onClose={handleCloseMiniVerseEditor}
            onComplete={handleMiniVerseComplete}
            onBlockingChange={setIsNavigationBlocked}
          />
        );
      case 'ragJuridique':
        return <RagJuridiqueChat />;
      case 'ragJuridiqueAdmin':
        return <RagJuridiqueAdmin />;
      default:
        return currentMiniVerse ? <MiniVerseChat /> : <ChatContainer />;
    }
  };

  return (
    <div className="app">
      <Sidebar
        isNavigationBlocked={isNavigationBlocked}
        currentView={currentView}
        onOpenSettings={() => setSettingsOpen(true)}
        onOpenFileManager={() => setCurrentView('fileManager')}
        onCloseFileManager={() => setCurrentView('chat')}
        onSelectApp={handleSelectApp}
        miniVerseSection={
          <MiniVerseSidebar
            isNavigationBlocked={isNavigationBlocked}
            onOpenMiniVerseSettings={handleOpenMiniVerseEditor}
            onCreateMiniVerse={() => handleOpenMiniVerseEditor()}
            onSelectApp={handleSelectApp}
          />
        }
      />
      {renderMainContent()}
      <Settings isOpen={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </div>
  );
}


function AppContent() {
  const { isAuthenticated, isLoading, user } = useAuth();

  console.log('🎯 APP - Render state:', { isAuthenticated, isLoading, user });

  // Show loading spinner while checking authentication
  if (isLoading) {
    console.log('⏳ APP - Showing loading spinner');
    return (
      <div className="loading-spinner">
        <div className="spinner"></div>
      </div>
    );
  }

  // Show login if not authenticated (OIDC handles registration automatically)
  if (!isAuthenticated) {
    console.log('🔒 APP - Not authenticated, showing OIDC login');
    return <Login />;
  }

  console.log('✅ APP - Authenticated! Showing main app');

  // Show main app if authenticated
  return (
    <NotificationProvider>
      <ChatProvider>
        <MiniVerseProvider>
          <RagJuridiqueProvider>
            <MainApp />
          </RagJuridiqueProvider>
        </MiniVerseProvider>
      </ChatProvider>
    </NotificationProvider>
  );
}

function App() {
  const { isSharedPage, shareToken } = useRouter();

  // If on shared page, render without AuthProvider (no auth required)
  if (isSharedPage && shareToken) {
    return (
      <NotificationProvider>
        <SharedConversation shareToken={shareToken} />
      </NotificationProvider>
    );
  }

  // Normal app with authentication
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}

export default App;

