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
  orange: { name: 'Forest', value: '#28634D', hover: '#204F3E' },
  lavender: { name: 'Lagoon', value: '#398B88', hover: '#2E7472' },
  mint: { name: 'Sky', value: '#568BA8', hover: '#426F88' },
  butter: { name: 'Berry', value: '#A65E78', hover: '#874A61' },
  peach: { name: 'Sunshine', value: '#B58B36', hover: '#94712B' },
};

export const BACKGROUNDS = {
  cream: { name: 'Soft ivory', light: '#F6F7F1', dark: '#121C18' },
  pure: { name: 'Bright', light: '#FFFFFF', dark: '#101815' },
  warm: { name: 'Paper', light: '#F7F4EC', dark: '#1A1B16' },
  cool: { name: 'Mist', light: '#F0F6F5', dark: '#121B20' },
};

export const FONT_SIZES = {
  small: { name: 'Small', scale: 0.94 },
  medium: { name: 'Medium', scale: 1 },
  large: { name: 'Large', scale: 1.1 },
};

export const ThemeProvider = ({ children }) => {
  const [theme, setTheme] = useState(() => {
    try {
      const stored = localStorage.getItem('studyai_theme');
      const parsed = stored ? JSON.parse(stored) : {};
      return { ...DEFAULT_THEME, ...parsed };
    } catch {
      return DEFAULT_THEME;
    }
  });

  const applyTheme = useCallback((t) => {
    const root = document.documentElement;
    const bg = BACKGROUNDS[t.background] || BACKGROUNDS.cream;
    const accent = ACCENT_COLORS[t.accent] || ACCENT_COLORS.orange;
    const fontScale = (FONT_SIZES[t.fontSize] || FONT_SIZES.medium).scale;

    if (t.mode === 'dark') {
      root.style.setProperty('--bg-main', bg.dark);
      root.style.setProperty('--bg-surface', '#1B2922');
      root.style.setProperty('--text-main', '#EEF3ED');
      root.style.setProperty('--border-main', '#34473C');
      root.style.setProperty('--shadow-color', 'rgba(0, 0, 0, 0.22)');
      root.style.setProperty('--muted-bg', '#223229');
    } else {
      root.style.setProperty('--bg-main', bg.light);
      root.style.setProperty('--bg-surface', '#FFFEFA');
      root.style.setProperty('--text-main', '#24332B');
      root.style.setProperty('--border-main', '#E1E8DE');
      root.style.setProperty('--shadow-color', 'rgba(37, 65, 49, 0.08)');
      root.style.setProperty('--muted-bg', '#EAF0E8');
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

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
};

export const useTheme = () => {
  const context = useContext(ThemeContext);
  if (!context) throw new Error('useTheme must be used within ThemeProvider');
  return context;
};

export default ThemeContext;
