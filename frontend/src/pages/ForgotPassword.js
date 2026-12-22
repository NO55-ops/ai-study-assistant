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
    <div className="min-h-screen flex items-center justify-center px-4 noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-[#FF5722] rounded-2xl border-2 border-[#0A0A0A] neo-shadow mb-4">
            <BookOpen className="w-8 h-8 text-[#FDFBF7]" strokeWidth={2.5} />
          </div>
          <h1 className="text-4xl font-black text-[#0A0A0A] tracking-tight" style={{ fontFamily: 'Outfit, sans-serif' }}>
            Forgot password?
          </h1>
          <p className="text-base text-[#0A0A0A] mt-2" style={{ fontFamily: 'DM Sans, sans-serif' }}>
            Enter your email and we&apos;ll send you a reset link
          </p>
        </div>

        <div className="bg-white rounded-2xl border-2 border-[#0A0A0A] neo-shadow p-8" data-testid="forgot-password-card">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-semibold text-[#0A0A0A] mb-2" style={{ fontFamily: 'DM Sans, sans-serif' }}>
                EMAIL
              </label>
              <div className="relative">
                <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-[#0A0A0A]" />
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input-field pl-14"
                  placeholder="you@example.com"
                  required
                  autoComplete="email"
                  data-testid="forgot-password-email-input"
                />
              </div>
            </div>

            {status.message && (
              <p
                className={`text-sm font-medium ${status.type === 'success' ? 'text-green-700' : 'text-red-600'}`}
                role={status.type === 'error' ? 'alert' : 'status'}
                data-testid="forgot-password-status"
              >
                {status.message}
              </p>
            )}

            <button
              type="submit"
              disabled={loading}
              className="btn-primary w-full mt-2"
              data-testid="forgot-password-submit-button"
            >
              {loading ? 'Sending...' : 'Send reset link'}
            </button>
          </form>

          <p className="text-center text-sm text-[#0A0A0A] mt-6" style={{ fontFamily: 'DM Sans, sans-serif' }}>
            <Link to="/login" className="font-semibold underline" data-testid="forgot-password-back-to-login-link">
              Back to login
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

export default ForgotPassword;
