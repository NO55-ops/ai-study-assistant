import React, { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BarChart3, CheckCircle2, Clock, FileCheck2, HelpCircle, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import Quiz from './Quiz';
import MockExams from './MockExams';
import { mockExamService, quizService } from '../services/api';
import { formatSeconds } from '../lib/exam';

const TABS = [
  { key: 'quizzes', label: 'Quizzes', icon: HelpCircle },
  { key: 'mock-exams', label: 'Mock Exams', icon: FileCheck2 },
  { key: 'attempts', label: 'Previous attempts', icon: Clock },
  { key: 'performance', label: 'Results & performance', icon: BarChart3 },
];

const Tests = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = TABS.some((tab) => tab.key === searchParams.get('tab'))
    ? searchParams.get('tab')
    : 'quizzes';

  const [quizAttempts, setQuizAttempts] = useState([]);
  const [mockAttempts, setMockAttempts] = useState([]);
  const [performance, setPerformance] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [review, setReview] = useState(null);
  const [reviewError, setReviewError] = useState(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const calls = [
        typeof quizService.listAttempts === 'function'
          ? quizService.listAttempts().catch(() => ({ data: { attempts: [] } }))
          : Promise.resolve({ data: { attempts: [] } }),
        typeof quizService.getPerformance === 'function'
          ? quizService.getPerformance().catch(() => ({ data: null }))
          : Promise.resolve({ data: null }),
      ];
      const mockPromise = typeof mockExamService?.listAttempts === 'function'
        ? mockExamService.listAttempts().catch(() => ({ data: { attempts: [] } }))
        : Promise.resolve({ data: { attempts: [] } });
      const [quizResponse, performanceResponse, mockResponse] = await Promise.all([...calls, mockPromise]);
      setQuizAttempts(quizResponse?.data?.attempts || []);
      setPerformance(performanceResponse?.data || null);
      setMockAttempts(mockResponse?.data?.attempts || []);
    } catch (requestError) {
      setError(requestError?.response?.data?.detail || 'Could not load test history.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'attempts' || activeTab === 'performance') loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab]);

  const setTab = (key) => {
    const next = new URLSearchParams(searchParams);
    next.set('tab', key);
    setSearchParams(next, { replace: true });
  };

  const openQuizAttempt = async (attemptId) => {
    setReviewError(null);
    try {
      if (typeof quizService.getAttempt !== 'function') throw new Error('unavailable');
      const { data } = await quizService.getAttempt(attemptId);
      setReview(data);
    } catch (requestError) {
      setReviewError(requestError?.response?.data?.detail || 'Could not open this quiz attempt.');
      toast.error(requestError?.response?.data?.detail || 'Could not open this quiz attempt.');
    }
  };

  const openMockAttempt = async (attemptId) => {
    setReviewError(null);
    try {
      const { data } = await mockExamService.getAttempt(attemptId);
      setReview({ ...data, kind: 'mock' });
    } catch (requestError) {
      setReviewError(requestError?.response?.data?.detail || 'Could not open this mock-exam attempt.');
      toast.error(requestError?.response?.data?.detail || 'Could not open this mock-exam attempt.');
    }
  };

  const combinedAttempts = useMemo(() => {
    const quizzes = quizAttempts.map((item) => ({ ...item, kind: 'quiz' }));
    const mocks = mockAttempts.map((item) => ({ ...item, kind: 'mock' }));
    return [...quizzes, ...mocks].sort((a, b) => Date.parse(b.completed_at || b.created_at || '') - Date.parse(a.completed_at || a.created_at || ''));
  }, [quizAttempts, mockAttempts]);

  const mockCompleted = mockAttempts.filter((item) => item.status === 'completed');
  const averageMock = mockCompleted.length
    ? Math.round(mockCompleted.reduce((sum, item) => sum + (Number(item.accuracy_percent) || 0), 0) / mockCompleted.length)
    : 0;

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="max-w-6xl mx-auto px-4 py-8 md:px-8">
        <div className="mb-6">
          <h1 className="text-4xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>Tests</h1>
          <p className="text-sm mt-1 text-[color:var(--text-muted)]">Quizzes, timed mock exams, previous attempts and your performance in one place.</p>
        </div>

        <div className="mb-5 flex flex-wrap gap-2" role="tablist" aria-label="Tests sections">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const selected = activeTab === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                role="tab"
                aria-selected={selected}
                onClick={() => setTab(tab.key)}
                className="inline-flex items-center gap-1 px-3 py-2 rounded-xl border text-sm font-bold"
                style={{
                  borderColor: 'var(--border-main)',
                  background: selected ? 'var(--accent)' : 'var(--bg-surface)',
                  color: selected ? 'var(--accent-ink)' : 'var(--text-main)',
                }}
                data-testid={`tests-tab-${tab.key}`}
              >
                <Icon size={14} /> {tab.label}
              </button>
            );
          })}
        </div>

        {activeTab === 'quizzes' && (
          <div data-testid="tests-quizzes">
            <p className="text-sm mb-4 rounded-xl border px-4 py-3" style={{ borderColor: 'var(--border-main)' }}>
              Generate a quiz from your documents, choose the topic and difficulty, then answer and review explanations. Quiz progress is kept if you leave this page.
            </p>
            <Quiz embedded enableDraft />
          </div>
        )}

        {activeTab === 'mock-exams' && (
          <div data-testid="tests-mock-exams">
            <MockExams />
          </div>
        )}

        {activeTab === 'attempts' && (
          <div data-testid="tests-attempts" className="space-y-4">
            {loading ? (
              <p className="text-sm font-semibold">Loading previous attempts...</p>
            ) : error ? (
              <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
                <p className="text-sm font-semibold">{error}</p>
                <button type="button" onClick={loadData} className="underline text-sm font-bold mt-2">Try again</button>
              </div>
            ) : combinedAttempts.length === 0 ? (
              <p className="text-sm">No previous attempts yet. Take a quiz or a mock exam to see results here.</p>
            ) : (
              <ul className="space-y-2">
                {combinedAttempts.map((item) => (
                  <li key={`${item.kind}-${item.id}`} className="rounded-xl border px-4 py-3 flex flex-wrap items-center justify-between gap-3" style={{ borderColor: 'var(--border-main)' }}>
                    <div>
                      <p className="font-bold flex items-center gap-2">
                        <span className="badge">{item.kind === 'mock' ? 'Mock exam' : 'Quiz'}</span>
                        {item.exam_title || item.document_name || 'Quiz attempt'}
                      </p>
                      <p className="text-xs mt-1">
                        {item.status === 'in_progress'
                          ? `In progress · ${item.answered || 0}/${item.total_questions || 0} answered`
                          : `${item.correct ?? 0}/${item.total_questions ?? 0} · ${item.accuracy_percent ?? 0}%`}
                        {item.difficulty ? ` · ${String(item.difficulty).replace('_', ' ')}` : ''}
                      </p>
                    </div>
                    <button
                      type="button"
                      className="btn-secondary py-2 px-4 text-sm inline-flex items-center gap-1"
                      onClick={() => (item.kind === 'mock' ? openMockAttempt(item.id) : openQuizAttempt(item.id))}
                      data-testid={`review-attempt-${item.id}`}
                    >
                      {item.status === 'in_progress' ? 'Open' : 'Review'}
                    </button>
                  </li>
                ))}
              </ul>
            )}

            {reviewError && <p className="text-sm font-semibold">{reviewError}</p>}

            {review && (
              <div className="rounded-xl border p-4 space-y-3" style={{ borderColor: 'var(--border-main)' }} data-testid="attempt-review-panel">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-xl font-bold" style={{ fontFamily: 'Outfit, sans-serif' }}>
                    {review.exam_title || 'Quiz attempt review'}
                  </h2>
                  <button type="button" className="btn-secondary py-2 px-4 text-sm" onClick={() => setReview(null)}>Close review</button>
                </div>
                <p className="text-sm font-semibold">{review.correct ?? 0} of {review.total_questions ?? 0} correct · {review.accuracy_percent ?? 0}%</p>
                {review.status === 'in_progress' && (
                  <p className="text-sm">This mock exam is still in progress. Open it from the Mock Exams tab to resume.</p>
                )}
                {Array.isArray(review.weak_topics) && review.weak_topics.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {review.weak_topics.map((topic) => (
                      <span key={topic.topic} className="badge badge-peach">{topic.topic} · {topic.accuracy_percent}%</span>
                    ))}
                  </div>
                )}
                <div className="space-y-2">
                  {(review.questions || []).map((row, index) => (
                    <div key={index} className="rounded-lg border p-3" style={{ borderColor: 'var(--border-main)' }}>
                      <div className="flex items-start gap-2">
                        {row.is_correct ? <CheckCircle2 className="w-4 h-4 mt-1" /> : <XCircle className="w-4 h-4 mt-1" />}
                        <div className="flex-1 text-sm">
                          <p className="font-bold">{index + 1}. {row.question}</p>
                          <p><span className="font-semibold">Your answer:</span> {row.given_answer || 'No answer'}</p>
                          <p><span className="font-semibold">Correct answer:</span> {row.correct_answer}</p>
                          {row.explanation && <p className="opacity-80 mt-1">{row.explanation}</p>}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'performance' && (
          <div data-testid="tests-performance" className="space-y-4">
            {loading ? (
              <p className="text-sm font-semibold">Loading performance...</p>
            ) : (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
                    <p className="text-xs font-bold uppercase">Quiz attempts</p>
                    <p className="text-3xl font-bold mt-1">{quizAttempts.length}</p>
                  </div>
                  <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
                    <p className="text-xs font-bold uppercase">Mock exams completed</p>
                    <p className="text-3xl font-bold mt-1">{mockCompleted.length}</p>
                  </div>
                  <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
                    <p className="text-xs font-bold uppercase">Average mock score</p>
                    <p className="text-3xl font-bold mt-1">{averageMock}%</p>
                  </div>
                </div>
                <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
                  <h2 className="font-bold mb-2">Quiz performance</h2>
                  {performance?.weak_topics?.length > 0 ? (
                    <div className="flex flex-wrap gap-2">
                      {performance.weak_topics.map((topic) => (
                        <span key={topic.topic} className="badge badge-peach">{topic.topic} · {topic.accuracy_percent}%</span>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm">No weak topics recorded yet. Complete a quiz to see topic-level feedback.</p>
                  )}
                  {typeof performance?.average_accuracy === 'number' && (
                    <p className="text-sm mt-2">Average quiz accuracy: {performance.average_accuracy}%</p>
                  )}
                </div>
                {mockCompleted.length > 0 && (
                  <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
                    <h2 className="font-bold mb-2">Recent mock exam scores</h2>
                    <ul className="space-y-1 text-sm">
                      {mockCompleted.slice(0, 8).map((item) => (
                        <li key={item.id} className="flex justify-between gap-2">
                          <span>{item.exam_title}</span>
                          <span className="font-bold">{item.accuracy_percent}%</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export { formatSeconds };
export default Tests;
