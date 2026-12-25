import React, { useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { BookOpen, Lock, Eye, EyeOff } from 'lucide-react';
import { toast } from 'sonner';
import { authService } from '../services/api';
import { formatApiErrorDetail } from '../context/AuthContext';

const MIN_PASSWORD_LENGTH = 8;
const MAX_PASSWORD_LENGTH = 72;

const ResetPassword = () => {
  const [searchParams] = useSearchParams();
  const token = useMemo(() => (searchParams.get('token') || '').trim(), [searchParams]);

  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  const validatePassword = (nextPassword, nextConfirmPassword) => {
    if (nextPassword.length < MIN_PASSWORD_LENGTH) {
      return `Password must be at least ${MIN_PASSWORD_LENGTH} characters long.`;
    }
    if (nextPassword.length > MAX_PASSWORD_LENGTH) {
      return `Password must be no more than ${MAX_PASSWORD_LENGTH} characters long.`;
    }
    if (nextPassword !== nextConfirmPassword) {
      return 'Passwords do not match.';
    }
    return '';
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const validationError = validatePassword(password, confirmPassword);
    if (validationError) {
      setError(validationError);
      return;
    }

    setError('');
    setLoading(true);

    try {
      const { data } = await authService.resetPassword(token, password);
      setPassword('');
      setConfirmPassword('');
      setSuccessMessage(
        data?.message || 'Your password has been reset. You can now log in with your new password.'
      );
      toast.success('Password updated');
    } catch (err) {
      setError(
        formatApiErrorDetail(err.response?.data?.detail) ||
          'Something went wrong. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  const missingToken = !token;

  return (
    <div className="auth-page">
      <div className="auth-shell">
        <div className="auth-brand">
          <div className="auth-logo">
            <BookOpen className="w-7 h-7" strokeWidth={2.25} aria-hidden="true" />
          </div>
          <p className="type-eyebrow">Account recovery</p>
          <h1 className="auth-title">Choose a new password</h1>
        </div>

        <div className="auth-card" data-testid="reset-password-card">
          {missingToken || successMessage ? (
            <div className="space-y-4">
              {missingToken ? (
                <div className="auth-message is-error !font-medium" role="alert" data-testid="reset-password-error">
                  This password reset link is invalid or has expired. Please request a new one.
                </div>
              ) : (
                <div className="auth-message is-success !font-medium" role="status" data-testid="reset-password-success">
                  {successMessage}
                </div>
              )}

              <Link
                to={missingToken ? '/forgot-password' : '/login'}
                className="btn-primary auth-submit"
                data-testid="reset-password-login-link"
              >
                {missingToken ? 'Request a new link' : 'Go to login'}
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="auth-label" htmlFor="reset-new-password">New password</label>
                <div className="relative">
                  <Lock className="auth-icon w-5 h-5" aria-hidden="true" />
                  <input
                    id="reset-new-password"
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="input-field pl-12 pr-12"
                    placeholder="••••••••"
                    required
                    minLength={MIN_PASSWORD_LENGTH}
                    maxLength={MAX_PASSWORD_LENGTH}
                    autoComplete="new-password"
                    data-testid="reset-password-input"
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
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="input-field pl-12 pr-12"
                    placeholder="••••••••"
                    required
                    autoComplete="new-password"
                    data-testid="reset-password-confirm-input"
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

              {error && (
                <p className="text-sm font-medium text-[color:var(--danger)]" role="alert" data-testid="reset-password-error">
                  {error}
                </p>
              )}

              <p className="type-meta">
                Use {MIN_PASSWORD_LENGTH}–{MAX_PASSWORD_LENGTH} characters.
              </p>

              <button
                type="submit"
                disabled={loading}
                className="btn-primary auth-submit"
                data-testid="reset-password-submit-button"
              >
                {loading ? 'Updating...' : 'Update password'}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};

export default ResetPassword;
