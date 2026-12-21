import React, { createContext, useState, useContext, useEffect, useMemo, useCallback } from 'react';
import axios from 'axios';
import { authService } from '../services/api';
import { BACKEND_BASE_URL } from '../config/backend';

const AuthContext = createContext(null);

const API = `${BACKEND_BASE_URL}/api`;

export const formatApiErrorDetail = (detail) => {
  if (detail == null) return 'Something went wrong. Please try again.';
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail))
    return detail
      .map((e) => (e && typeof e.msg === 'string' ? e.msg : JSON.stringify(e)))
      .filter(Boolean)
      .join(' ');
  if (detail && typeof detail.msg === 'string') return detail.msg;
  return String(detail);
};

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const checkAuth = useCallback(async () => {
    try {
      const { data } = await axios.get(`${API}/auth/me`, { withCredentials: true });
      setUser(data);
    } catch (e) {
      try {
        // The access cookie is short-lived; use the refresh cookie to restore
        // the session so a page refresh does not sign the student out.
        const { data } = await axios.post(`${API}/auth/refresh`, {}, { withCredentials: true });
        setUser(data);
      } catch (refreshError) {
        setUser(false);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  const login = async (email, password) => {
    try {
      const { data } = await axios.post(`${API}/auth/login`, { email, password }, { withCredentials: true });
      setUser(data);
      return { success: true, user: data };
    } catch (e) {
      return { success: false, error: formatApiErrorDetail(e.response?.data?.detail) || e.message };
    }
  };

  const register = async (name, email, password) => {
    try {
      const { data } = await axios.post(`${API}/auth/register`, { name, email, password }, { withCredentials: true });
      setUser(data);
      return { success: true, user: data };
    } catch (e) {
      return { success: false, error: formatApiErrorDetail(e.response?.data?.detail) || e.message };
    }
  };

  const requestPasswordReset = async (email) => {
    try {
      const { data } = await authService.requestPasswordReset(email);
      return { success: true, message: data?.message || 'If an account exists, a reset link was sent.' };
    } catch (e) {
      return { success: false, error: formatApiErrorDetail(e.response?.data?.detail) || e.message };
    }
  };

  const confirmPasswordReset = async (email, token, newPassword) => {
    try {
      const { data } = await authService.confirmPasswordReset(email, token, newPassword);
      return { success: true, message: data?.message || 'Password reset successfully.' };
    } catch (e) {
      return { success: false, error: formatApiErrorDetail(e.response?.data?.detail) || e.message };
    }
  };

  const logout = async () => {
    try {
      await axios.post(`${API}/auth/logout`, {}, { withCredentials: true });
      setUser(false);
    } catch (e) {
      console.error('Logout error:', e);
    }
  };

  const completeOnboarding = useCallback(async (onboardingData) => {
  try {
    await axios.post(`${API}/auth/onboarding`, onboardingData, { withCredentials: true });
    await checkAuth();
    return { success: true };
  } catch (e) {
    return { success: false, error: formatApiErrorDetail(e.response?.data?.detail) || e.message };
  }
}, [checkAuth]);

  const value = useMemo(
    () => ({ user, loading, login, register, requestPasswordReset, confirmPasswordReset, logout, checkAuth, completeOnboarding }),
    [user, loading, checkAuth, completeOnboarding]
  );

  return (
    <AuthContext.Provider value={value}>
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

export default AuthContext;
