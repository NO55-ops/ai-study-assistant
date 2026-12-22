import {
  assignLevels, descendantIds, layoutSection, mapCounts, visibleSection, wrapLabel,
} from './conceptMap';

const section = {
  key: 'one',
  title: 'One',
  nodes: [
    { id: 'root', label: 'Quadratics', kind: 'concept', source: 'document' },
    { id: 'factor', label: 'Factorisation', kind: 'process', source: 'document' },
    { id: 'formula', label: 'Quadratic formula', kind: 'formula', source: 'document' },
    { id: 'disc', label: 'Discriminant', kind: 'concept', source: 'ai' },
  ],
  edges: [
    { id: 'e1', from: 'root', to: 'factor', relation: 'requires' },
    { id: 'e2', from: 'root', to: 'formula', relation: 'requires' },
    { id: 'e3', from: 'formula', to: 'disc', relation: 'uses' },
    { id: 'e4', from: 'root', to: 'missing', relation: 'uses' },
  ],
};

test('levels start at the first node and follow edges', () => {
  const { levels, rootId, maxLevel } = assignLevels(section);

  expect(rootId).toBe('root');
  expect(levels.root).toBe(0);
  expect(levels.factor).toBe(1);
  expect(levels.disc).toBe(2);
  expect(maxLevel).toBe(2);
});

test('layout puts each level in its own column and keeps edges in bounds', () => {
  const layout = layoutSection(section);

  expect(layout.nodes).toHaveLength(4);
  expect(layout.edges).toHaveLength(3);
  const root = layout.nodes.find((node) => node.id === 'root');
  const formula = layout.nodes.find((node) => node.id === 'formula');
  expect(formula.x).toBeGreaterThan(root.x);
  // Layout must keep the node content, not only its box.
  expect(root.label).toBe('Quadratics');
  expect(root.source).toBe('document');
  layout.edges.forEach((edge) => {
    expect(edge.x1).toBeGreaterThanOrEqual(0);
    expect(edge.x2).toBeLessThanOrEqual(layout.width);
  });
});

test('layout is deterministic and ignores dangling edges', () => {
  const first = layoutSection(section);
  const second = layoutSection(section);

  expect(first.nodes).toEqual(second.nodes);
  expect(first.edges.map((edge) => edge.id)).not.toContain('e4');
});

test('unreachable nodes still get a position', () => {
  const withIsland = {
    ...section,
    nodes: [...section.nodes, { id: 'island', label: 'Island', kind: 'fact', source: 'ai' }],
  };

  const layout = layoutSection(withIsland);

  expect(layout.nodes).toHaveLength(5);
  expect(layout.nodes.find((node) => node.id === 'island')).toBeTruthy();
});

test('collapsing a node hides its descendants but keeps the node', () => {
  const visible = visibleSection(section, ['formula']);

  expect(visible.nodes.map((node) => node.id)).toEqual(['root', 'factor', 'formula']);
  expect(visible.edges.map((edge) => edge.id)).toEqual(['e1', 'e2']);
  expect(Array.from(descendantIds(section, 'formula'))).toEqual(['disc']);
});

test('labels wrap to three short lines', () => {
  const lines = wrapLabel('The quadratic formula and the discriminant together', 20);

  expect(lines.length).toBeLessThanOrEqual(3);
  lines.forEach((line) => expect(line.length).toBeLessThanOrEqual(20));
});

test('counts separate document-backed nodes from AI explanations', () => {
  expect(mapCounts({ sections: [section] })).toEqual({
    sections: 1,
    nodes: 4,
    edges: 4,
    documentNodes: 3,
    aiNodes: 1,
  });
});


test('source labels never call deleted-document quotes verified evidence', () => {
  const { sourceLabel, isEvidenceLinked, documentStatusMessage } = require('./conceptMap');
  expect(sourceLabel('document', true)).toBe('From document');
  expect(sourceLabel('document', false)).toContain('not verified');
  expect(sourceLabel('ai', true)).toBe('AI explanation');
  expect(isEvidenceLinked({ document_status: 'linked' })).toBe(true);
  expect(isEvidenceLinked({ document_status: 'deleted' })).toBe(false);
  expect(isEvidenceLinked({ evidence_verified: false })).toBe(false);
  expect(documentStatusMessage('deleted')).toContain('was deleted');
  expect(documentStatusMessage('detached')).toContain('no longer linked');
  expect(documentStatusMessage('missing')).toContain('could not be found');
});


test('evidence flagged unverified is not counted as document-backed', () => {
  const { mapCounts } = require('./conceptMap');
  const unverified = {
    sections: [{
      ...section,
      nodes: section.nodes.map((node) => ({ ...node, evidence_verified: node.source !== 'document' })),
    }],
  };
  expect(mapCounts(unverified).documentNodes).toBe(0);
  expect(mapCounts(unverified).aiNodes).toBe(1);
});
