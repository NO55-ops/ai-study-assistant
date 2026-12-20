/**
 * Grading, results-summary and submission-reliability coverage for the quiz.
 *
 * These tests drive the real Quiz component through the DOM, mocking only the
 * HTTP layer (`services/api`) and the workspace shell, so they exercise the
 * behaviour a student actually sees.
 */
import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter } from 'react-router-dom';
import { toast } from 'sonner';
import Quiz from './Quiz';
import { documentService, aiService, quizService } from '../services/api';

jest.mock('../services/api', () => ({
  documentService: { list: jest.fn(), get: jest.fn(), getFile: jest.fn() },
  aiService: { generateQuiz: jest.fn(), generateSummary: jest.fn(), generateFlashcards: jest.fn() },
  quizService: { submitResult: jest.fn() },
}));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

jest.mock('../components/StudyWorkspace', () => ({
  __esModule: true,
  default: ({ children }) => <div>{children}</div>,
}));

const DOCUMENT = { id: 'doc-1', original_filename: 'Physics.pdf' };

const question = (overrides = {}) => ({
  type: 'multiple_choice',
  topic: 'Mechanics',
  question: 'What is 2+2?',
  options: ['3', '4', '5', '6'],
  correct_answer: 'B',
  explanation: 'Two plus two is four.',
  ...overrides,
});

const buildQuiz = (id, questions) => ({ id, quiz_data: { questions: [].concat(questions) } });

const gradedRow = (index, isCorrect, overrides = {}) => ({
  index,
  is_correct: isCorrect,
  given_answer: isCorrect ? '4' : '3',
  correct_answer: 'B',
  explanation: '',
  ...overrides,
});

const deferred = () => {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
};

const flush = async () => {
  await act(async () => {
    await Promise.resolve();
  });
};

const renderQuiz = async () => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={['/quiz?doc=doc-1']}>
        <Quiz />
      </MemoryRouter>,
    );
  });
  await flush();
  return { container, root };
};

const byTestId = (container, id) => container.querySelector(`[data-testid="${id}"]`);

const click = (element) =>
  act(async () => {
    element.dispatchEvent(new MouseEvent('click', { bubbles: true }));
  });

const typeInto = (input, text) =>
  act(async () => {
    const setValue = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
    setValue.call(input, text);
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });

const chooseOption = (container, questionIndex, optionIndex) =>
  click(byTestId(container, `question-${questionIndex}-option-${optionIndex}`));

const startQuiz = async (quiz) => {
  aiService.generateQuiz.mockResolvedValueOnce({ data: quiz });
  rendered = await renderQuiz();
  await click(byTestId(rendered.container, 'generate-quiz-btn'));
  await flush();
  return rendered.container;
};

const submit = async (container) => {
  await click(byTestId(container, 'submit-quiz-btn'));
  await flush();
};

let rendered;

beforeEach(() => {
  jest.clearAllMocks();
  documentService.list.mockResolvedValue({ data: [DOCUMENT] });
});

afterEach(() => {
  if (rendered) {
    const { root, container } = rendered;
    act(() => root.unmount());
    container.remove();
    rendered = null;
  }
});

