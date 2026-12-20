import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import ConceptMaps from './ConceptMaps';
import ConceptMapView from './ConceptMapView';
import { conceptMapService, documentService } from '../services/api';

jest.mock('../services/api', () => ({
  conceptMapService: {
    list: jest.fn(),
    get: jest.fn(),
    generate: jest.fn(),
    regenerateSection: jest.fn(),
    delete: jest.fn(),
  },
  documentService: { list: jest.fn(), get: jest.fn(), getFile: jest.fn() },
}));

jest.mock('../components/ConceptMapCanvas', () => ({ section, onSelect }) => (
  <div data-testid="canvas-mock">
    {(section?.nodes || []).map((node) => (
      <button key={node.id} type="button" onClick={() => onSelect(node.id)}>
        {node.label}
      </button>
    ))}
  </div>
));

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn(), message: jest.fn() } }));

const DOCUMENT = { id: 'doc-1', original_filename: 'Mathematics.pdf' };

const section = {
  key: 'methods',
  title: 'Methods',
  summary: 'Ways to solve a quadratic.',
  nodes: [
    {
      id: 'q',
      label: 'Quadratic equations',
      description: 'Equations with an x squared term.',
      kind: 'concept',
      source: 'document',
      evidence: 'ax^2 + bx + c = 0',
      evidence_verified: true,
    },
    {
      id: 'ai',
      label: 'Why it works',
      description: 'An added explanation.',
      kind: 'concept',
      source: 'ai',
      evidence: '',
      evidence_verified: false,
    },
  ],
  edges: [],
};

const makeMap = (overrides = {}) => ({
  id: 'map-1',
  title: 'Quadratics',
  document_id: 'doc-1',
  document_status: 'linked',
  evidence_verified: true,
  version: 1,
  map_data: {
    central: 'Quadratic equations',
    document_title: 'Mathematics.pdf',
    sections: [section],
  },
  stats: { sections: 1, nodes: 2, edges: 0, document_nodes: 1, ai_nodes: 1, unverified_quotes: 0 },
  ...overrides,
});

const flush = async () => {
  await act(async () => { await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); });
};

const renderAt = async (entry) => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={[entry]}>
        <Routes>
          <Route path="/concept-maps" element={<ConceptMaps />} />
          <Route path="/concept-maps/:id" element={<ConceptMapView />} />
        </Routes>
      </MemoryRouter>,
    );
  });
  await flush();
  return { container, root };
};

let rendered;

beforeEach(() => {
  jest.clearAllMocks();
  documentService.list.mockResolvedValue({ data: [DOCUMENT] });
  conceptMapService.get.mockResolvedValue({ data: makeMap() });
});

afterEach(() => {
  if (rendered) {
    const { root, container } = rendered;
    act(() => root.unmount());
    container.remove();
    rendered = null;
  }
});

describe('concept-map list status', () => {
  it('shows linked, deleted, detached and missing maps honestly', async () => {
    const deleted = makeMap({
      id: 'map-deleted',
      document_status: 'deleted',
      evidence_verified: false,
      stats: { sections: 1, nodes: 2, edges: 0, document_nodes: 0, ai_nodes: 1, unverified_quotes: 1 },
    });
    const detached = makeMap({
      id: 'map-detached',
      document_id: null,
      document_status: 'detached',
      evidence_verified: false,
      stats: { sections: 1, nodes: 2, edges: 0, document_nodes: 0, ai_nodes: 1, unverified_quotes: 1 },
    });
    const missing = makeMap({
      id: 'map-missing',
      document_status: 'missing',
      evidence_verified: false,
      stats: { sections: 1, nodes: 2, edges: 0, document_nodes: 0, ai_nodes: 1, unverified_quotes: 1 },
    });
    conceptMapService.list.mockResolvedValue({
      data: { concept_maps: [makeMap(), deleted, detached, missing] },
    });

    rendered = await renderAt('/concept-maps');
    const { container } = rendered;
    const cards = [...container.querySelectorAll('.card')].filter((card) => card.querySelector('[data-testid="map-card-status"]') || card.textContent.includes('from document'));

    expect(container.textContent).toContain('1 from document');
    expect(container.textContent).toContain('1 old quotes — not verified');
    expect(container.textContent).toContain('The source document for this map was deleted.');
    expect(container.textContent).toContain('This map is no longer linked to a source document.');
    expect(container.textContent).toContain('The source document for this map could not be found.');
    expect(cards.length).toBeGreaterThanOrEqual(1);
  });
});

