import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter } from 'react-router-dom';
import { toast } from 'sonner';
import Quiz from './Quiz';
import { documentService, aiService } from '../services/api';

jest.mock('../services/api', () => ({
  documentService: { list: jest.fn(), get: jest.fn(), getFile: jest.fn() },
  aiService: { generateQuiz: jest.fn(), generateSummary: jest.fn(), generateFlashcards: jest.fn() },
}));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

jest.mock('../components/StudyWorkspace', () => ({
  __esModule: true,
  default: ({ children }) => <div>{children}</div>,
}));

const DOCUMENT = { id: 'doc-1', original_filename: 'Physics.pdf' };

const buildQuiz = (id, question) => ({
  id,
  quiz_data: {
    questions: [
      {
        type: 'multiple_choice',
        topic: 'Mechanics',
        question,
        options: ['3', '4', '5', '6'],
        correct_answer: 'B',
        explanation: 'Two plus two is four.',
      },
    ],
  },
});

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

describe('quiz generation reliability', () => {
  it('sends only one request when Generate Quiz is clicked repeatedly', async () => {
    let resolveGeneration;
    aiService.generateQuiz.mockReturnValue(
      new Promise((resolve) => {
        resolveGeneration = resolve;
      }),
    );

    rendered = await renderQuiz();
    const { container } = rendered;
    const generateButton = byTestId(container, 'generate-quiz-btn');

    expect(generateButton).not.toBeNull();
    await act(async () => {
      generateButton.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      generateButton.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    await click(generateButton);

    expect(aiService.generateQuiz).toHaveBeenCalledTimes(1);
    expect(generateButton.disabled).toBe(true);
    expect(generateButton.textContent).toContain('Generating Quiz...');

    await act(async () => {
      resolveGeneration({ data: buildQuiz('quiz-1', 'What is 2+2?') });
    });
    await flush();

    expect(byTestId(container, 'quiz-card')).not.toBeNull();
    // The setup card closes once the quiz exists, so its button leaves the DOM.
    expect(byTestId(container, 'generate-quiz-btn')).toBeNull();
    expect(toast.success).toHaveBeenCalledWith('Quiz generated!');
  });

  it('reports a failed first generation without leaving a quiz behind', async () => {
    aiService.generateQuiz.mockRejectedValueOnce(new Error('network down'));

    rendered = await renderQuiz();
    const { container } = rendered;

    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();

    expect(aiService.generateQuiz).toHaveBeenCalledTimes(1);
    expect(toast.error).toHaveBeenCalledWith('Failed to generate quiz');
    expect(byTestId(container, 'quiz-card')).toBeNull();
    expect(byTestId(container, 'generate-quiz-btn').disabled).toBe(false);
  });

  it('keeps the current questions and answers when a replacement fails, then allows another attempt', async () => {
    aiService.generateQuiz.mockResolvedValueOnce({ data: buildQuiz('quiz-1', 'What is 2+2?') });

    rendered = await renderQuiz();
    const { container } = rendered;

    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();

    // Answer the first question so the failed replacement has an answer to keep.
    await click(byTestId(container, 'question-0-option-1'));
    await flush();
    expect(byTestId(container, 'question-0-option-1').className).toContain('bg-[var(--accent)]');

    await click(byTestId(container, 'new-quiz-btn'));
    await flush();
    await click(byTestId(container, 'quiz-replace-confirm-btn'));
    await flush();
    expect(byTestId(container, 'quiz-setup-card')).not.toBeNull();

    aiService.generateQuiz.mockRejectedValueOnce(new Error('AI unavailable'));
    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();

    expect(toast.error).toHaveBeenCalledWith(
      'Could not generate a new quiz. Your current quiz and results are unchanged.',
    );
    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 2+2?');
    expect(byTestId(container, 'quiz-card').textContent).not.toContain('What is 3+3?');
    // The answer the student had already selected is still selected.
    expect(byTestId(container, 'question-0-option-1').className).toContain('bg-[var(--accent)]');

    // The generation guard is released, so the setup card can be used again.
    const generateButton = byTestId(container, 'generate-quiz-btn');
    expect(generateButton.disabled).toBe(false);
    expect(generateButton.getAttribute('aria-busy')).toBe('false');
    expect(byTestId(container, 'quiz-setup-card')).not.toBeNull();
    expect(byTestId(container, 'quiz-cancel-replace-btn').disabled).toBe(false);

    aiService.generateQuiz.mockResolvedValueOnce({ data: buildQuiz('quiz-2', 'What is 3+3?') });
    await click(generateButton);
    await flush();

    expect(aiService.generateQuiz).toHaveBeenCalledTimes(3);
    expect(toast.success).toHaveBeenCalledWith('New quiz ready. Your previous quiz was replaced.');
    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 3+3?');
    expect(byTestId(container, 'quiz-card').textContent).not.toContain('What is 2+2?');
    expect(byTestId(container, 'question-0-option-1').className).not.toContain('bg-[var(--accent)]');
    expect(byTestId(container, 'quiz-setup-card')).toBeNull();
  });

  it('cannot cancel a replacement while its request is in flight', async () => {
    aiService.generateQuiz.mockResolvedValueOnce({ data: buildQuiz('quiz-1', 'What is 2+2?') });

    rendered = await renderQuiz();
    const { container } = rendered;

    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();
    await click(byTestId(container, 'new-quiz-btn'));
    await flush();
    await click(byTestId(container, 'quiz-replace-confirm-btn'));
    await flush();

    let resolveReplacement;
    aiService.generateQuiz.mockReturnValueOnce(
      new Promise((resolve) => {
        resolveReplacement = resolve;
      }),
    );
    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();

    const cancelButton = byTestId(container, 'quiz-cancel-replace-btn');
    expect(cancelButton).not.toBeNull();
    expect(cancelButton.disabled).toBe(true);

    // A click on the disabled control must not hide the setup card, so the
    // in-flight response can never swap in behind the student's back.
    await click(cancelButton);
    await flush();
    expect(byTestId(container, 'quiz-setup-card')).not.toBeNull();
    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 2+2?');

    await act(async () => {
      resolveReplacement({ data: buildQuiz('quiz-2', 'What is 3+3?') });
    });
    await flush();

    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 3+3?');
    expect(byTestId(container, 'quiz-setup-card')).toBeNull();
  });

  it('allows cancelling again once a failed replacement has finished', async () => {
    aiService.generateQuiz.mockResolvedValueOnce({ data: buildQuiz('quiz-1', 'What is 2+2?') });

    rendered = await renderQuiz();
    const { container } = rendered;

    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();
    await click(byTestId(container, 'new-quiz-btn'));
    await flush();
    await click(byTestId(container, 'quiz-replace-confirm-btn'));
    await flush();

    aiService.generateQuiz.mockRejectedValueOnce(new Error('AI unavailable'));
    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();

    const cancelButton = byTestId(container, 'quiz-cancel-replace-btn');
    expect(cancelButton.disabled).toBe(false);
    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 2+2?');

    await click(cancelButton);
    await flush();

    expect(byTestId(container, 'quiz-setup-card')).toBeNull();
    expect(byTestId(container, 'quiz-card').textContent).toContain('What is 2+2?');
    expect(aiService.generateQuiz).toHaveBeenCalledTimes(2);
  });

  it('does not open the setup card before the student confirms replacement', async () => {
    aiService.generateQuiz.mockResolvedValueOnce({ data: buildQuiz('quiz-1', 'What is 2+2?') });

    rendered = await renderQuiz();
    const { container } = rendered;

    await click(byTestId(container, 'generate-quiz-btn'));
    await flush();
    await click(byTestId(container, 'new-quiz-btn'));
    await flush();

    expect(byTestId(container, 'quiz-replace-dialog')).not.toBeNull();
    expect(byTestId(container, 'quiz-setup-card')).toBeNull();

    await click(byTestId(container, 'quiz-replace-cancel-btn'));
    await flush();
    expect(byTestId(container, 'quiz-replace-dialog')).toBeNull();
    expect(byTestId(container, 'quiz-setup-card')).toBeNull();
    expect(byTestId(container, 'quiz-card')).not.toBeNull();
    expect(aiService.generateQuiz).toHaveBeenCalledTimes(1);
  });
});