describe('quiz submission and grading', () => {
  it('submits the selected answers and shows the server-graded summary', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockResolvedValueOnce({
      data: {
        saved: true,
        total_questions: 1,
        correct: 1,
        accuracy_percent: 100,
        questions: [gradedRow(0, true)],
        by_topic: [{ topic: 'Mechanics', questions: 1, correct: 1, accuracy_percent: 100 }],
        weak_topics: [],
      },
    });

    await chooseOption(container, 0, 1);
    await submit(container);

    expect(quizService.submitResult).toHaveBeenCalledWith('quiz-1', { 0: '4' }, expect.any(String));
    expect(byTestId(container, 'quiz-result-summary')).not.toBeNull();
    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('100% ACCURACY');
    expect(toast.success).toHaveBeenCalledWith('You scored 1 of 1 (100%)');
    expect(byTestId(container, 'quiz-save-status').textContent).toContain('Saved to your progress history');
  });

  it('marks answers correct and incorrect from the graded rows', async () => {
    const container = await startQuiz(
      buildQuiz('quiz-1', [question(), question({ question: 'What is 3+3?', correct_answer: 'D', options: ['3', '4', '5', '6'] })]),
    );
    quizService.submitResult.mockResolvedValueOnce({
      data: {
        saved: true,
        total_questions: 2,
        correct: 1,
        accuracy_percent: 50,
        questions: [gradedRow(0, true), gradedRow(1, false, { given_answer: '4', correct_answer: 'D' })],
      },
    });

    await chooseOption(container, 0, 1);
    await chooseOption(container, 1, 1);
    await submit(container);

    const breakdown = byTestId(container, 'quiz-answer-breakdown').textContent;
    expect(breakdown).toContain('1 correct');
    expect(breakdown).toContain('1 incorrect');
    expect(breakdown).toContain('0 unanswered');
    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('50% ACCURACY');
  });

  it('accepts a multiple-choice answer whose correct value is a letter or the option text', async () => {
    const container = await startQuiz(
      buildQuiz('quiz-1', [
        question({ correct_answer: 'B' }),
        question({ question: 'What is 2+3?', correct_answer: '5', options: ['3', '4', '5', '6'] }),
      ]),
    );
    quizService.submitResult.mockRejectedValueOnce(new Error('offline'));

    await chooseOption(container, 0, 1);
    await chooseOption(container, 1, 2);
    await submit(container);

    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('100% ACCURACY');
    expect(byTestId(container, 'quiz-answer-breakdown').textContent).toContain('2 correct');
  });

  it('grades true/false answers without treating "False" as a truthy string', async () => {
    const container = await startQuiz(
      buildQuiz('quiz-1', [
        question({
          type: 'true_false',
          question: 'Water boils at 50C.',
          options: ['True', 'False'],
          correct_answer: 'B',
        }),
      ]),
    );
    quizService.submitResult.mockRejectedValueOnce(new Error('offline'));

    await chooseOption(container, 0, 1);
    await submit(container);

    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('100% ACCURACY');
    expect(toast.error).toHaveBeenCalledWith('Could not save this quiz result. Showing your feedback below.');
  });

  it('grades fill-in-the-blank answers ignoring case and surrounding whitespace', async () => {
    const container = await startQuiz(
      buildQuiz('quiz-1', [
        question({
          type: 'fill_in_blank',
          question: 'Plants make food using ___.',
          options: undefined,
          correct_answer: undefined,
          answer: 'photosynthesis',
        }),
      ]),
    );
    quizService.submitResult.mockRejectedValueOnce(new Error('offline'));

    await typeInto(byTestId(container, 'question-0-text-input'), '  Photosynthesis  ');
    await submit(container);

    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('100% ACCURACY');
  });

  it('counts unanswered questions as incorrect and keeps the totals consistent', async () => {
    const container = await startQuiz(
      buildQuiz('quiz-1', [question(), question({ question: 'Second?' }), question({ question: 'Third?' })]),
    );
    quizService.submitResult.mockRejectedValueOnce(new Error('offline'));

    await chooseOption(container, 0, 1);
    await chooseOption(container, 1, 0);
    await submit(container);

    const breakdown = byTestId(container, 'quiz-answer-breakdown').textContent;
    expect(breakdown).toContain('1 correct');
    expect(breakdown).toContain('2 incorrect');
    expect(breakdown).toContain('1 unanswered');
    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('33% ACCURACY');
  });
});

