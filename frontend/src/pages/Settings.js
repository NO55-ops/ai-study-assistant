import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTheme, ACCENT_OPTIONS, FONT_SIZES } from '../context/ThemeContext';
import { useAuth } from '../context/AuthContext';
import { progressService } from '../services/api';
import {
  Settings as SettingsIcon, Sun, Moon, Palette, Type, Target,
  Zap, RotateCcw, Check, ShieldCheck, LogOut, Mail,
} from 'lucide-react';
import { toast } from 'sonner';

const DEFAULT_DAILY_GOAL = 60;
const GOAL_PRESETS = [20, 30, 45, 60, 90, 120];

const clampGoal = (value) => {
  const numeric = Math.round(Number(value));
  if (!Number.isFinite(numeric)) return DEFAULT_DAILY_GOAL;
  return Math.min(720, Math.max(15, numeric));
};

const SectionHeading = ({ icon: Icon, eyebrow, title, description }) => (
  <div className="settings-section-heading">
    <div className="settings-section-icon"><Icon size={19} strokeWidth={1.9} /></div>
    <div>
      <p className="settings-eyebrow">{eyebrow}</p>
      <h2>{title}</h2>
      <p>{description}</p>
    </div>
  </div>
);

const Settings = () => {
  const { theme, updateTheme, resetTheme } = useTheme();
  const { user, requestPasswordReset, logout } = useAuth();
  const navigate = useNavigate();
  const [dailyGoal, setDailyGoal] = useState(DEFAULT_DAILY_GOAL);
  const [goalSaving, setGoalSaving] = useState(false);
  const [sendingReset, setSendingReset] = useState(false);

  useEffect(() => {
    let active = true;
    progressService.getSummary().then(({ data }) => {
      const value = Number(data?.daily_goal?.goal_minutes);
      if (active && Number.isFinite(value) && value >= 15) {
        setDailyGoal(clampGoal(value));
      }
    }).catch(() => {
      // Keep the default goal when the progress endpoint is offline.
    });
    return () => { active = false; };
  }, []);

  const saveDailyGoal = async () => {
    const goal = clampGoal(dailyGoal);
    setGoalSaving(true);
    try {
      await progressService.setDailyGoal(goal);
      setDailyGoal(goal);
      toast.success('Daily study goal saved');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Could not save your daily goal');
    } finally {
      setGoalSaving(false);
    }
  };

  const handleReset = async () => {
    resetTheme();
    setDailyGoal(DEFAULT_DAILY_GOAL);
    try {
      await progressService.setDailyGoal(DEFAULT_DAILY_GOAL);
      toast.success('Appearance and study preferences reset');
    } catch {
      toast.error('Appearance reset; account daily goal could not be updated');
    }
  };

  const handlePasswordReset = async () => {
    if (!user?.email) return;
    setSendingReset(true);
    try {
      const result = await requestPasswordReset(user.email);
      if (result.success) {
        toast.success(result.message || 'Password reset email sent');
      } else {
        toast.error(result.error || 'Could not send the reset email');
      }
    } finally {
      setSendingReset(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <main className="settings-page">
      <div className="settings-layout">
        <header className="settings-hero">
          <div className="settings-hero-mark">
            <SettingsIcon size={24} strokeWidth={2} />
          </div>
          <div>
            <p className="settings-eyebrow">Your study space</p>
            <h1>Make it yours.</h1>
            <p>Set up a calm space that fits how you study. Changes save automatically.</p>
          </div>
        </header>

        <section className="settings-section" data-testid="theme-mode-section">
          <SectionHeading
            icon={Sun}
            eyebrow="01 / Appearance"
            title="Choose your canvas"
            description="White Mode for bright study sessions. Black Mode for late-night focus."
          />
          <div className="settings-theme-grid" role="group" aria-label="Theme mode">
            <button
              type="button"
              onClick={() => updateTheme({ mode: 'light' })}
              data-testid="theme-light-btn"
              aria-pressed={theme.mode === 'light'}
              className={`settings-theme-card ${theme.mode === 'light' ? 'is-selected' : ''}`}
            >
              <div className="settings-theme-preview light" aria-hidden="true">
                <span className="settings-preview-bar" />
                <span className="settings-preview-line" />
                <span className="settings-preview-line short" />
                <span className="settings-preview-row">
                  <span className="settings-preview-chip" />
                  <span className="settings-preview-dot" />
                </span>
              </div>
              <div className="settings-theme-copy">
                <span>
                  <strong>White Mode</strong>
                  <small>White background, black text</small>
                </span>
                <span className="settings-check">
                  {theme.mode === 'light' && <Check size={14} strokeWidth={3} />}
                </span>
              </div>
            </button>

            <button
              type="button"
              onClick={() => updateTheme({ mode: 'dark' })}
              data-testid="theme-dark-btn"
              aria-pressed={theme.mode === 'dark'}
              className={`settings-theme-card ${theme.mode === 'dark' ? 'is-selected' : ''}`}
            >
              <div className="settings-theme-preview dark" aria-hidden="true">
                <span className="settings-preview-bar" />
                <span className="settings-preview-line" />
                <span className="settings-preview-line short" />
                <span className="settings-preview-row">
                  <span className="settings-preview-chip" />
                  <span className="settings-preview-dot" />
                </span>
              </div>
              <div className="settings-theme-copy">
                <span>
                  <strong>Black Mode</strong>
                  <small>Black background, white text</small>
                </span>
                <span className="settings-check">
                  {theme.mode === 'dark' && <Check size={14} strokeWidth={3} />}
                </span>
              </div>
            </button>
          </div>
        </section>

        <section className="settings-section" data-testid="accent-color-section">
          <SectionHeading
            icon={Palette}
            eyebrow="02 / Accent"
            title="Lime highlighter"
            description="Lime green marks selected tabs, primary buttons, progress and important highlights."
          />
          <div className="settings-accent-grid">
            {ACCENT_OPTIONS.map((colour) => {
              const selected = theme.accent === colour.key;
              return (
                <button
                  key={colour.key}
                  type="button"
                  onClick={() => updateTheme({ accent: colour.key })}
                  data-testid={`accent-${colour.key}-btn`}
                  aria-pressed={selected}
                  aria-label={`${colour.name} accent colour`}
                  className={`settings-accent-card ${selected ? 'is-selected' : ''}`}
                >
                  <span className="settings-swatch" aria-hidden="true" />
                  <div>
                    <strong>{colour.name}</strong>
                    <small>{colour.description}</small>
                  </div>
                  <span className="settings-check">
                    {selected && <Check size={14} strokeWidth={3} />}
                  </span>
                </button>
              );
            })}
          </div>
        </section>

        <section className="settings-section" data-testid="font-size-section">
          <SectionHeading
            icon={Type}
            eyebrow="03 / Typography"
            title="Text size"
            description="Scale the whole study workspace for comfortable reading."
          />
          <div className="settings-segment" role="group" aria-label="Font size">
            {Object.entries(FONT_SIZES).map(([key, size], index) => {
              const selected = theme.fontSize === key;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => updateTheme({ fontSize: key })}
                  data-testid={`font-${key}-btn`}
                  aria-pressed={selected}
                  className={`settings-segment-btn ${selected ? 'is-selected' : ''}`}
                >
                  <span className="settings-segment-copy">
                    <span
                      className="settings-segment-sample block mb-1"
                      style={{ fontSize: `${1 + index * 0.14}rem` }}
                      aria-hidden="true"
                    >
                      Aa
                    </span>
                    <strong>{size.name}</strong>
                    <small>{size.description}</small>
                  </span>
                  <span className="settings-check">
                    {selected && <Check size={14} strokeWidth={3} />}
                  </span>
                </button>
              );
            })}
          </div>
        </section>

        <section className="settings-section" data-testid="daily-goal-section">
          <SectionHeading
            icon={Target}
            eyebrow="04 / Study goal"
            title="Daily study goal"
            description="Choose a realistic target. Your streak and weekly progress use this goal."
          />
          <div className="settings-preference-grid">
            <div className="settings-field">
              <label htmlFor="settings-daily-goal">Minutes per day</label>
              <div className="settings-goal-row">
                {GOAL_PRESETS.map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setDailyGoal(preset)}
                    aria-pressed={clampGoal(dailyGoal) === preset}
                    className={`settings-preset ${clampGoal(dailyGoal) === preset ? 'is-selected' : ''}`}
                  >
                    {preset}m
                  </button>
                ))}
                <input
                  id="settings-daily-goal"
                  type="number"
                  min="15"
                  max="720"
                  step="5"
                  value={dailyGoal}
                  onChange={(event) => setDailyGoal(event.target.value)}
                  onBlur={() => setDailyGoal((value) => clampGoal(value))}
                  className="settings-goal-input"
                  data-testid="daily-goal-input"
                />
              </div>
              <small>Between 15 and 720 minutes. You can change this any time.</small>
            </div>
            <button
              type="button"
              onClick={saveDailyGoal}
              disabled={goalSaving}
              className="settings-save-button self-end"
              data-testid="daily-goal-save-btn"
            >
              {goalSaving ? 'Saving...' : 'Save goal'}
            </button>
          </div>
        </section>

        <section className="settings-section" data-testid="motion-section">
          <SectionHeading
            icon={Zap}
            eyebrow="05 / Accessibility"
            title="Motion"
            description="Reduce movement across the app if animations distract you."
          />
          <div className="settings-toggle-row">
            <div>
              <strong>Reduce motion</strong>
              <small>Turn off page transitions and loading animations.</small>
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={Boolean(theme.reduceMotion)}
              aria-label="Reduce motion"
              onClick={() => updateTheme({ reduceMotion: !theme.reduceMotion })}
              data-testid="motion-toggle-btn"
              className={`settings-switch ${theme.reduceMotion ? 'is-on' : ''}`}
            >
              <span />
            </button>
          </div>
        </section>

        <section className="settings-section" data-testid="account-section">
          <SectionHeading
            icon={ShieldCheck}
            eyebrow="06 / Account"
            title="Profile and security"
            description="Your account details and the actions that keep your study space secure."
          />
          <div className="settings-account-grid">
            <div className="settings-account-card">
              <span>Name</span>
              <strong>{user?.name || 'Student'}</strong>
            </div>
            <div className="settings-account-card">
              <span>Email</span>
              <strong>{user?.email || 'Not set'}</strong>
            </div>
          </div>
          <div className="settings-account-actions">
            <button
              type="button"
              onClick={handlePasswordReset}
              disabled={sendingReset || !user?.email}
              className="btn-secondary"
              data-testid="send-password-reset-btn"
            >
              <Mail size={16} strokeWidth={2} />
              {sendingReset ? 'Sending...' : 'Email password reset link'}
            </button>
            <button
              type="button"
              onClick={handleLogout}
              className="btn-secondary"
              data-testid="settings-logout-btn"
            >
              <LogOut size={16} strokeWidth={2} />
              Sign out
            </button>
          </div>
        </section>

        <footer className="settings-footer">
          <p>Appearance resets to White Mode with the lime accent. Your daily goal returns to 60 minutes.</p>
          <button
            type="button"
            onClick={handleReset}
            data-testid="reset-settings-btn"
            className="settings-reset"
          >
            <RotateCcw size={15} strokeWidth={2} />
            Reset to defaults
          </button>
        </footer>
      </div>
    </main>
  );
};

export default Settings;
