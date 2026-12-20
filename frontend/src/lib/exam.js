// Shared helpers for mock exams and practice-test interfaces.

export const formatSeconds = (seconds) => {
  const safe = Math.max(0, Math.floor(Number(seconds) || 0));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
};

export const secondsUntil = (deadlineAt, now = Date.now()) => {
  const deadline = Date.parse(deadlineAt || '');
  if (!Number.isFinite(deadline)) return 0;
  return Math.max(0, Math.ceil((deadline - now) / 1000));
};

export const optionLetter = (index) => ['A', 'B', 'C', 'D'][index] || '';

export const answerIsCorrectChoice = (question, given) => {
  if (!question) return false;
  const options = Array.isArray(question.options) ? question.options : [];
  const type = String(question.type || '').toLowerCase();
  const value = String(given ?? '').trim();
  if (!value) return false;
  if (type === 'multiple_choice') {
    const label = String(question.correct_answer || '').trim().toUpperCase();
    if (value.toUpperCase() === label) return true;
    const index = label.charCodeAt(0) - 65;
    return index >= 0 && index < options.length && value === options[index];
  }
  if (type === 'true_false') {
    return value.toLowerCase() === String(question.correct_answer || '').trim().toLowerCase();
  }
  return false;
};