describe('quiz result API handling', () => {
  it('falls back to local grading when the request fails, keeping the attempt on screen', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockRejectedValueOnce(new Error('network down'));

    await chooseOption(container, 0, 1);
    await submit(container);

    expect(byTestId(container, 'quiz-result-summary')).not.toBeNull();
    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('100% ACCURACY');
    expect(byTestId(container, 'quiz-save-status').textContent).toContain('checked in your browser');
    expect(byTestId(container, 'quiz-retry-save-btn')).not.toBeNull();
  });

  it('reports an unsaved attempt when the server returns saved: false', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockResolvedValueOnce({
      data: {
        saved: false,
        total_questions: 1,
        correct: 0,
        accuracy_percent: 0,
        questions: [gradedRow(0, false, { given_answer: '4' })],
      },
    });

    await chooseOption(container, 0, 1);
    await submit(container);

    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('0% ACCURACY');
    expect(byTestId(container, 'quiz-save-status').textContent).toContain('not in your progress history yet');
    expect(byTestId(container, 'quiz-retry-save-btn')).not.toBeNull();
    expect(toast.error).toHaveBeenCalledWith('Your score could not be saved, but your results are shown below.');
  });

  it.each([
    ['a null payload', { data: null }],
    ['an empty object', { data: {} }],
    ['unexpected field types', { data: { correct: 'lots', total_questions: null, accuracy_percent: 'abc', questions: 'nope' } }],
    ['a missing response body', undefined],
  ])('falls back to local grading for %s instead of showing broken numbers', async (_label, response) => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockResolvedValueOnce(response);

    await chooseOption(container, 0, 1);
    await submit(container);

    const summary = byTestId(container, 'quiz-result-summary').textContent;
    expect(summary).not.toMatch(/NaN|undefined/);
    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('100% ACCURACY');
    expect(byTestId(container, 'quiz-save-status').textContent).toContain('checked in your browser');
    expect(byTestId(container, 'quiz-retry-save-btn')).not.toBeNull();
  });

  it('rebuilds malformed per-question rows without losing the quiz result', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', [question(), question({ question: 'Second?' })]));
    quizService.submitResult.mockResolvedValueOnce({
      data: { saved: true, total_questions: 2, correct: 1, questions: [null, { index: 1 }], by_topic: 'not-an-array' },
    });

    await chooseOption(container, 0, 1);
    await chooseOption(container, 1, 3);
    await submit(container);

    const summary = byTestId(container, 'quiz-result-summary').textContent;
    expect(summary).not.toMatch(/NaN|undefined/);
    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('50% ACCURACY');
    expect(byTestId(container, 'quiz-answer-breakdown').textContent).toContain('1 correct');
  });
});

