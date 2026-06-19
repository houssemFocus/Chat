import React, { useState, useEffect } from 'react';
import { ArrowRight, User, Lock, Building2, X } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import '../styles/Auth.css';

export const Login: React.FC = () => {
  const { login } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    document.body.style.overflow = 'auto';
    document.body.style.overflowX = 'hidden';
    return () => {
      document.body.style.overflow = 'hidden';
    };
  }, []);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!username.trim() || !password) {
      setError('Veuillez entrer vos identifiants');
      return;
    }

    setIsLoading(true);

    try {
      await login(username.trim(), password);
    } catch (err: any) {
      setError(err.message || 'Échec de connexion. Veuillez réessayer.');
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-container">
      {/* Video Background */}
      <div className="video-background" style={{ position: 'fixed', top: 0, left: 0, width: '100vw', height: '100vh', zIndex: -1 }}>
        <video
          autoPlay
          muted
          loop
          playsInline
          className="bg-video"
          style={{ width: '100%', height: '100%', objectFit: 'cover' }}
          onError={(e) => console.error('Video failed to load:', e)}
        >
          <source src="/Login.mp4" type="video/mp4" />
        </video>
        <div className="video-overlay"></div>
      </div>

      {/* Main Content */}
      <div className="auth-content auth-content-centered">
        {/* Login Form */}
        <div className="auth-form-container">
          <div className="auth-card">
            <div className="auth-header">
              <div className="logo-icon focus-logo">
                <img src="/logoF.png" alt="FocusMind" className="bank-logo-img" />
              </div>
              <h1 className="auth-title">FocusMind</h1>
            </div>

            <form className="auth-form" onSubmit={handleLogin}>
              {error && (
                <div className="auth-error">
                  <div className="error-icon">⚠️</div>
                  <span className="error-message">{error}</span>
                  <button 
                    type="button" 
                    className="error-close-button"
                    onClick={() => setError('')}
                  >
                    <X size={14} />
                  </button>
                </div>
              )}

              <div className="form-group">
                <label htmlFor="username" className="form-label">
                  <User size={16} />
                  <span>Identifiant</span>
                </label>
                <input
                  type="text"
                  id="username"
                  className="form-input"
                  placeholder="Entrez votre identifiant"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  disabled={isLoading}
                  autoComplete="username"
                  autoFocus
                />
              </div>

              <div className="form-group">
                <label htmlFor="password" className="form-label">
                  <Lock size={16} />
                  <span>Mot de passe</span>
                </label>
                <input
                  type="password"
                  id="password"
                  className="form-input"
                  placeholder="Entrez votre mot de passe"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={isLoading}
                  autoComplete="current-password"
                />
              </div>

              <button
                type="submit"
                className="auth-button ad-login-button"
                disabled={isLoading}
              >
                {isLoading ? (
                  <>
                    <div className="button-spinner"></div>
                    <span>Connexion...</span>
                  </>
                ) : (
                  <>
                    <Building2 size={20} />
                    <span>Se connecter</span>
                    <ArrowRight className="button-icon" size={20} />
                  </>
                )}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
};
