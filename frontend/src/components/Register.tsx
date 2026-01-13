import React, { useState, useEffect } from 'react';
import { Shield, Lock, User, Key, MessageCircle, Sparkles, Zap, ArrowRight } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import '../styles/Auth.css';

interface RegisterProps {
  onSwitchToLogin: () => void;
}

export const Register: React.FC<RegisterProps> = ({ onSwitchToLogin }) => {
  const { register } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [token, setToken] = useState('');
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

    // Validation
    if (password.length < 6) {
      setError('Password must be at least 6 characters long');
      return;
    }

    if (password !== confirmPassword) {
      setError('Passwords do not match');
      return;
    }

    setIsLoading(true);

    try {
      await register(username, password, token);
    } catch (err: any) {
      setError(err.message || 'Registration failed. Please try again.');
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
            <h2>Join Our Platform</h2>
            <p className="tagline-highlight">All AI models available - multimodal, reasoning, fast and more</p>
          </div>

          <div className="feature-list">
            <div className="feature-item">
              <div className="feature-icon">
                <Shield size={24} />
              </div>
              <div className="feature-text">
                <h3>Secure & Private</h3>
                <p>Your data stays yours with industry-leading security</p>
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

        {/* Right Side - Register Form */}
        <div className="auth-form-container">
          <div className="auth-card">
            <div className="auth-header">
              <h1 className="auth-title">Create Account</h1>
              <p className="auth-subtitle">Join our secure chat platform</p>
            </div>

            <form className="auth-form" onSubmit={handleSubmit}>
              {error && (
                <div className="auth-error">
                  <div className="error-icon">⚠️</div>
                  <span>{error}</span>
                </div>
              )}

          <div className="form-group">
            <label htmlFor="reg-username">
              <User size={16} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
              Username
            </label>
            <input
              id="reg-username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Choose a username"
              required
              autoComplete="username"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label htmlFor="reg-password">
              <Lock size={16} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
              Password
            </label>
            <input
              id="reg-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a password (min 6 characters)"
              required
              autoComplete="new-password"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label htmlFor="confirm-password">
              <Lock size={16} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
              Confirm Password
            </label>
            <input
              id="confirm-password"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Confirm your password"
              required
              autoComplete="new-password"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label htmlFor="reg-token">
              <Key size={16} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
              Registration Token
            </label>
            <input
              id="reg-token"
              type="text"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Enter your registration token from admin"
              required
              autoComplete="off"
              disabled={isLoading}
            />
            <p className="form-hint" style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '4px' }}>
              Get this token from your administrator
            </p>
          </div>

              <button
                type="submit"
                className="auth-button"
                disabled={isLoading || !username || !password || !confirmPassword || !token}
              >
                {isLoading ? (
                  <>
                    <div className="button-spinner"></div>
                    <span>Creating account...</span>
                  </>
                ) : (
                  <>
                    <span>Create Account</span>
                    <ArrowRight className="button-icon" size={20} />
                  </>
                )}
              </button>
            </form>

            <div className="auth-divider">
              <span>Already have an account?</span>
            </div>

            <button
              type="button"
              className="auth-secondary-button"
              onClick={onSwitchToLogin}
              disabled={isLoading}
            >
              Sign In
            </button>

            <div className="auth-footer">
              <div className="security-badge">
                <Shield size={16} />
                <span>Secure & encrypted registration</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

