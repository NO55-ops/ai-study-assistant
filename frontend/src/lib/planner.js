// Pure date helpers for the planner and calendar. Kept out of the page so the
// month/week maths can be tested without React.

export const DAY_LABELS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

const pad = (value) => String(value).padStart(2, '0');

export const toISODate = (value) => {
  const date = value instanceof Date ? value : new Date(value);
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};

export const parseISODate = (value) => {
  const text = String(value || '').slice(0, 10);
  const [year, month, day] = text.split('-').map(Number);
  if (!year || !month || !day) return null;
  return new Date(year, month - 1, day);
};

export const addDays = (value, days) => {
  const date = new Date(value);
  date.setDate(date.getDate() + days);
  return date;
};

// Weeks start on Monday, matching the planner's weekday names.
export const startOfWeek = (value) => {
  const date = new Date(value);
  date.setHours(0, 0, 0, 0);
  const offset = (date.getDay() + 6) % 7;
  return addDays(date, -offset);
};

export const weekDays = (anchor) => {
  const start = startOfWeek(anchor);
  return Array.from({ length: 7 }, (_, index) => addDays(start, index));
};

export const monthMatrix = (anchor) => {
  const date = new Date(anchor);
  const first = new Date(date.getFullYear(), date.getMonth(), 1);
  const gridStart = startOfWeek(first);
  return Array.from({ length: 42 }, (_, index) => addDays(gridStart, index));
};

export const nextMonday = (today = new Date()) => {
  const date = new Date(today);
  date.setHours(0, 0, 0, 0);
  const offset = (8 - date.getDay()) % 7 || 7;
  return addDays(date, offset);
};

export const formatTime = (value) => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
};

export const timeInputValue = (value) => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '16:00';
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
};

export const sessionDateKey = (session) => toISODate(session?.start_at || new Date());

export const groupSessionsByDay = (sessions) => {
  const grouped = {};
  (sessions || []).forEach((session) => {
    const key = sessionDateKey(session);
    if (!grouped[key]) grouped[key] = [];
    grouped[key].push(session);
  });
  Object.values(grouped).forEach((rows) => {
    rows.sort((a, b) => new Date(a.start_at) - new Date(b.start_at));
  });
  return grouped;
};

export const effectiveStatus = (session, now = new Date()) => {
  const status = String(session?.status || 'planned').toLowerCase();
  if (status === 'planned' || status === 'rescheduled') {
    const end = new Date(session?.end_at);
    if (!Number.isNaN(end.getTime()) && end < now) return 'missed';
  }
  return status;
};

export const statusLabel = (status) => {
  switch (String(status || '').toLowerCase()) {
    case 'completed':
      return 'Completed';
    case 'missed':
      return 'Missed';
    case 'rescheduled':
      return 'Rescheduled';
    case 'cancelled':
      return 'Cancelled';
    default:
      return 'Planned';
  }
};

export const statusColors = (status) => {
  switch (String(status || '').toLowerCase()) {
    case 'completed':
      return { background: 'var(--accent-soft)', borderColor: 'var(--border-main)' };
    case 'missed':
      return { background: 'var(--muted-bg)', borderColor: 'var(--accent-hover)' };
    case 'rescheduled':
      return { background: 'var(--bg-subtle)', borderColor: 'var(--border-main)' };
    case 'cancelled':
      return { background: 'var(--muted-bg)', borderColor: 'var(--border-main)' };
    default:
      return { background: 'var(--bg-surface)', borderColor: 'var(--border-main)' };
  }
};

export const combineDateAndTime = (dateKey, timeValue) => {
  const date = parseISODate(dateKey);
  if (!date) return null;
  const [hours, minutes] = String(timeValue || '16:00').split(':').map(Number);
  date.setHours(Number.isFinite(hours) ? hours : 16, Number.isFinite(minutes) ? minutes : 0, 0, 0);
  return date;
};

export const calendarRange = (view, anchor) => {
  if (view === 'day') {
    const start = new Date(anchor);
    start.setHours(0, 0, 0, 0);
    return { start: toISODate(start), end: toISODate(addDays(start, 1)) };
  }
  if (view === 'month') {
    const start = monthMatrix(anchor)[0];
    return { start: toISODate(start), end: toISODate(addDays(start, 42)) };
  }
  const start = startOfWeek(anchor);
  return { start: toISODate(start), end: toISODate(addDays(start, 7)) };
};

export const totalPlannedMinutes = (sessions) =>
  (sessions || [])
    .filter((session) => effectiveStatus(session) !== 'cancelled')
    .reduce((total, session) => total + (Number(session.duration_minutes) || 0), 0);
