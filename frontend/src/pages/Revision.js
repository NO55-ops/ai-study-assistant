import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import {
  AlertTriangle, ArrowRight, BookOpen, Check, CheckCircle2, Flame, ListChecks,
  Loader2, Play, RefreshCw, Sparkles, Target, TrendingUp, X,
} from 'lucide-react';
import { revisionService, documentService } from '../services/api';
import StudyWorkspace from '../components/StudyWorkspace';
import { REVISION } from '../constants/testIds';

const CHOICE_TYPES = ['multiple_choice', 'true_false'];

const formatDate = (value) => {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
};

const priorityStyles = {
  high: { background: 'var(--accent)', color: 'var(--accent-ink)', label: 'HIGH PRIORITY' },
  medium: { background: 'var(--muted-bg)', color: 'var(--text-main)', label: 'NEEDS WORK' },
};

const accuracyTone = (value) => (value >= 70 ? 'var(--text-main)' : value >= 40 ? 'var(--text-muted)' : 'var(--danger)');
const accuracyFill = (value) => (value >= 70 ? 'var(--accent)' : value >= 40 ? 'var(--text-main)' : 'var(--danger)');

const PageShell = ({ children }) => (
  <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
    <div className="max-w-7xl mx-auto px-4 py-8">{children}</div>
  </div>
);

