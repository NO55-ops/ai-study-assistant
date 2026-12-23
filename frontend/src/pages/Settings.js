import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTheme, ACCENT_COLORS, BACKGROUNDS, FONT_SIZES } from '../context/ThemeContext';
import { useAuth } from '../context/AuthContext';
import { progressService } from '../services/api';
import {
  Settings as SettingsIcon, Sun, Moon, Palette, Type, Zap, RotateCcw,
  Check, Clock3, Target, ShieldCheck, ArrowUpRight, Leaf, Monitor,
} from 'lucide-react';
import { toast } from 'sonner';

const STUDY_PREFS_KEY = 'studyai_study_preferences';
const DEFAULT_STUDY_PREFS = { sessionMinutes: 45, breakMinutes: 10, dailyGoalMinutes: 60 };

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

const ChoiceButton = ({ selected, onClick, children, className = '' }) => (
  <button type="button" className={`settings-choice ${selected ? 'is-selected' : ''} ${className}`}
    aria-pressed={selected} onClick={onClick}>
    {children}
    {selected && <Check size={16} aria-hidden="true" />}
  </button>
);

const Settings = () => {
  const { theme, updateTheme, resetTheme } = useTheme();
  const { user } = useAuth();
  const [studyPrefs, setStudyPrefs] = useState(() => {
    try {
      return { ...DEFAULT_STUDY_PREFS, ...JSON.parse(localStorage.getItem(STUDY_PREFS_KEY) || '{}') };
    } catch {
      return DEFAULT_STUDY_PREFS;
    }
  });
  const [goalSaving, setGoalSaving] = useState(false);
  const [goalLoaded, setGoalLoaded] = useState(false);

  useEffect(() => {
    let active = true;
    progressService.getSummary().then(({ data }) => {
      const goal = Number(data?.daily_goal?.goal_minutes);
      if (active && Number.isFinite(goal) && goal > 0) {
        setStudyPrefs((current) => ({ ...current, dailyGoalMinutes: goal }));
      }
    }).catch(() => {
      // Keep the locally saved preference available if the progress endpoint is offline.
    }).finally(() => {
      if (active) setGoalLoaded(true);
    });
    return () => { active = false; };
  }, []);

  const updateStudyPref = (key, value) => {
    setStudyPrefs((current) => {
      const next = { ...current, [key]: value };
      localStorage.setItem(STUDY_PREFS_KEY, JSON.stringify(next));
      return next;
    });
  };

  const saveDailyGoal = async () => {
    setGoalSaving(true);
    try {
      await progressService.setDailyGoal(studyPrefs.dailyGoalMinutes);
      toast.success('Daily study goal saved');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Could not save your daily goal');
    } finally {
      setGoalSaving(false);
    }
  };

  const handleReset = async () => {
    resetTheme();
    const resetPrefs = { ...DEFAULT_STUDY_PREFS };
    setStudyPrefs(resetPrefs);
    localStorage.setItem(STUDY_PREFS_KEY, JSON.stringify(resetPrefs));
    try {
      await progressService.setDailyGoal(DEFAULT_STUDY_PREFS.dailyGoalMinutes);
      toast.success('Appearance and study preferences reset');
    } catch {
      toast.error('Appearance reset; account daily goal could not be updated');
    }
  };

  return (
    <main className="settings-page">
      <div className="settings-layout">
        <header className="settings-hero">
          <div className="settings-hero-mark"><SettingsIcon size={22} /></div>
          <div>
            <p className="settings-eyebrow">YOUR STUDY SPACE</p>
            <h1>Make it yours.</h1>
            <p>Set up a space that helps you feel focused, comfortable and ready to learn.</p>
          </div>
        </header>

        <section className="settings-section" data-testid="theme-mode-section">
          <SectionHeading icon={Monitor} eyebrow="01 / APPEARANCE" title="Choose your atmosphere"
            description="A light, bright workspace or a quieter dark one." />
          <div className="settings-choice-grid two">
            <ChoiceButton selected={theme.mode === 'light'} onClick={() => updateTheme({ mode: 'light' })}>
              <span className="settings-preview light"><Sun size={19} /></span>
              <span><strong>Daylight</strong><small>Clear and airy</small></span>
            </ChoiceButton>
            <ChoiceButton selected={theme.mode === 'dark'} onClick={() => updateTheme({ mode: 'dark' })}>
              <span className="settings-preview dark"><Moon size={19} /></span>
              <span><strong>Evening</strong><small>Soft on the eyes</small></span>
            </ChoiceButton>
          </div>
        </section>

        <section className="settings-section" data-testid="accent-color-section">
          <SectionHeading icon={Palette} eyebrow="02 / COLOUR" title="Pick your energy"
            description="Choose a calm accent that brings a little character to your workspace." />
          <div className="settings-colour-list">
            {Object.entries(ACCENT_COLORS).map(([key, colour]) => (
              <button key={key} type="button" className={`settings-colour-choice ${theme.accent === key ? 'is-selected' : ''}`}
                onClick={() => updateTheme({ accent: key })} aria-pressed={theme.accent === key}
                aria-label={`${colour.name} accent colour`}>
                <span className="settings-colour-swatch" style={{ background: colour.value }} />
                <span>{colour.name}</span>
                {theme.accent === key && <Check size={16} />}
              </button>
            ))}
          </div>
        </section>

        <section className="settings-section" data-testid="background-section">
          <SectionHeading icon={Leaf} eyebrow="03 / BACKGROUND" title="Set the page tone"
            description="Small changes to the canvas can make long study sessions feel more comfortable." />
          <div className="settings-choice-grid four">
            {Object.entries(BACKGROUNDS).map(([key, bg]) => (
              <ChoiceButton key={key} selected={theme.background === key}
                onClick={() => updateTheme({ background: key })} className="settings-background-choice">
                <span className="settings-background-swatch" style={{ background: theme.mode === 'dark' ? bg.dark : bg.light }} />
                <strong>{bg.name}</strong>
              </ChoiceButton>
            ))}
          </div>
        </section>

        <section className="settings-section" data-testid="study-preferences-section">
          <SectionHeading icon={Target} eyebrow="04 / STUDY RHYTHM" title="Build a rhythm that works"
            description="Set your usual focus block, break and daily target. Your daily goal is saved to your account." />
          <div className="settings-preference-grid">
            <label className="settings-field">
              <span><Clock3 size={16} /> Focus session</span>
              <select value={studyPrefs.sessionMinutes} onChange={(e) => updateStudyPref('sessionMinutes', Number(e.target.value))}>
                {[25, 30, 45, 50, 60, 75, 90].map((n) => <option key={n} value={n}>{n} minutes</option>)}
              </select>
              <small>Saved on this device as your preferred study block.</small>
            </label>
            <label className="settings-field">
              <span><Clock3 size={16} /> Break length</span>
              <select value={studyPrefs.breakMinutes} onChange={(e) => updateStudyPref('breakMinutes', Number(e.target.value))}>
                {[5, 10, 15, 20].map((n) => <option key={n} value={n}>{n} minutes</option>)}
              </select>
              <small>Saved on this device as your preferred break.</small>
            </label>
            <label className="settings-field">
              <span><Target size={16} /> Daily study goal</span>
              <select value={studyPrefs.dailyGoalMinutes} onChange={(e) => updateStudyPref('dailyGoalMinutes', Number(e.target.value))}>
                {[30, 45, 60, 90, 120, 150, 180, 240].map((n) => <option key={n} value={n}>{n >= 60 ? `${n / 60} hour${n === 60 ? '' : 's'}` : `${n} minutes`}</option>)}
              </select>
              <small>{goalLoaded ? 'Account goal can be updated below.' : 'Loading your saved account goal…'}</small>
              <button type="button" className="settings-save-button" onClick={saveDailyGoal} disabled={goalSaving || !goalLoaded}>
                {goalSaving ? 'Saving…' : 'Save daily goal'}
              </button>
            </label>
          </div>
        </section>

        <section className="settings-section" data-testid="accessibility-section">
          <SectionHeading icon={Type} eyebrow="05 / ACCESSIBILITY" title="Make reading comfortable"
            description="Adjust text size and motion to suit how you like to work." />
          <div className="settings-accessibility-row">
            <div><strong>Text size</strong><small>Applies across the app.</small></div>
            <div className="settings-choice-inline">
              {Object.entries(FONT_SIZES).map(([key, size]) => (
                <ChoiceButton key={key} selected={theme.fontSize === key} onClick={() => updateTheme({ fontSize: key })}>
                  <span style={{ fontSize: `${size.scale}rem` }}>Aa</span><small>{size.name}</small>
                </ChoiceButton>
              ))}
            </div>
          </div>
          <div className="settings-accessibility-row">
            <div><strong>Reduce motion</strong><small>Limit animations and transitions.</small></div>
            <button type="button" role="switch" aria-checked={theme.reduceMotion}
              className={`settings-switch ${theme.reduceMotion ? 'is-on' : ''}`}
              onClick={() => updateTheme({ reduceMotion: !theme.reduceMotion })}>
              <span />
            </button>
          </div>
        </section>

        <section className="settings-section" data-testid="account-settings-section">
          <SectionHeading icon={ShieldCheck} eyebrow="06 / ACCOUNT" title="Account and security"
            description="Your sign-in details and password recovery." />
          <div className="settings-account-row">
            <div><strong>{user?.name || 'Student account'}</strong><small>{user?.email || 'Signed-in account'}</small></div>
            <Link to="/forgot-password" className="settings-text-link">Reset password <ArrowUpRight size={15} /></Link>
          </div>
          <p className="settings-account-note">Password changes are handled through the secure email reset flow. Your study preferences and appearance settings do not change your account credentials.</p>
        </section>

        <footer className="settings-footer">
          <p>Changes to appearance and study rhythm are saved as you make them.</p>
          <button type="button" className="settings-reset-button" onClick={handleReset}>
            <RotateCcw size={15} /> Reset preferences
          </button>
        </footer>
      </div>
    </main>
  );
};

export default Settings;
