import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import { documentService, aiService, quizService } from '../services/api';
import { HelpCircle, Check, X, AlertTriangle } from 'lucide-react';
import { toast } from 'sonner';
import StudyWorkspace from '../components/StudyWorkspace';
import { QUIZ } from '../constants/testIds';

const CHOICE_TYPES = ['multiple_choice', 'true_false'];
const TYPED_TYPES = ['short_answer', 'fill_in_blank'];
const ANSWER_LABELS = ['A', 'B', 'C', 'D'];
// Kept in step with the server: a topic needs at least this many questions
// before a below-threshold score is called out as a weak area.
const WEAK_TOPIC_MIN_QUESTIONS = 2;
const WEAK_TOPIC_THRESHOLD_PERCENT = 70;

// One id per attempt. Retrying a save reuses it so the backend can store the
// attempt exactly once, while a brand new attempt always gets a fresh id.
const createAttemptId = () => {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `attempt-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
};

// Same normalization the server uses to grade, so the local fallback and the
// server agree on whether an answer matches.
const normalizeAnswer = (value) =>
  String(value ?? '')
    .trim()
    .toLowerCase()
    .replace(/\u2019/g, "'")
    .replace(/[^\w\s'./-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();

const asFiniteNumber = (value, fallback = null) => {
  if (value === null || value === undefined || value === '' || typeof value === 'boolean') return fallback;
  const number = typeof value === 'number' ? value : Number(value);
  return Number.isFinite(number) ? number : fallback;
};

const uniqueAnswers = (values) => [...new Set(values.filter(Boolean))];

const answerLabelIndex = (value) => ANSWER_LABELS.indexOf(String(value ?? '').trim().toUpperCase());

const optionsFor = (question) => (Array.isArray(question?.options) ? question.options : []);

// Multiple choice can arrive as a letter ("B") or as the option text, so resolve
// both spellings to the option the student actually sees.
const optionTextFor = (question, value) => {
  const options = optionsFor(question);
  const labelIndex = answerLabelIndex(value);
  if (labelIndex >= 0 && options[labelIndex] !== undefined) return String(options[labelIndex]);
  const expected = normalizeAnswer(value);
  const matchedIndex = options.findIndex((option) => normalizeAnswer(option) === expected);
  return matchedIndex >= 0 ? String(options[matchedIndex]) : String(value ?? '').trim();
};

const expectedAnswers = (question) => {
  if (!question || typeof question !== 'object') return [];
  const type = String(question.type || '').trim().toLowerCase();
  const correctAnswer = question.correct_answer;

  if (type === 'multiple_choice') {
    const options = optionsFor(question);
    const labelIndex = answerLabelIndex(correctAnswer);
    if (labelIndex >= 0) {
      return uniqueAnswers([
        labelIndex < options.length ? normalizeAnswer(options[labelIndex]) : '',
        ANSWER_LABELS[labelIndex].toLowerCase(),
      ]);
    }
    return uniqueAnswers([normalizeAnswer(correctAnswer)]);
  }

  if (type === 'true_false') {
    const label = String(correctAnswer ?? '').trim().toLowerCase();
    return ['true', 'a', 'yes', 'correct'].includes(label)
      ? ['true', 'a', 'yes']
      : ['false', 'b', 'no'];
  }

  const raw = String(question.answer || correctAnswer || '').trim();
  return uniqueAnswers(raw.split(/[|;]/).map(normalizeAnswer));
};

const answerIsCorrect = (question, givenAnswer) => {
  const normalized = normalizeAnswer(givenAnswer);
  if (!normalized) return false;

  const expected = expectedAnswers(question);
  if (!expected.length) return false;
  if (expected.includes(normalized)) return true;

  // Typed answers are hand-written, so an accepted phrase inside a fuller
  // sentence still counts. Choice answers must match exactly.
  const type = String(question?.type || '').trim().toLowerCase();
  if (TYPED_TYPES.includes(type)) {
    return expected.some((candidate) => candidate.length >= 3 && normalized.includes(candidate));
  }
  return false;
};

const canonicalAnswer = (question) => {
  if (!question) return '';
  const type = String(question.type || '').trim().toLowerCase();

  if (type === 'multiple_choice') {
    if (question.correct_answer === undefined || question.correct_answer === null) return '';
    return optionTextFor(question, question.correct_answer);
  }

  if (type === 'true_false') {
    const label = String(question.correct_answer ?? '').trim().toLowerCase();
    return ['true', 'a', 'yes', 'correct'].includes(label) ? 'True' : 'False';
  }

  return String(question.answer || question.correct_answer || '').trim();
};

const correctOptionIndex = (question) => {
  const options = optionsFor(question);
  const labelIndex = answerLabelIndex(question?.correct_answer);
  if (labelIndex >= 0 && options[labelIndex] !== undefined) return labelIndex;
  const expected = normalizeAnswer(question?.correct_answer);
  return options.findIndex((option) => normalizeAnswer(option) === expected);
};

const topicRowsFrom = (rows) => {
  const buckets = new Map();
  rows.forEach((row) => {
    const topic = String(row.topic || 'General').trim() || 'General';
    const key = topic.toLowerCase();
    const bucket = buckets.get(key) || { topic, questions: 0, correct: 0 };
    bucket.questions += 1;
    if (row.is_correct) bucket.correct += 1;
    buckets.set(key, bucket);
  });

  return [...buckets.values()].map((bucket) => ({
    ...bucket,
    accuracy_percent: bucket.questions ? Math.round((bucket.correct / bucket.questions) * 100) : 0,
  }));
};

const normalizeTopicRows = (rows) => {
  if (!Array.isArray(rows)) return [];

  return rows
    .filter((row) => row && typeof row === 'object' && typeof row.topic === 'string' && row.topic.trim())
    .map((row) => {
      const questions = Math.max(0, Math.round(asFiniteNumber(row.questions, 0)));
      const correct = Math.min(questions, Math.max(0, Math.round(asFiniteNumber(row.correct, 0))));
      const reported = asFiniteNumber(row.accuracy_percent);
      const accuracy = reported === null
        ? (questions ? Math.round((correct / questions) * 100) : 0)
        : reported;
      return {
        topic: row.topic.trim(),
        questions,
        correct,
        accuracy_percent: Math.min(100, Math.max(0, Math.round(accuracy))),
      };
    });
};

// One rule for weak topics: enough questions on a topic, below the threshold,
// no duplicates, weakest first.
const deriveWeakTopics = (topicRows) => {
  const seen = new Set();
  return (topicRows || [])
    .filter((row) => row.questions >= WEAK_TOPIC_MIN_QUESTIONS
      && row.accuracy_percent < WEAK_TOPIC_THRESHOLD_PERCENT)
    .filter((row) => {
      const key = row.topic.toLowerCase();
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .sort((a, b) => a.accuracy_percent - b.accuracy_percent || b.questions - a.questions)
    .slice(0, 5)
    .map((row) => ({
      topic: row.topic,
      questions: row.questions,
      correct: row.correct,
      accuracy_percent: row.accuracy_percent,
    }));
};

const summarize = (source, rows, topicRows, saved) => {
  const totalQuestions = rows.length;
  const correct = rows.filter((row) => row.is_correct).length;
  const answered = rows.filter((row) => row.given_answer).length;
  const weakTopics = deriveWeakTopics(topicRows);

  return {
    source,
    saved,
    total_questions: totalQuestions,
    correct,
    // The server counts unanswered questions as incorrect, and so does this.
    incorrect: Math.max(0, totalQuestions - correct),
    answered,
    unanswered: Math.max(0, totalQuestions - answered),
    accuracy_percent: totalQuestions ? Math.round((correct / totalQuestions) * 100) : 0,
    questions: rows,
    by_topic: topicRows,
    weak_topics: weakTopics,
    has_limited_topic_evidence: weakTopics.length === 0
      && topicRows.some((row) => row.questions < WEAK_TOPIC_MIN_QUESTIONS),
  };
};

// Local fallback grading, used only when the server response cannot be used.
const gradeLocally = (questions, answers) => {
  const rows = (questions || []).map((question, index) => {
    const givenAnswer = String(answers?.[index] ?? '').trim();
    return {
      index,
      is_correct: answerIsCorrect(question, givenAnswer),
      given_answer: givenAnswer,
      correct_answer: canonicalAnswer(question),
      explanation: String(question?.explanation || ''),
      topic: String(question?.topic || 'General').trim() || 'General',
    };
  });

  return summarize('local', rows, topicRowsFrom(rows), false);
};

// A defensive wrapper around the server response: it keeps the server's grading
// when that is usable and never trusts a malformed field. Returns null when the
// payload carries no trustworthy grading at all, so the caller can fall back.
const normalizeServerResult = (data, questions, answers) => {
  if (!data || typeof data !== 'object' || Array.isArray(data)) return null;

  const hasGradingData = Array.isArray(data.questions)
    || asFiniteNumber(data.total_questions) !== null
    || asFiniteNumber(data.correct) !== null;
  if (!hasGradingData) return null;

  const serverRows = Array.isArray(data.questions) ? data.questions : [];
  const rows = (questions || []).map((question, index) => {
    const candidate = serverRows.find((row) => row && typeof row === 'object' && asFiniteNumber(row.index) === index)
      || serverRows[index];
    const row = candidate && typeof candidate === 'object' ? candidate : {};
    const givenAnswer = typeof row.given_answer === 'string'
      ? row.given_answer.trim()
      : String(answers?.[index] ?? '').trim();

    return {
      index,
      is_correct: typeof row.is_correct === 'boolean'
        ? row.is_correct
        : answerIsCorrect(question, givenAnswer),
      given_answer: givenAnswer,
      // Show the option text rather than a bare letter, whichever spelling the
      // server used for the correct answer.
      correct_answer: question ? canonicalAnswer(question) : String(row.correct_answer ?? '').trim(),
      explanation: typeof row.explanation === 'string' && row.explanation
        ? row.explanation
        : String(question?.explanation || ''),
      topic: typeof row.topic === 'string' && row.topic.trim()
        ? row.topic.trim()
        : String(question?.topic || 'General').trim() || 'General',
    };
  });

  const reportedTopics = normalizeTopicRows(data.by_topic);
  const topicRows = reportedTopics.length ? reportedTopics : topicRowsFrom(rows);
  return summarize('server', rows, topicRows, data.saved !== false);
};

const Quiz = ({ embedded = false, fixedDocumentId = null, topic = null, enableDraft = false } = {}) => {
  const [searchParams] = useSearchParams();
  const docId = fixedDocumentId || searchParams.get('doc');
  const draftKey = `ai-study-quiz-draft:${docId || 'all'}`;
  const [topicInput, setTopicInput] = useState(topic || searchParams.get('topic') || '');
  const [documents, setDocuments] = useState([]);
  const [selectedDocs, setSelectedDocs] = useState(docId ? [docId] : []);
  const [questionTypes, setQuestionTypes] = useState(['multiple_choice']);
  const [difficulty, setDifficulty] = useState('medium');
  const [numQuestions, setNumQuestions] = useState(8);
  const [quiz, setQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [result, setResult] = useState(null);
  const [showResults, setShowResults] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  // 'idle' | 'saving' | 'saved' | 'unsaved' | 'local'. Kept separate from the
  // grading result so a failed save never masquerades as a saved attempt.
  const [saveState, setSaveState] = useState('idle');
  const [submitNotice, setSubmitNotice] = useState('');
  const [loadingStep, setLoadingStep] = useState(0);
  const [previousAttempts, setPreviousAttempts] = useState([]);
  const [loadingAttempt, setLoadingAttempt] = useState(false);
  // The setup card is shown beside an existing quiz when the student is
  // preparing a replacement, so the current quiz stays visible until a new one
  // has actually been generated.
  const [showSetup, setShowSetup] = useState(false);
  const [confirmReplaceOpen, setConfirmReplaceOpen] = useState(false);
  // Set synchronously on click so a second click in the same tick cannot start
  // another AI request before React has re-rendered the disabled button.
  const generatingRef = useRef(false);
  // Synchronous guards: React state alone cannot stop a second click that lands
  // before the re-render, nor identify a response that belongs to an old quiz.
  const submittingRef = useRef(false);
  const activeQuizIdRef = useRef(null);
  const attemptRef = useRef(null);
  const submitRequestRef = useRef(0);

  useEffect(() => {
    const fetchDocs = async () => {
      try {
        const { data } = await documentService.list();
        setDocuments(data);
      } catch (e) {
        toast.error('Failed to load documents');
      }
    };
    fetchDocs();
  }, []);

  useEffect(() => {
    if (!generating) return undefined;

    const interval = setInterval(() => {
      setLoadingStep((prev) => {
        const next = (prev + 1) % 4;
        return next;
      });
    }, 700);

    return () => clearInterval(interval);
  }, [generating]);

  useEffect(() => {
    if (topic) setTopicInput(topic);
  }, [topic]);

  // Restore an in-progress quiz when the student navigates back to it.
  useEffect(() => {
    if (!enableDraft || typeof window === 'undefined') return;
    try {
      const raw = window.localStorage.getItem(draftKey);
      if (!raw) return;
      const draft = JSON.parse(raw);
      if (!draft?.quiz?.id) return;
      setQuiz(draft.quiz);
      activeQuizIdRef.current = draft.quiz.id;
      setAnswers(draft.answers || {});
      setResult(draft.result || null);
      setShowResults(Boolean(draft.showResults));
      setSaveState(draft.saveState || 'idle');
      if (draft.topicInput) setTopicInput(draft.topicInput);
    } catch (error) {
      // Ignore a corrupted draft; the student can generate a new quiz.
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enableDraft, draftKey]);

  useEffect(() => {
    if (!enableDraft || typeof window === 'undefined' || !quiz?.id) return;
    try {
      window.localStorage.setItem(draftKey, JSON.stringify({
        quiz, answers, result, showResults, saveState, topicInput,
      }));
    } catch (error) {
      // Storage can be full or blocked; the quiz still works in memory.
    }
  }, [enableDraft, draftKey, quiz, answers, result, showResults, saveState, topicInput]);

  useEffect(() => {
    if (typeof quizService?.listAttempts !== 'function') return;
    let active = true;
    quizService.listAttempts()
      .then((response) => {
        if (!active) return;
        const list = response?.data?.attempts || [];
        setPreviousAttempts(Array.isArray(list) ? list.slice(0, 5) : []);
      })
      .catch(() => {});
    return () => { active = false; };
  }, [result]);

  const toggleDoc = (id) => {
    // Inside the revision workspace the document stays fixed to the open one.
    if (embedded) return;
    setSelectedDocs((prev) => (prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]));
  };

  const toggleQuestionType = (type) => {
    setQuestionTypes((prev) => (prev.includes(type) ? prev.filter((t) => t !== type) : [...prev, type]));
  };

  const generateQuiz = async () => {
    if (generatingRef.current || submittingRef.current) return;
    if (selectedDocs.length === 0 || questionTypes.length === 0) {
      toast.error('Please select at least one document and question type');
      return;
    }

    const replacing = Boolean(quiz);
    generatingRef.current = true;
    setGenerating(true);
    setLoadingStep(0);
    try {
      const { data } = await aiService.generateQuiz(selectedDocs, questionTypes, difficulty, numQuestions, topicInput.trim() || null);
      // Only swap the quiz once the new one has arrived, so a failed request
      // leaves the current quiz, answers and results untouched.
      setQuiz(data);
      activeQuizIdRef.current = data?.id ?? null;
      attemptRef.current = null;
      setAnswers({});
      setResult(null);
      setSaveState('idle');
      setSubmitNotice('');
      setShowResults(false);
      setShowSetup(false);
      toast.success(replacing ? 'New quiz ready. Your previous quiz was replaced.' : 'Quiz generated!');
    } catch (e) {
      toast.error(
        replacing
          ? 'Could not generate a new quiz. Your current quiz and results are unchanged.'
          : 'Failed to generate quiz',
      );
    } finally {
      generatingRef.current = false;
      setGenerating(false);
    }
  };

  const retryQuiz = () => {
    if (!quiz || submittingRef.current || generatingRef.current) return;
    attemptRef.current = null;
    setAnswers({});
    setResult(null);
    setShowResults(false);
    setSaveState('idle');
    setSubmitNotice('');
    toast.success('Quiz reset. Try again when ready.');
  };

  const reviewPreviousAttempt = async (attemptId) => {
    if (loadingAttempt || typeof quizService?.getAttempt !== 'function') return;
    setLoadingAttempt(true);
    try {
      const { data } = await quizService.getAttempt(attemptId);
      const rows = Array.isArray(data?.questions) ? data.questions : [];
      if (rows.length === 0) {
        toast.error('This attempt has no saved question details to review.');
        return;
      }
      const restoredQuestions = rows.map((row) => ({
        type: row.type || 'short_answer',
        topic: row.topic || 'General',
        question: row.question,
        options: row.options || [],
        correct_answer: row.correct_answer,
        explanation: row.explanation || '',
      }));
      const restoredAnswers = Object.fromEntries(rows.map((row, index) => [index, row.given_answer || '']));
      setQuiz({ id: data.quiz_id || `attempt-${attemptId}`, quiz_data: { questions: restoredQuestions } });
      activeQuizIdRef.current = data.quiz_id || `attempt-${attemptId}`;
      setAnswers(restoredAnswers);
      setResult(normalizeServerResult(data, restoredQuestions, restoredAnswers) || gradeLocally(restoredQuestions, restoredAnswers));
      setShowResults(true);
      setSaveState('saved');
      setSubmitNotice('');
      setShowSetup(false);
      toast.success('Previous attempt loaded.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not load this attempt.');
    } finally {
      setLoadingAttempt(false);
    }
  };

  const requestNewQuiz = () => {
    if (submittingRef.current) return;
    if (!quiz) {
      setShowSetup(true);
      return;
    }
    setConfirmReplaceOpen(true);
  };

  const questions = quiz?.quiz_data?.questions || [];

  const applyLocalResult = (attemptQuestions, attemptAnswers) => {
    setResult(gradeLocally(attemptQuestions, attemptAnswers));
    setShowResults(true);
    setSaveState('local');
  };

  const submitQuiz = async () => {
    if (!quiz || submittingRef.current || generatingRef.current) return;

    const answeredCount = questions.filter((question, index) => String(answers[index] ?? '').trim()).length;
    if (!answeredCount) {
      // An empty attempt would only ever be recorded as a misleading 0%.
      setSubmitNotice('Answer at least one question before submitting. Unanswered questions count as incorrect.');
      return;
    }

    const quizId = quiz.id;
    const attemptQuestions = questions;
    const submittedAnswers = { ...answers };
    const attemptId = createAttemptId();
    const requestId = submitRequestRef.current + 1;
    submitRequestRef.current = requestId;
    attemptRef.current = { quizId, answers: submittedAnswers, questions: attemptQuestions, attemptId };
    submittingRef.current = true;
    setSubmitting(true);
    setSubmitNotice('');
    setSaveState('saving');

    try {
      const response = await quizService.submitResult(quizId, submittedAnswers, attemptId);
      // A response for a quiz that is no longer active must never overwrite the
      // answers, results or save state of the quiz the student is looking at.
      if (requestId !== submitRequestRef.current || quizId !== activeQuizIdRef.current) return;

      const graded = normalizeServerResult(response?.data, attemptQuestions, submittedAnswers);
      if (!graded) {
        applyLocalResult(attemptQuestions, submittedAnswers);
        toast.error('The graded result could not be read. Showing your checked answers below.');
        return;
      }

      setResult(graded);
      setShowResults(true);
      setSaveState(graded.saved ? 'saved' : 'unsaved');
      toast.success(`You scored ${graded.correct} of ${graded.total_questions} (${graded.accuracy_percent}%)`);
      if (!graded.saved) {
        toast.error('Your score could not be saved, but your results are shown below.');
      }
    } catch (e) {
      if (requestId !== submitRequestRef.current || quizId !== activeQuizIdRef.current) return;
      // Still review the attempt locally instead of losing the student's feedback.
      applyLocalResult(attemptQuestions, submittedAnswers);
      toast.error('Could not save this quiz result. Showing your feedback below.');
    } finally {
      if (requestId === submitRequestRef.current) {
        submittingRef.current = false;
        setSubmitting(false);
      }
    }
  };

  // Re-sends the exact attempt that is already on screen, so saving never costs
  // the student a retake and never creates a second quiz.
  const retrySave = async () => {
    const attempt = attemptRef.current;
    if (!attempt || submittingRef.current) return;

    const fallbackSaveState = saveState === 'local' ? 'local' : 'unsaved';
    const requestId = submitRequestRef.current + 1;
    submitRequestRef.current = requestId;
    submittingRef.current = true;
    setSubmitting(true);
    setSaveState('saving');

    try {
      const response = await quizService.submitResult(attempt.quizId, attempt.answers, attempt.attemptId);
      if (
        requestId !== submitRequestRef.current
        || attempt.quizId !== activeQuizIdRef.current
        || attemptRef.current !== attempt
      ) return;

      const graded = normalizeServerResult(response?.data, attempt.questions, attempt.answers);
      if (!graded) {
        setSaveState(fallbackSaveState);
        toast.error('The saved result could not be read. Your feedback is still shown below.');
        return;
      }

      setResult(graded);
      setSaveState(graded.saved ? 'saved' : 'unsaved');
      if (graded.saved) {
        toast.success('Your quiz result has been saved to your progress history.');
      } else {
        toast.error('The server graded this quiz but could not store the result. Try again later.');
      }
    } catch (e) {
      if (requestId !== submitRequestRef.current || attempt.quizId !== activeQuizIdRef.current) return;
      setSaveState(fallbackSaveState);
      toast.error('Could not save this result. Your feedback is still shown below.');
    } finally {
      if (requestId === submitRequestRef.current) {
        submittingRef.current = false;
        setSubmitting(false);
      }
    }
  };

  const reviewByIndex = new Map((result?.questions || []).map((row) => [row.index, row]));
  const totalQuestions = result?.total_questions ?? questions.length;
  const correctCount = result?.correct ?? 0;
  const incorrectCount = result?.incorrect ?? 0;
  const unansweredCount = result?.unanswered ?? 0;
  const accuracyPercent = result?.accuracy_percent ?? 0;
  const weakTopics = result?.weak_topics || [];
  const showWeakTopicNote = Boolean(result)
    && weakTopics.length === 0
    && result.has_limited_topic_evidence;
  const canRetrySave = saveState === 'local' || saveState === 'unsaved';

  const allTypes = ['multiple_choice', 'true_false', 'fill_in_blank', 'short_answer'];
  const difficulties = ['easy', 'medium', 'hard', 'exam_level'];
  const loadingStages = [
    { label: 'Scanning documents', progress: 20 },
    { label: 'Finding key ideas', progress: 45 },
    { label: 'Drafting quiz questions', progress: 72 },
    { label: 'Checking answers', progress: 94 },
  ];
  const currentStage = loadingStages[loadingStep] || loadingStages[0];
  const selectedDocument = documents.find((doc) => selectedDocs.includes(doc.id)) || null;
  const workspaceTitle = selectedDocs.length > 1
    ? `${selectedDocs.length} documents selected`
    : selectedDocument?.original_filename || 'No document selected';

  const renderAnswerInput = (question, index) => {
    const givenAnswer = answers[index] ?? '';
    const review = reviewByIndex.get(index);

    if (CHOICE_TYPES.includes(question.type) && Array.isArray(question.options)) {
      const expectedIndex = correctOptionIndex(question);
      return (
        <div className="space-y-2 ml-12">
          {question.options.map((option, optIdx) => {
            const isSelected = givenAnswer === option;
            const isExpected = optIdx === expectedIndex;
            let optionClass = 'bg-[var(--bg-surface)] text-[color:var(--text-main)] hover:bg-[var(--bg-subtle)]';
            if (!showResults && isSelected) {
              optionClass = 'bg-[var(--accent)] text-[color:var(--accent-ink)]';
            } else if (showResults && isExpected) {
              optionClass = 'bg-[var(--accent-soft)] text-[color:var(--text-main)]';
            } else if (showResults && isSelected && !isExpected) {
              optionClass = 'bg-[var(--muted-bg)] text-[color:var(--text-main)]';
            }

            return (
              <button
                key={optIdx}
                type="button"
                onClick={() => {
                  if (showResults) return;
                  setSubmitNotice('');
                  setAnswers((prev) => ({ ...prev, [index]: option }));
                }}
                disabled={showResults}
                data-testid={`question-${index}-option-${optIdx}`}
                className={`w-full text-left p-3 rounded-lg border border-[color:var(--border-main)] font-medium transition-all ${optionClass}`}
              >
                <div className="flex items-center justify-between">
                  <span>{option}</span>
                  {showResults && isExpected && <Check className="w-5 h-5 text-[color:var(--text-main)]" strokeWidth={3} />}
                  {showResults && isSelected && !isExpected && <X className="w-5 h-5 text-[color:var(--danger)]" strokeWidth={3} />}
                </div>
              </button>
            );
          })}
        </div>
      );
    }

    return (
      <div className="ml-12">
        <input
          type="text"
          value={givenAnswer}
          onChange={(e) => {
            setSubmitNotice('');
            setAnswers((prev) => ({ ...prev, [index]: e.target.value }));
          }}
          disabled={showResults}
          placeholder={question.type === 'fill_in_blank' ? 'Type the missing word or phrase' : 'Type your answer'}
          className="input-field"
          data-testid={`question-${index}-text-input`}
        />
        {showResults && review && (
          <p className="text-sm text-[color:var(--text-main)] mt-2">
            <span className="font-semibold">Correct answer:</span> {review.correct_answer}
          </p>
        )}
      </div>
    );
  };

  const quizContent = (
    <div className="study-workspace__section">
          {generating && !quiz && (
            <div className="quiz-loading-shell card" data-testid="quiz-loading-state">
              <div className="quiz-loading-header">
                <div className="quiz-badge">AI POWERED</div>
                <div className="quiz-loader-dots" aria-label="Loading">
                  <span />
                  <span />
                  <span />
                </div>
              </div>

              <h2 className="quiz-loading-title">Crafting your quiz</h2>
              <p className="quiz-loading-text">{currentStage.label}</p>

              <div className="quiz-loading-bar">
                <div className="quiz-loading-progress" style={{ width: `${currentStage.progress}%` }} />
              </div>

              <div className="quiz-loading-pills">
                {loadingStages.map((stage, index) => (
                  <span
                    key={stage.label}
                    className={`quiz-loading-pill ${index === loadingStep ? 'active' : ''}`}
                  >
                    {stage.label}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="text-center mb-8">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-[var(--accent-soft)] rounded-2xl border border-[color:var(--border-main)] neo-shadow mb-4">
              <HelpCircle className="w-8 h-8 text-[color:var(--text-main)]" strokeWidth={2.5} />
            </div>
            <h1 className="text-5xl font-bold text-[color:var(--text-main)] tracking-tight mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>
              Quiz Generator
            </h1>
            <p className="text-lg text-[color:var(--text-main)]" style={{ fontFamily: 'DM Sans, sans-serif' }}>
              Test your knowledge with AI-generated quizzes
            </p>
          </div>

          {(!quiz || showSetup) && (
            <div className="card mb-6" data-testid="quiz-setup-card">
              {quiz && (
                <div
                  className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[color:var(--border-main)] bg-[var(--muted-bg)] px-4 py-3"
                  data-testid="quiz-replace-notice"
                >
                  <p className="text-sm font-semibold text-[color:var(--text-main)]">
                    Your current quiz stays available until the new one is ready.
                  </p>
                  <button
                    type="button"
                    onClick={() => setShowSetup(false)}
                    disabled={generating}
                    aria-disabled={generating}
                    className="btn-secondary py-2 px-4 text-sm disabled:opacity-60"
                    data-testid="quiz-cancel-replace-btn"
                  >
                    Keep current quiz
                  </button>
                </div>
              )}
              <div className="space-y-6">
                <div>
                  <label className="block text-sm font-bold text-[color:var(--text-main)] mb-3 uppercase tracking-wide">
                    Select Documents
                  </label>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {documents.map((doc) => (
                      <button
                        key={doc.id}
                        onClick={() => toggleDoc(doc.id)}
                        data-testid={`doc-select-${doc.id}`}
                        className={`p-4 rounded-xl border border-[color:var(--border-main)] font-semibold text-left transition-all truncate ${
                          selectedDocs.includes(doc.id)
                            ? 'bg-[var(--accent)] text-[color:var(--accent-ink)]'
                            : 'bg-[var(--bg-surface)] text-[color:var(--text-main)] hover:-translate-y-1 hover:neo-shadow'
                        }`}
                      >
                        {doc.original_filename}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-bold text-[color:var(--text-main)] mb-3 uppercase tracking-wide">
                    Question Types
                  </label>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    {allTypes.map((type) => (
                      <button
                        key={type}
                        onClick={() => toggleQuestionType(type)}
                        data-testid={`type-${type}-btn`}
                        className={`py-3 px-4 rounded-xl border border-[color:var(--border-main)] font-semibold text-xs transition-all ${
                          questionTypes.includes(type)
                            ? 'bg-[var(--accent-soft)] text-[color:var(--text-main)] neo-shadow'
                            : 'bg-[var(--bg-surface)] text-[color:var(--text-main)] hover:-translate-y-1 hover:neo-shadow'
                        }`}
                      >
                        {type.replace('_', ' ').toUpperCase()}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-bold text-[color:var(--text-main)] mb-3 uppercase tracking-wide">Topic (optional)</label>
                  <input
                    type="text"
                    value={topicInput}
                    onChange={(e) => setTopicInput(e.target.value)}
                    maxLength={120}
                    className="input-field"
                    placeholder="Focus the quiz on a topic, e.g. photosynthesis"
                    data-testid="quiz-topic-input"
                  />
                </div>

                <div className="grid grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-bold text-[color:var(--text-main)] mb-3 uppercase tracking-wide">Difficulty</label>
                    <div className="grid grid-cols-2 gap-2">
                      {difficulties.map((diff) => (
                        <button
                          key={diff}
                          onClick={() => setDifficulty(diff)}
                          data-testid={`difficulty-${diff}-btn`}
                          className={`py-2 px-4 rounded-xl border border-[color:var(--border-main)] font-semibold text-xs transition-all ${
                            difficulty === diff
                              ? 'bg-[var(--accent-soft)] text-[color:var(--text-main)] neo-shadow'
                              : 'bg-[var(--bg-surface)] text-[color:var(--text-main)] hover:-translate-y-1 hover:neo-shadow'
                          }`}
                        >
                          {diff.toUpperCase()}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-bold text-[color:var(--text-main)] mb-3 uppercase tracking-wide">
                      Number of Questions
                    </label>
                    <input
                      type="number"
                      value={numQuestions}
                      onChange={(e) => setNumQuestions(parseInt(e.target.value, 10) || 8)}
                      min="3"
                      max="8"
                      className="input-field"
                      data-testid="num-questions-input"
                    />
                    <p className="text-xs text-[color:var(--text-muted)] mt-2">3 to 8 questions per quiz.</p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={generateQuiz}
                  disabled={generating}
                  aria-busy={generating}
                  className="btn-primary w-full disabled:opacity-60"
                  data-testid="generate-quiz-btn"
                >
                  {generating
                    ? quiz
                      ? 'Generating New Quiz...'
                      : 'Generating Quiz...'
                    : quiz
                      ? 'Generate Replacement Quiz'
                      : 'Generate Quiz'}
                </button>
                {generating && quiz && (
                  <p className="text-sm text-[color:var(--text-muted)]" data-testid="quiz-replace-loading">
                    Creating a new quiz. Your current quiz and results stay here until it is ready.
                    You can cancel once this request finishes.
                  </p>
                )}
              </div>
            </div>
          )}

          {quiz && (
            <div className="space-y-6">
              {showResults && result && (
                <div className="card" data-testid={QUIZ.resultSummary}>
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--text-muted)]">Your result</p>
                      <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                        {correctCount} of {totalQuestions} correct
                      </h2>
                    </div>
                    <span className="badge badge-butter" data-testid={QUIZ.accuracyValue}>
                      {accuracyPercent}% ACCURACY
                    </span>
                  </div>

                  <div className="h-3 bg-[var(--muted-bg)] border border-[color:var(--border-main)] rounded-full overflow-hidden">
                    <div className="h-full bg-[var(--accent)]" style={{ width: `${Math.min(100, accuracyPercent)}%` }} />
                  </div>

                  <div
                    className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm font-semibold text-[color:var(--text-main)]"
                    data-testid={QUIZ.answerBreakdown}
                  >
                    <span>{correctCount} correct</span>
                    <span>{incorrectCount} incorrect</span>
                    <span>{unansweredCount} unanswered</span>
                  </div>
                  {unansweredCount > 0 && (
                    <p className="text-xs text-[color:var(--text-muted)] mt-1">
                      Unanswered questions are counted as incorrect.
                    </p>
                  )}

                  {weakTopics.length > 0 && (
                    <div className="mt-5" data-testid={QUIZ.weakTopics}>
                      <div className="flex items-center gap-2 mb-2">
                        <AlertTriangle className="w-4 h-4 text-[color:var(--text-main)]" strokeWidth={2.5} />
                        <p className="text-xs uppercase tracking-[0.15em] text-[color:var(--text-muted)]">Topics to revise</p>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {weakTopics.map((topic) => (
                          <span key={topic.topic} className="badge badge-peach">
                            {topic.topic} · {topic.accuracy_percent}%
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {showWeakTopicNote && (
                    <p className="text-xs text-[color:var(--text-muted)] mt-5" data-testid={QUIZ.weakTopicsNote}>
                      This quiz has too few questions per topic to judge your strengths, so no
                      topics are flagged yet.
                    </p>
                  )}

                  <div className="mt-5 border-t border-[color:var(--border-main)] pt-4">
                    {saveState === 'saved' && (
                      <p className="text-sm text-[color:var(--text-main)]" data-testid={QUIZ.saveStatus}>
                        Saved to your progress history.
                      </p>
                    )}

                    {(saveState === 'unsaved' || saveState === 'local' || saveState === 'saving') && (
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                        <p className="text-sm text-[color:var(--text-main)]" data-testid={QUIZ.saveStatus}>
                          {saveState === 'saving'
                            ? 'Saving your result...'
                            : saveState === 'local'
                              ? 'These results were checked in your browser because the server could not grade this attempt. They are not in your progress history yet.'
                              : 'Your results are shown above, but this attempt is not in your progress history yet.'}
                        </p>
                        {(canRetrySave || saveState === 'saving') && (
                          <button
                            type="button"
                            onClick={retrySave}
                            disabled={submitting}
                            aria-busy={submitting}
                            className="btn-secondary py-2 px-4 text-sm disabled:opacity-60"
                            data-testid={QUIZ.retrySave}
                          >
                            {submitting ? 'Saving...' : 'Retry Saving Results'}
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              )}

              <div className="card" data-testid="quiz-card">
                <div className="flex items-center justify-between mb-6">
                  <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                    Quiz Questions
                  </h2>
                  <span className="badge badge-butter">{questions.length} QUESTIONS</span>
                </div>

                <div className="space-y-6">
                  {questions.map((q, idx) => {
                    const review = reviewByIndex.get(idx);
                    return (
                      <div key={idx} className="p-6 bg-[var(--bg-subtle)] rounded-xl border border-[color:var(--border-main)]" data-testid={`question-${idx}`}>
                        <div className="flex items-start gap-4 mb-4">
                          <span className="flex-shrink-0 w-8 h-8 bg-[var(--accent)] rounded-lg flex items-center justify-center text-[color:var(--accent-ink)] font-bold border border-[color:var(--border-main)]">
                            {idx + 1}
                          </span>
                          <div className="flex-1">
                            <p className="font-semibold text-[color:var(--text-main)]">{q.question}</p>
                            <div className="flex flex-wrap items-center gap-2 mt-2">
                              {q.topic && <span className="badge badge-mint">{q.topic}</span>}
                              <span className="text-xs uppercase tracking-[0.1em] text-[color:var(--text-muted)]">
                                {String(q.type || '').replace('_', ' ')}
                              </span>
                            </div>
                          </div>
                          {showResults && review && (
                            review.is_correct
                              ? <Check className="w-6 h-6 text-[color:var(--text-main)] flex-shrink-0" strokeWidth={3} />
                              : <X className="w-6 h-6 text-[color:var(--danger)] flex-shrink-0" strokeWidth={3} />
                          )}
                        </div>

                        {renderAnswerInput(q, idx)}

                        {showResults && q.explanation && (
                          <div className="mt-4 ml-12 p-4 bg-[var(--bg-surface)] rounded-lg border border-[color:var(--border-main)]">
                            <p className="text-sm font-semibold text-[color:var(--text-main)] mb-1">Explanation:</p>
                            <p className="text-sm text-[color:var(--text-main)]">{q.explanation}</p>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-wrap gap-4">
                {showResults && (
                  <button
                    type="button"
                    onClick={retryQuiz}
                    disabled={submitting}
                    className="btn-primary flex-1 py-3 disabled:opacity-60"
                    data-testid="retry-quiz-btn"
                  >
                    Retry This Quiz
                  </button>
                )}
                <button
                  type="button"
                  onClick={requestNewQuiz}
                  disabled={submitting}
                  aria-disabled={submitting}
                  className="btn-secondary flex-1 disabled:opacity-60"
                  data-testid="new-quiz-btn"
                >
                  Generate New Quiz
                </button>
                {!showResults && (
                  <button
                    type="button"
                    onClick={submitQuiz}
                    disabled={submitting || generating}
                    aria-busy={submitting}
                    className="btn-primary flex-1 disabled:opacity-60"
                    data-testid="submit-quiz-btn"
                  >
                    {submitting ? 'Checking answers...' : 'Submit Quiz'}
                  </button>
                )}
              </div>

              {submitNotice && !showResults && (
                <p className="text-sm font-semibold text-[color:var(--text-main)]" role="status" data-testid={QUIZ.submitNotice}>
                  {submitNotice}
                </p>
              )}
            </div>
          )}

          {previousAttempts.length > 0 && !showResults && (
            <div className="card" data-testid="quiz-previous-attempts">
              <h3 className="text-lg font-bold text-[color:var(--text-main)] mb-3" style={{ fontFamily: 'Outfit, sans-serif' }}>Previous quiz attempts</h3>
              <ul className="space-y-2">
                {previousAttempts.map((attempt) => (
                  <li key={attempt.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3 py-2" style={{ borderColor: 'var(--border-main)' }}>
                    <span className="text-sm">
                      {attempt.document_name || 'Quiz'} · {attempt.correct ?? 0}/{attempt.total_questions ?? 0} · {attempt.accuracy_percent ?? 0}%
                    </span>
                    <button
                      type="button"
                      className="btn-secondary py-1 px-3 text-xs"
                      onClick={() => reviewPreviousAttempt(attempt.id)}
                      disabled={loadingAttempt}
                      data-testid={`review-quiz-attempt-${attempt.id}`}
                    >
                      {loadingAttempt ? 'Loading...' : 'Review'}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {confirmReplaceOpen && (
            <div
              className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 px-4"
              role="dialog"
              aria-modal="true"
              aria-labelledby="quiz-replace-title"
              aria-describedby="quiz-replace-description"
              data-testid="quiz-replace-dialog"
            >
              <div className="card w-full max-w-md">
                <h2
                  id="quiz-replace-title"
                  className="text-2xl font-bold text-[color:var(--text-main)] mb-3"
                  style={{ fontFamily: 'Outfit, sans-serif' }}
                >
                  Replace this quiz?
                </h2>
                <p id="quiz-replace-description" className="text-[color:var(--text-muted)]">
                  Your current quiz, answers and results stay exactly as they are unless a new quiz
                  generates successfully. Nothing is replaced when a request fails.
                </p>
                <div className="mt-6 flex flex-col gap-3 sm:flex-row">
                  <button
                    type="button"
                    onClick={() => setConfirmReplaceOpen(false)}
                    className="btn-secondary flex-1"
                    data-testid="quiz-replace-cancel-btn"
                  >
                    Keep current quiz
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setConfirmReplaceOpen(false);
                      setShowSetup(true);
                    }}
                    className="btn-primary flex-1"
                    data-testid="quiz-replace-confirm-btn"
                  >
                    Continue
                  </button>
                </div>
              </div>
            </div>
          )}
    </div>
  );

  if (embedded) return quizContent;

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <StudyWorkspace
        document={selectedDocument}
        title={workspaceTitle}
        subtitle="Keep the source material visible while you build and answer your quiz."
        sessionType="Quiz practice"
      >
        {quizContent}
      </StudyWorkspace>
    </div>
  );
};

export default Quiz;
