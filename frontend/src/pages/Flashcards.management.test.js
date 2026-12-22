import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter } from 'react-router-dom';
import { toast } from 'sonner';
import Flashcards from './Flashcards';
import { flashcardService, documentService, aiService } from '../services/api';

jest.mock('../services/api', () => ({
  flashcardService: {
    list: jest.fn(),
    update: jest.fn(),
    delete: jest.fn(),
    saveProgress: jest.fn(),
  },
  documentService: { list: jest.fn() },
  aiService: { generateFlashcards: jest.fn() },
}));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));
jest.mock('../components/StudyWorkspace', () => ({ __esModule: true, default: ({ children }) => <div>{children}</div> }));

const SETS = [
  {
    id: 'set-1', name: 'Biology Unit 1', document_id: 'doc-1', document_name: 'Biology.pdf',
    created_at: '2026-12-18T09:00:00.000Z', study_progress: {},
    flashcards: [
      { front: 'Mitochondria', back: 'Makes ATP' },
      { front: 'Nucleus', back: 'Stores DNA' },
    ],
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
    root.render(<MemoryRouter><Flashcards /></MemoryRouter>);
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
  window.confirm = jest.fn(() => true);
  flashcardService.list.mockResolvedValue({ data: SETS });
  documentService.list.mockResolvedValue({ data: [{ id: 'doc-1', original_filename: 'Biology.pdf' }] });
  flashcardService.update.mockImplementation((id, payload) => Promise.resolve({ data: { ...SETS[0], ...payload } }));
  flashcardService.delete.mockResolvedValue({ data: { deleted: true } });
  flashcardService.saveProgress.mockImplementation((id, index, status) => {
    const id2 = `progress-${id}`;
    const state = flashcardService.saveProgress.state || {};
    state[String(index)] = { status, reviews: 1, last_reviewed: '2026-12-18T10:00:00.000Z' };
    flashcardService.saveProgress.state = state;
    return Promise.resolve({ data: { study_progress: { ...state, [id2]: true } } });
  });
  flashcardService.saveProgress.state = {};
});

afterEach(() => {
  if (rendered) {
    act(() => rendered.root.unmount());
    rendered.container.remove();
    rendered = null;
  }
});

describe('flashcard management', () => {
  it('renames and edits cards in a set', async () => {
    rendered = await render();
    const { container } = rendered;

    await click(byTestId(container, 'edit-flashcard-set-btn'));
    expect(byTestId(container, 'flashcard-edit-panel')).not.toBeNull();

    await setInput(byTestId(container, 'edit-flashcard-name-input'), 'Cell biology cards');
    await click(byTestId(container, 'save-flashcard-set-btn'));

    expect(flashcardService.update).toHaveBeenCalledWith('set-1', expect.objectContaining({
      name: 'Cell biology cards',
      flashcards: [
        { front: 'Mitochondria', back: 'Makes ATP' },
        { front: 'Nucleus', back: 'Stores DNA' },
      ],
    }));
    expect(toast.success).toHaveBeenCalledWith('Flashcard set updated.');
  });

  it('tracks known and difficult progress and studies difficult cards only', async () => {
    rendered = await render();
    const { container } = rendered;

    await click(byTestId(container, 'mark-difficult-btn'));
    expect(flashcardService.saveProgress).toHaveBeenCalledWith('set-1', 0, 'difficult');
    expect(byTestId(container, 'flashcard').textContent).toContain('Nucleus');

    await click(byTestId(container, 'mark-known-btn'));
    expect(flashcardService.saveProgress).toHaveBeenCalledWith('set-1', 1, 'known');
    expect(container.textContent).toContain('1 known');
    expect(container.textContent).toContain('1 difficult');
  });

  it('deletes a set', async () => {
    rendered = await render();
    const { container } = rendered;

    await click(byTestId(container, 'delete-flashcard-set-btn'));
    expect(flashcardService.delete).toHaveBeenCalledWith('set-1');
    expect(container.textContent).toContain('No Flashcards Yet');
  });

  it('creates a named set from a document', async () => {
    rendered = await render();
    const { container } = rendered;
    aiService.generateFlashcards.mockResolvedValue({
      data: { id: 'set-2', name: 'Photosynthesis', document_id: 'doc-1', flashcards: [{ front: 'Q', back: 'A' }] },
    });

    const select = byTestId(container, 'flashcard-document-select');
    const selectSetter = Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, 'value').set;
    await act(async () => {
      selectSetter.call(select, 'doc-1');
      select.dispatchEvent(new Event('change', { bubbles: true }));
    });
    await flush();
    await setInput(byTestId(container, 'flashcard-set-name-input'), 'Photosynthesis');
    await click(byTestId(container, 'create-flashcard-set-btn'));

    expect(aiService.generateFlashcards).toHaveBeenCalledWith('doc-1', 'Photosynthesis');
    expect(toast.success).toHaveBeenCalledWith('Flashcard set created with 1 cards.');
  });
});
