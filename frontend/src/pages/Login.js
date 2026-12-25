import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { BookOpen, Mail, Lock, User, Eye, EyeOff } from 'lucide-react';
import { toast } from 'sonner';

const Login = () => {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [name, setName] = useState('');
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [passwordError, setPasswordError] = useState('');
  const [resetStage, setResetStage] = useState('login');
  const [resetEmail, setResetEmail] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newPasswordConfirm, setNewPasswordConfirm] = useState('');
  const [resetLoading, setResetLoading] = useState(false);
  const [resetMessage, setResetMessage] = useState('');
  const [resetError, setResetError] = useState('');
  const { login, register, requestPasswordReset, confirmPasswordReset } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  useEffect(() => {
    const mode = searchParams.get('mode');
    const urlToken = searchParams.get('token');
    const urlEmail = searchParams.get('email');

    if (mode === 'reset' && urlToken && urlEmail) {
      setResetStage('confirm');
      setIsLogin(true);
      setResetEmail(urlEmail);
      setResetToken(urlToken);
      setResetError('');
      setResetMessage('Choose a new password to finish resetting your account.');
      return;
    }

    if (resetStage === 'confirm' && !urlToken) {
      setResetToken('');
    }
  }, [searchParams, resetStage]);

  const getPasswordError = (nextPassword, nextConfirmPassword) => {
    if (!nextPassword || !nextConfirmPassword) {
      return 'Passwords do not match.';
    }
    if (nextPassword !== nextConfirmPassword) {
      return 'Passwords do not match.';
    }
    return '';
  };

  const handlePasswordChange = (value) => {
    setPassword(value);
    if (!isLogin) {
      setPasswordError(getPasswordError(value, confirmPassword));
    }
  };

  const handleConfirmPasswordChange = (value) => {
    setConfirmPassword(value);
    if (!isLogin) {
      setPasswordError(getPasswordError(password, value));
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!isLogin) {
      if (!password || !confirmPassword || password !== confirmPassword) {
        setPasswordError('Passwords do not match.');
        return;
      }
    }

    setLoading(true);

    let result;
    if (isLogin) {
      result = await login(email, password);
    } else {
      result = await register(name, email, password);
    }

    setLoading(false);

    if (result.success) {
      toast.success(isLogin ? 'Welcome back!' : 'Account created!');
      const userData = result.user || {};
      if (userData.onboarded) {
        navigate('/dashboard');
      } else {
        navigate('/onboarding');
      }
    } else {
      toast.error(result.error);
    }
  };

  const beginPasswordReset = () => {
    setResetStage('request');
    setResetMessage('');
    setResetError('');
    setResetEmail(email || '');
    setResetToken('');
    setNewPassword('');
    setNewPasswordConfirm('');
  };

  const handlePasswordResetRequest = async (e) => {
    e.preventDefault();
    if (!resetEmail.trim()) {
      setResetError('Please enter your email address.');
      return;
    }

    setResetLoading(true);
    setResetError('');
    const result = await requestPasswordReset(resetEmail.trim());
    setResetLoading(false);

    if (!result.success) {
      setResetError(result.error || 'Unable to send a reset email right now.');
      return;
    }

    setResetMessage('Check your email for a secure reset link. Click it to choose a new password.');
    setResetStage('confirm');
    toast.success(result.message || 'If an account exists, a reset link was sent.');
  };

  const handlePasswordResetConfirm = async (e) => {
    e.preventDefault();
    if (!resetEmail.trim()) {
      setResetError('Please enter your email address.');
      return;
    }

    const resolvedToken = (resetToken || searchParams.get('token') || '').trim();
    if (!resolvedToken) {
      setResetError('Please open the secure reset link from your email to continue.');
      return;
    }
    if (newPassword.length < 8) {
      setResetError('New password must be at least 8 characters long.');
      return;
    }
    if (newPassword !== newPasswordConfirm) {
      setResetError('Passwords do not match.');
      return;
    }

    setResetLoading(true);
    setResetError('');
    const result = await confirmPasswordReset(resetEmail.trim(), resolvedToken, newPassword);
    setResetLoading(false);

    if (!result.success) {
      setResetError(result.error || 'Unable to reset the password.');
      return;
    }

    toast.success(result.message || 'Password reset succeeded.');
    setResetStage('login');
    setResetMessage('');
    setResetEmail('');
    setResetToken('');
    setNewPassword('');
    setNewPasswordConfirm('');
    setIsLogin(true);
    setPassword('');
    setConfirmPassword('');
  };

  const resetToLogin = () => {
    setResetStage('login');
    setResetError('');
    setResetMessage('');
    setResetEmail('');
    setResetToken('');
    setNewPassword('');
    setNewPasswordConfirm('');
  };

  const authCardContent = resetStage === 'login' ? (
    <form onSubmit={handleSubmit} className="space-y-4">
      {!isLogin && (
        <div>
          <label className="auth-label" htmlFor="login-name">Name</label>
          <div className="relative">
            <User className="auth-icon w-5 h-5" aria-hidden="true" />
            <input
              id="login-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="input-field pl-12"
              placeholder="Your name"
              required={!isLogin}
              data-testid="name-input"
            />
          </div>
        </div>
      )}

      <div>
        <label className="auth-label" htmlFor="login-email">Email</label>
        <div className="relative">
          <Mail className="auth-icon w-5 h-5" aria-hidden="true" />
          <input
            id="login-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="input-field pl-12"
            placeholder="you@example.com"
            required
            data-testid="email-input"
          />
        </div>
      </div>

      <div>
        <label className="auth-label" htmlFor="login-password">Password</label>
        <div className="relative">
          <Lock className="auth-icon w-5 h-5" aria-hidden="true" />
          <input
            id="login-password"
            type={showPassword ? 'text' : 'password'}
            value={password}
            onChange={(e) => handlePasswordChange(e.target.value)}
            className="input-field pl-12 pr-12"
            placeholder="••••••••"
            required
            autoComplete="new-password"
            data-testid="password-input"
          />
          <button
            type="button"
            aria-label={showPassword ? 'Hide password' : 'Show password'}
            onClick={() => setShowPassword((prev) => !prev)}
            className="auth-icon-btn"
          >
            {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {!isLogin && (
        <div>
          <label className="auth-label" htmlFor="login-confirm-password">Confirm password</label>
          <div className="relative">
            <Lock className="auth-icon w-5 h-5" aria-hidden="true" />
            <input
              id="login-confirm-password"
              type={showConfirmPassword ? 'text' : 'password'}
              value={confirmPassword}
              onChange={(e) => handleConfirmPasswordChange(e.target.value)}
              className="input-field pl-12 pr-12"
              placeholder="••••••••"
              required={!isLogin}
              autoComplete="new-password"
              data-testid="register-password-confirm-input"
            />
            <button
              type="button"
              aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
              onClick={() => setShowConfirmPassword((prev) => !prev)}
              className="auth-icon-btn"
            >
              {showConfirmPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
            </button>
          </div>
          {passwordError && (
            <p className="mt-2 text-sm font-medium text-[color:var(--danger)]" role="alert">
              {passwordError}
            </p>
          )}
        </div>
      )}

      <button
        type="submit"
        disabled={loading}
        className="btn-primary auth-submit"
        data-testid="submit-auth-btn"
      >
        {loading ? 'Please wait...' : isLogin ? 'Login' : 'Create Account'}
      </button>

      {isLogin && (
        <div className="text-right mt-3">
          <button
            type="button"
            onClick={beginPasswordReset}
            className="link-accent text-sm"
            data-testid="forgot-password-link"
          >
            Forgot password?
          </button>
        </div>
      )}
    </form>
  ) : (
    <form onSubmit={resetStage === 'request' ? handlePasswordResetRequest : handlePasswordResetConfirm} className="space-y-4">
      <div className="mb-4">
        <h2 className="type-section">
          {resetStage === 'request' ? 'Reset your password' : 'Set a new password'}
        </h2>
      </div>

      {resetMessage && (
        <div className="auth-message is-success" role="status">
          {resetMessage}
        </div>
      )}

      {resetError && (
        <div className="auth-message is-error" role="alert">
          {resetError}
        </div>
      )}

      <div>
        <label className="auth-label" htmlFor="reset-email">Email</label>
        <div className="relative">
          <Mail className="auth-icon w-5 h-5" aria-hidden="true" />
          <input
            id="reset-email"
            type="email"
            value={resetEmail}
            onChange={(e) => setResetEmail(e.target.value)}
            className="input-field pl-12"
            placeholder="you@example.com"
            required
            data-testid="reset-email-input"
          />
        </div>
      </div>

      {resetStage === 'confirm' && (
        <>
          {!resetToken && !searchParams.get('token') && (
            <div className="auth-message" role="status">
              Check your email for the secure reset link. Open it to continue.
            </div>
          )}

          {(resetToken || searchParams.get('token')) && (
            <div className="auth-message is-success">
              Secure reset link detected. Set your new password below.
            </div>
          )}

          <div>
            <label className="auth-label" htmlFor="reset-new-password">New password</label>
            <div className="relative">
              <Lock className="auth-icon w-5 h-5" aria-hidden="true" />
              <input
                id="reset-new-password"
                type={showPassword ? 'text' : 'password'}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="input-field pl-12 pr-12"
                placeholder="••••••••"
                required
                autoComplete="new-password"
                data-testid="reset-new-password-input"
              />
              <button
                type="button"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                onClick={() => setShowPassword((prev) => !prev)}
                className="auth-icon-btn"
              >
                {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
              </button>
            </div>
          </div>

          <div>
            <label className="auth-label" htmlFor="reset-confirm-password">Confirm new password</label>
            <div className="relative">
              <Lock className="auth-icon w-5 h-5" aria-hidden="true" />
              <input
                id="reset-confirm-password"
                type={showConfirmPassword ? 'text' : 'password'}
                value={newPasswordConfirm}
                onChange={(e) => setNewPasswordConfirm(e.target.value)}
                className="input-field pl-12 pr-12"
                placeholder="••••••••"
                required
                autoComplete="new-password"
                data-testid="reset-confirm-password-input"
              />
              <button
                type="button"
                aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
                onClick={() => setShowConfirmPassword((prev) => !prev)}
                className="auth-icon-btn"
              >
                {showConfirmPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
              </button>
            </div>
          </div>
        </>
      )}

      <button type="submit" disabled={resetLoading} className="btn-primary auth-submit" data-testid="reset-submit-btn">
        {resetLoading ? 'Please wait...' : resetStage === 'request' ? 'Send reset link' : 'Reset password'}
      </button>

      <button
        type="button"
        onClick={resetToLogin}
        className="link-accent text-sm"
        data-testid="back-to-login-btn"
      >
        Back to login
      </button>
    </form>
  );

  return (
    <div className="auth-page">
      <div className="auth-shell">
        <div className="auth-brand">
          <div className="auth-logo">
            <BookOpen className="w-7 h-7" strokeWidth={2.25} aria-hidden="true" />
          </div>
          <p className="type-eyebrow">Your study workspace</p>
          <h1 className="auth-title">AI Study Assistant</h1>
          <p className="auth-subtitle">Focus better. Revise smarter. Remember more.</p>
        </div>

        <div className="auth-card" data-testid="auth-card">
          {resetStage === 'login' && (
            <div className="auth-tabs" role="tablist" aria-label="Account access">
              <button
                type="button"
                role="tab"
                aria-selected={isLogin}
                onClick={() => {
                  setIsLogin(true);
                  setResetStage('login');
                  setResetError('');
                  setResetMessage('');
                }}
                data-testid="login-tab-btn"
                className={`auth-tab ${isLogin ? 'is-active' : ''}`}
              >
                Login
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={!isLogin}
                onClick={() => {
                  setIsLogin(false);
                  setResetStage('login');
                  setResetError('');
                  setResetMessage('');
                }}
                data-testid="register-tab-btn"
                className={`auth-tab ${!isLogin ? 'is-active' : ''}`}
              >
                Sign Up
              </button>
            </div>
          )}

          {authCardContent}
        </div>

        {resetStage === 'login' && (
          <p className="auth-footer">
            {isLogin ? "Don't have an account? " : 'Already have an account? '}
            <button
              type="button"
              onClick={() => setIsLogin(!isLogin)}
              data-testid="toggle-auth-mode-btn"
            >
              {isLogin ? 'Sign up' : 'Login'}
            </button>
          </p>
        )}
      </div>
    </div>
  );
};

export default Login;
