import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, CheckCircle2, ChevronDown, ChevronUp, Loader2, RefreshCw, Save, Search, Trash2, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { questionBankService } from '../services/api';

const TYPE_LABELS = {
  multiple_choice: 'Multiple choice',
  true_false: 'True / false',
  fill_in_blank: 'Fill in the blank',
  short_answer: 'Short answer',
};

const QuestionBank = () => {
  const [subjects, setSubjects] = useState([]);
  const [allQuestions, setAllQuestions] = useState([]);
  const [sourceNote, setSourceNote] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [subject, setSubject] = useState('');
  const [topic, setTopic] = useState('');
  const [difficulty, setDifficulty] = useState('');
  const [questionType, setQuestionType] = useState('');
  const [query, setQuery] = useState('');
  const [expanded, setExpanded] = useState({});

  const [practiceName, setPracticeName] = useState('');
  const [practiceQuestions, setPracticeQuestions] = useState(null);
  const [practiceAnswers, setPracticeAnswers] = useState({});
  const [practiceResult, setPracticeResult] = useState(null);
  const [loadingPractice, setLoadingPractice] = useState(false);
  const [grading, setGrading] = useState(false);

  const [savedSets, setSavedSets] = useState([]);
  const [setsAvailable, setSetsAvailable] = useState(true);
  const [setName, setSetName] = useState('');
  const [savingSet, setSavingSet] = useState(false);
  const [openSavedSet, setOpenSavedSet] = useState(null);
  const [openSetAnswers, setOpenSetAnswers] = useState({});

  const loadBank = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [{ data: subjectsData }, { data: questionsData }] = await Promise.all([
        questionBankService.listSubjects(),
        questionBankService.listQuestions({ limit: 200 }),
      ]);
      setSubjects(subjectsData?.subjects || []);
      setAllQuestions(questionsData?.questions || []);
      setSourceNote(subjectsData?.source_note || questionsData?.source_note || '');
      if (typeof questionBankService.listSets === 'function') {
        try {
          const { data } = await questionBankService.listSets();
          setSavedSets(Array.isArray(data) ? data : []);
        } catch (setError) {
          setSetsAvailable(false);
        }
      } else {
        setSetsAvailable(false);
      }
    } catch (requestError) {
      setError(requestError?.response?.data?.detail || 'Could not load the question bank.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadBank(); }, [loadBank]);

  const activeSubject = useMemo(() => subjects.find((item) => item.subject === subject) || null, [subjects, subject]);
  const topics = useMemo(() => {
    if (!activeSubject?.topics) return [];
    if (Array.isArray(activeSubject.topics)) {
      return activeSubject.topics.map((item) => (typeof item === 'string' ? { topic: item } : item));
    }
    return Object.values(activeSubject.topics).map((item) => (typeof item === 'string' ? { topic: item } : item));
  }, [activeSubject]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return allQuestions.filter((question) => {
      if (subject && question.subject !== subject) return false;
      if (topic && question.topic !== topic) return false;
      if (difficulty && question.difficulty !== difficulty) return false;
      if (questionType && question.type !== questionType) return false;
      if (needle) {
        const haystack = `${question.question} ${question.topic} ${question.subtopic || ''} ${question.explanation || ''}`.toLowerCase();
        if (!haystack.includes(needle)) return false;
      }
      return true;
    });
  }, [allQuestions, subject, topic, difficulty, questionType, query]);

  const buildPractice = async () => {
    if (loadingPractice) return;
    setLoadingPractice(true);
    try {
      const { data } = await questionBankService.practiceSet({
        subject: subject || undefined,
        topic: topic || undefined,
        difficulty: difficulty || undefined,
        question_type: questionType || undefined,
        count: 8,
      });
      const questions = data?.questions || [];
      if (questions.length === 0) {
        toast.error('No questions match these filters. Try a wider selection.');
        return;
      }
      setPracticeQuestions(questions);
      setPracticeAnswers({});
      setPracticeResult(null);
      toast.success(`${questions.length} practice questions ready.`);
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not build a practice set.');
    } finally {
      setLoadingPractice(false);
    }
  };

  const checkPractice = async () => {
    if (!practiceQuestions || grading) return;
    const answers = Object.fromEntries(
      Object.entries(practiceAnswers).filter(([, value]) => String(value ?? '').trim() !== ''),
    );
    if (Object.keys(answers).length === 0) {
      toast.error('Answer at least one question before checking.');
      return;
    }
    setGrading(true);
    try {
      const { data } = await questionBankService.grade(answers);
      setPracticeResult(data);
      toast.success(`You scored ${data.correct} of ${data.total_questions} (${data.accuracy_percent}%).`);
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not grade the practice set.');
    } finally {
      setGrading(false);
    }
  };

  const saveFilteredSet = async () => {
    if (savingSet) return;
    if (!setName.trim()) {
      toast.error('Name the question set before saving.');
      return;
    }
    if (filtered.length === 0) {
      toast.error('No questions match the current filters.');
      return;
    }
    setSavingSet(true);
    try {
      const payload = {
        name: setName.trim(),
        subject: subject || filtered[0].subject || '',
        topic: topic || '',
        difficulty: difficulty || 'medium',
        question_type: questionType || filtered[0].type || 'multiple_choice',
        questions: filtered.map((question) => ({
          question: question.question,
          type: question.type,
          options: question.options || [],
          correct_answer: question.correct_answer || question.answer || '',
          answer: question.answer || question.correct_answer || '',
          explanation: question.explanation || '',
        })),
      };
      const { data } = await questionBankService.createSet(payload);
      setSavedSets((sets) => [data, ...sets]);
      setOpenSavedSet(data);
      setOpenSetAnswers({});
      setSetsAvailable(true);
      setSetName('');
      toast.success('Question set saved.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not save the question set.');
    } finally {
      setSavingSet(false);
    }
  };

  const deleteSet = async (setId) => {
    if (typeof questionBankService.deleteSet !== 'function') return;
    try {
      await questionBankService.deleteSet(setId);
      setSavedSets((sets) => sets.filter((set) => set.id !== setId));
      setOpenSavedSet((current) => (current?.id === setId ? null : current));
      toast.success('Question set deleted.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not delete the question set.');
    }
  };

  const resultById = useMemo(() => {
    const map = new Map();
    (practiceResult?.questions || []).forEach((row) => map.set(row.question_id, row));
    return map;
  }, [practiceResult]);

  const renderInput = (question) => {
    const value = practiceAnswers[question.id] ?? '';
    const update = (next) => setPracticeAnswers((answers) => ({ ...answers, [question.id]: next }));
    const disabled = Boolean(practiceResult);
    if (question.type === 'multiple_choice' && Array.isArray(question.options) && question.options.length) {
      return (
        <div className="space-y-2">
          {question.options.map((option, index) => (
            <button
              key={index}
              type="button"
              disabled={disabled}
              onClick={() => update(option)}
              className={`w-full text-left p-3 rounded-lg border font-medium ${value === option ? 'bg-[var(--accent-soft)]' : 'bg-[var(--bg-surface)]'}`}
              style={{ borderColor: 'var(--border-main)' }}
            >
              <span className="font-bold mr-2">{['A', 'B', 'C', 'D'][index]}.</span>{option}
            </button>
          ))}
        </div>
      );
    }
    if (question.type === 'true_false') {
      return (
        <div className="flex gap-3">
          {['True', 'False'].map((option) => (
            <button
              key={option}
              type="button"
              disabled={disabled}
              onClick={() => update(option)}
              className={`px-5 py-3 rounded-lg border font-bold ${value === option ? 'bg-[var(--accent-soft)]' : 'bg-[var(--bg-surface)]'}`}
              style={{ borderColor: 'var(--border-main)' }}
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
        disabled={disabled}
        value={value}
        onChange={(event) => update(event.target.value)}
        className="input-field"
        placeholder={question.type === 'fill_in_blank' ? 'Type the missing word or phrase' : 'Type your answer'}
      />
    );
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--bg-main)' }}>
        <div className="text-center">
          <Loader2 className="w-8 h-8 animate-spin mx-auto" />
          <p className="mt-3 text-sm font-semibold">Loading question bank...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="max-w-6xl mx-auto px-4 py-8 md:px-8">
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-4xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>Question bank</h1>
            <p className="text-sm mt-1 text-[color:var(--text-muted)]">Original practice questions across subjects, topics and difficulty levels.</p>
          </div>
          <Link to="/library" className="btn-secondary py-2 px-4 text-sm inline-flex items-center gap-1">
            <BookOpen size={14} /> Study Library
          </Link>
        </div>

        <p className="text-xs mb-5 rounded-xl border px-4 py-3" style={{ borderColor: 'var(--border-main)' }} data-testid="question-bank-source-note">
          {sourceNote || 'Original practice questions written for this app. They are not official examination-board or past-paper questions.'}
        </p>

        {error && (
          <div className="rounded-xl border p-4 mb-4" style={{ borderColor: 'var(--border-main)' }}>
            <p className="text-sm font-semibold">{error}</p>
            <button type="button" onClick={loadBank} className="underline text-sm font-bold mt-2 inline-flex items-center gap-1">
              <RefreshCw size={12} /> Try again
            </button>
          </div>
        )}

        <div className="card mb-5">
          <div className="flex flex-wrap gap-2 mb-4">
            <button type="button" onClick={() => { setSubject(''); setTopic(''); }} className={`px-3 py-2 rounded-xl border text-xs font-bold ${!subject ? 'bg-[var(--accent-soft)]' : 'bg-[var(--bg-surface)]'}`} style={{ borderColor: 'var(--border-main)' }} data-testid="subject-all">
              All subjects
            </button>
            {subjects.map((item) => (
              <button
                key={item.subject}
                type="button"
                onClick={() => { setSubject(item.subject); setTopic(''); }}
                className={`px-3 py-2 rounded-xl border text-xs font-bold ${subject === item.subject ? 'bg-[var(--accent-soft)]' : 'bg-[var(--bg-surface)]'}`}
                style={{ borderColor: 'var(--border-main)' }}
                data-testid={`subject-${item.subject}`}
              >
                {item.subject} ({item.question_count})
              </button>
            ))}
          </div>

          {topics.length > 0 && (
            <div className="flex flex-wrap gap-2 mb-4">
              <button type="button" onClick={() => setTopic('')} className={`px-3 py-1 rounded-lg border text-xs font-semibold ${!topic ? 'bg-[var(--accent-soft)]' : 'bg-[var(--bg-surface)]'}`} style={{ borderColor: 'var(--border-main)' }}>
                All topics
              </button>
              {topics.map((item) => (
                <button
                  key={item.topic}
                  type="button"
                  onClick={() => setTopic(item.topic)}
                  className={`px-3 py-1 rounded-lg border text-xs font-semibold ${topic === item.topic ? 'bg-[var(--accent-soft)]' : 'bg-[var(--bg-surface)]'}`}
                  style={{ borderColor: 'var(--border-main)' }}
                >
                  {item.topic}
                </button>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <label className="text-sm font-bold md:col-span-2">Search
              <div className="relative mt-1">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" />
                <input className="input-field w-full pl-9" placeholder="Search questions or topics" value={query} onChange={(event) => setQuery(event.target.value)} data-testid="question-search-input" />
              </div>
            </label>
            <label className="text-sm font-bold">Difficulty
              <select className="input-field mt-1 w-full" value={difficulty} onChange={(event) => setDifficulty(event.target.value)} data-testid="difficulty-filter">
                <option value="">All levels</option>
                {['easy', 'medium', 'hard'].map((level) => <option key={level} value={level}>{level}</option>)}
              </select>
            </label>
            <label className="text-sm font-bold">Question type
              <select className="input-field mt-1 w-full" value={questionType} onChange={(event) => setQuestionType(event.target.value)} data-testid="type-filter">
                <option value="">All types</option>
                {Object.entries(TYPE_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
          </div>
          <p className="text-xs mt-3 font-semibold">{filtered.length} question{filtered.length === 1 ? '' : 's'} match these filters.</p>
        </div>

        <div className="card mb-5" data-testid="practice-panel">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-bold" style={{ fontFamily: 'Outfit, sans-serif' }}>Practice set</h2>
              <p className="text-sm">Build a short practice set from the current filters and check your answers.</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button type="button" className="btn-primary py-2 px-4 text-sm inline-flex items-center gap-1" onClick={buildPractice} disabled={loadingPractice} data-testid="build-practice-btn">
                {loadingPractice ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
                {loadingPractice ? 'Building...' : 'Build practice set'}
              </button>
              {practiceQuestions && !practiceResult && (
                <button type="button" className="btn-secondary py-2 px-4 text-sm" onClick={checkPractice} disabled={grading} data-testid="check-practice-btn">
                  {grading ? 'Checking...' : 'Check answers'}
                </button>
              )}
              {practiceQuestions && (
                <button type="button" className="btn-secondary py-2 px-4 text-sm" onClick={() => { setPracticeQuestions(null); setPracticeResult(null); setPracticeAnswers({}); }}>
                  Clear
                </button>
              )}
            </div>
          </div>

          {practiceQuestions && (
            <div className="mt-5 space-y-4" data-testid="practice-questions">
              {practiceResult && (
                <div className="rounded-xl border p-3 text-sm font-semibold" style={{ borderColor: 'var(--border-main)' }}>
                  Score: {practiceResult.correct} / {practiceResult.total_questions} ({practiceResult.accuracy_percent}%)
                </div>
              )}
              {practiceQuestions.map((question, index) => {
                const row = resultById.get(question.id);
                return (
                  <div key={question.id} className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <p className="font-bold">{index + 1}. {question.question}</p>
                      {row && (row.is_correct ? <CheckCircle2 className="w-5 h-5 text-[color:var(--text-main)]" /> : <XCircle className="w-5 h-5 text-[color:var(--danger)]" />)}
                    </div>
                    <p className="text-xs mb-3 opacity-70">{question.subject} · {question.topic}{question.subtopic ? ` · ${question.subtopic}` : ''} · {question.difficulty} · {TYPE_LABELS[question.type] || question.type}</p>
                    {renderInput(question)}
                    {row && (
                      <div className="mt-3 rounded-lg border p-3 text-sm" style={{ borderColor: 'var(--border-main)' }}>
                        <p><span className="font-semibold">Your answer:</span> {row.given_answer || 'No answer'}</p>
                        <p><span className="font-semibold">Correct answer:</span> {row.correct_answer}</p>
                        {row.explanation && <p className="mt-1 opacity-80">{row.explanation}</p>}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="mb-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="text-xl font-bold" style={{ fontFamily: 'Outfit, sans-serif' }}>Browse questions</h2>
          </div>
          {filtered.length === 0 ? (
            <p className="text-sm">No questions match these filters.</p>
          ) : (
            <div className="space-y-3">
              {filtered.map((question) => (
                <div key={question.id} className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-bold">{question.question}</p>
                      <p className="text-xs mt-1 opacity-70">{question.subject} · {question.topic}{question.subtopic ? ` · ${question.subtopic}` : ''} · {question.difficulty} · {TYPE_LABELS[question.type] || question.type}</p>
                    </div>
                    <button
                      type="button"
                      className="btn-secondary py-1 px-3 text-xs inline-flex items-center gap-1"
                      onClick={() => setExpanded((current) => ({ ...current, [question.id]: !current[question.id] }))}
                    >
                      {expanded[question.id] ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                      {expanded[question.id] ? 'Hide answer' : 'Show answer'}
                    </button>
                  </div>
                  {expanded[question.id] && (
                    <div className="mt-3 rounded-lg border p-3 text-sm" style={{ borderColor: 'var(--border-main)' }}>
                      <p><span className="font-semibold">Answer:</span> {question.correct_answer || question.answer || 'See explanation'}</p>
                      {question.explanation && <p className="mt-1 opacity-80">{question.explanation}</p>}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card" data-testid="saved-question-sets">
          <h2 className="text-xl font-bold mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>Saved question sets</h2>
          <p className="text-sm mb-3">Save the currently filtered questions as a reusable set.</p>
          <div className="flex flex-col sm:flex-row gap-2 mb-4">
            <input className="input-field flex-1" placeholder="Question set name" value={setName} maxLength={120} onChange={(event) => setSetName(event.target.value)} data-testid="question-set-name-input" />
            <button type="button" className="btn-primary py-2 px-4 text-sm inline-flex items-center justify-center gap-1" onClick={saveFilteredSet} disabled={savingSet} data-testid="save-question-set-btn">
              <Save size={14} /> {savingSet ? 'Saving...' : 'Save current questions'}
            </button>
          </div>
          {!setsAvailable ? (
            <p className="text-sm">Saved question sets are unavailable right now.</p>
          ) : savedSets.length === 0 ? (
            <p className="text-sm">No saved question sets yet.</p>
          ) : (
            <ul className="space-y-2">
              {savedSets.map((set) => (
                <li key={set.id} className="rounded-xl border px-3 py-2 flex flex-wrap items-center justify-between gap-2" style={{ borderColor: 'var(--border-main)' }}>
                  <div>
                    <p className="font-bold text-sm">{set.name}</p>
                    <p className="text-xs">{Array.isArray(set.questions) ? set.questions.length : 0} questions{set.subject ? ` · ${set.subject}` : ''}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      className="btn-secondary py-1 px-3 text-xs inline-flex items-center gap-1"
                      onClick={() => { setOpenSavedSet(set); setOpenSetAnswers({}); }}
                      data-testid={`open-question-set-${set.id}`}
                    >
                      <BookOpen size={12} /> Open set
                    </button>
                    {typeof questionBankService.deleteSet === 'function' && (
                      <button type="button" className="btn-secondary py-1 px-3 text-xs inline-flex items-center gap-1" onClick={() => deleteSet(set.id)} data-testid={`delete-question-set-${set.id}`}>
                        <Trash2 size={12} /> Delete
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
          {openSavedSet && (
            <div className="mt-5 rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }} data-testid="saved-question-set-panel">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div>
                  <h3 className="text-lg font-bold" style={{ fontFamily: 'Outfit, sans-serif' }}>{openSavedSet.name}</h3>
                  <p className="text-xs">{(openSavedSet.questions || []).length} questions{openSavedSet.subject ? ` · ${openSavedSet.subject}` : ''}</p>
                </div>
                <button type="button" className="btn-secondary py-1 px-3 text-xs" onClick={() => setOpenSavedSet(null)}>Close set</button>
              </div>
              <div className="space-y-3">
                {(openSavedSet.questions || []).map((question, index) => (
                  <div key={question.id || index} className="rounded-lg border p-3" style={{ borderColor: 'var(--border-main)' }}>
                    <p className="font-bold text-sm">{index + 1}. {question.question}</p>
                    <div className="flex flex-wrap gap-2 mt-2">
                      <button
                        type="button"
                        className="btn-secondary py-1 px-3 text-xs"
                        onClick={() => setOpenSetAnswers((current) => ({ ...current, [index]: !current[index] }))}
                      >
                        {openSetAnswers[index] ? 'Hide answer' : 'Show answer'}
                      </button>
                      {openSetAnswers[index] && (
                        <p className="text-sm"><span className="font-semibold">Answer:</span> {question.correct_answer || question.answer || 'See explanation'}</p>
                      )}
                    </div>
                    {openSetAnswers[index] && question.explanation && (
                      <p className="text-sm mt-2 opacity-80">{question.explanation}</p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default QuestionBank;
