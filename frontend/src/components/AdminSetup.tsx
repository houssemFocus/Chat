import React, { useState } from 'react';
import { Shield, Lock, User, AlertCircle } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import '../styles/Auth.css';

export const AdminSetup: React.FC = () => {
  const { setupAdmin } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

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
      await setupAdmin(username, password);
    } catch (err: any) {
      setError(err.message || 'Setup failed. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-card">
        <div className="auth-header">
          <h1 className="auth-title">Initial Setup</h1>
          <p className="auth-subtitle">Create your administrator account</p>
        </div>

        <div className="setup-info">
          <p>
            <AlertCircle size={16} style={{ verticalAlign: 'middle', marginRight: '8px' }} />
            <strong>First-time setup:</strong> Create the administrator account to manage 
            registration tokens and user access. This can only be done once.
          </p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          {error && <div className="form-error">{error}</div>}

          <div className="form-group">
            <label htmlFor="admin-username">
              <User size={16} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
              Admin Username
            </label>
            <input
              id="admin-username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Choose an admin username"
              required
              autoComplete="username"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label htmlFor="admin-password">
              <Lock size={16} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
              Password
            </label>
            <input
              id="admin-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a strong password (min 6 characters)"
              required
              autoComplete="new-password"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label htmlFor="admin-confirm-password">
              <Lock size={16} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
              Confirm Password
            </label>
            <input
              id="admin-confirm-password"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Confirm your password"
              required
              autoComplete="new-password"
              disabled={isLoading}
            />
          </div>

          <button
            type="submit"
            className="auth-button"
            disabled={isLoading || !username || !password || !confirmPassword}
          >
            {isLoading ? 'Setting up...' : 'Create Admin Account'}
          </button>
        </form>

        <div className="auth-welcome-message" style={{ marginTop: '24px' }}>
          <p>
            <Shield className="icon" size={16} style={{ verticalAlign: 'middle' }} />
            After setup, you'll be able to create registration tokens for new users 
            and manage access to your secure chat platform.
          </p>
        </div>
      </div>
    </div>
  );
};

