import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle, CalendarDays, CheckCircle2, ChevronLeft, ChevronRight,
  Clock, Loader2, Plus, RefreshCw, Sparkles, Trash2, Wand2, X,
} from 'lucide-react';
import { toast } from 'sonner';
import { plannerService } from '../services/api';
import {
  DAY_LABELS, calendarRange, combineDateAndTime, formatTime, groupSessionsByDay,
  monthMatrix, nextMonday, sessionDateKey, startOfWeek, statusColors, statusLabel,
  timeInputValue, toISODate, totalPlannedMinutes, weekDays,
} from '../lib/planner';

const newGenerationForm = () => ({
  start_date: toISODate(nextMonday()),
  daily_study_time: 60,
  exam_date: '',
  exam_subject: '',
});

const viewTitle = (view, anchor) => {
  if (view === 'month') {
    return anchor.toLocaleDateString(undefined, { month: 'long', year: 'numeric' });
  }
  if (view === 'day') {
    return anchor.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' });
  }
  const start = startOfWeek(anchor);
  const end = new Date(start);
  end.setDate(end.getDate() + 6);
  const sameMonth = start.getMonth() === end.getMonth();
  return `${start.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })} – ${end.toLocaleDateString(undefined, sameMonth ? { day: 'numeric', month: 'short' } : { day: 'numeric', month: 'short', year: 'numeric' })}`;
};

