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
    <div className="min-h-screen flex items-center justify-center px-4 noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-[#FF5722] rounded-2xl border-2 border-[#0A0A0A] neo-shadow mb-4">
            <BookOpen className="w-8 h-8 text-[#FDFBF7]" strokeWidth={2.5} />
          </div>
          <h1 className="text-4xl font-black text-[#0A0A0A] tracking-tight" style={{ fontFamily: 'Outfit, sans-serif' }}>
            Choose a new password
          </h1>
        </div>

        <div className="bg-white rounded-2xl border-2 border-[#0A0A0A] neo-shadow p-8" data-testid="reset-password-card">
          {missingToken || successMessage ? (
            <div className="space-y-4">
              {missingToken ? (
                <p className="text-sm font-medium text-red-600" role="alert" data-testid="reset-password-error">
                  This password reset link is invalid or has expired. Please request a new one.
                </p>
              ) : (
                <p className="text-sm font-medium text-green-700" role="status" data-testid="reset-password-success">
                  {successMessage}
                </p>
              )}

              <Link
                to={missingToken ? '/forgot-password' : '/login'}
                className="btn-primary w-full text-center block"
                data-testid="reset-password-login-link"
              >
                {missingToken ? 'Request a new link' : 'Go to login'}
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-semibold text-[#0A0A0A] mb-2" style={{ fontFamily: 'DM Sans, sans-serif' }}>
                  NEW PASSWORD
                </label>
                <div className="relative">
                  <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-[#0A0A0A]" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="input-field pl-14 pr-12"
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
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[#0A0A0A] hover:opacity-80"
                  >
                    {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-sm font-semibold text-[#0A0A0A] mb-2" style={{ fontFamily: 'DM Sans, sans-serif' }}>
                  CONFIRM NEW PASSWORD
                </label>
                <div className="relative">
                  <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-[#0A0A0A]" />
                  <input
                    type={showConfirmPassword ? 'text' : 'password'}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="input-field pl-14 pr-12"
                    placeholder="••••••••"
                    required
                    autoComplete="new-password"
                    data-testid="reset-password-confirm-input"
                  />
                  <button
                    type="button"
                    aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
                    onClick={() => setShowConfirmPassword((prev) => !prev)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[#0A0A0A] hover:opacity-80"
                  >
                    {showConfirmPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                  </button>
                </div>
              </div>

              {error && (
                <p className="text-sm font-medium text-red-600" role="alert" data-testid="reset-password-error">
                  {error}
                </p>
              )}

              <p className="text-xs text-[#0A0A0A]" style={{ fontFamily: 'DM Sans, sans-serif' }}>
                Use {MIN_PASSWORD_LENGTH}–{MAX_PASSWORD_LENGTH} characters.
              </p>

              <button
                type="submit"
                disabled={loading}
                className="btn-primary w-full mt-2"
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
