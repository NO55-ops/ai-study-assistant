import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle, CheckCircle2, Clock, Flag, Loader2, Play, Plus, RefreshCw, XCircle,
} from 'lucide-react';
import { toast } from 'sonner';
import { documentService, mockExamService } from '../services/api';
import { answerIsCorrectChoice, formatSeconds, optionLetter, secondsUntil } from '../lib/exam';

const emptyBuilder = {
  document_id: '',
  subject: '',
  topic: '',
  title: '',
  difficulty: 'medium',
  duration_minutes: 30,
  num_questions: 10,
};

const MockExams = () => {
  const [exams, setExams] = useState([]);
  const [attempts, setAttempts] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [builder, setBuilder] = useState(emptyBuilder);
  const [questionTypes, setQuestionTypes] = useState(['multiple_choice', 'true_false', 'fill_in_blank']);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [generating, setGenerating] = useState(false);
  const [activeExam, setActiveExam] = useState(null);
  const [attempt, setAttempt] = useState(null);
  const [answers, setAnswers] = useState({});
  const [flags, setFlags] = useState([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [remaining, setRemaining] = useState(0);
  const [saving, setSaving] = useState(false);
  const [saveNotice, setSaveNotice] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [review, setReview] = useState(null);
  const autoSubmittedRef = useRef(false);
  const saveTimerRef = useRef(null);
  const answersRef = useRef({});
  const flagsRef = useRef([]);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [examResponse, attemptResponse, documentResponse] = await Promise.all([
        mockExamService.list(),
        mockExamService.listAttempts(),
        documentService.list().catch(() => ({ data: [] })),
      ]);
      setExams(examResponse.data?.mock_exams || []);
      setAttempts(attemptResponse.data?.attempts || []);
      const docs = Array.isArray(documentResponse.data) ? documentResponse.data : [];
      setDocuments(docs);
      setBuilder((prev) => (prev.document_id || docs.length === 0
        ? prev
        : { ...prev, document_id: docs[0].id }));
    } catch (requestError) {
      setError(requestError?.response?.data?.detail || 'Could not load mock exams.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadAll(); }, [loadAll]);

  useEffect(() => { answersRef.current = answers; }, [answers]);
  useEffect(() => { flagsRef.current = flags; }, [flags]);

  const questions = useMemo(() => activeExam?.exam_data?.questions || [], [activeExam]);

  const saveAttempt = useCallback(async (attemptId, nextAnswers, nextFlags, silent = false) => {
    if (!attemptId) return null;
    if (!silent) setSaving(true);
    try {
      const { data } = await mockExamService.saveAttempt(attemptId, nextAnswers, nextFlags);
      if (!silent) {
        setSaveNotice('Saved');
        setAttempt((prev) => ({ ...(prev || {}), ...data }));
      }
      return data;
    } catch (requestError) {
      if (!silent) {
        const message = requestError?.response?.data?.detail || 'Could not save your answers.';
        setSaveNotice(message);
        toast.error(message);
      }
      return null;
    } finally {
      if (!silent) setSaving(false);
    }
  }, []);

  const submitAttempt = useCallback(async () => {
    if (!attempt || submitting || attempt.status === 'completed') return;
    setSubmitting(true);
    try {
      const { data } = await mockExamService.submitAttempt(attempt.id, answersRef.current, flagsRef.current);
      setAttempt(data);
      setReview(data);
      setSaveNotice('Submitted');
      setActiveExam((prev) => (prev ? { ...prev, active_attempt: null } : prev));
      toast.success(`Exam submitted: ${data.correct} of ${data.total_questions} correct.`);
      loadAll();
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not submit the exam.');
    } finally {
      setSubmitting(false);
    }
  }, [attempt, submitting, loadAll]);

  useEffect(() => {
    if (!attempt || attempt.status !== 'in_progress') return undefined;
    autoSubmittedRef.current = false;
    const tick = () => {
      const seconds = secondsUntil(attempt.deadline_at);
      setRemaining(seconds);
      if (seconds <= 0 && !autoSubmittedRef.current) {
        autoSubmittedRef.current = true;
        submitAttempt();
      }
    };
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [attempt, submitAttempt]);

  useEffect(() => () => {
    if (saveTimerRef.current) clearTimeout(saveTimerRef.current);
  }, []);

  const generateExam = async () => {
    if (generating) return;
    if (!builder.document_id && !builder.subject.trim() && !builder.topic.trim()) {
      toast.error('Choose a document, or enter a subject or topic.');
      return;
    }
    setGenerating(true);
    try {
      const { data } = await mockExamService.generate({
        document_id: builder.document_id || null,
        subject: builder.subject.trim() || null,
        topic: builder.topic.trim() || null,
        title: builder.title.trim() || null,
        difficulty: builder.difficulty,
        duration_minutes: Number(builder.duration_minutes) || 30,
        num_questions: Number(builder.num_questions) || 10,
        question_types: questionTypes,
      });
      setExams((current) => [data, ...current]);
      toast.success('Mock exam ready.');
      await openExam(data.id);
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not generate the mock exam.');
    } finally {
      setGenerating(false);
    }
  };

  const openExam = async (examId) => {
    try {
      const { data } = await mockExamService.get(examId);
      setActiveExam(data);
      setReview(null);
      setAttempt(null);
      setAnswers({});
      setFlags([]);
      setCurrentIndex(0);
      setSaveNotice('');
      if (data.active_attempt) {
        setAttempt(data.active_attempt);
        setAnswers(data.active_attempt.answers || {});
        setFlags(data.active_attempt.flags || []);
        setRemaining(secondsUntil(data.active_attempt.deadline_at));
      }
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not open the mock exam.');
    }
  };

  const startAttempt = async () => {
    if (!activeExam) return;
    try {
      const { data } = await mockExamService.startAttempt(activeExam.id);
      setAttempt(data);
      setAnswers(data.answers || {});
      setFlags(data.flags || []);
      setCurrentIndex(0);
      setReview(null);
      setSaveNotice('');
      setRemaining(secondsUntil(data.deadline_at));
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not start the exam.');
    }
  };

  const updateAnswer = (index, value) => {
    const next = { ...answersRef.current, [index]: value };
    answersRef.current = next;
    setAnswers(next);
    setSaveNotice('Saving...');
    if (saveTimerRef.current) clearTimeout(saveTimerRef.current);
    saveTimerRef.current = setTimeout(() => {
      saveAttempt(attempt?.id, next, flagsRef.current, true).then((data) => {
        if (data) setSaveNotice('Answers saved');
      });
    }, 600);
  };

  const toggleFlag = (index) => {
    const next = flags.includes(index) ? flags.filter((item) => item !== index) : [...flags, index];
    flagsRef.current = next;
    setFlags(next);
    saveAttempt(attempt?.id, answersRef.current, next, true);
  };

  const openReview = async (attemptId) => {
    try {
      const { data } = await mockExamService.getAttempt(attemptId);
      if (data.status === 'in_progress' && data.exam_id) {
        const examResponse = await mockExamService.get(data.exam_id);
        setActiveExam(examResponse.data);
        setAttempt(data);
        setAnswers(data.answers || {});
        setFlags(data.flags || []);
        setCurrentIndex(0);
        setReview(null);
        setSaveNotice('');
        setRemaining(secondsUntil(data.deadline_at));
        return;
      }
      setActiveExam(null);
      setAttempt(data);
      setReview(data);
      setAnswers(data.answers || {});
      setFlags(data.flags || []);
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not open this attempt.');
    }
  };

  const question = questions[currentIndex];
  const reviewRows = useMemo(() => {
    const rows = review?.questions || [];
    return Array.isArray(rows) ? rows : [];
  }, [review]);

  const renderRunnerQuestion = (q, index) => {
    if (!q) return null;
    const value = answers[index] ?? '';
    if ((q.type === 'multiple_choice' || q.type === 'true_false') && Array.isArray(q.options) && q.options.length) {
      return (
        <div className="space-y-2">
          {q.options.map((option, optIndex) => (
            <button
              key={optIndex}
              type="button"
              onClick={() => updateAnswer(index, option)}
              className={`w-full text-left p-3 rounded-lg border border-[color:var(--border-main)] font-medium ${
                value === option ? 'bg-[var(--accent)] text-[color:var(--accent-ink)]' : 'bg-[var(--bg-surface)] hover:bg-[var(--bg-subtle)]'
              }`}
            >
              <span className="font-bold mr-2">{optionLetter(optIndex)}.</span>{option}
            </button>
          ))}
        </div>
      );
    }
    if (q.type === 'true_false') {
      return (
        <div className="flex gap-3">
          {['True', 'False'].map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => updateAnswer(index, option)}
              className={`px-5 py-3 rounded-lg border border-[color:var(--border-main)] font-bold ${
                value === option ? 'bg-[var(--accent)] text-[color:var(--accent-ink)]' : 'bg-[var(--bg-surface)]'
              }`}
            >
              {option}
            </button>
          ))}
        </div>
      );
    }
    return (
      <input
        type="text"
        value={value}
        onChange={(event) => updateAnswer(index, event.target.value)}
        className="input-field"
        placeholder={q.type === 'fill_in_blank' ? 'Type the missing word or phrase' : 'Type your answer'}
      />
    );
  };

  if (loading) {
    return <div className="p-8 text-center text-sm font-semibold">Loading mock exams...</div>;
  }

  if (review) {
    const rows = review.questions || [];
    return (
      <div className="space-y-4" data-testid="mock-exam-review">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-2xl font-bold" style={{ fontFamily: 'Outfit, sans-serif' }}>
              {review.exam_title || activeExam?.title || 'Mock exam result'}
            </h2>
            <p className="text-sm mt-1">
              {review.correct} of {review.total_questions} correct · {review.accuracy_percent}% accuracy
            </p>
          </div>
          <button type="button" className="btn-secondary py-2 px-4 text-sm" onClick={() => { setReview(null); setAttempt(null); setActiveExam(null); loadAll(); }}>
            Back to mock exams
          </button>
        </div>
        {Array.isArray(review.weak_topics) && review.weak_topics.length > 0 && (
          <div className="rounded-xl border px-4 py-3" style={{ borderColor: 'var(--border-main)' }}>
            <p className="text-xs font-bold uppercase mb-2">Topics to revise</p>
            <div className="flex flex-wrap gap-2">
              {review.weak_topics.map((topic) => (
                <span key={topic.topic} className="badge badge-peach">{topic.topic} · {topic.accuracy_percent}%</span>
              ))}
            </div>
          </div>
        )}
        {review.status === 'in_progress' && (
          <p className="text-sm font-semibold">This attempt is still in progress. Resume it from the exam list.</p>
        )}
        <div className="space-y-4">
          {rows.map((row, index) => (
            <div key={index} className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
              <div className="flex items-start gap-3">
                {row.is_correct ? <CheckCircle2 className="w-5 h-5 text-[color:var(--text-main)] mt-1" /> : <XCircle className="w-5 h-5 text-[color:var(--danger)] mt-1" />}
                <div className="flex-1">
                  <p className="font-bold">{index + 1}. {row.question}</p>
                  <p className="text-sm mt-2"><span className="font-semibold">Your answer:</span> {row.given_answer || 'No answer'}</p>
                  <p className="text-sm"><span className="font-semibold">Correct answer:</span> {row.correct_answer}</p>
                  {row.explanation && <p className="text-sm mt-2 opacity-80">{row.explanation}</p>}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (activeExam && !attempt) {
    const questionsForExam = activeExam.exam_data?.questions || [];
    return (
      <div className="space-y-4" data-testid="mock-exam-start">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-2xl font-bold" style={{ fontFamily: 'Outfit, sans-serif' }}>{activeExam.title}</h2>
          <button type="button" className="btn-secondary py-2 px-4 text-sm" onClick={() => setActiveExam(null)}>Back</button>
        </div>
        <div className="rounded-xl border p-5" style={{ borderColor: 'var(--border-main)' }}>
          <p className="text-xs font-bold uppercase mb-2">Instructions</p>
          <p className="text-sm mb-3">{activeExam.exam_data?.instructions}</p>
          <ul className="text-sm space-y-1 list-disc pl-5">
            <li>{questionsForExam.length} questions</li>
            <li>{activeExam.duration_minutes} minutes</li>
            <li>Difficulty: {String(activeExam.difficulty || 'medium').replace('_', ' ')}</li>
            <li>Flag questions to revisit them later.</li>
            <li>Answers are saved while you work. The exam submits automatically when time runs out.</li>
          </ul>
          {activeExam.attempts?.length > 0 && (
            <p className="text-sm mt-3">Previous attempts: {activeExam.attempts.length}</p>
          )}
          <button type="button" className="btn-primary mt-4 py-2 px-5 inline-flex items-center gap-2" onClick={startAttempt} data-testid="start-mock-exam-btn">
            <Play size={16} /> Start exam
          </button>
        </div>
      </div>
    );
  }

  if (activeExam && attempt) {
    const answeredCount = Object.values(answers).filter((value) => String(value ?? '').trim()).length;
    return (
      <div className="space-y-4" data-testid="mock-exam-runner">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3" style={{ borderColor: 'var(--border-main)' }}>
          <div>
            <h2 className="text-xl font-bold">{activeExam.title}</h2>
            <p className="text-xs">Question {currentIndex + 1} of {questions.length} · {answeredCount} answered · {flags.length} flagged</p>
          </div>
          <div className="flex items-center gap-3">
            <span className={`badge ${remaining < 60 ? 'badge-peach' : 'badge-butter'} inline-flex items-center gap-1`} data-testid="mock-exam-timer">
              <Clock size={12} /> {formatSeconds(remaining)}
            </span>
            <button type="button" className="btn-primary py-2 px-4 text-sm" onClick={submitAttempt} disabled={submitting} data-testid="submit-mock-exam-btn">
              {submitting ? 'Submitting...' : 'Submit exam'}
            </button>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {questions.map((_, index) => {
            const answered = String(answers[index] ?? '').trim() !== '';
            return (
              <button
                key={index}
                type="button"
                onClick={() => setCurrentIndex(index)}
                className={`w-9 h-9 rounded-lg border text-xs font-bold ${
                  index === currentIndex ? 'bg-[var(--accent-soft)]' : answered ? 'bg-[var(--accent-soft)]' : 'bg-[var(--bg-surface)]'
                }`}
                style={{ borderColor: 'var(--border-main)' }}
                data-testid={`mock-question-nav-${index}`}
              >
                {index + 1}{flags.includes(index) ? '⚑' : ''}
              </button>
            );
          })}
        </div>
        {question && (
          <div className="rounded-xl border p-5" style={{ borderColor: 'var(--border-main)' }}>
            <div className="flex items-start justify-between gap-3 mb-4">
              <p className="font-bold">{currentIndex + 1}. {question.question}</p>
              <button type="button" className="btn-secondary py-1 px-3 text-xs inline-flex items-center gap-1" onClick={() => toggleFlag(currentIndex)} data-testid="flag-mock-question-btn">
                <Flag size={12} /> {flags.includes(currentIndex) ? 'Unflag' : 'Flag'}
              </button>
            </div>
            {renderRunnerQuestion(question, currentIndex)}
          </div>
        )}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex gap-2">
            <button type="button" className="btn-secondary py-2 px-4 text-sm" disabled={currentIndex === 0} onClick={() => setCurrentIndex((i) => i - 1)}>Previous</button>
            <button type="button" className="btn-secondary py-2 px-4 text-sm" disabled={currentIndex >= questions.length - 1} onClick={() => setCurrentIndex((i) => i + 1)}>Next</button>
          </div>
          <span className="text-xs font-semibold" data-testid="mock-exam-save-state">
            {saving ? 'Saving...' : saveNotice || 'Progress saves while you work'}
          </span>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border p-5" style={{ borderColor: 'var(--border-main)' }}>
        <h2 className="text-xl font-bold mb-1" style={{ fontFamily: 'Outfit, sans-serif' }}>Create a mock exam</h2>
        <p className="text-sm mb-4">Timed practice with saved answers, flags, a countdown timer and a results review. Questions are original AI-generated practice, not official past papers.</p>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <label className="text-sm font-bold">Document
            <select className="input-field mt-1 w-full" value={builder.document_id} onChange={(e) => setBuilder({ ...builder, document_id: e.target.value })}>
              <option value="">No document (use topic only)</option>
              {documents.map((doc) => <option key={doc.id} value={doc.id}>{doc.original_filename}</option>)}
            </select>
          </label>
          <label className="text-sm font-bold">Subject
            <input className="input-field mt-1 w-full" value={builder.subject} onChange={(e) => setBuilder({ ...builder, subject: e.target.value })} placeholder="e.g. Physics" />
          </label>
          <label className="text-sm font-bold">Topic
            <input className="input-field mt-1 w-full" value={builder.topic} onChange={(e) => setBuilder({ ...builder, topic: e.target.value })} placeholder="e.g. Electricity" />
          </label>
          <label className="text-sm font-bold">Difficulty
            <select className="input-field mt-1 w-full" value={builder.difficulty} onChange={(e) => setBuilder({ ...builder, difficulty: e.target.value })}>
              {['easy', 'medium', 'hard', 'exam_level'].map((d) => <option key={d} value={d}>{d.replace('_', ' ')}</option>)}
            </select>
          </label>
          <label className="text-sm font-bold">Duration (minutes)
            <input type="number" min="5" max="240" className="input-field mt-1 w-full" value={builder.duration_minutes} onChange={(e) => setBuilder({ ...builder, duration_minutes: e.target.value })} />
          </label>
          <label className="text-sm font-bold">Questions
            <input type="number" min="1" max="30" className="input-field mt-1 w-full" value={builder.num_questions} onChange={(e) => setBuilder({ ...builder, num_questions: e.target.value })} />
          </label>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {['multiple_choice', 'true_false', 'fill_in_blank', 'short_answer'].map((type) => (
            <button
              key={type}
              type="button"
              onClick={() => setQuestionTypes((prev) => (prev.includes(type) ? prev.filter((t) => t !== type) : [...prev, type]))}
              className={`px-3 py-2 rounded-lg border text-xs font-bold ${questionTypes.includes(type) ? 'bg-[var(--accent-soft)]' : 'bg-[var(--bg-surface)]'}`}
              style={{ borderColor: 'var(--border-main)' }}
            >
              {type.replace('_', ' ')}
            </button>
          ))}
        </div>
        <button type="button" className="btn-primary mt-4 py-2 px-5 inline-flex items-center gap-2" onClick={generateExam} disabled={generating}>
          {generating ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />}
          {generating ? 'Building exam...' : 'Generate mock exam'}
        </button>
      </div>

      {error && <p className="text-sm font-semibold">{error}</p>}

      <div>
        <h2 className="text-xl font-bold mb-3" style={{ fontFamily: 'Outfit, sans-serif' }}>Your mock exams</h2>
        {exams.length === 0 ? (
          <p className="text-sm">No mock exams yet. Create one above from a document, subject or topic.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {exams.map((exam) => (
              <div key={exam.id} className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
                <h3 className="font-bold">{exam.title}</h3>
                <p className="text-xs mt-1">{exam.question_count} questions · {exam.duration_minutes} min · {String(exam.difficulty).replace('_', ' ')}</p>
                <p className="text-xs mt-1">
                  {exam.attempt_counts?.completed || 0} completed · {exam.attempt_counts?.in_progress || 0} in progress
                </p>
                <button type="button" className="btn-primary mt-3 py-2 px-4 text-sm" onClick={() => openExam(exam.id)}>
                  {exam.attempt_counts?.in_progress ? 'Resume exam' : 'Open exam'}
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      <div>
        <h2 className="text-xl font-bold mb-3" style={{ fontFamily: 'Outfit, sans-serif' }}>Mock exam history</h2>
        {attempts.length === 0 ? (
          <p className="text-sm">Completed mock exams will appear here for review.</p>
        ) : (
          <ul className="space-y-2">
            {attempts.map((item) => (
              <li key={item.id} className="rounded-xl border px-4 py-3 flex flex-wrap items-center justify-between gap-2" style={{ borderColor: 'var(--border-main)' }}>
                <div>
                  <p className="font-bold">{item.exam_title}</p>
                  <p className="text-xs">
                    {item.status === 'completed'
                      ? `${item.correct}/${item.total_questions} · ${item.accuracy_percent}%`
                      : `In progress · ${item.answered}/${item.total_questions} answered`}
                  </p>
                </div>
                <button type="button" className="btn-secondary py-2 px-4 text-sm" onClick={() => openReview(item.id)} data-testid={`review-mock-attempt-${item.id}`}>
                  {item.status === 'completed' ? 'Review' : 'Open'}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
};

export default MockExams;
