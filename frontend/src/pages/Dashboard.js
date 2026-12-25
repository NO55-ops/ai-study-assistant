import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { dashboardService, progressService } from '../services/api';
import { Link } from 'react-router-dom';
import { FileText, BookOpen, Brain, Award, TrendingUp, Calendar, Flame, NotebookPen, Target, CheckCircle2, Sparkles, ArrowRight, Upload } from 'lucide-react';
import { toast } from 'sonner';
import { PROGRESS } from '../constants/testIds';

const formatMinutes = (value) => {
  const minutes = Math.max(0, Math.round(Number(value) || 0));
  const hours = Math.floor(minutes / 60);
  const remainder = minutes % 60;
  if (!hours) return `${minutes}m`;
  return remainder ? `${hours}h ${remainder}m` : `${hours}h`;
};

const Dashboard = () => {
  const { user } = useAuth();
  const [dashboardData, setDashboardData] = useState(null);
  const [studySummary, setStudySummary] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchDashboard = async () => {
      try {
        const [dashboardResp, summaryResp, analyticsResp] = await Promise.all([
          dashboardService.get(),
          progressService.getSummary(),
          dashboardService.getAnalytics(),
        ]);
        setDashboardData(dashboardResp.data);
        setStudySummary(summaryResp.data);
        setAnalytics(analyticsResp.data);
      } catch (e) {
        toast.error('Failed to load dashboard');
      } finally {
        setLoading(false);
      }
    };
    fetchDashboard();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen" style={{ background: 'var(--bg-main)' }}>
        <div className="text-center">
          <div className="spinner mx-auto" />
          <p className="mt-4 type-meta">Loading your dashboard...</p>
        </div>
      </div>
    );
  }

  const stats = dashboardData?.stats || {};
  const summary = studySummary || dashboardData?.study_summary || {};
  const analyticsSummary = analytics || {};
  const dailyGoal = summary.daily_goal || analyticsSummary.daily_goal || { goal_minutes: 60, minutes_completed: 0, minutes_remaining: 60, progress_percent: 0, goal_reached: false };
  const weeklyActivity = summary.weekly_activity || analyticsSummary.weekly_activity || [];
  const weeklySummary = summary.weekly_summary || {};
  const weeklyGoalPercent = Math.min(100, Math.max(0, Math.round(Number(weeklySummary.goal_percent) || 0)));
  const quizPerformance = stats.quiz_performance || {};
  const weakTopics = quizPerformance.weak_topics || [];
  const recentActivity = summary.recent_activity || [];
  const mockExamHistory = analyticsSummary.mock_exam_history || [];
  const flashcardMastery = analyticsSummary.flashcard_mastery || { total_cards: 0, average_mastery: 0, cards_reviewed: 0 };
  const performanceOverTime = analyticsSummary.quiz_performance_over_time || [];
  const recommendations = analyticsSummary.recommendations || [];
  const insightList = analyticsSummary.insights || [];

  const activityCalendar = Array.from({ length: 35 }, (_, index) => {
    const date = new Date();
    date.setDate(date.getDate() - (34 - index));
    const iso = date.toISOString().slice(0, 10);
    const minuteTotal = summary.calendar?.[iso] || 0;
    return {
      date: iso,
      minutes: minuteTotal,
      active: minuteTotal > 0,
      label: date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' }),
    };
  });

  const sortedRecentActivity = recentActivity.slice(0, 5);

  return (
    <div className="dashboard-page">
      <div className="dashboard-container">
        <header className="dashboard-hero">
          <div>
            <p className="type-eyebrow">Overview</p>
            <h1 className="dashboard-hero-title">Welcome back, {user?.name || 'Student'}.</h1>
            <p className="dashboard-hero-text">Pick up where you left off. One focused session is enough to keep the momentum going.</p>
          </div>
          <div className="dashboard-hero-actions">
            <Link to="/revision" className="btn-primary">
              <Sparkles className="w-4 h-4" aria-hidden="true" />
              Continue revising
            </Link>
            <Link to="/upload" className="btn-secondary">
              <Upload className="w-4 h-4" aria-hidden="true" />
              Upload material
            </Link>
          </div>
        </header>

        <div className="stat-strip">
          <div className="stat-cell animate-fade-up stagger-1" data-testid="streak-card">
            <div className="stat-cell-head">
              <span className="metric-label">Study streak</span>
              <span className="badge">Days</span>
            </div>
            <p className="metric-value text-[color:var(--text-main)]">{stats.current_streak || 0}</p>
            <p className="metric-note">Longest: {stats.longest_streak || 0} days</p>
          </div>

          <div className="stat-cell animate-fade-up stagger-2" data-testid="documents-card">
            <div className="stat-cell-head">
              <span className="metric-label">Documents</span>
              <span className="badge">Library</span>
            </div>
            <p className="metric-value text-[color:var(--text-main)]">{stats.documents_uploaded || 0}</p>
            <p className="metric-note">Documents uploaded</p>
          </div>

          <div className="stat-cell animate-fade-up stagger-3" data-testid="quizzes-card">
            <div className="stat-cell-head">
              <span className="metric-label">Quiz accuracy</span>
              <span className="badge">Quiz</span>
            </div>
            <p className="metric-value text-[color:var(--text-main)]">{stats.quiz_accuracy_percent || 0}%</p>
            <p className="metric-note">{stats.quizzes_taken || 0} quizzes completed</p>
          </div>

          <div className="stat-cell animate-fade-up stagger-4" data-testid="study-time-card">
            <div className="stat-cell-head">
              <span className="metric-label">Study time</span>
              <span className="badge">Total</span>
            </div>
            <p className="metric-value text-[color:var(--text-main)]">{Math.round((stats.total_study_minutes || 0) / 60)}h</p>
            <p className="metric-note">Total study time</p>
          </div>
        </div>

        <div className="dashboard-grid">
          <section className="card animate-fade-up stagger-5" data-testid="streak-dashboard-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Study streak</p>
                <h2>Progress tracker</h2>
              </div>
              <span className="panel-icon"><Flame className="w-5 h-5" aria-hidden="true" /></span>
            </div>

            <div className="grid grid-cols-2 gap-3 mb-5">
              <div className="subpanel p-3">
                <p className="metric-label">Current</p>
                <p className="text-2xl font-bold mt-1">{summary.current_streak || 0}</p>
              </div>
              <div className="subpanel p-3">
                <p className="metric-label">Longest</p>
                <p className="text-2xl font-bold mt-1">{summary.longest_streak || 0}</p>
              </div>
              <div className="subpanel p-3 col-span-2">
                <p className="metric-label">Active study days</p>
                <p className="text-2xl font-bold mt-1">{summary.total_active_days || 0}</p>
              </div>
            </div>

            <div className="space-y-2.5">
              {weeklyActivity.length > 0 ? weeklyActivity.map((day, index) => (
                <div key={`${day.date}-${index}`} className="progress-row">
                  <span className="w-10 text-xs font-semibold text-[color:var(--text-muted)]">{day.day}</span>
                  <div className="progress-track flex-1">
                    <div
                      className="progress-fill"
                      style={{ width: `${Math.min(100, (day.minutes / Math.max(1, dailyGoal.goal_minutes || 60)) * 100)}%` }}
                    />
                  </div>
                  <span className="w-9 text-right text-xs font-semibold">{day.minutes || 0}m</span>
                </div>
              )) : (
                <p className="type-meta">No study activity recorded yet this week.</p>
              )}
            </div>
          </section>

          <section className="card animate-fade-up stagger-6" data-testid="today-goal-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Daily goal</p>
                <h2>Today&apos;s progress</h2>
              </div>
              <span className="panel-icon"><Target className="w-5 h-5" aria-hidden="true" /></span>
            </div>

            <div className="space-y-4">
              <div className="flex justify-between items-end gap-3">
                <div>
                  <p className="metric-value">{dailyGoal.minutes_completed || 0}m</p>
                  <p className="metric-note">of {dailyGoal.goal_minutes || 60} minute goal</p>
                </div>
                <span className="badge badge-accent">
                  <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                  {dailyGoal.goal_reached ? 'Goal reached' : 'In progress'}
                </span>
              </div>

              <div className="progress-track">
                <div
                  className="progress-fill"
                  style={{ width: `${Math.min(100, dailyGoal.progress_percent || 0)}%` }}
                />
              </div>

              <div className="flex justify-between text-sm">
                <span className="text-[color:var(--text-muted)]">Remaining</span>
                <span className="font-semibold">{dailyGoal.minutes_remaining || 0} minutes</span>
              </div>
            </div>
          </section>

          <section className="card animate-fade-up stagger-7" data-testid={PROGRESS.quizPerformanceCard}>
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Quiz accuracy</p>
                <h2>Focus areas</h2>
              </div>
              <span className="panel-icon"><Brain className="w-5 h-5" aria-hidden="true" /></span>
            </div>

            <div className="flex items-end justify-between mb-3">
              <p className="metric-value" data-testid={PROGRESS.quizAccuracyValue}>
                {quizPerformance.accuracy_percent || 0}%
              </p>
              <p className="type-meta">
                {quizPerformance.attempts || 0} {quizPerformance.attempts === 1 ? 'attempt' : 'attempts'}
              </p>
            </div>

            <div className="progress-track mb-5">
              <div
                className="progress-fill"
                style={{ width: `${Math.min(100, quizPerformance.accuracy_percent || 0)}%` }}
              />
            </div>

            <p className="metric-label mb-2">Weakest topics</p>
            {weakTopics.length > 0 ? (
              <div className="space-y-1" data-testid={PROGRESS.quizWeakTopics}>
                {weakTopics.slice(0, 3).map((topic) => (
                  <div
                    key={topic.topic}
                    className="flex items-center justify-between py-2 border-t border-[color:var(--border-main)] first:border-t-0"
                  >
                    <span className="text-sm font-medium truncate">{topic.topic}</span>
                    <span className="text-xs font-semibold">{topic.accuracy_percent}%</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="type-meta">
                {quizPerformance.attempts
                  ? 'No weak topics yet — keep practising.'
                  : 'Finish a quiz to see your focus areas.'}
              </p>
            )}

            <Link to="/revision" className="link-accent text-sm mt-4 inline-flex items-center gap-1.5" data-testid="revision-dashboard-link">
              Open your revision plan
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          </section>

          <section className="card animate-fade-up stagger-7" data-testid="recent-study-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Recent activity</p>
                <h2>Study log</h2>
              </div>
              <span className="panel-icon"><Calendar className="w-5 h-5" aria-hidden="true" /></span>
            </div>

            <div>
              {sortedRecentActivity.length > 0 ? sortedRecentActivity.map((entry, idx) => (
                <div key={`${entry.started_at || idx}-${idx}`} className="list-row">
                  <div>
                    <p className="font-semibold text-sm">{entry.session_type || 'Study session'}</p>
                    <p className="type-meta mt-0.5">
                      {new Date(entry.started_at).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })}
                    </p>
                  </div>
                  <span className="badge">{entry.duration_minutes || 0}m</span>
                </div>
              )) : (
                <p className="type-meta">No study sessions logged yet.</p>
              )}
            </div>
          </section>

          <section className="card animate-fade-up stagger-8" data-testid="performance-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Overall progress</p>
                <h2>Learning momentum</h2>
              </div>
              <span className="panel-icon"><TrendingUp className="w-5 h-5" aria-hidden="true" /></span>
            </div>
            <div className="mb-4">
              <div className="flex items-end justify-between mb-3">
                <span className="metric-value">{analyticsSummary.overall_progress ?? 0}%</span>
                <span className="type-meta">Based on real study data</span>
              </div>
              <div className="progress-track">
                <div className="progress-fill" style={{ width: `${Math.min(100, analyticsSummary.overall_progress ?? 0)}%` }} />
              </div>
            </div>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between"><span className="text-[color:var(--text-muted)]">Study time</span><span className="font-semibold">{summary.total_minutes ?? 0}m</span></div>
              <div className="flex justify-between"><span className="text-[color:var(--text-muted)]">Documents</span><span className="font-semibold">{stats.documents_uploaded ?? 0}</span></div>
              <div className="flex justify-between"><span className="text-[color:var(--text-muted)]">Flashcards</span><span className="font-semibold">{flashcardMastery.total_cards ?? 0}</span></div>
            </div>
          </section>

          <section className="card animate-fade-up stagger-9" data-testid="mock-exam-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Mock exam</p>
                <h2>Recent results</h2>
              </div>
              <span className="panel-icon"><Award className="w-5 h-5" aria-hidden="true" /></span>
            </div>
            {mockExamHistory.length > 0 ? (
              <div>
                {mockExamHistory.slice(0, 3).map((attempt, index) => (
                  <div key={attempt.exam_id || index} className="list-row">
                    <div>
                      <p className="text-sm font-semibold">{attempt.percentage ?? 0}%</p>
                      <p className="type-meta mt-0.5">
                        {attempt.created_at ? new Date(attempt.created_at).toLocaleDateString() : 'Recent attempt'}
                      </p>
                    </div>
                    <span className="badge">{attempt.total_marks ?? 0}/{attempt.max_marks ?? 0}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="type-meta">No mock exam results yet. Complete a timed exam to build this trend.</p>
            )}
          </section>

          <section className="card animate-fade-up stagger-10" data-testid="mastery-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Flashcards</p>
                <h2>Mastery</h2>
              </div>
              <span className="panel-icon"><BookOpen className="w-5 h-5" aria-hidden="true" /></span>
            </div>
            <div className="mb-4">
              <p className="metric-value">{flashcardMastery.average_mastery ?? 0}%</p>
              <p className="metric-note">Average deck mastery</p>
            </div>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${Math.min(100, flashcardMastery.average_mastery ?? 0)}%` }} />
            </div>
            <p className="type-meta mt-3">{flashcardMastery.cards_reviewed ?? 0} reviewed cards across {flashcardMastery.total_cards ?? 0} total cards.</p>
          </section>
        </div>

        <section className="card mt-5 animate-fade-up stagger-11" data-testid="calendar-card">
          <div className="dashboard-panel-head">
            <div>
              <p className="type-eyebrow">Calendar</p>
              <h2>Study activity over time</h2>
            </div>
            <span className="flex items-center gap-2 type-meta">
              <span className="inline-block w-3 h-3 rounded-[4px] bg-[var(--accent)] border border-[color:var(--accent-hover)]" /> Active day
            </span>
          </div>

          <div className="subpanel grid grid-cols-2 md:grid-cols-4 mb-6 overflow-hidden" data-testid={PROGRESS.weeklySummary}>
            <div className="p-3 md:p-4 border-b md:border-b-0 md:border-r border-[color:var(--border-main)]">
              <p className="metric-label">This week</p>
              <p className="text-2xl font-bold mt-1">{formatMinutes(weeklySummary.total_minutes)}</p>
            </div>
            <div className="p-3 md:p-4 border-b md:border-b-0 md:border-r border-[color:var(--border-main)]">
              <p className="metric-label">Active days</p>
              <p className="text-2xl font-bold mt-1">{weeklySummary.active_days || 0}/{weeklySummary.total_days || 7}</p>
            </div>
            <div className="p-3 md:p-4 border-b md:border-b-0 md:border-r border-[color:var(--border-main)]">
              <p className="metric-label">Avg / active day</p>
              <p className="text-2xl font-bold mt-1">{formatMinutes(weeklySummary.average_minutes_per_active_day)}</p>
            </div>
            <div className="p-3 md:p-4">
              <p className="metric-label">Daily goals met</p>
              <p className="text-2xl font-bold mt-1">{weeklySummary.goal_days_met || 0}/{weeklySummary.total_days || 7}</p>
            </div>
          </div>

          <div className="mb-6">
            <div className="flex items-center justify-between text-sm font-semibold mb-2">
              <span>Weekly goal progress</span>
              <span>
                {formatMinutes(weeklySummary.total_minutes)} of {formatMinutes(weeklySummary.weekly_goal_minutes)}
              </span>
            </div>
            <div className="progress-track" data-testid={PROGRESS.weeklyGoalBar}>
              <div className="progress-fill" style={{ width: `${weeklyGoalPercent}%` }} />
            </div>
            <p className="type-meta mt-2">
              {weeklySummary.goal_days_met || 0} of {weeklySummary.total_days || 7} daily goals met
              {weeklySummary.best_day
                ? ` · Best day ${weeklySummary.best_day.day} (${formatMinutes(weeklySummary.best_day.minutes)})`
                : ''}
            </p>
          </div>

          <div className="grid grid-cols-7 gap-2">
            {activityCalendar.map((day) => (
              <div key={day.date} className="text-center">
                <div
                  className={`calendar-cell ${day.active ? 'is-active' : ''}`}
                  title={`${day.date}: ${day.minutes} minutes`}
                >
                  {day.minutes > 0 ? `${day.minutes}m` : '•'}
                </div>
                <p className="text-[10px] mt-1.5 text-[color:var(--text-muted)]">{day.label.split(' ')[0]}</p>
              </div>
            ))}
          </div>
        </section>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mt-5">
          <section className="card animate-fade-up stagger-12" data-testid="performance-trend-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Performance</p>
                <h2>Quiz and mock exam trend</h2>
              </div>
            </div>
            {performanceOverTime.length > 0 ? (
              <div className="space-y-3">
                {performanceOverTime.slice(-5).map((point, index) => (
                  <div key={`${point.date || index}-${index}`} className="progress-row">
                    <span className="text-xs font-semibold text-[color:var(--text-muted)] w-16">{point.date ? new Date(point.date).toLocaleDateString([], { month: 'short', day: 'numeric' }) : 'Recent'}</span>
                    <div className="progress-track flex-1">
                      <div className="progress-fill" style={{ width: `${Math.min(100, point.percentage || 0)}%` }} />
                    </div>
                    <span className="w-12 text-right text-xs font-semibold">{point.percentage ?? 0}%</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="type-meta">No quiz or mock exam performance data has been recorded yet.</p>
            )}
          </section>

          <section className="card animate-fade-up stagger-13" data-testid="insights-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">AI guidance</p>
                <h2>Insights &amp; recommendations</h2>
              </div>
            </div>
            <ul className="space-y-3 text-sm">
              {(insightList.length > 0 ? insightList : ['Your progress is being tracked in real time as you study.']).map((insight, index) => (
                <li key={`${insight}-${index}`} className="flex gap-2.5">
                  <span className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--text-main)]" />
                  <span>{insight}</span>
                </li>
              ))}
              {(recommendations.length > 0) && recommendations.map((recommendation, index) => (
                <li key={`${recommendation}-${index}`} className="flex gap-2.5">
                  <span className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--accent)] ring-1 ring-[color:var(--accent-hover)]" />
                  <span>{recommendation}</span>
                </li>
              ))}
            </ul>
          </section>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mt-5">
          <section className="lg:col-span-2 card animate-fade-up stagger-9" data-testid="quick-actions-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Start something</p>
                <h2>Quick actions</h2>
              </div>
            </div>
            <div className="quick-grid">
              <Link to="/planner" className="quick-action" data-testid="planner-action-btn">
                <span className="quick-action-icon"><Calendar className="w-4 h-4" aria-hidden="true" /></span>
                <span><strong>Study Planner</strong><small>Build your schedule</small></span>
              </Link>
              <Link to="/upload" className="quick-action" data-testid="upload-action-btn">
                <span className="quick-action-icon"><FileText className="w-4 h-4" aria-hidden="true" /></span>
                <span><strong>Upload Material</strong><small>Add new study docs</small></span>
              </Link>
              <Link to="/notes" className="quick-action" data-testid="notes-action-btn">
                <span className="quick-action-icon"><NotebookPen className="w-4 h-4" aria-hidden="true" /></span>
                <span><strong>Take Notes</strong><small>Capture your thoughts</small></span>
              </Link>
              <Link to="/tutor" className="quick-action" data-testid="tutor-action-btn">
                <span className="quick-action-icon"><BookOpen className="w-4 h-4" aria-hidden="true" /></span>
                <span><strong>AI Tutor</strong><small>Get instant help</small></span>
              </Link>
              <Link to="/quiz" className="quick-action" data-testid="quiz-action-btn">
                <span className="quick-action-icon"><Brain className="w-4 h-4" aria-hidden="true" /></span>
                <span><strong>Take Quiz</strong><small>Test your knowledge</small></span>
              </Link>
              <Link to="/revision" className="quick-action" data-testid="revision-action-btn">
                <span className="quick-action-icon"><Sparkles className="w-4 h-4" aria-hidden="true" /></span>
                <span><strong>Revise</strong><small>Fix weak topics</small></span>
              </Link>
              <Link to="/flashcards" className="quick-action" data-testid="flashcards-action-btn">
                <span className="quick-action-icon"><Award className="w-4 h-4" aria-hidden="true" /></span>
                <span><strong>Flashcards</strong><small>Review concepts</small></span>
              </Link>
              <Link to="/documents" className="quick-action" data-testid="documents-action-btn">
                <span className="quick-action-icon"><FileText className="w-4 h-4" aria-hidden="true" /></span>
                <span><strong>My Library</strong><small>Browse documents</small></span>
              </Link>
            </div>
          </section>

          <section className="card animate-fade-up stagger-10" data-testid="recent-docs-card">
            <div className="dashboard-panel-head">
              <div>
                <p className="type-eyebrow">Library</p>
                <h2>Recent documents</h2>
              </div>
            </div>
            <div>
              {dashboardData?.recent_documents?.length > 0 ? (
                dashboardData.recent_documents.slice(0, 5).map((doc, idx) => (
                  <Link
                    key={doc.id}
                    to={`/documents/${doc.id}`}
                    className="list-row group"
                    data-testid={`recent-doc-${idx}`}
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-sm truncate group-hover:underline decoration-[color:var(--accent-hover)] decoration-2 underline-offset-4">{doc.original_filename}</p>
                      <p className="type-meta mt-0.5">
                        {new Date(doc.created_at).toLocaleDateString()}
                      </p>
                    </div>
                    <ArrowRight className="w-4 h-4 shrink-0 text-[color:var(--text-muted)]" aria-hidden="true" />
                  </Link>
                ))
              ) : (
                <div className="text-center py-6">
                  <FileText className="w-9 h-9 text-[color:var(--text-muted)] mx-auto mb-3" aria-hidden="true" />
                  <p className="type-meta">No documents yet</p>
                  <Link to="/upload" className="link-accent text-sm mt-2 inline-block">
                    Upload your first document
                  </Link>
                </div>
              )}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
