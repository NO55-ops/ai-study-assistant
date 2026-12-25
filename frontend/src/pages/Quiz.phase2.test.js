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
  quizService: {
    submitResult: jest.fn(),
    listAttempts: jest.fn(),
    getAttempt: jest.fn(),
    get: jest.fn(),
  },
}));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));
jest.mock('../components/StudyWorkspace', () => ({
  __esModule: true,
  default: ({ children }) => <div>{children}</div>,
}));

const DOCUMENT = { id: 'doc-1', original_filename: 'Physics.pdf' };
const QUIZ = {
  id: 'quiz-1',
  quiz_data: {
    questions: [
      { type: 'multiple_choice', topic: 'Mechanics', question: 'What is 2+2?', options: ['3', '4', '5', '6'], correct_answer: 'B', explanation: 'Two plus two is four.' },
    ],
  },
};

const flush = async () => {
  for (let i = 0; i < 4; i += 1) {
    // eslint-disable-next-line no-await-in-loop
    await act(async () => { await Promise.resolve(); });
  }
};

const renderQuiz = async (props = {}) => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={['/quiz?doc=doc-1']}>
        <Quiz enableDraft {...props} />
      </MemoryRouter>,
    );
  });
  await flush();
  return { container, root };
};

const byTestId = (container, id) => container.querySelector(`[data-testid="${id}"]`);
const click = async (element) => {
  await act(async () => { element.dispatchEvent(new MouseEvent('click', { bubbles: true })); });
  await flush();
};

let rendered;

beforeEach(() => {
  jest.clearAllMocks();
  window.localStorage.clear();
  documentService.list.mockResolvedValue({ data: [DOCUMENT] });
  quizService.listAttempts.mockResolvedValue({ data: { attempts: [] } });
  quizService.submitResult.mockResolvedValue({
    data: {
      id: 'attempt-1', quiz_id: 'quiz-1', correct: 1, incorrect: 0, accuracy_percent: 100, total_questions: 1, saved: true,
      questions: [{ index: 0, question: 'What is 2+2?', given_answer: '4', correct_answer: '4', is_correct: true, explanation: 'Two plus two is four.', topic: 'Mechanics' }],
      by_topic: [{ topic: 'Mechanics', questions: 1, correct: 1, accuracy_percent: 100 }],
      weak_topics: [],
    },
  });
});

afterEach(() => {
  if (rendered) {
    act(() => rendered.root.unmount());
    rendered.container.remove();
    rendered = null;
  }
  window.localStorage.clear();
});

describe('quiz topic, retry and draft persistence', () => {
  it('sends the chosen topic and retries the same quiz after grading', async () => {
    aiService.generateQuiz.mockResolvedValue({ data: QUIZ });
    rendered = await renderQuiz();
    let { container } = rendered;

    const topicInput = byTestId(container, 'quiz-topic-input');
    const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
    await act(async () => {
      setter.call(topicInput, 'Mechanics');
      topicInput.dispatchEvent(new Event('input', { bubbles: true }));
    });
    await click(byTestId(container, 'generate-quiz-btn'));
    expect(aiService.generateQuiz).toHaveBeenCalledWith(['doc-1'], ['multiple_choice'], 'medium', 8, 'Mechanics');

    await click(byTestId(container, 'question-0-option-1'));
    await click(byTestId(container, 'submit-quiz-btn'));
    expect(quizService.submitResult).toHaveBeenCalledTimes(1);
    expect(byTestId(container, 'retry-quiz-btn')).not.toBeNull();

    await click(byTestId(container, 'retry-quiz-btn'));
    expect(byTestId(container, 'quiz-card')).not.toBeNull();
    expect(byTestId(container, 'question-0-option-1').className).not.toContain('bg-[var(--accent)]');
    expect(aiService.generateQuiz).toHaveBeenCalledTimes(1);
  });

  it('restores an answered quiz after navigating away and back', async () => {
    aiService.generateQuiz.mockResolvedValue({ data: QUIZ });
    rendered = await renderQuiz();
    let { container } = rendered;

    await click(byTestId(container, 'generate-quiz-btn'));
    await click(byTestId(container, 'question-0-option-1'));
    expect(byTestId(container, 'question-0-option-1').className).toContain('bg-[var(--accent)]');

    act(() => rendered.root.unmount());
    container.remove();
    rendered = await renderQuiz();
    container = rendered.container;

    expect(byTestId(container, 'quiz-card')).not.toBeNull();
    expect(byTestId(container, 'question-0-option-1').className).toContain('bg-[var(--accent)]');
    expect(aiService.generateQuiz).toHaveBeenCalledTimes(1);
  });
});
