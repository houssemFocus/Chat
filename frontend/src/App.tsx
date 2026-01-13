import { useState, useEffect } from 'react';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { ChatProvider } from './contexts/ChatContext';
import { NotificationProvider } from './contexts/NotificationContext';
import { MiniVerseProvider, useMiniVerse } from './contexts/MiniVerseContext';
import { Sidebar } from './components/Sidebar';
import { ChatContainer } from './components/ChatContainer';
import { Settings } from './components/Settings';
import { FileManager } from './components/FileManager';
import { Login } from './components/Login';
import { Register } from './components/Register';
import { AdminSetup } from './components/AdminSetup';
import { SharedConversation } from './components/SharedConversation';
import { MiniVerseSidebar } from './components/MiniVerseSidebar';
import { MiniVerseChat } from './components/MiniVerseChat';
import { MiniVerseSettings } from './components/MiniVerseSettings';
import { ModelComparisonContainer } from './components/ModelComparisonContainer';
import { MiniVerse } from './types';
import './styles/App.css';

type AppView = 'chat' | 'fileManager' | 'modelComparison';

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
  const { currentMiniVerse } = useMiniVerse();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [currentView, setCurrentView] = useState<AppView>('chat');
  const [miniVerseSettingsOpen, setMiniVerseSettingsOpen] = useState(false);
  const [editingMiniVerse, setEditingMiniVerse] = useState<MiniVerse | null>(null);

  const handleOpenMiniVerseSettings = (mv?: MiniVerse) => {
    setEditingMiniVerse(mv || null);
    setMiniVerseSettingsOpen(true);
  };

  const handleCloseMiniVerseSettings = () => {
    setMiniVerseSettingsOpen(false);
    setEditingMiniVerse(null);
  };

  const renderMainContent = () => {
    switch (currentView) {
      case 'fileManager':
        return <FileManager onClose={() => setCurrentView('chat')} />;
      case 'modelComparison':
        return <ModelComparisonContainer onBack={() => setCurrentView('chat')} />;
      default:
        return currentMiniVerse ? <MiniVerseChat /> : <ChatContainer />;
    }
  };

  return (
    <div className="app">
      <Sidebar
        onOpenSettings={() => setSettingsOpen(true)}
        onOpenFileManager={() => setCurrentView('fileManager')}
        onCloseFileManager={() => setCurrentView('chat')}
        onOpenModelComparison={() => setCurrentView('modelComparison')}
        miniVerseSection={
          <MiniVerseSidebar
            onOpenMiniVerseSettings={handleOpenMiniVerseSettings}
            onCreateMiniVerse={() => handleOpenMiniVerseSettings()}
          />
        }
      />
      {renderMainContent()}
      <Settings isOpen={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <MiniVerseSettings
        isOpen={miniVerseSettingsOpen}
        onClose={handleCloseMiniVerseSettings}
        editMiniVerse={editingMiniVerse}
      />
    </div>
  );
}

function AppContent() {
  const { isAuthenticated, isLoading, setupRequired, user } = useAuth();
  const [showRegister, setShowRegister] = useState(false);

  console.log('🎯 APP - Render state:', { isAuthenticated, isLoading, setupRequired, user });

  // Show loading spinner while checking authentication
  if (isLoading) {
    console.log('⏳ APP - Showing loading spinner');
    return (
      <div className="loading-spinner">
        <div className="spinner"></div>
      </div>
    );
  }

  // Show admin setup if required
  if (setupRequired) {
    console.log('🔧 APP - Showing admin setup');
    return <AdminSetup />;
  }

  // Show login/register if not authenticated
  if (!isAuthenticated) {
    console.log('🔒 APP - Not authenticated, showing login/register');
    return showRegister ? (
      <Register onSwitchToLogin={() => setShowRegister(false)} />
    ) : (
      <Login onSwitchToRegister={() => setShowRegister(true)} />
    );
  }

  console.log('✅ APP - Authenticated! Showing main app');

  // Show main app if authenticated
  return (
    <NotificationProvider>
      <ChatProvider>
        <MiniVerseProvider>
          <MainApp />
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