const Planner = () => {
  const [planPayload, setPlanPayload] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [view, setView] = useState('week');
  const [anchor, setAnchor] = useState(new Date());
  const [form, setForm] = useState(newGenerationForm);
  const [generating, setGenerating] = useState(false);
  const [approving, setApproving] = useState(false);
  const [editor, setEditor] = useState(null);
  const [reschedule, setReschedule] = useState(null);
  const [busy, setBusy] = useState(false);
  const [warnings, setWarnings] = useState([]);
  const [refreshKey, setRefreshKey] = useState(0);

  const range = useMemo(() => calendarRange(view, anchor), [view, anchor]);
  const grouped = useMemo(() => groupSessionsByDay(sessions), [sessions]);
  const plan = planPayload?.plan || null;
  const planData = plan?.plan_data || null;
  const counts = planPayload?.counts || { planned: 0, completed: 0, missed: 0 };
  const isDraft = Boolean(planData?.weeks?.length) && planData?.status !== 'approved';

  const reload = useCallback(() => setRefreshKey((value) => value + 1), []);

  useEffect(() => {
    let active = true;
    const load = async () => {
      if (!planPayload) setLoading(true);
      try {
        const [planResponse, calendarResponse] = await Promise.all([
          plannerService.getPlan(),
          plannerService.getCalendar(range.start, range.end),
        ]);
        if (!active) return;
        setPlanPayload(planResponse.data || { plan: null, sessions: [] });
        setSessions(calendarResponse.data?.sessions || []);
        setError(null);
      } catch (requestError) {
        if (!active) return;
        setError(
          requestError?.response?.data?.detail
          || 'Could not load your planner. Check your connection and try again.',
        );
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => { active = false; };
    // planPayload is intentionally not a dependency: reloads are driven by
    // refreshKey so the first response does not trigger a second request loop.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [range.start, range.end, refreshKey]);

  const shiftAnchor = (direction) => {
    const next = new Date(anchor);
    if (view === 'month') {
      next.setMonth(next.getMonth() + direction);
    } else {
      next.setDate(next.getDate() + direction * (view === 'week' ? 7 : 1));
    }
    setAnchor(next);
  };

  const generatePlan = async () => {
    if (generating) return;
    setGenerating(true);
    setWarnings([]);
    try {
      const examDates = form.exam_date
        ? [{ date: form.exam_date, subject: form.exam_subject || 'Exam' }]
        : [];
      const { data } = await plannerService.generatePlan({
        exam_dates: examDates,
        daily_study_time: Number(form.daily_study_time) || 60,
        start_date: form.start_date,
      });
      setWarnings(data?.warnings || []);
      toast.success('Study plan ready for review.');
      reload();
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not generate a study plan.');
    } finally {
      setGenerating(false);
    }
  };

  const approvePlan = async () => {
    if (!plan?.id || approving) return;
    setApproving(true);
    try {
      const { data } = await plannerService.approvePlan(plan.id);
      if (data.created) {
        toast.success(`${data.created} session${data.created === 1 ? '' : 's'} added to your calendar.`);
      }
      if (data.skipped) {
        toast.message(`${data.skipped} session${data.skipped === 1 ? ' was' : 's were'} already on the calendar.`);
      }
      setWarnings(data.warnings || []);
      reload();
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not approve the plan.');
    } finally {
      setApproving(false);
    }
  };

  const openCreate = (dateKey = toISODate(anchor)) => {
    setEditor({
      mode: 'create',
      id: null,
      subject: '',
      topic: '',
      title: '',
      notes: '',
      dateKey,
      time: '16:00',
      duration: 30,
      status: 'planned',
      updated_at: null,
    });
  };

  const openEdit = (session) => {
    setEditor({
      mode: 'edit',
      id: session.id,
      subject: session.subject || '',
      topic: session.topic || '',
      title: session.title || '',
      notes: session.notes || '',
      dateKey: sessionDateKey(session),
      time: timeInputValue(session.start_at),
      duration: session.duration_minutes || 30,
      status: session.status || 'planned',
      updated_at: session.updated_at,
    });
  };

  const saveSession = async (event) => {
    event.preventDefault();
    if (!editor) return;
    const start = combineDateAndTime(editor.dateKey, editor.time);
    if (!start) {
      toast.error('Choose a valid date and time.');
      return;
    }
    if (!editor.subject.trim() && !editor.topic.trim()) {
      toast.error('Enter a subject or a topic.');
      return;
    }
    setBusy(true);
    try {
      if (editor.mode === 'create') {
        await plannerService.createSession({
          subject: editor.subject.trim() || editor.topic.trim(),
          topic: editor.topic.trim(),
          title: editor.title.trim() || undefined,
          notes: editor.notes.trim() || undefined,
          start_at: start.toISOString(),
          duration_minutes: Number(editor.duration) || 30,
        });
        toast.success('Study session added.');
      } else {
        await plannerService.updateSession(editor.id, {
          subject: editor.subject.trim(),
          topic: editor.topic.trim(),
          title: editor.title.trim(),
          notes: editor.notes.trim(),
          start_at: start.toISOString(),
          duration_minutes: Number(editor.duration) || 30,
          expected_updated_at: editor.updated_at,
        });
        toast.success('Study session updated.');
      }
      setEditor(null);
      reload();
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not save the session.');
    } finally {
      setBusy(false);
    }
  };

  const completeSession = async () => {
    if (!editor?.id) return;
    setBusy(true);
    try {
      await plannerService.completeSession(editor.id);
      toast.success('Session marked as completed.');
      setEditor(null);
      reload();
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not complete the session.');
    } finally {
      setBusy(false);
    }
  };

  const deleteSession = async () => {
    if (!editor?.id) return;
    if (!window.confirm('Delete this study session?')) return;
    setBusy(true);
    try {
      await plannerService.deleteSession(editor.id);
      toast.success('Study session deleted.');
      setEditor(null);
      reload();
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not delete the session.');
    } finally {
      setBusy(false);
    }
  };

  const previewReschedule = async () => {
    setBusy(true);
    try {
      const { data } = await plannerService.previewReschedule({
        from_date: toISODate(new Date()),
        daily_minutes: Number(planData?.daily_study_time) || 60,
      });
      if (!data?.changes?.length) {
        toast.message('Nothing needs to move right now.');
        return;
      }
      setReschedule(data);
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not build a reschedule plan.');
    } finally {
      setBusy(false);
    }
  };

  const applyReschedule = async () => {
    if (!reschedule?.changes?.length) return;
    setBusy(true);
    try {
      const { data } = await plannerService.applyReschedule(
        reschedule.changes.map((change) => ({
          id: change.id,
          start_at: change.start_at,
          end_at: change.end_at,
          expected_updated_at: change.expected_updated_at,
        })),
      );
      toast.success(`${data.applied} session${data.applied === 1 ? '' : 's'} rescheduled.`);
      setReschedule(null);
      reload();
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not apply the changes.');
    } finally {
      setBusy(false);
    }
  };

  const renderSessionChip = (session, compact = false) => {
    const status = session.display_status || session.status;
    return (
      <button
        key={session.id}
        type="button"
        onClick={() => openEdit(session)}
        className={`block w-full rounded-lg border px-2 py-1 text-left transition-transform hover:-translate-y-0.5 ${compact ? 'text-[10px]' : 'text-xs'}`}
        style={statusColors(status)}
        title={`${statusLabel(status)} · ${session.topic || session.subject}`}
        data-testid={`planner-session-${session.id}`}
      >
        <span className="block font-bold">{formatTime(session.start_at)}</span>
        <span className="block truncate font-semibold">{session.topic || session.subject}</span>
      </button>
    );
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center" style={{ background: 'var(--bg-main)' }}>
        <div className="text-center">
          <div className="spinner mx-auto" />
          <p className="mt-4 font-semibold text-[color:var(--text-main)]">Loading your planner...</p>
        </div>
      </div>
    );
  }

  if (error && !planPayload) {
    return (
      <div className="min-h-screen px-4 py-12" style={{ background: 'var(--bg-main)' }}>
        <div className="card mx-auto max-w-xl text-center" data-testid="planner-error-state">
          <AlertTriangle className="mx-auto mb-4 h-12 w-12 text-[color:var(--text-main)]" strokeWidth={2.5} />
          <h1 className="mb-2 text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
            Planner unavailable
          </h1>
          <p className="mb-6 text-[color:var(--text-main)]">{error}</p>
          <button type="button" className="btn-primary" onClick={reload} data-testid="planner-retry-btn">
            <RefreshCw className="mr-2 inline h-4 w-4" /> Try again
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="mx-auto max-w-7xl px-4 py-8">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.25em] text-[color:var(--text-muted)]">Study planner</p>
            <h1 className="text-5xl font-bold tracking-tight text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
              Plan your week
            </h1>
            <p className="mt-1 text-lg text-[color:var(--text-main)]">
              Turn a study plan into a calendar you can edit, move and complete.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button type="button" className="btn-secondary py-2 text-sm" onClick={() => openCreate()} data-testid="planner-add-session-btn">
              <Plus className="mr-1 inline h-4 w-4" /> Add session
            </button>
            <button type="button" className="btn-secondary py-2 text-sm" onClick={previewReschedule} disabled={busy} data-testid="planner-reschedule-btn">
              <Wand2 className="mr-1 inline h-4 w-4" /> Reschedule missed
            </button>
          </div>
        </div>

        {error && (
          <div className="mb-6 rounded-xl border border-[color:var(--border-main)] bg-[var(--muted-bg)] p-4 text-sm font-semibold text-[color:var(--text-main)]" role="alert">
            {error}
          </div>
        )}

        <div className="mb-6 grid grid-cols-2 gap-4 md:grid-cols-4">
          <div className="card">
            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">Planned</p>
            <p className="mt-2 text-3xl font-bold text-[color:var(--text-main)]">{counts.planned || 0}</p>
          </div>
          <div className="card">
            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">Completed</p>
            <p className="mt-2 text-3xl font-bold text-[color:var(--text-main)]">{counts.completed || 0}</p>
          </div>
          <div className="card">
            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">Missed</p>
            <p className="mt-2 text-3xl font-bold text-[color:var(--text-main)]">{counts.missed || 0}</p>
          </div>
          <div className="card">
            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">This window</p>
            <p className="mt-2 text-3xl font-bold text-[color:var(--text-main)]">{totalPlannedMinutes(sessions)}m</p>
          </div>
        </div>

        <div className="mb-6 card" data-testid="planner-generate-card">
          <div className="mb-4 flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-[color:var(--text-main)]" strokeWidth={2.5} />
            <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
              {plan ? 'Generate another plan' : 'Generate a study plan'}
            </h2>
          </div>

          <div className="grid gap-4 md:grid-cols-4">
            <label className="block text-sm font-bold text-[color:var(--text-main)]">
              Start date (Monday)
              <input
                type="date"
                className="input-field mt-1"
                value={form.start_date}
                onChange={(event) => setForm({ ...form, start_date: event.target.value })}
                data-testid="planner-start-date-input"
              />
            </label>
            <label className="block text-sm font-bold text-[color:var(--text-main)]">
              Minutes per day
              <input
                type="number"
                min="15"
                max="720"
                className="input-field mt-1"
                value={form.daily_study_time}
                onChange={(event) => setForm({ ...form, daily_study_time: event.target.value })}
                data-testid="planner-daily-minutes-input"
              />
            </label>
            <label className="block text-sm font-bold text-[color:var(--text-main)]">
              Exam date (optional)
              <input
                type="date"
                className="input-field mt-1"
                value={form.exam_date}
                onChange={(event) => setForm({ ...form, exam_date: event.target.value })}
                data-testid="planner-exam-date-input"
              />
            </label>
            <label className="block text-sm font-bold text-[color:var(--text-main)]">
              Exam subject
              <input
                type="text"
                className="input-field mt-1"
                placeholder="Mathematics"
                value={form.exam_subject}
                onChange={(event) => setForm({ ...form, exam_subject: event.target.value })}
                data-testid="planner-exam-subject-input"
              />
            </label>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button type="button" className="btn-primary" onClick={generatePlan} disabled={generating} data-testid="planner-generate-btn">
              {generating ? <Loader2 className="mr-1 inline h-4 w-4 animate-spin" /> : <Sparkles className="mr-1 inline h-4 w-4" />}
              {generating ? 'Building your plan...' : 'Generate plan'}
            </button>
            <p className="text-sm text-[color:var(--text-muted)]">
              The plan stays a draft until you approve it. Nothing is added to the calendar before that.
            </p>
          </div>

          {warnings.length > 0 && (
            <ul className="mt-4 space-y-1 rounded-xl border border-[color:var(--border-main)] bg-[var(--muted-bg)] p-3 text-sm text-[color:var(--text-main)]" data-testid="planner-warnings">
              {warnings.map((warning, index) => (
                <li key={`warning-${index}`}>• {warning}</li>
              ))}
            </ul>
          )}
        </div>

        {planData?.weeks?.length > 0 && (
          <div className="mb-6 card" data-testid="planner-plan-preview">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--text-muted)]">
                  {planData.status === 'approved' ? 'Approved plan' : 'Draft plan'}
                </p>
                <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                  Week of {planData.start_date || 'your draft'}
                </h2>
              </div>
              {isDraft && (
                <button type="button" className="btn-primary" onClick={approvePlan} disabled={approving} data-testid="planner-approve-btn">
                  {approving ? <Loader2 className="mr-1 inline h-4 w-4 animate-spin" /> : <CheckCircle2 className="mr-1 inline h-4 w-4" />}
                  {approving ? 'Adding to calendar...' : 'Approve and add to calendar'}
                </button>
              )}
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              {planData.weeks.map((week) => (
                <div key={`week-${week.week_number}`} className="rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] p-4">
                  <p className="mb-3 text-sm font-bold uppercase tracking-[0.12em] text-[color:var(--text-main)]">
                    Week {week.week_number}
                  </p>
                  <div className="space-y-3">
                    {week.days.map((day) => (
                      <div key={`${week.week_number}-${day.day}`}>
                        <p className="text-xs font-bold uppercase tracking-[0.1em] text-[color:var(--text-muted)]">{day.day}</p>
                        <ul className="mt-1 space-y-1">
                          {day.tasks.map((task, index) => (
                            <li key={`${day.day}-${index}`} className="flex flex-wrap items-center gap-2 text-sm text-[color:var(--text-main)]">
                              <Clock className="h-3 w-3" />
                              <span className="font-semibold">{task.duration_minutes}m</span>
                              <span>{task.subject}: {task.topic}</span>
                              {task.start_time && <span className="text-xs text-[color:var(--text-muted)]">{task.start_time}</span>}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="card" data-testid="planner-calendar">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => shiftAnchor(-1)} className="rounded-lg border border-[color:var(--border-main)] bg-[var(--bg-surface)] p-2" aria-label="Previous period">
                <ChevronLeft className="h-4 w-4" />
              </button>
              <button type="button" onClick={() => setAnchor(new Date())} className="rounded-lg border border-[color:var(--border-main)] bg-[var(--bg-surface)] px-3 py-1 text-sm font-bold">
                Today
              </button>
              <button type="button" onClick={() => shiftAnchor(1)} className="rounded-lg border border-[color:var(--border-main)] bg-[var(--bg-surface)] p-2" aria-label="Next period">
                <ChevronRight className="h-4 w-4" />
              </button>
              <h2 className="ml-2 text-xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                {viewTitle(view, anchor)}
              </h2>
            </div>

            <div className="flex rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-surface)] p-1" role="tablist" aria-label="Calendar view">
              {['day', 'week', 'month'].map((option) => (
                <button
                  key={option}
                  type="button"
                  role="tab"
                  aria-selected={view === option}
                  onClick={() => setView(option)}
                  className={`rounded-lg px-3 py-1 text-sm font-bold capitalize ${view === option ? 'bg-[var(--accent-soft)]' : 'bg-transparent'}`}
                  data-testid={`planner-view-${option}`}
                >
                  {option}
                </button>
              ))}
            </div>
          </div>

          {view === 'week' && (
            <div className="grid gap-3 md:grid-cols-7">
              {weekDays(anchor).map((day, index) => {
                const key = toISODate(day);
                const daySessions = grouped[key] || [];
                const isToday = key === toISODate(new Date());
                return (
                  <div key={key} className={`min-h-[140px] rounded-xl border border-[color:var(--border-main)] p-2 ${isToday ? 'bg-[var(--muted-bg)]' : 'bg-[var(--bg-subtle)]'}`}>
                    <button type="button" onClick={() => { setAnchor(day); setView('day'); }} className="mb-2 flex w-full items-baseline justify-between text-left">
                      <span className="text-[10px] font-bold uppercase tracking-[0.1em] text-[color:var(--text-muted)]">{DAY_LABELS[index]}</span>
                      <span className="text-lg font-bold text-[color:var(--text-main)]">{day.getDate()}</span>
                    </button>
                    <div className="space-y-1">
                      {daySessions.map((session) => renderSessionChip(session, true))}
                      {daySessions.length === 0 && <p className="text-[10px] text-[color:var(--text-muted)]">No sessions</p>}
                    </div>
                    <button type="button" onClick={() => openCreate(key)} className="mt-2 w-full rounded-lg border border-dashed border-[color:var(--border-main)] py-1 text-[10px] font-bold text-[color:var(--text-muted)]">
                      + Add
                    </button>
                  </div>
                );
              })}
            </div>
          )}

          {view === 'month' && (
            <div>
              <div className="mb-2 grid grid-cols-7 gap-2">
                {DAY_LABELS.map((label) => (
                  <p key={label} className="text-center text-[10px] font-bold uppercase tracking-[0.1em] text-[color:var(--text-muted)]">{label}</p>
                ))}
              </div>
              <div className="overflow-x-auto">
              <div className="grid min-w-[560px] grid-cols-7 gap-2">
                {monthMatrix(anchor).map((day) => {
                  const key = toISODate(day);
                  const daySessions = grouped[key] || [];
                  const outside = day.getMonth() !== anchor.getMonth();
                  return (
                    <div key={key} className={`min-h-[92px] rounded-lg border border-[color:var(--border-main)] p-1.5 ${outside ? 'opacity-45' : ''} ${key === toISODate(new Date()) ? 'bg-[var(--muted-bg)]' : 'bg-[var(--bg-subtle)]'}`}>
                      <button type="button" onClick={() => { setAnchor(day); setView('day'); }} className="mb-1 text-xs font-bold text-[color:var(--text-main)]">
                        {day.getDate()}
                      </button>
                      <div className="space-y-0.5">
                        {daySessions.slice(0, 2).map((session) => renderSessionChip(session, true))}
                        {daySessions.length > 2 && (
                          <p className="text-[10px] font-bold text-[color:var(--text-muted)]">+{daySessions.length - 2} more</p>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
              </div>
            </div>
          )}

          {view === 'day' && (
            <div>
              {(grouped[toISODate(anchor)] || []).length === 0 ? (
                <div className="rounded-xl border border-dashed border-[color:var(--border-main)] bg-[var(--bg-subtle)] py-12 text-center">
                  <CalendarDays className="mx-auto mb-3 h-10 w-10 text-[color:var(--text-muted)]" />
                  <p className="font-semibold text-[color:var(--text-main)]">No study sessions on this day.</p>
                  <button type="button" className="btn-secondary mt-4 py-2 text-sm" onClick={() => openCreate(toISODate(anchor))}>
                    <Plus className="mr-1 inline h-4 w-4" /> Add a session
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  {(grouped[toISODate(anchor)] || []).map((session) => (
                    <button
                      key={session.id}
                      type="button"
                      onClick={() => openEdit(session)}
                      className="flex w-full flex-wrap items-center justify-between gap-3 rounded-xl border border-[color:var(--border-main)] p-4 text-left"
                      style={statusColors(session.display_status || session.status)}
                    >
                      <div>
                        <p className="font-bold text-[color:var(--text-main)]">{session.topic || session.subject}</p>
                        <p className="text-sm text-[color:var(--text-muted)]">
                          {formatTime(session.start_at)} – {formatTime(session.end_at)} · {session.duration_minutes} min
                        </p>
                      </div>
                      <span className="badge">{statusLabel(session.display_status || session.status)}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {editor && (
        <div className="fixed inset-0 z-[80] flex items-end justify-center bg-black/50 p-0 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-labelledby="planner-editor-title">
          <form onSubmit={saveSession} className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-t-2xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] p-6 sm:rounded-2xl" data-testid="planner-session-editor">
            <div className="mb-4 flex items-start justify-between gap-3">
              <h2 id="planner-editor-title" className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                {editor.mode === 'create' ? 'Add study session' : 'Edit study session'}
              </h2>
              <button type="button" onClick={() => setEditor(null)} className="rounded-lg border border-[color:var(--border-main)] bg-[var(--bg-surface)] p-1.5" aria-label="Close">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="space-y-4">
              <label className="block text-sm font-bold text-[color:var(--text-main)]">
                Subject
                <input type="text" className="input-field mt-1" value={editor.subject} onChange={(event) => setEditor({ ...editor, subject: event.target.value })} data-testid="planner-session-subject" />
              </label>
              <label className="block text-sm font-bold text-[color:var(--text-main)]">
                Topic
                <input type="text" className="input-field mt-1" value={editor.topic} onChange={(event) => setEditor({ ...editor, topic: event.target.value })} data-testid="planner-session-topic" />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label className="block text-sm font-bold text-[color:var(--text-main)]">
                  Date
                  <input type="date" className="input-field mt-1" value={editor.dateKey} onChange={(event) => setEditor({ ...editor, dateKey: event.target.value })} required />
                </label>
                <label className="block text-sm font-bold text-[color:var(--text-main)]">
                  Start time
                  <input type="time" className="input-field mt-1" value={editor.time} onChange={(event) => setEditor({ ...editor, time: event.target.value })} required />
                </label>
              </div>
              <label className="block text-sm font-bold text-[color:var(--text-main)]">
                Duration (minutes)
                <input type="number" min="5" max="480" className="input-field mt-1" value={editor.duration} onChange={(event) => setEditor({ ...editor, duration: event.target.value })} required />
              </label>
              <label className="block text-sm font-bold text-[color:var(--text-main)]">
                Notes
                <textarea className="input-field mt-1" rows="2" value={editor.notes} onChange={(event) => setEditor({ ...editor, notes: event.target.value })} />
              </label>
            </div>

            <div className="mt-6 flex flex-wrap gap-3">
              <button type="submit" className="btn-primary" disabled={busy} data-testid="planner-session-save">
                {busy ? <Loader2 className="mr-1 inline h-4 w-4 animate-spin" /> : null}
                Save session
              </button>
              {editor.mode === 'edit' && editor.status !== 'completed' && (
                <button type="button" className="btn-secondary" onClick={completeSession} disabled={busy} data-testid="planner-session-complete">
                  <CheckCircle2 className="mr-1 inline h-4 w-4" /> Mark complete
                </button>
              )}
              {editor.mode === 'edit' && (
                <button type="button" className="ml-auto rounded-xl border border-[color:var(--border-main)] bg-[var(--muted-bg)] px-4 py-2 font-bold text-[color:var(--text-main)]" onClick={deleteSession} disabled={busy} data-testid="planner-session-delete">
                  <Trash2 className="mr-1 inline h-4 w-4" /> Delete
                </button>
              )}
            </div>
          </form>
        </div>
      )}

      {reschedule && (
        <div className="fixed inset-0 z-[80] flex items-end justify-center bg-black/50 p-0 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-labelledby="planner-reschedule-title">
          <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-t-2xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] p-6 sm:rounded-2xl" data-testid="planner-reschedule-dialog">
            <div className="mb-3 flex items-start justify-between gap-3">
              <div>
                <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--text-muted)]">Review before applying</p>
                <h2 id="planner-reschedule-title" className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                  Proposed changes
                </h2>
              </div>
              <button type="button" onClick={() => setReschedule(null)} className="rounded-lg border border-[color:var(--border-main)] bg-[var(--bg-surface)] p-1.5" aria-label="Close">
                <X className="h-4 w-4" />
              </button>
            </div>

            <p className="mb-4 text-sm text-[color:var(--text-main)]">
              Completed sessions stay where they are. {reschedule.unchanged || 0} session(s) already fit and will not move.
            </p>

            {reschedule.warnings?.length > 0 && (
              <ul className="mb-4 space-y-1 rounded-xl border border-[color:var(--border-main)] bg-[var(--muted-bg)] p-3 text-sm text-[color:var(--text-main)]">
                {reschedule.warnings.map((warning, index) => <li key={`reschedule-warning-${index}`}>• {warning}</li>)}
              </ul>
            )}

            <div className="max-h-64 space-y-2 overflow-y-auto">
              {reschedule.changes.map((change) => {
                return (
                  <div key={change.id} className="rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-surface)] p-3 text-sm">
                    <p className="font-bold text-[color:var(--text-main)]">{change.topic || change.subject || change.title || 'Study session'}</p>
                    <p className="text-[color:var(--text-muted)]">
                      {formatTime(change.previous_start_at)} → {formatTime(change.start_at)}
                      {' · '}
                      {new Date(change.start_at).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })}
                    </p>
                  </div>
                );
              })}
            </div>

            <div className="mt-6 flex flex-wrap gap-3">
              <button type="button" className="btn-primary" onClick={applyReschedule} disabled={busy} data-testid="planner-reschedule-apply">
                {busy ? <Loader2 className="mr-1 inline h-4 w-4 animate-spin" /> : <CheckCircle2 className="mr-1 inline h-4 w-4" />}
                Apply changes
              </button>
              <button type="button" className="btn-secondary" onClick={() => setReschedule(null)} disabled={busy}>
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Planner;