describe('concept-map detail evidence panel', () => {
  it('shows verified evidence for a linked document', async () => {
    rendered = await renderAt('/concept-maps/map-1');
    const { container } = rendered;

    expect(container.querySelector('[data-testid="map-evidence-status"]')).toBeNull();
    const nodeButton = [...container.querySelectorAll('[data-testid="canvas-mock"] button')]
      .find((button) => button.textContent.includes('Quadratic equations'));
    await act(async () => { nodeButton.dispatchEvent(new MouseEvent('click', { bubbles: true })); });
    await flush();

    expect(container.querySelector('[data-testid="map-source-label"]').textContent).toBe('From document');
    expect(container.querySelector('[data-testid="map-evidence-quote"]').textContent).toContain('ax^2 + bx + c = 0');
    expect(container.querySelector('[data-testid="map-evidence-note"]')).toBeNull();
  });

  it('does not present old quotations as verified when the document was deleted', async () => {
    conceptMapService.get.mockResolvedValue({
      data: makeMap({
        document_status: 'deleted',
        evidence_verified: false,
        stats: { sections: 1, nodes: 2, edges: 0, document_nodes: 0, ai_nodes: 1, unverified_quotes: 1 },
      }),
    });
    rendered = await renderAt('/concept-maps/map-1');
    const { container } = rendered;

    expect(container.querySelector('[data-testid="map-evidence-status"]').textContent)
      .toContain('The source document for this map was deleted.');
    expect(container.querySelector('[data-testid="map-evidence-status"]').textContent)
      .toContain('not verified evidence');
    const nodeButton = [...container.querySelectorAll('[data-testid="canvas-mock"] button')]
      .find((button) => button.textContent.includes('Quadratic equations'));
    await act(async () => { nodeButton.dispatchEvent(new MouseEvent('click', { bubbles: true })); });
    await flush();

    expect(container.querySelector('[data-testid="map-source-label"]').textContent)
      .toContain('not verified');
    expect(container.querySelector('[data-testid="map-evidence-note"]').textContent)
      .toContain('not verified evidence');
    // The old quote remains readable for reference.
    expect(container.querySelector('[data-testid="map-evidence-quote"]').textContent)
      .toContain('ax^2 + bx + c = 0');
    const regenerate = [...container.querySelectorAll('button')]
      .find((button) => button.textContent.includes('Regenerate this section'));
    expect(regenerate.disabled).toBe(true);
    expect(container.querySelector('a[href^="/documents/"]')).toBeNull();
  });

  it('marks detached and missing source documents as unverified', async () => {
    for (const status of ['detached', 'missing']) {
      conceptMapService.get.mockResolvedValue({
        data: makeMap({
          document_id: status === 'detached' ? null : 'doc-1',
          document_status: status,
          evidence_verified: false,
          stats: { sections: 1, nodes: 2, edges: 0, document_nodes: 0, ai_nodes: 1, unverified_quotes: 1 },
        }),
      });
      rendered = await renderAt('/concept-maps/map-1');
      const { container } = rendered;
      expect(container.querySelector('[data-testid="map-evidence-status"]').textContent)
        .toContain(status === 'detached' ? 'no longer linked' : 'could not be found');
      act(() => rendered.root.unmount());
      container.remove();
      rendered = null;
    }
  });
});
