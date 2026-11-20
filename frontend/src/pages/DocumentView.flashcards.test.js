import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { toast } from 'sonner';
import DocumentView from './DocumentView';
import { documentService, aiService } from '../services/api';

jest.mock('../services/api', () => ({
  documentService: { get: jest.fn(), list: jest.fn(), getFile: jest.fn() },
  aiService: { generateFlashcards: jest.fn(), generateSummary: jest.fn() },
}));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

const DOCUMENT = {
  id: 'doc-1',
  original_filename: 'Biology.pdf',
  created_at: '2026-01-05T10:00:00.000Z',
};

const flush = async () => {
  await act(async () => {
    await Promise.resolve();
  });
};

const renderDocumentView = async () => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={['/documents/doc-1']}>
        <Routes>
          <Route path="/documents/:id" element={<DocumentView />} />
        </Routes>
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
  documentService.get.mockResolvedValue({ data: DOCUMENT });
});

afterEach(() => {
  if (rendered) {
    const { root, container } = rendered;
    act(() => root.unmount());
    container.remove();
    rendered = null;
  }
});

describe('flashcard generation reliability', () => {
  it('sends one request for repeated clicks, then links to the new set', async () => {
    let resolveGeneration;
    aiService.generateFlashcards.mockReturnValue(
      new Promise((resolve) => {
        resolveGeneration = resolve;
      }),
    );

    rendered = await renderDocumentView();
    const { container } = rendered;
    const button = byTestId(container, 'generate-flashcards-btn');

    expect(button).not.toBeNull();
    await act(async () => {
      button.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      button.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    await click(button);

    expect(aiService.generateFlashcards).toHaveBeenCalledTimes(1);
    expect(button.disabled).toBe(true);
    expect(button.textContent).toContain('Creating flashcards...');

    await act(async () => {
      resolveGeneration({
        data: {
          id: 'set-9',
          document_name: 'Biology.pdf',
          flashcards: [
            { front: 'Mitochondria', back: 'Powerhouse of the cell' },
            { front: 'Nucleus', back: 'Stores DNA' },
          ],
        },
      });
    });
    await flush();

    expect(button.disabled).toBe(false);
    expect(button.textContent).toContain('Create Flashcards');

    const notice = byTestId(container, 'flashcards-created-notice');
    expect(notice).not.toBeNull();
    expect(notice.textContent).toContain('New flashcard set created');
    expect(notice.textContent).toContain('2 cards');
    expect(byTestId(container, 'open-new-flashcards-link').getAttribute('href')).toBe(
      '/flashcards?set=set-9',
    );
    expect(toast.success).toHaveBeenCalledWith('New flashcard set created with 2 cards.');
  });

  it('shows an error on failure, keeps existing sets and allows a retry', async () => {
    aiService.generateFlashcards.mockRejectedValueOnce(new Error('AI unavailable'));

    rendered = await renderDocumentView();
    const { container } = rendered;
    const button = byTestId(container, 'generate-flashcards-btn');

    await click(button);
    await flush();

    expect(toast.error).toHaveBeenCalledWith(
      'Could not create flashcards. Your existing sets are unchanged. Please try again.',
    );
    expect(button.disabled).toBe(false);
    expect(button.textContent).toContain('Create Flashcards');
    expect(byTestId(container, 'flashcards-created-notice')).toBeNull();
    // The document page and its summary section are untouched by the failure.
    expect(byTestId(container, 'summary-section')).not.toBeNull();

    aiService.generateFlashcards.mockResolvedValueOnce({
      data: { id: 'set-10', document_name: 'Biology.pdf', flashcards: [] },
    });
    await click(button);
    await flush();

    expect(aiService.generateFlashcards).toHaveBeenCalledTimes(2);
    expect(byTestId(container, 'flashcards-created-notice')).not.toBeNull();
  });

  it('does not link to a set with zero cards and shows an empty state instead', async () => {
    aiService.generateFlashcards.mockResolvedValueOnce({
      data: { id: 'set-11', document_name: 'Biology.pdf', flashcards: [] },
    });

    rendered = await renderDocumentView();
    const { container } = rendered;

    await click(byTestId(container, 'generate-flashcards-btn'));
    await flush();

    expect(byTestId(container, 'flashcards-created-notice')).not.toBeNull();
    expect(byTestId(container, 'flashcards-empty-state')).not.toBeNull();
    expect(byTestId(container, 'flashcards-empty-state').textContent).toContain(
      'did not produce any cards',
    );
    // The empty set is kept, but nothing links to a blank review screen.
    expect(byTestId(container, 'open-new-flashcards-link')).toBeNull();
    expect(toast.success).toHaveBeenCalledWith('No flashcards were created for this document.');
    expect(toast.error).not.toHaveBeenCalled();
  });
});
