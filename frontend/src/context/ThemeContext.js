import React, { createContext, useContext, useState, useEffect, useMemo, useCallback } from 'react';

const ThemeContext = createContext(null);

const DEFAULT_THEME = {
  mode: 'light',
  accent: 'orange',
  background: 'cream',
  fontSize: 'medium',
  reduceMotion: false,
};

export const ACCENT_COLORS = {
  orange: { name: 'Indigo', value: '#6558E8', hover: '#5145D3' },
  lavender: { name: 'Violet', value: '#8B78D6', hover: '#7561C2' },
  mint: { name: 'Teal', value: '#269B8C', hover: '#1E8073' },
  butter: { name: 'Amber', value: '#C28A31', hover: '#A87524' },
  peach: { name: 'Rose', value: '#D66B78', hover: '#BD5664' },
};

export const BACKGROUNDS = {
  cream: { name: 'Soft neutral', light: '#F5F6FA', dark: '#111522' },
  pure: { name: 'Pure', light: '#FFFFFF', dark: '#0B0D14' },
  warm: { name: 'Warm', light: '#F8F6F2', dark: '#171614' },
  cool: { name: 'Cool', light: '#F1F5FA', dark: '#111827' },
};

export const FONT_SIZES = {
  small: { name: 'Small', scale: 0.9 },
  medium: { name: 'Medium', scale: 1 },
  large: { name: 'Large', scale: 1.1 },
};

export const ThemeProvider = ({ children }) => {
  const [theme, setTheme] = useState(() => {
    try {
      const stored = localStorage.getItem('studyai_theme');
      return stored ? { ...DEFAULT_THEME, ...JSON.parse(stored) } : DEFAULT_THEME;
    } catch {
      return DEFAULT_THEME;
    }
  });

  const applyTheme = useCallback((t) => {
    const root = document.documentElement;
    const bg = BACKGROUNDS[t.background];
    const accent = ACCENT_COLORS[t.accent];
    const fontScale = FONT_SIZES[t.fontSize].scale;

    if (t.mode === 'dark') {
      root.style.setProperty('--bg-main', bg.dark);
      root.style.setProperty('--bg-surface', '#1B2130');
      root.style.setProperty('--text-main', '#EEF1F7');
      root.style.setProperty('--border-main', '#30394C');
      root.style.setProperty('--shadow-color', 'rgba(0, 0, 0, 0.24)');
      root.style.setProperty('--muted-bg', '#151B28');
    } else {
      root.style.setProperty('--bg-main', bg.light);
      root.style.setProperty('--bg-surface', '#FFFFFF');
      root.style.setProperty('--text-main', '#202638');
      root.style.setProperty('--border-main', '#E5E8F0');
      root.style.setProperty('--shadow-color', 'rgba(25, 35, 60, 0.07)');
      root.style.setProperty('--muted-bg', bg.light);
    }

    root.style.setProperty('--accent', accent.value);
    root.style.setProperty('--accent-hover', accent.hover);
    root.style.setProperty('--font-scale', fontScale);
    root.setAttribute('data-theme', t.mode);
    root.setAttribute('data-reduce-motion', t.reduceMotion ? 'true' : 'false');
  }, []);

  useEffect(() => {
    localStorage.setItem('studyai_theme', JSON.stringify(theme));
    applyTheme(theme);
  }, [theme, applyTheme]);

  const updateTheme = useCallback((updates) => {
    setTheme((prev) => ({ ...prev, ...updates }));
  }, []);

  const resetTheme = useCallback(() => {
    setTheme(DEFAULT_THEME);
  }, []);

  const value = useMemo(
    () => ({ theme, updateTheme, resetTheme }),
    [theme, updateTheme, resetTheme]
  );

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  );
};

export const useTheme = () => {
  const context = useContext(ThemeContext);
  if (!context) throw new Error('useTheme must be used within ThemeProvider');
  return context;
};

export default ThemeContext;