describe('quiz submission protection', () => {
  it('sends only one submission when Submit is clicked repeatedly', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    const pending = deferred();
    quizService.submitResult.mockReturnValueOnce(pending.promise);

    await chooseOption(container, 0, 1);
    const submitButton = byTestId(container, 'submit-quiz-btn');
    await act(async () => {
      submitButton.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      submitButton.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    await click(submitButton);

    expect(quizService.submitResult).toHaveBeenCalledTimes(1);
    expect(submitButton.disabled).toBe(true);
    expect(submitButton.textContent).toContain('Checking answers...');

    await act(async () => {
      pending.resolve({
        data: { saved: true, total_questions: 1, correct: 1, accuracy_percent: 100, questions: [gradedRow(0, true)] },
      });
    });
    await flush();

    expect(byTestId(container, 'quiz-result-summary')).not.toBeNull();
    expect(byTestId(container, 'quiz-save-status').textContent).toContain('Saved');
  });

  it('does not allow the quiz to be replaced while a submission is in flight', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    const pending = deferred();
    quizService.submitResult.mockReturnValueOnce(pending.promise);

    await chooseOption(container, 0, 1);
    await submit(container);

    const newQuizButton = byTestId(container, 'new-quiz-btn');
    expect(newQuizButton.disabled).toBe(true);
    await click(newQuizButton);
    expect(byTestId(container, 'quiz-replace-dialog')).toBeNull();
    expect(byTestId(container, 'quiz-setup-card')).toBeNull();
    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 2+2?');

    await act(async () => {
      pending.resolve({
        data: { saved: true, total_questions: 1, correct: 1, accuracy_percent: 100, questions: [gradedRow(0, true)] },
      });
    });
    await flush();

    expect(byTestId(container, 'quiz-result-summary')).not.toBeNull();
  });

  it('refuses a submission for a quiz that is being replaced, so no stale grade can land', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));

    await chooseOption(container, 0, 1);
    await click(byTestId(container, 'new-quiz-btn'));
    await flush();
    await click(byTestId(container, 'quiz-replace-confirm-btn'));
    await flush();

    const pendingGeneration = deferred();
    aiService.generateQuiz.mockReturnValueOnce(pendingGeneration.promise);
    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();

    const submitButton = byTestId(container, 'submit-quiz-btn');
    expect(submitButton.disabled).toBe(true);
    await click(submitButton);
    expect(quizService.submitResult).not.toHaveBeenCalled();

    await act(async () => {
      pendingGeneration.resolve({ data: buildQuiz('quiz-2', question({ question: 'What is 3+3?' })) });
    });
    await flush();

    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 3+3?');
    expect(byTestId(container, 'quiz-result-summary')).toBeNull();
    expect(quizService.submitResult).not.toHaveBeenCalled();
  });

  it('restores the submit control after a failed submission and keeps the answers', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockRejectedValueOnce(new Error('offline'));

    await chooseOption(container, 0, 1);
    await submit(container);

    // The local fallback keeps the reviewed attempt instead of pretending to save it.
    expect(byTestId(container, 'quiz-save-status').textContent).toContain('not in your progress history yet');
    expect(byTestId(container, 'quiz-retry-save-btn').disabled).toBe(false);

    quizService.submitResult.mockResolvedValueOnce({
      data: { saved: true, total_questions: 1, correct: 1, accuracy_percent: 100, questions: [gradedRow(0, true)] },
    });
    await click(byTestId(container, 'quiz-retry-save-btn'));
    await flush();

    expect(quizService.submitResult).toHaveBeenCalledTimes(2);
    expect(byTestId(container, 'quiz-save-status').textContent).toContain('Saved to your progress history');
  });
});