const Revision = () => {
  const [overview, setOverview] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [generatingPlan, setGeneratingPlan] = useState(false);
  const [startingTopic, setStartingTopic] = useState(null);
  const [session, setSession] = useState(null);
  const [question, setQuestion] = useState(null);
  const [answer, setAnswer] = useState('');
  const [feedback, setFeedback] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [sessionError, setSessionError] = useState(null);
  const sessionTopRef = useRef(null);
  const [searchParams] = useSearchParams();
  const autoStartRef = useRef(false);

  const loadOverview = useCallback(async ({ quiet = false } = {}) => {
    if (!quiet) setLoading(true);
    setError(null);
    try {
      const { data } = await revisionService.getOverview();
      setOverview(data);
    } catch (e) {
      setError(e?.response?.data?.detail || 'Could not load your revision dashboard.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
    documentService.list()
      .then(({ data }) => setDocuments(Array.isArray(data) ? data : []))
      .catch(() => setDocuments([]));
  }, [loadOverview]);

  const activeSessionId = session?.id || null;

  useEffect(() => {
    if (activeSessionId && sessionTopRef.current) {
      sessionTopRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, [activeSessionId]);

  const openSession = useCallback((payload) => {
    setSession(payload);
    setQuestion(payload?.current_question || null);
    setAnswer('');
    setFeedback(null);
    setSessionError(null);
  }, []);

  const startSession = async (topic, documentId = null) => {
    if (startingTopic) return;
    setStartingTopic(topic);
    setSessionError(null);
    try {
      const { data } = await revisionService.startSession({
        topic,
        document_id: documentId,
        difficulty: 'medium',
      });
      openSession(data);
      toast.success(`Revision session started: ${topic}`);
    } catch (e) {
      const detail = e?.response?.data?.detail || 'Could not start the revision session.';
      setSessionError(detail);
      toast.error(detail);
    } finally {
      setStartingTopic(null);
    }
  };

  // A "Start revision" link from a document or concept map carries the
  // document id and topic. Start exactly once so a refresh cannot open a
  // second AI session by accident.
  useEffect(() => {
    if (autoStartRef.current) return;
    const documentId = searchParams.get('doc');
    const topic = (searchParams.get('topic') || '').trim();
    if (!documentId || !topic) return;
    if (!documents.some((doc) => String(doc.id) === String(documentId))) return;
    autoStartRef.current = true;
    startSession(topic, documentId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [documents, searchParams]);

  const resumeSession = async (sessionId) => {
    setSessionError(null);
    try {
      const { data } = await revisionService.getSession(sessionId);
      openSession(data);
    } catch (e) {
      const detail = e?.response?.data?.detail || 'Could not open that revision session.';
      setSessionError(detail);
      toast.error(detail);
    }
  };

  const submitAnswer = async () => {
    if (!session || !question || submitting) return;
    if (!answer.trim()) {
      toast.error('Choose or type an answer first.');
      return;
    }
    setSubmitting(true);
    setSessionError(null);
    try {
      const { data } = await revisionService.answer(session.id, answer);
      setSession(data.session);
      setFeedback({
        isCorrect: data.is_correct,
        correctAnswer: data.correct_answer,
        explanation: data.explanation,
        adaptation: data.last_adaptation,
      });
      setQuestion(data.next_question || null);
      setAnswer('');
      if (data.completed) {
        toast.success(`Session complete — ${data.session.score.correct} of ${data.session.score.answered} correct.`);
        loadOverview({ quiet: true });
      }
    } catch (e) {
      const detail = e?.response?.data?.detail || 'Could not submit that answer.';
      setSessionError(detail);
      toast.error(detail);
    } finally {
      setSubmitting(false);
    }
  };

  const finishSession = async () => {
    if (!session || finishing) return;
    setFinishing(true);
    try {
      const { data } = await revisionService.complete(session.id);
      setSession(data);
      setQuestion(null);
      setFeedback(null);
      loadOverview({ quiet: true });
      toast.success('Revision session saved.');
    } catch (e) {
      toast.error(e?.response?.data?.detail || 'Could not finish this session.');
    } finally {
      setFinishing(false);
    }
  };

  const generatePlan = async () => {
    if (generatingPlan) return;
    setGeneratingPlan(true);
    try {
      const { data } = await revisionService.generateRecommendations();
      setOverview((current) => ({ ...(current || {}), ...data }));
      if (data.ai_error) {
        toast.message(data.ai_error);
      } else if (data.recommendations?.length) {
        toast.success('AI revision plan ready.');
      }
    } catch (e) {
      toast.error(e?.response?.data?.detail || 'Could not generate an AI revision plan.');
    } finally {
      setGeneratingPlan(false);
    }
  };

  const documentsById = useMemo(
    () => new Map((documents || []).map((doc) => [String(doc.id), doc])),
    [documents],
  );

  const sessionDocument = session?.document?.id ? documentsById.get(String(session.document.id)) : null;

  if (loading) {
    return (
      <PageShell>
        <div className="flex items-center justify-center min-h-[60vh]" data-testid={REVISION.loadingState}>
          <div className="text-center">
            <div className="spinner mx-auto" />
            <p className="mt-4 font-semibold text-[color:var(--text-main)]">Building your revision plan...</p>
          </div>
        </div>
      </PageShell>
    );
  }

  if (error) {
    return (
      <PageShell>
        <div className="card max-w-xl mx-auto mt-16 text-center" data-testid={REVISION.errorState}>
          <AlertTriangle className="w-12 h-12 text-[color:var(--text-main)] mx-auto mb-4" strokeWidth={2.5} />
          <h1 className="text-2xl font-bold text-[color:var(--text-main)] mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>
            Revision dashboard unavailable
          </h1>
          <p className="text-[color:var(--text-main)] mb-6">{error}</p>
          <button type="button" onClick={() => loadOverview()} className="btn-primary" data-testid={REVISION.refreshButton}>
            <RefreshCw className="w-4 h-4" /> Try again
          </button>
        </div>
      </PageShell>
    );
  }

  const recommendations = overview?.recommendations || [];
  const weakTopics = overview?.weak_topics || [];
  const recentQuizzes = overview?.recent_quizzes || [];
  const progress = overview?.progress || { series: [], accuracy_trend: {} };
  const series = progress.series || [];
  const maxSeriesValue = Math.max(1, ...series.map((day) => Math.max(day.questions || 0, day.study_minutes || 0)));
  const completedSessions = overview?.completed_sessions || [];
  const activeSessions = overview?.active_sessions || [];
  const performance = overview?.quiz_performance || {};
  const sessionsCompletedCount = (overview?.completed_sessions || []).length;

  const renderQuestionInput = () => {
    if (!question) return null;
    if (CHOICE_TYPES.includes(question.type) && question.options?.length) {
      return (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {question.options.map((option, index) => {
            const selected = answer === option;
            return (
              <button
                key={`${question.id}-option-${index}`}
                type="button"
                onClick={() => setAnswer(option)}
                disabled={submitting}
                className={`text-left p-4 rounded-xl border border-[color:var(--border-main)] font-semibold transition-all ${
                  selected ? 'bg-[var(--accent)] text-[color:var(--accent-ink)]' : 'bg-[var(--bg-surface)] hover:-translate-y-0.5 hover:neo-shadow'
                }`}
                data-testid={`${REVISION.answerInput}-option-${index}`}
              >
                {option}
              </button>
            );
          })}
        </div>
      );
    }
    return (
      <input
        type="text"
        value={answer}
        onChange={(event) => setAnswer(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter') submitAnswer();
        }}
        placeholder={question.type === 'fill_in_blank' ? 'Type the missing word or phrase' : 'Type your answer'}
        className="input-field"
        disabled={submitting}
        data-testid={REVISION.answerInput}
      />
    );
  };

  const renderSession = () => {
    const answeredRows = session.asked || [];
    const total = session.question_count || 0;
    const isComplete = session.status === 'completed';
    const brief = session.brief || {};

    return (
      <div ref={sessionTopRef} data-testid={REVISION.session}>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
          <div>
            <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--text-muted)]">Revision session</p>
            <h1 className="text-4xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
              {session.topic}
            </h1>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="badge badge-mint">{session.score.correct}/{session.score.answered} correct</span>
            <span className="badge badge-butter">{session.accuracy_percent}% accuracy</span>
            <button
              type="button"
              onClick={() => {
                setSession(null);
                setQuestion(null);
                setFeedback(null);
                loadOverview({ quiet: true });
              }}
              className="px-4 py-2 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] text-sm font-bold"
            >
              Back to dashboard
            </button>
          </div>
        </div>

        <StudyWorkspace
          document={sessionDocument}
          title={session.document?.title || 'Revision session'}
          subtitle="Your source material stays beside the session so every explanation can be checked."
          sessionType={`Revision: ${session.topic}`}
        >
          <div className="study-workspace__section space-y-6">
            <div className="card" data-testid={REVISION.briefCard}>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                  Topic briefing
                </h2>
                <span className={`badge ${brief.source === 'ai' ? 'badge-mint' : ''}`}>
                  {brief.source === 'ai' ? 'AI EXPLANATION' : 'FROM YOUR NOTES'}
                </span>
              </div>

              <p className="text-[color:var(--text-main)] whitespace-pre-line leading-relaxed">{brief.explanation}</p>

              {brief.key_concepts?.length > 0 && (
                <div className="mt-5" data-testid={REVISION.keyConcepts}>
                  <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)] mb-2">Key definitions</p>
                  <dl className="space-y-2">
                    {brief.key_concepts.map((concept, index) => (
                      <div key={`${concept.term}-${index}`} className="p-3 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)]">
                        <dt className="font-bold text-[color:var(--text-main)]">{concept.term}</dt>
                        <dd className="text-sm text-[color:var(--text-main)]">{concept.definition}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              )}

              {brief.key_points?.length > 0 && (
                <ul className="mt-5 space-y-2">
                  {brief.key_points.map((point, index) => (
                    <li key={`point-${index}`} className="flex items-start gap-2 text-sm text-[color:var(--text-main)]">
                      <ListChecks className="w-4 h-4 mt-0.5 flex-shrink-0" strokeWidth={2.5} />
                      <span>{point}</span>
                    </li>
                  ))}
                </ul>
              )}

              {session.document?.id && (
                <Link
                  to={`/documents/${session.document.id}`}
                  className="inline-flex items-center gap-2 text-sm font-semibold link-accent mt-4"
                  data-testid={REVISION.sourceDocumentLink}
                >
                  <BookOpen className="w-4 h-4" /> Open {session.document.title}
                </Link>
              )}
            </div>

            {sessionError && (
              <div className="p-4 rounded-xl border border-[color:var(--border-main)] bg-[var(--muted-bg)] text-sm font-semibold text-[color:var(--text-main)]">
                {sessionError}
              </div>
            )}

            {isComplete ? (
              <div className="card" data-testid={REVISION.sessionSummary}>
                <div className="flex items-center gap-3 mb-3">
                  <CheckCircle2 className="w-8 h-8 text-[color:var(--text-main)]" strokeWidth={2.5} />
                  <div>
                    <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--text-muted)]">Session complete</p>
                    <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                      {session.score.correct} of {session.score.answered} correct
                    </h2>
                  </div>
                </div>
                <div className="h-3 bg-[var(--muted-bg)] border border-[color:var(--border-main)] rounded-full overflow-hidden mb-4">
                  <div className="h-full bg-[var(--accent)]" style={{ width: `${Math.min(100, session.accuracy_percent)}%` }} />
                </div>
                {session.ended_early && (
                  <p className="text-sm text-[color:var(--text-main)] mb-3">
                    The AI could not produce another question, so the session ended early. Your answers are saved.
                  </p>
                )}
                {answeredRows.length > 0 && (
                  <div className="space-y-2 mb-5">
                    <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">Answers</p>
                    {answeredRows.map((row, index) => (
                      <div key={`${row.id}-${index}`} className="p-3 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)]">
                        <div className="flex items-start justify-between gap-3">
                          <p className="text-sm font-semibold text-[color:var(--text-main)]">
                            {index + 1}. {row.question}
                          </p>
                          {row.is_correct
                            ? <Check className="w-5 h-5 text-[color:var(--text-main)] flex-shrink-0" strokeWidth={3} />
                            : <X className="w-5 h-5 text-[color:var(--danger)] flex-shrink-0" strokeWidth={3} />}
                        </div>
                        <p className="text-xs text-[color:var(--text-main)] mt-1">
                          Your answer: {row.given_answer || '—'}
                          {!row.is_correct && ` · Correct: ${row.correct_answer}`}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
                <div className="flex flex-wrap gap-3">
                  <button
                    type="button"
                    onClick={() => startSession(session.topic, session.document?.id || null)}
                    className="btn-primary"
                    data-testid={REVISION.startSessionButton}
                  >
                    <RefreshCw className="w-4 h-4" /> Revise this topic again
                  </button>
                  <Link
                    to={session.document?.id ? `/quiz?doc=${session.document.id}` : '/quiz'}
                    className="px-4 py-2 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] font-bold text-[color:var(--text-main)]"
                  >
                    Take a quiz on it
                  </Link>
                </div>
              </div>
            ) : (
              <div className="card" data-testid={REVISION.questionCard}>
                <div className="flex items-center justify-between mb-4">
                  <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--text-muted)]">
                    Question {answeredRows.length + 1} of {total}
                  </p>
                  <span className="badge badge-butter" data-testid={REVISION.questionDifficulty}>
                    {String(question?.difficulty || session.difficulty).toUpperCase()}
                  </span>
                </div>

                {question ? (
                  <>
                    <p className="text-lg font-semibold text-[color:var(--text-main)] mb-4">{question.question}</p>
                    <div className="flex flex-wrap items-center gap-2 mb-4">
                      <span className="badge badge-mint">{question.topic || session.topic}</span>
                      <span className="text-xs uppercase tracking-[0.1em] text-[color:var(--text-muted)]">
                        {String(question.type || '').replace('_', ' ')}
                      </span>
                    </div>
                    {renderQuestionInput()}
                    <button
                      type="button"
                      onClick={submitAnswer}
                      disabled={submitting}
                      className="btn-primary mt-4"
                      data-testid={REVISION.submitAnswerButton}
                    >
                      {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <ArrowRight className="w-4 h-4" />}
                      {submitting ? 'Checking...' : 'Submit answer'}
                    </button>
                  </>
                ) : (
                  <div>
                    <p className="text-[color:var(--text-main)] mb-4">
                      {session.ended_early
                        ? 'The AI could not produce another question, so the session ended early.'
                        : 'No question is available right now.'}
                    </p>
                    <button
                      type="button"
                      onClick={finishSession}
                      disabled={finishing}
                      className="btn-primary"
                      data-testid={REVISION.finishSessionButton}
                    >
                      {finishing ? 'Saving...' : 'Finish and save session'}
                    </button>
                  </div>
                )}

                {feedback && (
                  <div
                    className="mt-5 p-4 rounded-xl border border-[color:var(--border-main)]"
                    style={{ background: feedback.isCorrect ? 'var(--accent-soft)' : 'var(--muted-bg)' }}
                    data-testid={REVISION.feedback}
                  >
                    <div className="flex items-center gap-2 mb-2">
                      {feedback.isCorrect
                        ? <Check className="w-5 h-5 text-[color:var(--text-main)]" strokeWidth={3} />
                        : <X className="w-5 h-5 text-[color:var(--danger)]" strokeWidth={3} />}
                      <p className="font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                        {feedback.isCorrect ? 'Correct' : 'Not quite'}
                      </p>
                    </div>
                    {!feedback.isCorrect && feedback.correctAnswer && (
                      <p className="text-sm text-[color:var(--text-main)] mb-1">
                        <span className="font-semibold">Correct answer:</span> {feedback.correctAnswer}
                      </p>
                    )}
                    {feedback.explanation && (
                      <p className="text-sm text-[color:var(--text-main)]">{feedback.explanation}</p>
                    )}
                    {feedback.adaptation?.direction !== 'kept' && (
                      <p className="text-xs font-semibold text-[color:var(--text-main)] mt-2">
                        Next question difficulty {feedback.adaptation.direction} to {feedback.adaptation.to}
                        {' '}({feedback.adaptation.based_on}).
                      </p>
                    )}
                  </div>
                )}

                {question && feedback && (
                  <p className="text-xs text-[color:var(--text-muted)] mt-3">
                    Your answer was saved. The next question is ready above.
                  </p>
                )}
              </div>
            )}

            {!isComplete && (
              <button
                type="button"
                onClick={finishSession}
                disabled={finishing}
                className="text-sm font-semibold text-[color:var(--text-main)] underline"
                data-testid={REVISION.finishSessionButton}
              >
                {finishing ? 'Saving session...' : 'Finish session early and keep my progress'}
              </button>
            )}
          </div>
        </StudyWorkspace>
      </div>
    );
  };

  if (session) {
    return <PageShell>{renderSession()}</PageShell>;
  }

  return (
    <PageShell>
      <div data-testid={REVISION.dashboard}>
        <div className="flex flex-wrap items-end justify-between gap-4 mb-8">
          <div>
            <p className="text-xs uppercase tracking-[0.25em] text-[color:var(--text-muted)]">Personalised revision</p>
            <h1 className="text-5xl font-bold text-[color:var(--text-main)] tracking-tight" style={{ fontFamily: 'Outfit, sans-serif' }}>
              Revision Dashboard
            </h1>
            <p className="text-lg text-[color:var(--text-main)] mt-1">
              Built from your quiz answers and your own documents — revise what you actually get wrong.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => loadOverview()}
              className="px-4 py-2 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] font-bold text-[color:var(--text-main)]"
              data-testid={REVISION.refreshButton}
            >
              <RefreshCw className="w-4 h-4 inline mr-1" /> Refresh
            </button>
            <button
              type="button"
              onClick={generatePlan}
              disabled={generatingPlan || recommendations.length === 0}
              className="btn-primary"
              data-testid={REVISION.aiPlanButton}
            >
              {generatingPlan
                ? <><Loader2 className="w-4 h-4 animate-spin" /> Writing plan...</>
                : <><Sparkles className="w-4 h-4" /> Generate AI study plan</>}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
          <div className="card">
            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">Quiz accuracy</p>
            <p className="text-3xl font-bold text-[color:var(--text-main)] mt-2">{performance.accuracy_percent || 0}%</p>
            <p className="text-sm text-[color:var(--text-main)]">{performance.attempts || 0} attempts · {performance.total_questions || 0} questions</p>
          </div>
          <div className="card">
            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">Topics to fix</p>
            <p className="text-3xl font-bold text-[color:var(--text-main)] mt-2">{weakTopics.length}</p>
            <p className="text-sm text-[color:var(--text-main)]">Below {70}% accuracy</p>
          </div>
          <div className="card">
            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">Sessions completed</p>
            <p className="text-3xl font-bold text-[color:var(--text-main)] mt-2">{sessionsCompletedCount}</p>
            <p className="text-sm text-[color:var(--text-main)]">{activeSessions.length} in progress</p>
          </div>
          <div className="card">
            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">Recent trend</p>
            <p className="text-3xl font-bold text-[color:var(--text-main)] mt-2 capitalize">{progress.accuracy_trend?.label || 'No data'}</p>
            <p className="text-sm text-[color:var(--text-main)]">
              {progress.accuracy_trend?.delta
                ? `${progress.accuracy_trend.delta > 0 ? '+' : ''}${progress.accuracy_trend.delta} points`
                : 'Finish a few quizzes to see a trend'}
            </p>
          </div>
        </div>

        {!overview?.has_data && (
          <div className="card mb-8 text-center" data-testid={REVISION.emptyState}>
            <Target className="w-12 h-12 mx-auto mb-3 text-[color:var(--text-main)]" strokeWidth={2.5} />
            <h2 className="text-2xl font-bold text-[color:var(--text-main)] mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>
              No quiz results yet
            </h2>
            <p className="text-[color:var(--text-main)] mb-5 max-w-xl mx-auto">
              Recommendations come from the questions you actually answer. Take a quiz on one of your documents
              and your weakest topics will appear here with passages to revisit.
            </p>
            <Link to="/quiz" className="btn-primary inline-flex">
              <Play className="w-4 h-4" /> Take your first quiz
            </Link>
          </div>
        )}

        {sessionError && (
          <div className="p-4 rounded-xl border border-[color:var(--border-main)] bg-[var(--muted-bg)] text-sm font-semibold text-[color:var(--text-main)] mb-6">
            {sessionError}
          </div>
        )}

        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <div className="xl:col-span-2 space-y-6">
            <div className="card" data-testid={REVISION.recommendations}>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-5">
                <div>
                  <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--text-muted)]">Recommended next</p>
                  <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                    Your revision plan
                  </h2>
                </div>
                {overview?.generated_by_ai && (
                  <span className="badge badge-mint">AI COACHED · {formatDate(overview.generated_at)}</span>
                )}
              </div>

              {recommendations.length === 0 ? (
                <p className="text-sm text-[color:var(--text-main)]">
                  {weakTopics.length === 0
                    ? 'No weak topics measured yet — a topic needs at least two answered questions before it is recommended.'
                    : 'Every measured topic is at or above 70% accuracy. Keep going!'}
                </p>
              ) : (
                <div className="space-y-4">
                  {recommendations.map((item) => {
                    const tone = priorityStyles[item.priority] || priorityStyles.medium;
                    return (
                      <div
                        key={item.id}
                        className="p-5 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)]"
                        data-testid={REVISION.recommendation}
                      >
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <div className="flex flex-wrap items-center gap-2 mb-1">
                              <h3 className="text-xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                                {item.topic}
                              </h3>
                              <span className="badge" style={{ background: tone.background, color: tone.color }}>{tone.label}</span>
                            </div>
                            <p className="text-sm text-[color:var(--text-main)]">
                              {item.correct_answers} of {item.questions_answered} correct · {item.accuracy_percent}% accuracy
                              {item.last_practised_at ? ` · last practised ${formatDate(item.last_practised_at)}` : ''}
                            </p>
                          </div>
                          <span className="text-2xl font-bold" style={{ color: accuracyTone(item.accuracy_percent) }}>
                            {item.accuracy_percent}%
                          </span>
                        </div>

                        <div className="h-2 bg-[var(--muted-bg)] border border-[color:var(--border-main)] rounded-full overflow-hidden mt-3 mb-3">
                          <div
                            className="h-full"
                            style={{ width: `${Math.min(100, item.accuracy_percent)}%`, background: accuracyFill(item.accuracy_percent) }}
                          />
                        </div>

                        <p className="text-sm text-[color:var(--text-main)] leading-relaxed">{item.reason}</p>

                        {item.focus && (
                          <p className="text-sm text-[color:var(--text-main)] mt-2">
                            <span className="font-bold">What to do:</span> {item.focus}
                          </p>
                        )}

                        {item.missed_questions?.length > 0 && (
                          <div className="mt-3">
                            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)] mb-1">Questions you missed</p>
                            <ul className="space-y-1">
                              {item.missed_questions.map((question, index) => (
                                <li key={`miss-${index}`} className="text-sm text-[color:var(--text-main)] flex gap-2">
                                  <X className="w-3.5 h-3.5 mt-1 text-[color:var(--text-main)] flex-shrink-0" strokeWidth={3} />
                                  <span>{question}</span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}

                        {item.document && (
                          <div className="mt-3">
                            <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)] mb-1">Revisit these passages</p>
                            <Link to={`/documents/${item.document.id}`} className="text-sm font-semibold link-accent">
                              {item.document.title}
                            </Link>
                            {item.sections?.length > 0 ? (
                              <ul className="mt-2 space-y-1">
                                {item.sections.map((section, index) => (
                                  <li key={`section-${index}`} className="text-sm text-[color:var(--text-main)]">
                                    <span className="font-bold">{section.heading}:</span> {section.excerpt}
                                  </li>
                                ))}
                              </ul>
                            ) : (
                              <p className="text-sm text-[color:var(--text-main)] mt-1">
                                The document matches this topic, but no single passage stands out. Skim it for the key terms.
                              </p>
                            )}
                          </div>
                        )}

                        {!item.document && (
                          <p className="text-sm text-[color:var(--text-main)] mt-3">
                            No uploaded document covers this topic yet.{' '}
                            <Link to="/upload" className="font-semibold link-accent">Upload your notes</Link>{' '}
                            to ground future explanations.
                          </p>
                        )}

                        <div className="flex flex-wrap gap-3 mt-4">
                          <button
                            type="button"
                            onClick={() => startSession(item.topic, item.document?.id || null)}
                            disabled={Boolean(startingTopic)}
                            className="btn-primary"
                            data-testid={REVISION.startSessionButton}
                          >
                            {startingTopic === item.topic
                              ? <><Loader2 className="w-4 h-4 animate-spin" /> Preparing session...</>
                              : <><Play className="w-4 h-4" /> Start revision session</>}
                          </button>
                          <Link
                            to={item.document?.id ? `/quiz?doc=${item.document.id}` : '/quiz'}
                            className="px-4 py-2 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-surface)] font-bold text-[color:var(--text-main)] text-sm"
                          >
                            Practise with a quiz
                          </Link>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="card" data-testid={REVISION.progressChart}>
              <div className="flex items-center justify-between mb-5">
                <div>
                  <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--text-muted)]">Last {progress.days || 14} days</p>
                  <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                    Learning progress
                  </h2>
                </div>
                <TrendingUp className="w-6 h-6 text-[color:var(--text-main)]" strokeWidth={2.5} />
              </div>

              <div className="flex items-end gap-1.5 h-40" aria-label="Daily quiz accuracy and study time">
                {series.map((day) => {
                  const height = day.questions
                    ? Math.max(6, Math.round((day.accuracy_percent / 100) * 100))
                    : Math.max(4, Math.round(((day.study_minutes || 0) / maxSeriesValue) * 60));
                  return (
                    <div key={day.date} className="flex-1 flex flex-col items-center justify-end h-full">
                      <div
                        className="w-full rounded-t-md border border-[color:var(--border-main)]"
                        style={{
                          height: `${height}%`,
                          background: day.questions ? accuracyFill(day.accuracy_percent) : 'var(--muted-bg)',
                        }}
                        title={`${day.date}: ${day.questions ? `${day.accuracy_percent}% over ${day.questions} questions` : 'no quiz'} · ${day.study_minutes} min studied`}
                      />
                      <span className="text-[9px] mt-1 text-[color:var(--text-muted)]">{day.date.slice(8)}</span>
                    </div>
                  );
                })}
              </div>

              <p className="text-xs text-[color:var(--text-muted)] mt-3">
                Filled bars are quiz accuracy for that day; pale bars are study minutes only.
                {' '}
                {progress.accuracy_trend?.label === 'improving' && 'Your accuracy is trending up.'}
                {progress.accuracy_trend?.label === 'declining' && 'Accuracy has dipped recently — target a weak topic.'}
                {progress.accuracy_trend?.label === 'steady' && 'Accuracy is holding steady.'}
              </p>
            </div>
          </div>

          <div className="space-y-6">
            <div className="card" data-testid={REVISION.activeSessions}>
              <h2 className="text-xl font-bold text-[color:var(--text-main)] mb-3" style={{ fontFamily: 'Outfit, sans-serif' }}>
                Continue revising
              </h2>
              {activeSessions.length === 0 ? (
                <p className="text-sm text-[color:var(--text-main)]">No session in progress.</p>
              ) : (
                <div className="space-y-2">
                  {activeSessions.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => resumeSession(item.id)}
                      className="w-full text-left p-3 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] hover:-translate-y-0.5 hover:neo-shadow transition-all"
                    >
                      <p className="font-bold text-[color:var(--text-main)] truncate">{item.topic}</p>
                      <p className="text-xs text-[color:var(--text-main)]">
                        {item.score.answered}/{item.question_count} answered · {item.accuracy_percent}% correct
                      </p>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="card" data-testid={REVISION.weakTopic}>
              <h2 className="text-xl font-bold text-[color:var(--text-main)] mb-3" style={{ fontFamily: 'Outfit, sans-serif' }}>
                Topics that need work
              </h2>
              {weakTopics.length === 0 ? (
                <p className="text-sm text-[color:var(--text-main)]">No weak topics measured yet.</p>
              ) : (
                <div className="space-y-2">
                  {weakTopics.map((topic) => (
                    <div key={topic.topic} className="flex items-center justify-between p-2 rounded-lg border border-[color:var(--border-main)] bg-[var(--bg-subtle)]">
                      <span className="text-sm font-semibold text-[color:var(--text-main)] truncate">{topic.topic}</span>
                      <span className="text-xs font-bold text-[color:var(--text-main)]">
                        {topic.correct}/{topic.questions} · {topic.accuracy_percent}%
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card" data-testid={REVISION.recentPerformance}>
              <h2 className="text-xl font-bold text-[color:var(--text-main)] mb-3" style={{ fontFamily: 'Outfit, sans-serif' }}>
                Recent quiz performance
              </h2>
              {recentQuizzes.length === 0 ? (
                <p className="text-sm text-[color:var(--text-main)]">No quizzes completed yet.</p>
              ) : (
                <div className="space-y-2">
                  {recentQuizzes.map((attempt, index) => (
                    <div key={`${attempt.quiz_id}-${index}`} className="p-2 rounded-lg border border-[color:var(--border-main)] bg-[var(--bg-subtle)]">
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold text-[color:var(--text-main)] capitalize">
                          {String(attempt.difficulty || 'medium')} quiz
                        </span>
                        <span className="text-sm font-bold" style={{ color: accuracyTone(attempt.accuracy_percent) }}>
                          {attempt.accuracy_percent}%
                        </span>
                      </div>
                      <p className="text-xs text-[color:var(--text-main)]">
                        {attempt.correct}/{attempt.total_questions} correct · {formatDate(attempt.created_at)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card" data-testid={REVISION.completedSessions}>
              <h2 className="text-xl font-bold text-[color:var(--text-main)] mb-3" style={{ fontFamily: 'Outfit, sans-serif' }}>
                Completed sessions
              </h2>
              {completedSessions.length === 0 ? (
                <p className="text-sm text-[color:var(--text-main)]">Finish a session to see it here.</p>
              ) : (
                <div className="space-y-2">
                  {completedSessions.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => resumeSession(item.id)}
                      className="w-full text-left p-2 rounded-lg border border-[color:var(--border-main)] bg-[var(--bg-subtle)] hover:neo-shadow transition-all"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-[color:var(--text-main)] truncate">{item.topic}</span>
                        <span className="text-xs font-bold text-[color:var(--text-main)]">{item.accuracy_percent}%</span>
                      </div>
                      <p className="text-xs text-[color:var(--text-main)]">
                        {item.score.correct}/{item.score.answered} correct · {formatDate(item.completed_at)}
                      </p>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="card">
              <div className="flex items-center gap-2 mb-2">
                <Flame className="w-5 h-5 text-[color:var(--text-main)]" strokeWidth={2.5} />
                <h2 className="text-xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                  Keep the streak
                </h2>
              </div>
              <p className="text-sm text-[color:var(--text-main)] mb-3">
                Revision sessions count towards your study time, streaks and daily goal.
              </p>
              <Link to="/dashboard" className="text-sm font-semibold link-accent">
                View progress dashboard
              </Link>
            </div>
          </div>
        </div>
      </div>
    </PageShell>
  );
};

export default Revision;
