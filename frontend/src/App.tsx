import { useState, useEffect } from 'react';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { ChatProvider } from './contexts/ChatContext';
import { NotificationProvider } from './contexts/NotificationContext';
import { Sidebar } from './components/Sidebar';
import { ChatContainer } from './components/ChatContainer';
import { Settings } from './components/Settings';
import { FileManager } from './components/FileManager';
import { Login } from './components/Login';
import { Register } from './components/Register';
import { AdminSetup } from './components/AdminSetup';
import { SharedConversation } from './components/SharedConversation';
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

function AppContent() {
  const { isAuthenticated, isLoading, setupRequired, user } = useAuth();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [fileManagerOpen, setFileManagerOpen] = useState(false);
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
        <div className="app">
          <Sidebar
            onOpenSettings={() => setSettingsOpen(true)}
            onOpenFileManager={() => setFileManagerOpen(true)}
            onCloseFileManager={() => setFileManagerOpen(false)}
          />
          {fileManagerOpen ? (
            <FileManager onClose={() => setFileManagerOpen(false)} />
          ) : (
            <ChatContainer />
          )}
          <Settings isOpen={settingsOpen} onClose={() => setSettingsOpen(false)} />
        </div>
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

