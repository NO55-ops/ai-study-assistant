import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import RevisionWorkspace from './RevisionWorkspace';
import { aiService, conceptMapService, documentService, flashcardService } from '../services/api';

jest.mock('../services/api', () => ({
  aiService: { generateSummary: jest.fn(), generateFlashcards: jest.fn(), generateQuiz: jest.fn() },
  conceptMapService: { list: jest.fn(), generate: jest.fn() },
  documentService: {
    get: jest.fn(),
    list: jest.fn(),
    getSummaries: jest.fn(),
    getFile: jest.fn(),
  },
  flashcardService: { list: jest.fn() },
  quizService: { submitResult: jest.fn() },
  progressService: { logActivity: jest.fn() },
}));

jest.mock('../hooks/useStudySessionTracker', () => ({
  __esModule: true,
  default: () => ({ bufferedMinutes: 0, isRecording: false }),
}));

jest.mock('../components/SummaryDocument', () => ({ content }) => (
  <div data-testid="summary-content-mock">{content}</div>
));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn(), message: jest.fn() } }));

const DOCUMENT = {
  id: 'doc-1',
  original_filename: 'Mathematics.pdf',
  content_type: 'text/plain',
  extracted_text: 'Quadratic equations can be factorised.',
  created_at: '2026-01-05T10:00:00.000Z',
};

const flush = async () => {
  await act(async () => {
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
};

const renderWorkspace = async (initialEntry = '/documents/doc-1/revise') => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={[initialEntry]}>
        <Routes>
          <Route path="/documents/:id/revise" element={<RevisionWorkspace />} />
        </Routes>
      </MemoryRouter>,
    );
  });
  await flush();
  return { container, root };
};

const byTestId = (container, id) => container.querySelector(`[data-testid="${id}"]`);

const click = async (element) => {
  await act(async () => {
    element.dispatchEvent(new MouseEvent('click', { bubbles: true }));
  });
  await flush();
};

const tabButton = (container, label) =>
  [...container.querySelectorAll('[role="tab"]')].find((button) => button.textContent.includes(label));

let rendered;

beforeEach(() => {
  jest.clearAllMocks();
  documentService.get.mockResolvedValue({ data: DOCUMENT });
  documentService.list.mockResolvedValue({ data: [DOCUMENT] });
  documentService.getFile.mockResolvedValue({ data: { text: async () => 'Document text' } });
  conceptMapService.list.mockResolvedValue({ data: { concept_maps: [] } });
  documentService.getSummaries.mockResolvedValue({
    data: {
      summaries: [
        {
          id: 'sum-1',
          document_id: 'doc-1',
          summary_type: 'detailed',
          content: 'Existing detailed summary',
          created_at: '2026-10-02T09:00:00+00:00',
        },
      ],
    },
  });
  flashcardService.list.mockResolvedValue({
    data: [
      {
        id: 'set-1',
        document_id: 'doc-1',
        document_name: 'Mathematics.pdf',
        flashcards: [{ front: 'Two plus two', back: 'Four' }],
      },
    ],
  });
});

afterEach(() => {
  if (rendered) {
    const { root, container } = rendered;
    act(() => root.unmount());
    container.remove();
    rendered = null;
  }
});

