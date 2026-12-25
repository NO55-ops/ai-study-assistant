import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, Mail } from 'lucide-react';
import { toast } from 'sonner';
import { authService } from '../services/api';
import { formatApiErrorDetail } from '../context/AuthContext';

const ForgotPassword = () => {
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState({ type: '', message: '' });

  const handleSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    setStatus({ type: '', message: '' });

    try {
      const { data } = await authService.forgotPassword(email.trim());
      setStatus({
        type: 'success',
        message:
          data?.message ||
          'If an account exists for that email address, a password reset link has been sent.',
      });
      toast.success('Check your inbox');
    } catch (error) {
      setStatus({
        type: 'error',
        message:
          formatApiErrorDetail(error.response?.data?.detail) ||
          'Something went wrong. Please try again.',
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-shell">
        <div className="auth-brand">
          <div className="auth-logo">
            <BookOpen className="w-7 h-7" strokeWidth={2.25} aria-hidden="true" />
          </div>
          <p className="type-eyebrow">Account recovery</p>
          <h1 className="auth-title">Forgot password?</h1>
          <p className="auth-subtitle">Enter your email and we&apos;ll send you a reset link.</p>
        </div>

        <div className="auth-card" data-testid="forgot-password-card">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="auth-label" htmlFor="forgot-email">Email</label>
              <div className="relative">
                <Mail className="auth-icon w-5 h-5" aria-hidden="true" />
                <input
                  id="forgot-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input-field pl-12"
                  placeholder="you@example.com"
                  required
                  autoComplete="email"
                  data-testid="forgot-password-email-input"
                />
              </div>
            </div>

            {status.message && (
              <p
                className={`auth-message ${status.type === 'success' ? 'is-success' : 'is-error'} !font-medium`}
                role={status.type === 'error' ? 'alert' : 'status'}
                data-testid="forgot-password-status"
              >
                {status.message}
              </p>
            )}

            <button
              type="submit"
              disabled={loading}
              className="btn-primary auth-submit"
              data-testid="forgot-password-submit-button"
            >
              {loading ? 'Sending...' : 'Send reset link'}
            </button>
          </form>

          <p className="auth-footer">
            <Link to="/login" data-testid="forgot-password-back-to-login-link">
              Back to login
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

export default ForgotPassword;
