import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { HARDCODED_AUTH_TOKEN } from '../config/auth';

interface User {
  id: number;
  username: string;
  is_admin: boolean;
}

interface AuthContextType {
  user: User | null;
  authToken: string | null;
  isAuthenticated: boolean;
  isAdmin: boolean;
  isLoading: boolean;
  setupRequired: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, password: string, token: string) => Promise<void>;
  setupAdmin: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  checkSetup: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [authToken, setAuthToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [setupRequired, setSetupRequired] = useState(false);

  // Check setup and restore session on mount
  useEffect(() => {
    console.log('🚀 AUTH CONTEXT - Initializing...');
    initializeAuth();
  }, []);

  const initializeAuth = async () => {
    try {
      // First, try to restore existing session
      await verifySession();

      // Then check if setup is required
      await checkSetup();
    } catch (error) {
      console.error('Error initializing auth:', error);
      setIsLoading(false);
    }
  };

  const verifySession = async () => {
    try {
      const response = await fetch('/api/auth/verify', {
        credentials: 'include',
        headers: {
          'Authorization': `Bearer ${HARDCODED_AUTH_TOKEN}`
        }
      });

      if (response.ok) {
        const data = await response.json();
        if (data.valid && data.user) {
          console.log('✅ Session restored:', data.user.username);
          setUser(data.user);
          setAuthToken(HARDCODED_AUTH_TOKEN);
        }
      } else {
        console.log('ℹ️ No active session found');
      }
    } catch (error) {
      console.log('ℹ️ Session verification failed:', error);
    }
  };

  const checkSetup = async () => {
    try {
      const response = await fetch('/api/auth/check-setup', {
        credentials: 'include'
      });
      const data = await response.json();
      setSetupRequired(data.setup_required);
    } catch (error) {
      console.error('Error checking setup:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const setupAdmin = async (username: string, password: string) => {
    try {
      const response = await fetch('/api/auth/setup-admin', {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ username, password })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Setup failed');
      }

      setUser(data.user);
      setAuthToken(data.auth_token);
      setSetupRequired(false);
    } catch (error) {
      throw error;
    }
  };

  const login = async (username: string, password: string) => {
    try {
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ username, password })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Login failed');
      }

      setUser(data.user);
      setAuthToken(data.auth_token);
    } catch (error) {
      throw error;
    }
  };

  const register = async (username: string, password: string, token: string) => {
    try {
      const response = await fetch('/api/auth/register', {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ username, password, token })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Registration failed');
      }

      setUser(data.user);
      setAuthToken(data.auth_token);
    } catch (error) {
      throw error;
    }
  };

  const logout = async () => {
    try {
      await fetch('/api/auth/logout', {
        method: 'POST',
        credentials: 'include'
      });
    } catch (error) {
      console.error('Error during logout:', error);
    } finally {
      setUser(null);
      setAuthToken(null);
      await checkSetup();
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        authToken,
        isAuthenticated: !!user,
        isAdmin: user?.is_admin || false,
        isLoading,
        setupRequired,
        login,
        register,
        setupAdmin,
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