describe('revision workspace existing content', () => {
  it('loads the saved summary for the document instead of generating a new one', async () => {
    rendered = await renderWorkspace();
    const { container } = rendered;

    expect(documentService.getSummaries).toHaveBeenCalledWith('doc-1');
    expect(aiService.generateSummary).not.toHaveBeenCalled();
    expect(byTestId(container, 'workspace-summary')).not.toBeNull();
    expect(byTestId(container, 'summary-content-mock').textContent).toContain('Existing detailed summary');
  });

  it('loads existing flashcard sets for the document and creates a new set only on request', async () => {
    rendered = await renderWorkspace();
    const { container } = rendered;

    await click(tabButton(container, 'Flashcards'));

    expect(flashcardService.list).toHaveBeenCalledWith('doc-1');
    expect(aiService.generateFlashcards).not.toHaveBeenCalled();
    const panel = byTestId(container, 'workspace-flashcards');
    expect(panel.textContent).toContain('Mathematics.pdf');
    expect(panel.textContent).toContain('1 cards');
  });

  it('shows an empty state when the document has no saved flashcards', async () => {
    flashcardService.list.mockResolvedValue({ data: [] });
    rendered = await renderWorkspace();
    const { container } = rendered;

    await click(tabButton(container, 'Flashcards'));

    expect(byTestId(container, 'workspace-flashcards').textContent).toContain(
      'No flashcard sets for this document yet',
    );
  });

  it('shows a useful error state when saved content cannot be loaded', async () => {
    documentService.getSummaries.mockRejectedValueOnce({
      response: { data: { detail: 'Summaries are temporarily unavailable.' } },
    });
    rendered = await renderWorkspace();
    const { container } = rendered;

    expect(byTestId(container, 'workspace-summary').textContent).toContain(
      'Summaries are temporarily unavailable.',
    );
  });

  it('opens directly on the tab named in the URL', async () => {
    rendered = await renderWorkspace('/documents/doc-1/revise?tab=flashcards');
    const { container } = rendered;

    const panel = byTestId(container, 'workspace-flashcards');
    expect(panel).not.toBeNull();
    expect(panel.textContent).toContain('Mathematics.pdf');
  });

  it('keeps the document fixed when the Quiz tab is opened inside the workspace', async () => {
    rendered = await renderWorkspace('/documents/doc-1/revise?tab=quiz');
    const { container } = rendered;

    const panel = byTestId(container, 'workspace-quiz');
    expect(panel).not.toBeNull();
    expect(panel.textContent).toContain('Quiz');
    // The workspace does not redirect to a separate quiz page.
    expect(panel.querySelector('a[href^="/quiz"]')).toBeNull();
    expect(documentService.list).toHaveBeenCalled();
  });

  it('keeps the document fixed when the AI Tutor tab is opened inside the workspace', async () => {
    rendered = await renderWorkspace('/documents/doc-1/revise?tab=tutor');
    const { container } = rendered;

    const panel = byTestId(container, 'workspace-tutor');
    expect(panel).not.toBeNull();
    expect(panel.textContent).toContain('AI Tutor');
    const selector = panel.querySelector('[data-testid="select-document"]');
    expect(selector).not.toBeNull();
    expect(selector.disabled).toBe(true);
    expect(panel.querySelector('a[href^="/tutor"]')).toBeNull();
  });

  it('keeps the summary visible when switching tabs back and forth', async () => {
    rendered = await renderWorkspace();
    const { container } = rendered;

    await click(tabButton(container, 'Flashcards'));
    await click(tabButton(container, 'Summary'));

    expect(byTestId(container, 'summary-content-mock').textContent).toContain('Existing detailed summary');
    expect(documentService.getSummaries).toHaveBeenCalledTimes(1);
  });
});


describe('revision workspace concept-map status', () => {
  it('marks an unavailable-source map as unverified instead of claiming document evidence', async () => {
    conceptMapService.list.mockResolvedValue({
      data: {
        concept_maps: [
          {
            id: 'map-1',
            document_id: 'doc-1',
            title: 'Quadratics',
            document_status: 'deleted',
            evidence_verified: false,
            stats: { nodes: 3, unverified_quotes: 2 },
          },
        ],
      },
    });
    rendered = await renderWorkspace('/documents/doc-1/revise?tab=map');
    const { container } = rendered;

    const status = byTestId(container, 'workspace-map-status');
    expect(status).not.toBeNull();
    expect(status.textContent).toContain('old quotes are not verified');
    expect(container.textContent).not.toContain('from document');
  });
});
