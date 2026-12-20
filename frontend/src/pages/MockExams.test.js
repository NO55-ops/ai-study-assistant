import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter } from 'react-router-dom';
import { toast } from 'sonner';
import MockExams from './MockExams';
import { mockExamService, documentService } from '../services/api';

jest.mock('../services/api', () => ({
  mockExamService: {
    generate: jest.fn(),
    list: jest.fn(),
    get: jest.fn(),
    startAttempt: jest.fn(),
    saveAttempt: jest.fn(),
    submitAttempt: jest.fn(),
    listAttempts: jest.fn(),
    getAttempt: jest.fn(),
  },
  documentService: { list: jest.fn() },
}));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

const EXAM = {
  id: 'exam-1',
  title: 'Biology practice mock exam',
  duration_minutes: 30,
  difficulty: 'medium',
  question_count: 2,
  created_at: '2026-12-18T10:00:00.000Z',
  exam_data: {
    instructions: 'Answer all questions.',
    source_label: 'original_ai_practice',
    questions: [
      { type: 'multiple_choice', topic: 'Cells', question: 'Which organelle makes ATP?', options: ['Nucleus', 'Mitochondrion', 'Ribosome', 'Vacuole'] },
      { type: 'true_false', topic: 'Cells', question: 'Plant cells have a cell wall.' },
    ],
  },
};

const ATTEMPT = {
  id: 'attempt-1',
  exam_id: 'exam-1',
  exam_title: EXAM.title,
  status: 'in_progress',
  duration_minutes: 30,
  deadline_at: new Date(Date.now() + 10 * 60 * 1000).toISOString(),
  answers: {},
  flags: [],
  total_questions: 2,
  questions: [],
};

const flush = async () => {
  for (let i = 0; i < 4; i += 1) {
    // eslint-disable-next-line no-await-in-loop
    await act(async () => { await Promise.resolve(); });
  }
};

const render = async () => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(<MemoryRouter><MockExams /></MemoryRouter>);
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
  documentService.list.mockResolvedValue({ data: [{ id: 'doc-1', original_filename: 'Biology.pdf' }] });
  mockExamService.list.mockResolvedValue({ data: { mock_exams: [] } });
  mockExamService.listAttempts.mockResolvedValue({ data: { attempts: [] } });
  mockExamService.generate.mockResolvedValue({ data: EXAM });
  mockExamService.get.mockResolvedValue({ data: { ...EXAM, active_attempt: null, attempts: [] } });
  mockExamService.startAttempt.mockResolvedValue({ data: ATTEMPT });
  mockExamService.saveAttempt.mockImplementation((id, answers, flags) => Promise.resolve({ data: { ...ATTEMPT, answers, flags } }));
  mockExamService.submitAttempt.mockImplementation((id, answers, flags) => Promise.resolve({
    data: {
      ...ATTEMPT, status: 'completed', answers, flags, correct: 1, incorrect: 1, accuracy_percent: 50, total_questions: 2,
      weak_topics: [{ topic: 'Cells', accuracy_percent: 50 }],
      questions: [
        { question: 'Which organelle makes ATP?', given_answer: 'Nucleus', correct_answer: 'Mitochondrion', is_correct: false, explanation: 'Mitochondria release energy as ATP.' },
        { question: 'Plant cells have a cell wall.', given_answer: 'True', correct_answer: 'True', is_correct: true, explanation: 'Plant cells have a cellulose cell wall.' },
      ],
    },
  }));
});

afterEach(() => {
  if (rendered) {
    act(() => rendered.root.unmount());
    rendered.container.remove();
    rendered = null;
  }
});

describe('mock exam workflow', () => {
  it('generates an exam, starts it, saves answers, flags and submits to show results', async () => {
    rendered = await render();
    const { container } = rendered;

    await click(byTestId(container, 'generate-mock-exam-btn') || [...container.querySelectorAll('button')].find((b) => b.textContent.includes('Generate mock exam')));

    expect(mockExamService.generate).toHaveBeenCalledWith(expect.objectContaining({
      document_id: 'doc-1', duration_minutes: 30, num_questions: 10, difficulty: 'medium',
    }));
    expect(byTestId(container, 'mock-exam-start')).not.toBeNull();
    expect(byTestId(container, 'mock-exam-start').textContent).toContain('Instructions');

    await click(byTestId(container, 'start-mock-exam-btn'));
    expect(mockExamService.startAttempt).toHaveBeenCalledWith('exam-1');
    expect(byTestId(container, 'mock-exam-runner')).not.toBeNull();
    expect(byTestId(container, 'mock-exam-timer').textContent).toMatch(/\d{2}:\d{2}/);

    const optionButton = [...container.querySelectorAll('button')].find((b) => b.textContent.includes('Mitochondrion'));
    await click(optionButton);
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 700)); });
    expect(mockExamService.saveAttempt).toHaveBeenCalled();

    await click(byTestId(container, 'flag-mock-question-btn'));
    expect(mockExamService.saveAttempt).toHaveBeenCalledWith('attempt-1', expect.any(Object), [0]);

    await click(byTestId(container, 'submit-mock-exam-btn'));
    expect(mockExamService.submitAttempt).toHaveBeenCalledWith('attempt-1', expect.any(Object), [0]);
    const review = byTestId(container, 'mock-exam-review');
    expect(review).not.toBeNull();
    expect(review.textContent).toContain('Mitochondria release energy as ATP.');
    expect(review.textContent).toContain('Topics to revise');

    mockExamService.list.mockClear();
    await click([...review.querySelectorAll('button')].find((b) => b.textContent.includes('Back to mock exams')));
    expect(mockExamService.list).toHaveBeenCalled();
    expect(byTestId(container, 'mock-exam-review')).toBeNull();
    expect(byTestId(container, 'mock-exam-start')).toBeNull();
    expect(container.textContent).toContain('No mock exams yet');
  });
});
