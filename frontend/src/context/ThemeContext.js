import React, { createContext, useContext, useState, useEffect, useMemo, useCallback } from 'react';

const ThemeContext = createContext(null);

const DEFAULT_THEME = {
  mode: 'light',
  accent: 'orange', // Keep the legacy storage key so existing preferences remain compatible.
  background: 'cream',
  fontSize: 'medium',
  reduceMotion: false,
};

export const ACCENT_COLORS = {
  orange: { name: 'Lime Green', value: '#B7F23D', hover: '#A1D92B' },
  // Legacy keys remain valid for users with previously saved preferences.
  lavender: { name: 'Lime Green', value: '#B7F23D', hover: '#A1D92B' },
  mint: { name: 'Lime Green', value: '#B7F23D', hover: '#A1D92B' },
  butter: { name: 'Lime Green', value: '#B7F23D', hover: '#A1D92B' },
  peach: { name: 'Lime Green', value: '#B7F23D', hover: '#A1D92B' },
};

export const BACKGROUNDS = {
  cream: { name: 'White / Black', light: '#FFFFFF', dark: '#000000' },
  // Preserve old saved background keys while standardizing the surfaces.
  pure: { name: 'White / Black', light: '#FFFFFF', dark: '#000000' },
  warm: { name: 'White / Black', light: '#FFFFFF', dark: '#000000' },
  cool: { name: 'White / Black', light: '#FFFFFF', dark: '#000000' },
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
      root.style.setProperty('--bg-surface', '#090909');
      root.style.setProperty('--text-main', '#FDFBF7');
      root.style.setProperty('--border-main', '#303030');
      root.style.setProperty('--shadow-color', '#000000');
      root.style.setProperty('--muted-bg', '#111111');
    } else {
      root.style.setProperty('--bg-main', bg.light);
      root.style.setProperty('--bg-surface', '#FFFFFF');
      root.style.setProperty('--text-main', '#0A0A0A');
      root.style.setProperty('--border-main', '#E5E5E5');
      root.style.setProperty('--shadow-color', '#000000');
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
