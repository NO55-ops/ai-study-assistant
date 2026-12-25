import React, { createContext, useContext, useState, useEffect, useMemo, useCallback } from 'react';

const ThemeContext = createContext(null);

const THEME_STORAGE_KEY = 'studyai_theme';

// White / black canvas with a single lime accent. Legacy keys remain valid so
// previously saved theme preferences keep working after the palette update.
const LIME = { name: 'Lime Green', value: '#B7F23D', hover: '#A1D92B' };

const DEFAULT_THEME = {
  mode: 'light',
  accent: 'lime',
  background: 'cream',
  fontSize: 'medium',
  reduceMotion: false,
};

export const ACCENT_COLORS = {
  lime: LIME,
  orange: LIME,
  lavender: LIME,
  mint: LIME,
  butter: LIME,
  peach: LIME,
};

export const ACCENT_OPTIONS = [
  {
    key: 'lime',
    ...LIME,
    description: 'One highlighter accent for active tabs, primary buttons and progress.',
  },
];

export const BACKGROUNDS = {
  cream: { name: 'White / Black', light: '#FFFFFF', dark: '#000000' },
  pure: { name: 'White / Black', light: '#FFFFFF', dark: '#000000' },
  warm: { name: 'White / Black', light: '#FFFFFF', dark: '#000000' },
  cool: { name: 'White / Black', light: '#FFFFFF', dark: '#000000' },
};

export const FONT_SIZES = {
  small: { name: 'Small', description: 'Compact', scale: 0.9 },
  medium: { name: 'Medium', description: 'Default', scale: 1 },
  large: { name: 'Large', description: 'Easy reading', scale: 1.1 },
};

const normalizeTheme = (raw) => {
  const saved = raw && typeof raw === 'object' ? raw : {};
  return {
    ...DEFAULT_THEME,
    ...saved,
    mode: saved.mode === 'dark' ? 'dark' : 'light',
    // Every legacy accent key resolves to the single lime accent.
    accent: 'lime',
    background: Object.prototype.hasOwnProperty.call(BACKGROUNDS, saved.background) ? saved.background : 'cream',
    fontSize: Object.prototype.hasOwnProperty.call(FONT_SIZES, saved.fontSize) ? saved.fontSize : 'medium',
    reduceMotion: Boolean(saved.reduceMotion),
  };
};

export const ThemeProvider = ({ children }) => {
  const [theme, setTheme] = useState(() => {
    try {
      const stored = localStorage.getItem(THEME_STORAGE_KEY);
      return stored ? normalizeTheme(JSON.parse(stored)) : DEFAULT_THEME;
    } catch {
      return DEFAULT_THEME;
    }
  });

  const applyTheme = useCallback((nextTheme) => {
    const root = document.documentElement;
    const accent = ACCENT_COLORS[nextTheme.accent] || LIME;
    const fontSize = FONT_SIZES[nextTheme.fontSize] || FONT_SIZES.medium;

    root.style.setProperty('--accent', accent.value);
    root.style.setProperty('--accent-hover', accent.hover);
    root.style.setProperty('--accent-ink', '#0A0A0A');
    root.style.setProperty('--font-scale', fontSize.scale);
    root.setAttribute('data-theme', nextTheme.mode === 'dark' ? 'dark' : 'light');
    root.setAttribute('data-reduce-motion', nextTheme.reduceMotion ? 'true' : 'false');
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(THEME_STORAGE_KEY, JSON.stringify(theme));
    } catch {
      // Ignore storage failures; the active session still uses the theme.
    }
    applyTheme(theme);
  }, [theme, applyTheme]);

  const updateTheme = useCallback((updates) => {
    setTheme((prev) => normalizeTheme({ ...prev, ...updates }));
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