describe('quiz result retry', () => {
  it('retries saving with the same quiz and answers, then confirms the save', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockRejectedValueOnce(new Error('offline'));

    await chooseOption(container, 0, 1);
    await submit(container);

    quizService.submitResult.mockResolvedValueOnce({
      data: { saved: true, total_questions: 1, correct: 1, accuracy_percent: 100, questions: [gradedRow(0, true)] },
    });
    await click(byTestId(container, 'quiz-retry-save-btn'));
    await flush();

    expect(quizService.submitResult).toHaveBeenNthCalledWith(1, 'quiz-1', { 0: '4' }, expect.any(String));
    expect(quizService.submitResult).toHaveBeenNthCalledWith(2, 'quiz-1', { 0: '4' }, expect.any(String));
    // The retry must reuse the original attempt id so the server cannot store
    // the same attempt twice.
    const firstAttemptId = quizService.submitResult.mock.calls[0][2];
    const retryAttemptId = quizService.submitResult.mock.calls[1][2];
    expect(firstAttemptId).toBeTruthy();
    expect(retryAttemptId).toBe(firstAttemptId);
    expect(toast.success).toHaveBeenCalledWith('Your quiz result has been saved to your progress history.');
    expect(byTestId(container, 'quiz-save-status').textContent).toContain('Saved to your progress history');
    expect(byTestId(container, 'quiz-retry-save-btn')).toBeNull();
  });

  it('keeps the reviewed attempt when the retry fails again', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockRejectedValueOnce(new Error('offline'));

    await chooseOption(container, 0, 1);
    await submit(container);

    quizService.submitResult.mockRejectedValueOnce(new Error('still offline'));
    await click(byTestId(container, 'quiz-retry-save-btn'));
    await flush();

    expect(byTestId(container, 'quiz-accuracy-value').textContent).toBe('100% ACCURACY');
    expect(byTestId(container, 'quiz-save-status').textContent).toContain('not in your progress history yet');
    expect(byTestId(container, 'quiz-retry-save-btn').disabled).toBe(false);
    expect(toast.error).toHaveBeenCalledWith('Could not save this result. Your feedback is still shown below.');
  });

  it('converts an unsaved server result into a saved one on retry', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockResolvedValueOnce({
      data: { saved: false, total_questions: 1, correct: 1, accuracy_percent: 100, questions: [gradedRow(0, true)] },
    });

    await chooseOption(container, 0, 1);
    await submit(container);
    expect(byTestId(container, 'quiz-retry-save-btn')).not.toBeNull();

    quizService.submitResult.mockResolvedValueOnce({
      data: { saved: true, total_questions: 1, correct: 1, accuracy_percent: 100, questions: [gradedRow(0, true)] },
    });
    await click(byTestId(container, 'quiz-retry-save-btn'));
    await flush();

    expect(byTestId(container, 'quiz-save-status').textContent).toContain('Saved to your progress history');
  });

  it('does not fire a second retry while one is already in flight', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockRejectedValueOnce(new Error('offline'));

    await chooseOption(container, 0, 1);
    await submit(container);

    const pendingRetry = deferred();
    quizService.submitResult.mockReturnValueOnce(pendingRetry.promise);
    const retryButton = byTestId(container, 'quiz-retry-save-btn');
    await act(async () => {
      retryButton.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      retryButton.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    await click(retryButton);

    expect(quizService.submitResult).toHaveBeenCalledTimes(2);
    expect(retryButton.disabled).toBe(true);

    await act(async () => {
      pendingRetry.resolve({
        data: { saved: true, total_questions: 1, correct: 1, accuracy_percent: 100, questions: [gradedRow(0, true)] },
      });
    });
    await flush();

    expect(byTestId(container, 'quiz-save-status').textContent).toContain('Saved to your progress history');
  });
});

describe('empty attempts', () => {
  it('blocks an empty submission and explains why, without calling the API', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));

    await submit(container);

    expect(quizService.submitResult).not.toHaveBeenCalled();
    expect(byTestId(container, 'quiz-submit-notice').textContent).toContain('Answer at least one question');
    expect(byTestId(container, 'quiz-result-summary')).toBeNull();

    // The student can carry on answering after the notice appears.
    await chooseOption(container, 0, 1);
    expect(byTestId(container, 'quiz-submit-notice')).toBeNull();

    quizService.submitResult.mockResolvedValueOnce({
      data: { saved: true, total_questions: 1, correct: 1, accuracy_percent: 100, questions: [gradedRow(0, true)] },
    });
    await submit(container);
    expect(quizService.submitResult).toHaveBeenCalledWith('quiz-1', { 0: '4' }, expect.any(String));
  });
});

