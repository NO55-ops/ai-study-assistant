import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter } from 'react-router-dom';
import Tests from './Tests';
import { quizService, mockExamService } from '../services/api';

jest.mock('../services/api', () => ({
  quizService: {
    listAttempts: jest.fn(),
    getAttempt: jest.fn(),
    getPerformance: jest.fn(),
    submitResult: jest.fn(),
  },
  mockExamService: {
    list: jest.fn(),
    listAttempts: jest.fn(),
    getAttempt: jest.fn(),
  },
  documentService: { list: jest.fn() },
  aiService: { generateQuiz: jest.fn() },
}));

jest.mock('./MockExams', () => () => <div data-testid="mock-exams-panel">Mock exams panel</div>);
jest.mock('./Quiz', () => ({ embedded }) => <div data-testid="quiz-panel">{embedded ? 'Embedded quiz' : 'Quiz'}</div>);
jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

const flush = async () => {
  for (let i = 0; i < 4; i += 1) {
    // eslint-disable-next-line no-await-in-loop
    await act(async () => { await Promise.resolve(); });
  }
};

const render = async (entry = '/tests') => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(<MemoryRouter initialEntries={[entry]}><Tests /></MemoryRouter>);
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
  quizService.listAttempts.mockResolvedValue({
    data: { attempts: [{ id: 'q-attempt-1', quiz_id: 'quiz-1', document_name: 'Biology.pdf', correct: 2, total_questions: 3, accuracy_percent: 67, completed_at: '2026-12-18T10:00:00.000Z' }] },
  });
  quizService.getPerformance.mockResolvedValue({ data: { average_accuracy: 67, weak_topics: [{ topic: 'Cells', accuracy_percent: 50 }] } });
  quizService.getAttempt.mockResolvedValue({
    data: {
      id: 'q-attempt-1', quiz_id: 'quiz-1', correct: 2, total_questions: 3, accuracy_percent: 67, status: 'completed',
      questions: [{ question: 'What is a cell?', given_answer: 'Basic unit', correct_answer: 'Basic unit', is_correct: true, explanation: 'Cells are the basic unit of life.' }],
    },
  });
  mockExamService.listAttempts.mockResolvedValue({
    data: { attempts: [{ id: 'm-attempt-1', exam_title: 'Physics mock', status: 'completed', correct: 4, total_questions: 5, accuracy_percent: 80, created_at: '2026-12-17T10:00:00.000Z' }] },
  });
  mockExamService.getAttempt.mockResolvedValue({
    data: { id: 'm-attempt-1', exam_title: 'Physics mock', status: 'completed', correct: 4, total_questions: 5, accuracy_percent: 80, questions: [] },
  });
});

afterEach(() => {
  if (rendered) {
    act(() => rendered.root.unmount());
    rendered.container.remove();
    rendered = null;
  }
});

describe('Tests section', () => {
  it('has separate areas for quizzes and mock exams', async () => {
    rendered = await render('/tests');
    let { container } = rendered;
    expect(byTestId(container, 'tests-quizzes')).not.toBeNull();
    expect(byTestId(container, 'quiz-panel').textContent).toContain('Embedded quiz');

    await click(byTestId(container, 'tests-tab-mock-exams'));
    expect(byTestId(container, 'tests-mock-exams')).not.toBeNull();
    expect(byTestId(container, 'mock-exams-panel')).not.toBeNull();
  });

  it('lists quiz and mock exam attempts and opens a quiz review', async () => {
    rendered = await render('/tests?tab=attempts');
    const { container } = rendered;

    expect(quizService.listAttempts).toHaveBeenCalled();
    expect(mockExamService.listAttempts).toHaveBeenCalled();
    expect(byTestId(container, 'review-attempt-q-attempt-1')).not.toBeNull();
    expect(byTestId(container, 'review-attempt-m-attempt-1')).not.toBeNull();

    await click(byTestId(container, 'review-attempt-q-attempt-1'));
    expect(quizService.getAttempt).toHaveBeenCalledWith('q-attempt-1');
    const panel = byTestId(container, 'attempt-review-panel');
    expect(panel).not.toBeNull();
    expect(panel.textContent).toContain('Cells are the basic unit of life.');
  });

  it('shows results and performance summaries', async () => {
    rendered = await render('/tests?tab=performance');
    const { container } = rendered;

    const panel = byTestId(container, 'tests-performance');
    expect(panel).not.toBeNull();
    expect(panel.textContent).toContain('Quiz attempts');
    expect(panel.textContent).toContain('Mock exams completed');
    expect(panel.textContent).toContain('80%');
    expect(panel.textContent).toContain('Cells');
  });
});
