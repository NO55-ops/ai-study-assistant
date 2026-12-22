import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter } from 'react-router-dom';
import { toast } from 'sonner';
import QuestionBank from './QuestionBank';
import { questionBankService } from '../services/api';

jest.mock('../services/api', () => ({
  questionBankService: {
    listSubjects: jest.fn(),
    listQuestions: jest.fn(),
    practiceSet: jest.fn(),
    grade: jest.fn(),
    listSets: jest.fn(),
    createSet: jest.fn(),
    deleteSet: jest.fn(),
  },
}));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

const QUESTIONS = [
  {
    id: 'bio-1', subject: 'Biology', topic: 'Cells', subtopic: 'Organelles', difficulty: 'easy',
    type: 'multiple_choice', question: 'Which organelle makes ATP?', options: ['Nucleus', 'Mitochondrion', 'Ribosome', 'Vacuole'],
    correct_answer: 'B', explanation: 'Mitochondria release energy as ATP.',
  },
  {
    id: 'phys-1', subject: 'Physics', topic: 'Electricity', subtopic: "Ohm's law", difficulty: 'medium',
    type: 'short_answer', question: 'A 12 V battery drives 3 A through a resistor. What is its resistance in ohms?',
    answer: '4', explanation: 'R = V / I = 12 / 3 = 4 ohms.',
  },
];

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
    root.render(<MemoryRouter><QuestionBank /></MemoryRouter>);
  });
  await flush();
  return { container, root };
};

const byTestId = (container, id) => container.querySelector(`[data-testid="${id}"]`);
const click = async (element) => {
  await act(async () => { element.dispatchEvent(new MouseEvent('click', { bubbles: true })); });
  await flush();
};
const setInput = async (input, value) => {
  const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
  await act(async () => {
    setter.call(input, value);
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });
  await flush();
};

let rendered;

beforeEach(() => {
  jest.clearAllMocks();
  questionBankService.listSubjects.mockResolvedValue({
    data: {
      subjects: [
        { subject: 'Biology', question_count: 1, topics: [{ topic: 'Cells' }] },
        { subject: 'Physics', question_count: 1, topics: [{ topic: 'Electricity' }] },
      ],
      source_note: 'Original practice questions, not past papers.',
    },
  });
  questionBankService.listQuestions.mockResolvedValue({ data: { questions: QUESTIONS, total: 2 } });
  questionBankService.listSets.mockResolvedValue({ data: [] });
  questionBankService.practiceSet.mockResolvedValue({
    data: { questions: [{ id: 'bio-1', subject: 'Biology', topic: 'Cells', subtopic: 'Organelles', difficulty: 'easy', type: 'multiple_choice', question: 'Which organelle makes ATP?', options: ['Nucleus', 'Mitochondrion', 'Ribosome', 'Vacuole'] }] },
  });
  questionBankService.grade.mockResolvedValue({
    data: {
      total_questions: 1, correct: 1, incorrect: 0, accuracy_percent: 100,
      questions: [{ question_id: 'bio-1', given_answer: 'Mitochondrion', correct_answer: 'Mitochondrion', is_correct: true, explanation: 'Mitochondria release energy as ATP.' }],
    },
  });
  questionBankService.createSet.mockResolvedValue({ data: { id: 'set-1', name: 'Cell set', questions: [{ id: 'saved-q-1', question: 'Which organelle makes ATP?', correct_answer: 'Mitochondrion', explanation: 'Mitochondria release energy as ATP.' }] } });
  questionBankService.deleteSet.mockResolvedValue({ data: { deleted: true } });
});

afterEach(() => {
  if (rendered) {
    act(() => rendered.root.unmount());
    rendered.container.remove();
    rendered = null;
  }
});

describe('question bank', () => {
  it('browses and filters questions by subject and search', async () => {
    rendered = await render();
    const { container } = rendered;

    expect(byTestId(container, 'question-bank-source-note').textContent).toContain('not past papers');
    expect(container.textContent).toContain('Which organelle makes ATP?');

    await click(byTestId(container, 'subject-Physics'));
    expect(container.textContent).toContain('A 12 V battery drives 3 A');
    expect(container.textContent).not.toContain('Which organelle makes ATP?');

    await click(byTestId(container, 'subject-all'));
    await setInput(byTestId(container, 'question-search-input'), 'photosynthesis');
    expect(container.textContent).not.toContain('Which organelle makes ATP?');
  });

  it('builds a practice set, grades it and shows explanations', async () => {
    rendered = await render();
    const { container } = rendered;

    await click(byTestId(container, 'build-practice-btn'));
    expect(questionBankService.practiceSet).toHaveBeenCalled();
    const option = [...byTestId(container, 'practice-questions').querySelectorAll('button')].find((b) => b.textContent.includes('Mitochondrion'));
    await click(option);
    await click(byTestId(container, 'check-practice-btn'));

    expect(questionBankService.grade).toHaveBeenCalledWith({ 'bio-1': 'Mitochondrion' });
    expect(byTestId(container, 'practice-questions').textContent).toContain('Mitochondria release energy as ATP.');
    expect(byTestId(container, 'practice-questions').textContent).toContain('100%');
  });

  it('saves and deletes a question set', async () => {
    rendered = await render();
    const { container } = rendered;

    await setInput(byTestId(container, 'question-set-name-input'), 'Cell set');
    await click(byTestId(container, 'save-question-set-btn'));
    expect(questionBankService.createSet).toHaveBeenCalledWith(expect.objectContaining({ name: 'Cell set' }));
    expect(byTestId(container, 'saved-question-sets').textContent).toContain('Cell set');

    // The saved set can be reopened and answers revealed on request.
    await click(byTestId(container, 'open-question-set-set-1'));
    const opened = byTestId(container, 'saved-question-set-panel');
    expect(opened).not.toBeNull();
    expect(opened.textContent).toContain('Which organelle makes ATP?');
    expect(opened.textContent).not.toContain('Mitochondria release energy as ATP.');
    await click([...opened.querySelectorAll('button')].find((b) => b.textContent.includes('Show answer')));
    expect(opened.textContent).toContain('Mitochondria release energy as ATP.');

    await click(byTestId(container, 'delete-question-set-set-1'));
    expect(questionBankService.deleteSet).toHaveBeenCalledWith('set-1');
    expect(byTestId(container, 'saved-question-sets').textContent).toContain('No saved question sets yet.');
    expect(byTestId(container, 'saved-question-set-panel')).toBeNull();
  });
});