describe('weak topic analysis', () => {
  it('reports a weak topic when a topic has enough evidence', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', [question(), question({ question: 'Second?' })]));
    quizService.submitResult.mockResolvedValueOnce({
      data: {
        saved: true,
        total_questions: 2,
        correct: 1,
        accuracy_percent: 50,
        questions: [gradedRow(0, true), gradedRow(1, false)],
        by_topic: [{ topic: 'Mechanics', questions: 2, correct: 1, accuracy_percent: 50 }],
      },
    });

    await chooseOption(container, 0, 1);
    await chooseOption(container, 1, 0);
    await submit(container);

    expect(byTestId(container, 'quiz-weak-topics').textContent).toContain('Mechanics · 50%');
    expect(byTestId(container, 'quiz-weak-topics-note')).toBeNull();
  });

  it('does not flag a topic from a single question', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockResolvedValueOnce({
      data: {
        saved: true,
        total_questions: 1,
        correct: 0,
        accuracy_percent: 0,
        questions: [gradedRow(0, false, { given_answer: '3' })],
        by_topic: [{ topic: 'Mechanics', questions: 1, correct: 0, accuracy_percent: 0 }],
      },
    });

    await chooseOption(container, 0, 0);
    await submit(container);

    expect(byTestId(container, 'quiz-weak-topics')).toBeNull();
    expect(byTestId(container, 'quiz-weak-topics-note').textContent).toContain('too few questions per topic');
  });

  it('deduplicates repeated topic rows and keeps the weakest first', async () => {
    const container = await startQuiz(
      buildQuiz('quiz-1', [question(), question({ question: 'Second?' }), question({ question: 'Third?' })]),
    );
    quizService.submitResult.mockResolvedValueOnce({
      data: {
        saved: true,
        total_questions: 3,
        correct: 0,
        accuracy_percent: 0,
        questions: [gradedRow(0, false), gradedRow(1, false), gradedRow(2, false)],
        by_topic: [
          { topic: 'Mechanics', questions: 2, correct: 1, accuracy_percent: 50 },
          { topic: 'Mechanics', questions: 2, correct: 0, accuracy_percent: 0 },
          { topic: 'Optics', questions: 2, correct: 0, accuracy_percent: 0 },
        ],
      },
    });

    await chooseOption(container, 0, 0);
    await chooseOption(container, 1, 0);
    await chooseOption(container, 2, 0);
    await submit(container);

    const chips = byTestId(container, 'quiz-weak-topics').textContent;
    expect(chips.match(/Mechanics/g)).toHaveLength(1);
    expect(chips).toContain('Optics');
  });
});

describe('quiz replacement preserves graded results', () => {
  it('keeps the current quiz and results when a replacement fails, and only swaps after success', async () => {
    const container = await startQuiz(buildQuiz('quiz-1', question()));
    quizService.submitResult.mockResolvedValueOnce({
      data: {
        correct: 1,
        total_questions: 1,
        accuracy_percent: 100,
        saved: true,
        questions: [{ index: 0, is_correct: true, given_answer: '4', correct_answer: '4', explanation: '' }],
        weak_topics: [],
      },
    });

    await chooseOption(container, 0, 1);
    await submit(container);

    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 2+2?');
    expect(byTestId(container, 'quiz-result-summary')).not.toBeNull();

    await click(byTestId(container, 'new-quiz-btn'));
    await flush();
    expect(byTestId(container, 'quiz-replace-dialog')).not.toBeNull();
    expect(byTestId(container, 'quiz-card')).not.toBeNull();
    expect(byTestId(container, 'quiz-result-summary')).not.toBeNull();

    await click(byTestId(container, 'quiz-replace-confirm-btn'));
    await flush();
    expect(byTestId(container, 'quiz-setup-card')).not.toBeNull();
    expect(byTestId(container, 'quiz-card')).not.toBeNull();
    expect(byTestId(container, 'quiz-result-summary')).not.toBeNull();

    aiService.generateQuiz.mockRejectedValueOnce(new Error('AI unavailable'));
    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();

    expect(toast.error).toHaveBeenCalledWith(
      'Could not generate a new quiz. Your current quiz and results are unchanged.',
    );
    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 2+2?');
    expect(byTestId(container, 'quiz-result-summary')).not.toBeNull();

    aiService.generateQuiz.mockResolvedValueOnce({ data: buildQuiz('quiz-2', question({ question: 'What is 3+3?' })) });
    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();

    expect(aiService.generateQuiz).toHaveBeenCalledTimes(3);
    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 3+3?');
    expect(byTestId(container, 'quiz-card').textContent).not.toContain('What is 2+2?');
    expect(byTestId(container, 'quiz-result-summary')).toBeNull();
    expect(byTestId(container, 'quiz-setup-card')).toBeNull();
    expect(toast.success).toHaveBeenCalledWith('New quiz ready. Your previous quiz was replaced.');
  });
});
