import React, { useState, useEffect } from 'react';
import { Lock, ArrowRight, Zap, MessageCircle, Sparkles, User } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import '../styles/Auth.css';

interface LoginProps {
  onSwitchToRegister: () => void;
}

export const Login: React.FC<LoginProps> = ({ onSwitchToRegister }) => {
  const { login } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  // Enable scrolling on auth pages
  useEffect(() => {
    document.body.style.overflow = 'auto';
    document.body.style.overflowX = 'hidden';
    return () => {
      document.body.style.overflow = 'hidden';
    };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      await login(username, password);
    } catch (err: any) {
      setError(err.message || 'Login failed. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-container">
      {/* Animated Background */}
      <div className="auth-background">
        <div className="gradient-orb orb-1"></div>
        <div className="gradient-orb orb-2"></div>
        <div className="gradient-orb orb-3"></div>
        <div className="floating-particles">
          {[...Array(20)].map((_, i) => (
            <div key={i} className="particle" style={{
              left: `${Math.random() * 100}%`,
              animationDelay: `${Math.random() * 5}s`,
              animationDuration: `${5 + Math.random() * 10}s`
            }}></div>
          ))}
        </div>
      </div>

      {/* Main Content */}
      <div className="auth-content">
        {/* Left Side - Branding */}
        <div className="auth-branding">
          <div className="brand-logo">
            <div className="logo-icon">
              <MessageCircle size={48} strokeWidth={2} />
              <Sparkles className="logo-sparkle" size={24} />
            </div>
            <h1 className="brand-title">Chatverse</h1>
          </div>

          <div className="brand-tagline">
            <h2>Your Data With Us</h2>
            <p className="tagline-highlight">All AI models available - multimodal, reasoning, fast and more</p>
          </div>

          <div className="feature-list">
            <div className="feature-item">
              <div className="feature-icon">
                <MessageCircle size={24} />
              </div>
              <div className="feature-text">
                <h3>All Models Available</h3>
                <p>Access to every AI model you need</p>
              </div>
            </div>
            <div className="feature-item">
              <div className="feature-icon">
                <Zap size={24} />
              </div>
              <div className="feature-text">
                <h3>Fast & Reasoning</h3>
                <p>Quick responses and deep reasoning capabilities</p>
              </div>
            </div>
            <div className="feature-item">
              <div className="feature-icon">
                <Sparkles size={24} />
              </div>
              <div className="feature-text">
                <h3>Multimodal Support</h3>
                <p>Text, images, and more - all in one place</p>
              </div>
            </div>
          </div>
        </div>

        {/* Right Side - Login Form */}
        <div className="auth-form-container">
          <div className="auth-card">
            <div className="auth-header">
              <h1 className="auth-title">Welcome Back</h1>
              <p className="auth-subtitle">Sign in to continue your secure conversations</p>
            </div>

            <form className="auth-form" onSubmit={handleSubmit}>
              {error && (
                <div className="auth-error">
                  <div className="error-icon">⚠️</div>
                  <span>{error}</span>
                </div>
              )}

              <div className="form-group">
                <label htmlFor="username">Username</label>
                <div className="input-wrapper">
                  <User className="input-icon" size={20} />
                  <input
                    id="username"
                    type="text"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="Enter your username"
                    required
                    autoComplete="username"
                    disabled={isLoading}
                    className="input-with-icon"
                  />
                </div>
              </div>

              <div className="form-group">
                <label htmlFor="password">Password</label>
                <div className="input-wrapper">
                  <Lock className="input-icon" size={20} />
                  <input
                    id="password"
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    required
                    autoComplete="current-password"
                    disabled={isLoading}
                    className="input-with-icon"
                  />
                </div>
              </div>

              <button
                type="submit"
                className="auth-button"
                disabled={isLoading || !username || !password}
              >
                {isLoading ? (
                  <>
                    <div className="button-spinner"></div>
                    <span>Signing in...</span>
                  </>
                ) : (
                  <>
                    <span>Sign In</span>
                    <ArrowRight className="button-icon" size={20} />
                  </>
                )}
              </button>
            </form>

            <div className="auth-divider">
              <span>New to ChatApp?</span>
            </div>

            <button
              type="button"
              className="auth-secondary-button"
              onClick={onSwitchToRegister}
              disabled={isLoading}
            >
              Create an Account
            </button>

            <div className="auth-footer">
              <div className="security-badge">
                <Sparkles size={16} />
                <span>Powered by AI - All models available</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

