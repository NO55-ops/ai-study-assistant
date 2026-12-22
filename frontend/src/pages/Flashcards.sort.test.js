import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import Flashcards, { sortFlashcardSets } from './Flashcards';
import { flashcardService, documentService } from '../services/api';

jest.mock('../services/api', () => ({
  flashcardService: { list: jest.fn() },
  documentService: { list: jest.fn(), getFile: jest.fn() },
}));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

jest.mock('../components/StudyWorkspace', () => ({
  __esModule: true,
  default: ({ children }) => <div>{children}</div>,
}));

const SETS = [
  {
    id: 'older',
    document_id: 'doc-1',
    document_name: 'Older set',
    created_at: '2026-01-01T09:00:00.000Z',
    flashcards: [{ front: 'Old question', back: 'Old answer' }],
  },
  {
    id: 'newest',
    document_id: 'doc-1',
    document_name: 'Newest set',
    created_at: '2026-02-01T09:00:00.000Z',
    flashcards: [{ front: 'New question', back: 'New answer' }],
  },
  {
    id: 'middle',
    document_id: 'doc-2',
    document_name: 'Middle set',
    created_at: '2026-01-15T09:00:00.000Z',
    flashcards: [{ front: 'Middle question', back: 'Middle answer' }],
  },
];

const flush = async () => {
  await act(async () => {
    await Promise.resolve();
  });
};

const renderFlashcards = async (path) => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/flashcards" element={<Flashcards />} />
        </Routes>
      </MemoryRouter>,
    );
  });
  await flush();
  return { container, root };
};

const byTestId = (container, id) => container.querySelector(`[data-testid="${id}"]`);

let rendered;

beforeEach(() => {
  jest.clearAllMocks();
  flashcardService.list.mockResolvedValue({ data: SETS });
  documentService.list.mockResolvedValue({ data: [] });
});

afterEach(() => {
  if (rendered) {
    const { root, container } = rendered;
    act(() => root.unmount());
    container.remove();
    rendered = null;
  }
});

describe('flashcard set ordering and access', () => {
  it('sorts sets newest first without mutating the input', () => {
    const input = [...SETS];
    const ordered = sortFlashcardSets(input);

    expect(ordered.map((set) => set.id)).toEqual(['newest', 'middle', 'older']);
    expect(input.map((set) => set.id)).toEqual(['older', 'newest', 'middle']);
  });

  it('keeps sets without a usable timestamp after dated sets', () => {
    const ordered = sortFlashcardSets([
      { id: 'undated' },
      { id: 'dated', created_at: '2026-03-01T00:00:00.000Z' },
      { id: 'broken', created_at: 'not-a-date' },
    ]);

    expect(ordered.map((set) => set.id)).toEqual(['dated', 'undated', 'broken']);
  });

  it('opens the requested set immediately and otherwise shows the newest one', async () => {
    rendered = await renderFlashcards('/flashcards?set=older');
    let { container } = rendered;

    expect(byTestId(container, 'select-flashcard-set').value).toBe('older');
    expect(byTestId(container, 'flashcard').textContent).toContain('Old question');

    rendered.root.unmount();
    container.remove();
    rendered = await renderFlashcards('/flashcards');
    container = rendered.container;

    expect(byTestId(container, 'select-flashcard-set').value).toBe('newest');
    expect(byTestId(container, 'flashcard').textContent).toContain('New question');
    expect(container.querySelectorAll('[data-testid="select-flashcard-set"] option').length).toBe(3);
  });
});
