import { useEffect, useRef, useState } from 'react';
import { progressService } from '../services/api';
import { useAuth } from '../context/AuthContext';

// The backend rejects study sessions shorter than 5 minutes, so time is buffered
// and only sent once a full 5-minute block has been studied.
export const MIN_LOGGED_SESSION_SECONDS = 300;

// Seconds added per tick while the student is active, and how long the page can be
// untouched before the timer pauses (keeps an idle open tab from inflating progress).
const TICK_SECONDS = 15;
const IDLE_TIMEOUT_MS = 2 * 60 * 1000;
const RETRY_DELAY_MS = 60 * 1000;

const ACTIVITY_EVENTS = ['mousemove', 'mousedown', 'keydown', 'scroll', 'touchstart', 'wheel'];

const storageKeyFor = (accountKey) => `study-session-timer:${accountKey}`;

const localDayKey = () => {
  const now = new Date();
  return [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, '0'),
    String(now.getDate()).padStart(2, '0'),
  ].join('-');
};

const readBufferedSeconds = (accountKey) => {
  try {
    const raw = window.localStorage.getItem(storageKeyFor(accountKey));
    if (!raw) return 0;
    const parsed = JSON.parse(raw);
    // Time never carries over into a new day, so daily progress stays accurate.
    if (!parsed || parsed.day !== localDayKey()) return 0;
    const seconds = Number(parsed.seconds);
    return Number.isFinite(seconds) && seconds > 0 ? Math.floor(seconds) : 0;
  } catch (e) {
    return 0;
  }
};

const writeBufferedSeconds = (accountKey, seconds) => {
  try {
    if (seconds > 0) {
      window.localStorage.setItem(
        storageKeyFor(accountKey),
        JSON.stringify({ day: localDayKey(), seconds: Math.floor(seconds) }),
      );
    } else {
      window.localStorage.removeItem(storageKeyFor(accountKey));
    }
  } catch (e) {
    // Private browsing or a full quota: tracking continues in memory only.
  }
};

/**
 * Records the time a student actively spends in a study view as a study session,
 * through the existing POST /api/progress/log-activity endpoint.
 *
 * Buffered seconds survive a refresh (they are stored per account and reset daily),
 * and the buffer is only cleared after the backend has accepted the session.
 */
const useStudySessionTracker = ({ sessionType = 'study', enabled = true } = {}) => {
  const { user } = useAuth();
  const accountKey = user?.id || user?.email || 'anonymous';
  const [bufferedSeconds, setBufferedSeconds] = useState(0);
  const bufferedRef = useRef(0);
  const lastActivityRef = useRef(Date.now());
  const inFlightRef = useRef(false);
  const retryAfterRef = useRef(0);

  useEffect(() => {
    if (!enabled) {
      return undefined;
    }

    bufferedRef.current = readBufferedSeconds(accountKey);
    setBufferedSeconds(bufferedRef.current);
    lastActivityRef.current = Date.now();
    retryAfterRef.current = 0;

    const markActive = () => {
      lastActivityRef.current = Date.now();
    };

    const flushIfReady = async () => {
      const seconds = bufferedRef.current;
      const minutes = Math.floor(seconds / 60);
      if (inFlightRef.current || seconds < MIN_LOGGED_SESSION_SECONDS || minutes < 5) {
        return;
      }
      if (Date.now() < retryAfterRef.current) {
        return;
      }

      inFlightRef.current = true;
      const endedAt = new Date();
      const startedAt = new Date(endedAt.getTime() - minutes * 60 * 1000);
      try {
        await progressService.logActivity({
          started_at: startedAt.toISOString(),
          ended_at: endedAt.toISOString(),
          duration_minutes: minutes,
          session_type: sessionType,
          note: 'Recorded automatically while studying',
        });
        bufferedRef.current = Math.max(0, bufferedRef.current - minutes * 60);
        writeBufferedSeconds(accountKey, bufferedRef.current);
        setBufferedSeconds(bufferedRef.current);
      } catch (e) {
        // Keep the buffer so the time is sent on a later attempt instead of being lost.
        retryAfterRef.current = Date.now() + RETRY_DELAY_MS;
      } finally {
        inFlightRef.current = false;
      }
    };

    const tick = () => {
      const isVisible = typeof document === 'undefined' || document.visibilityState !== 'hidden';
      const isActive = Date.now() - lastActivityRef.current < IDLE_TIMEOUT_MS;
      if (isVisible && isActive) {
        bufferedRef.current += TICK_SECONDS;
        writeBufferedSeconds(accountKey, bufferedRef.current);
        setBufferedSeconds(bufferedRef.current);
      }
      flushIfReady();
    };

    const handleVisibilityChange = () => {
      if (typeof document !== 'undefined' && document.visibilityState === 'visible') {
        markActive();
      }
    };

    const intervalId = window.setInterval(tick, TICK_SECONDS * 1000);
    ACTIVITY_EVENTS.forEach((eventName) => window.addEventListener(eventName, markActive, { passive: true }));
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', handleVisibilityChange);
    }

    return () => {
      window.clearInterval(intervalId);
      ACTIVITY_EVENTS.forEach((eventName) => window.removeEventListener(eventName, markActive));
      if (typeof document !== 'undefined') {
        document.removeEventListener('visibilitychange', handleVisibilityChange);
      }
      writeBufferedSeconds(accountKey, bufferedRef.current);
    };
  }, [accountKey, enabled, sessionType]);

  return {
    bufferedSeconds,
    bufferedMinutes: Math.floor(bufferedSeconds / 60),
    minutesUntilLogged: Math.max(0, Math.ceil((MIN_LOGGED_SESSION_SECONDS - bufferedSeconds) / 60)),
    isRecording: enabled,
  };
};

export default useStudySessionTracker;
