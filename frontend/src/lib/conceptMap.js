// Pure helpers for concept-map layout and interaction. Kept out of the page so
// the graph maths can be tested without React or a DOM.

const NODE_WIDTH = 200;
const NODE_HEIGHT = 64;
const COLUMN_GAP = 70;
const ROW_GAP = 56;
const PADDING = 48;

export const nodeBox = (node) => ({
  ...node,
  width: NODE_WIDTH,
  height: NODE_HEIGHT,
  cx: node.x + NODE_WIDTH / 2,
  cy: node.y + NODE_HEIGHT / 2,
});

const neighbours = (section, id) => {
  const result = new Set();
  (section?.edges || []).forEach((edge) => {
    if (edge.from === id) result.add(edge.to);
    if (edge.to === id) result.add(edge.from);
  });
  return result;
};

// Breadth-first levels from the first node (the map's central concept).
// Unreachable nodes fall into one extra level so nothing is hidden.
export const assignLevels = (section) => {
  const nodes = Array.isArray(section?.nodes) ? section.nodes : [];
  if (!nodes.length) return { levels: {}, maxLevel: 0, rootId: null };
  const rootId = nodes[0].id;
  const levels = { [rootId]: 0 };
  const queue = [rootId];
  while (queue.length) {
    const current = queue.shift();
    neighbours(section, current).forEach((next) => {
      if (levels[next] === undefined) {
        levels[next] = levels[current] + 1;
        queue.push(next);
      }
    });
  }
  const unreachable = nodes.filter((node) => levels[node.id] === undefined);
  const reachedLevel = Math.max(0, ...nodes.map((node) => levels[node.id] ?? 0));
  unreachable.forEach((node) => {
    levels[node.id] = reachedLevel + 1;
  });
  return {
    levels,
    maxLevel: Math.max(0, ...nodes.map((node) => levels[node.id])),
    rootId,
  };
};

// Deterministic layered layout: level -> column, label order -> row. The same
// map always renders in the same place, so regenerating one section does not
// make the whole graph jump.
export const layoutSection = (section) => {
  const nodes = Array.isArray(section?.nodes) ? section.nodes : [];
  const { levels } = assignLevels(section);
  const columns = new Map();
  nodes.forEach((node) => {
    const level = levels[node.id] || 0;
    if (!columns.has(level)) columns.set(level, []);
    columns.get(level).push(node);
  });

  const placed = new Map();
  let maxRows = 0;
  Array.from(columns.keys()).sort((a, b) => a - b).forEach((level) => {
    const column = columns.get(level).slice().sort((a, b) => String(a.label).localeCompare(String(b.label)));
    maxRows = Math.max(maxRows, column.length);
    column.forEach((node, row) => {
      placed.set(node.id, {
        ...node,
        x: PADDING + level * (NODE_WIDTH + COLUMN_GAP),
        y: PADDING + row * (NODE_HEIGHT + ROW_GAP),
      });
    });
  });

  const positions = nodes.map((node) => nodeBox(placed.get(node.id)));
  const byId = Object.fromEntries(positions.map((box) => [box.id, box]));
  const edges = (section?.edges || [])
    .filter((edge) => byId[edge.from] && byId[edge.to])
    .map((edge) => {
      const from = byId[edge.from];
      const to = byId[edge.to];
      const start = { x: from.x + from.width, y: from.cy };
      const end = { x: to.x, y: to.cy };
      if (to.x < from.x) {
        start.x = from.x;
        end.x = to.x + to.width;
      }
      return {
        ...edge,
        x1: start.x,
        y1: start.y,
        x2: end.x,
        y2: end.y,
        mx: (start.x + end.x) / 2,
        my: (start.y + end.y) / 2,
      };
    });

  const columnsCount = columns.size || 1;
  return {
    nodes: positions,
    edges,
    width: PADDING * 2 + columnsCount * NODE_WIDTH + (columnsCount - 1) * COLUMN_GAP,
    height: PADDING * 2 + Math.max(1, maxRows) * NODE_HEIGHT + Math.max(0, maxRows - 1) * ROW_GAP,
    rootId: nodes[0]?.id || null,
  };
};

// All nodes below a node, excluding the node itself. Used to collapse a branch.
export const descendantIds = (section, nodeId) => {
  const found = new Set();
  const queue = [nodeId];
  while (queue.length) {
    const current = queue.shift();
    (section?.edges || []).forEach((edge) => {
      if (edge.from === current && edge.to !== nodeId && !found.has(edge.to)) {
        found.add(edge.to);
        queue.push(edge.to);
      }
    });
  }
  return found;
};

export const visibleSection = (section, collapsedIds = []) => {
  const collapsed = new Set(collapsedIds);
  if (!collapsed.size) return section;
  const hidden = new Set();
  collapsed.forEach((id) => {
    descendantIds(section, id).forEach((child) => hidden.add(child));
  });
  const nodes = (section?.nodes || []).filter((node) => !hidden.has(node.id));
  const visibleIds = new Set(nodes.map((node) => node.id));
  return {
    ...section,
    nodes,
    edges: (section?.edges || []).filter(
      (edge) => visibleIds.has(edge.from) && visibleIds.has(edge.to),
    ),
  };
};

export const wrapLabel = (label, maxChars = 24) => {
  const words = String(label || '').split(/\s+/).filter(Boolean);
  const lines = [];
  let line = '';
  words.forEach((word) => {
    if (!line) {
      line = word;
    } else if (`${line} ${word}`.length <= maxChars) {
      line = `${line} ${word}`;
    } else {
      lines.push(line);
      line = word;
    }
  });
  if (line) lines.push(line);
  return lines.slice(0, 3);
};

export const isEvidenceLinked = (map) => {
  if (map?.document_status) return map.document_status === 'linked';
  return map?.evidence_verified !== false;
};

export const documentStatusMessage = (status) => {
  if (status === 'deleted') {
    return 'The source document for this map was deleted.';
  }
  if (status === 'detached') {
    return 'This map is no longer linked to a source document.';
  }
  if (status === 'missing') {
    return 'The source document for this map could not be found.';
  }
  return '';
};

export const sourceLabel = (source, verified = true) => {
  if (String(source) !== 'document') return 'AI explanation';
  return verified ? 'From document' : 'Old quote — not verified (source document unavailable)';
};

export const mapCounts = (mapData) => {
  const sections = mapData?.sections || [];
  const nodes = sections.reduce((total, section) => total + (section.nodes || []).length, 0);
  const edges = sections.reduce((total, section) => total + (section.edges || []).length, 0);
  const documentNodes = sections.reduce(
    (total, section) => total + (section.nodes || []).filter((node) => node.source === 'document').length,
    0,
  );
  const verified = sections.every((section) =>
    (section.nodes || []).every((node) => node.evidence_verified !== false),
  );
  return {
    sections: sections.length,
    nodes,
    edges,
    documentNodes: verified ? documentNodes : 0,
    aiNodes: nodes - documentNodes,
  };
};
