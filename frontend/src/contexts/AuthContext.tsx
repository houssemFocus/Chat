import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode, useRef } from 'react';


interface User {
  id: number;
  username: string;
  display_name: string;
  is_admin: boolean;
}

interface AuthContextType {
  user: User | null;

  isAuthenticated: boolean;
  isAdmin: boolean;
  isLoading: boolean;
  setupRequired: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  checkSetup: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [setupRequired, setSetupRequired] = useState(false);

  const verifySession = useCallback(async () => {
    try {
      const response = await fetch('/api/auth/verify', {
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        const data = await response.json();
        if (data.valid && data.user) {
          console.log('✅ Session restored:', data.user.username);
          setUser({
            id: data.user.id,
            username: data.user.username,
            display_name: data.user.display_name || data.user.username,
            is_admin: data.user.is_admin
          });
        } else {
          console.log('ℹ️ No active session found');
        }
      }
    } catch (error) {
      console.log('ℹ️ Session verification failed:', error);
    }
  }, []);

  const checkSetup = useCallback(async () => {
    try {
      await fetch('/api/auth/check-setup', {
        credentials: 'include'
      });
      // With OIDC, setup is not required - first user from AD becomes admin
      setSetupRequired(false);
    } catch (error) {
      console.error('Error checking setup:', error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const initializeAuth = useCallback(async () => {
    try {
      // First, try to restore existing session
      await verifySession();

      // Then check if setup is required (for backwards compatibility)
      await checkSetup();
    } catch (error) {
      console.error('Error initializing auth:', error);
      setIsLoading(false);
    }
  }, [verifySession, checkSetup]);

  // Check setup and restore session on mount
  useEffect(() => {
    console.log('🚀 AUTH CONTEXT - Initializing...');
    initializeAuth();
  }, [initializeAuth]);

  const login = async (username: string, password: string) => {
    try {
      console.log('🔐 Logging in with AD credentials...');

      const response = await fetch('/api/auth/oidc/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        credentials: 'include',
        body: JSON.stringify({ username, password })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Login failed');
      }

      console.log('✅ Login successful:', data.user?.username);
      setUser({
        id: data.user.id,
        username: data.user.username,
        display_name: data.user.display_name || data.user.username,
        is_admin: data.user.is_admin
      });

      setSetupRequired(false);
    } catch (error) {
      console.error('Login error:', error);
      throw error;
    }
  };

  const logout = useCallback(async () => {
    try {
      // Call OIDC logout endpoint
      const response = await fetch('/api/auth/oidc/logout', {
        method: 'POST',
        credentials: 'include'
      });

      const data = await response.json();
      setUser(null);

      // If there's a Keycloak logout URL, redirect to it
      if (data.logout_url) {
        // Open logout in a popup to clear Keycloak session
        const popup = window.open(data.logout_url, 'keycloak-logout', 'width=500,height=400');
        // Close after a short delay
        setTimeout(() => popup?.close(), 2000);
      }
    } catch (error) {
      console.error('Error during logout:', error);
      setUser(null);
    }
  }, []);

  // Inactivity timeout logic
  const timeoutRef = useRef<NodeJS.Timeout | null>(null);

  const resetInactivityTimer = useCallback(() => {
    if (timeoutRef.current) clearTimeout(timeoutRef.current);

    if (user) {
      timeoutRef.current = setTimeout(() => {
        console.log('⏰ Session timed out due to inactivity (8 hours)');
        logout();
      }, 8 * 60 * 60 * 1000);
    }
  }, [user, logout]);

  useEffect(() => {
    if (!user) {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      return;
    }

    const events = ['mousedown', 'mousemove', 'keypress', 'scroll', 'touchstart'];

    const handleActivity = () => resetInactivityTimer();

    events.forEach(event => {
      document.addEventListener(event, handleActivity);
    });

    // Set initial timer
    resetInactivityTimer();

    return () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      events.forEach(event => {
        document.removeEventListener(event, handleActivity);
      });
    };
  }, [user, resetInactivityTimer]);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isAdmin: user?.is_admin || false,
        isLoading,
        setupRequired,
        login,
        logout,
        checkSetup
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return context;
};

