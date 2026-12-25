import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Maximize2, Minus, Plus } from 'lucide-react';
import { layoutSection, sourceLabel, visibleSection, wrapLabel } from '../lib/conceptMap';

const NODE_FILL = {
  concept: 'var(--bg-surface)',
  definition: 'var(--bg-subtle)',
  example: 'var(--accent-soft)',
  formula: 'var(--muted-bg)',
  process: 'var(--muted-bg)',
  fact: 'var(--bg-subtle)',
};

const ConceptMapCanvas = ({ section, selectedId, onSelect }) => {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [collapsed, setCollapsed] = useState([]);
  const [fitScale, setFitScale] = useState(1);
  const dragRef = useRef(null);
  const containerRef = useRef(null);

  const visible = useMemo(() => visibleSection(section, collapsed), [section, collapsed]);
  const layout = useMemo(() => layoutSection(visible), [visible]);
  const collapsedSet = new Set(collapsed);

  // Start zoomed out just enough to show the whole map in the panel, so the
  // right-hand column is not clipped before the student pans.
  useEffect(() => {
    const node = containerRef.current;
    if (!node) return undefined;
    const measure = () => {
      const available = node.clientWidth - 4;
      setFitScale(layout.width ? Math.min(1, available / layout.width) : 1);
    };
    measure();
    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null;
    if (observer) observer.observe(node);
    return () => { if (observer) observer.disconnect(); };
  }, [layout.width]);

  useEffect(() => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setCollapsed([]);
  }, [section?.key]);

  const scale = fitScale * zoom;

  const startDrag = (event) => {
    dragRef.current = { x: event.clientX, y: event.clientY, panX: pan.x, panY: pan.y };
    event.currentTarget.setPointerCapture?.(event.pointerId);
  };
  const moveDrag = (event) => {
    if (!dragRef.current) return;
    setPan({
      x: dragRef.current.panX + (event.clientX - dragRef.current.x),
      y: dragRef.current.panY + (event.clientY - dragRef.current.y),
    });
  };
  const endDrag = () => { dragRef.current = null; };

  const toggleCollapse = (nodeId) => {
    setCollapsed((current) => (
      current.includes(nodeId)
        ? current.filter((id) => id !== nodeId)
        : [...current, nodeId]
    ));
  };

  const hasChildren = (nodeId) => (section?.edges || []).some((edge) => edge.from === nodeId);

  return (
    <div className="rounded-xl border overflow-hidden" style={{ borderColor: 'var(--border-main)', background: 'var(--bg-surface)' }}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2" style={{ borderColor: 'var(--border-main)' }}>
        <p className="text-xs font-bold uppercase tracking-wide" style={{ color: 'var(--text-main)' }}>
          {layout.nodes.length} nodes · {layout.edges.length} links
        </p>
        <div className="flex items-center gap-1">
          <button type="button" className="p-2 rounded-lg border" style={{ borderColor: 'var(--border-main)' }} onClick={() => setZoom((value) => Math.max(0.5, Number((value - 0.1).toFixed(2))))} aria-label="Zoom out">
            <Minus size={14} />
          </button>
          <span className="w-12 text-center text-xs font-bold" style={{ color: 'var(--text-main)' }}>{Math.round(zoom * 100)}%</span>
          <button type="button" className="p-2 rounded-lg border" style={{ borderColor: 'var(--border-main)' }} onClick={() => setZoom((value) => Math.min(1.8, Number((value + 0.1).toFixed(2))))} aria-label="Zoom in">
            <Plus size={14} />
          </button>
          <button
            type="button"
            className="p-2 rounded-lg border"
            style={{ borderColor: 'var(--border-main)' }}
            onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }); setCollapsed([]); }}
            aria-label="Reset view"
          >
            <Maximize2 size={14} />
          </button>
        </div>
      </div>

      <div ref={containerRef} className="relative w-full overflow-hidden" style={{ height: 520, touchAction: 'none', cursor: 'grab' }}>
        {!layout.nodes.length ? (
          <p className="absolute inset-0 flex items-center justify-center text-sm" style={{ color: 'var(--text-main)' }}>
            This section has no nodes.
          </p>
        ) : (
          <svg
            width="100%"
            height="100%"
            onPointerDown={startDrag}
            onPointerMove={moveDrag}
            onPointerUp={endDrag}
            onPointerLeave={endDrag}
            role="img"
            aria-label={`Concept map: ${section?.title || 'section'}`}
          >
            <defs>
              <marker id="concept-arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto" markerUnits="strokeWidth">
                <path d="M0,0 L0,6 L9,3 z" fill="var(--text-main)" />
              </marker>
            </defs>
            <g transform={`translate(${pan.x} ${pan.y}) scale(${scale})`}>
              <rect x={0} y={0} width={layout.width} height={layout.height} fill="transparent" />
              {layout.edges.map((edge) => (
                <g key={edge.id || `${edge.from}-${edge.to}`}>
                  <path
                    d={`M ${edge.x1} ${edge.y1} C ${edge.mx} ${edge.y1}, ${edge.mx} ${edge.y2}, ${edge.x2} ${edge.y2}`}
                    fill="none"
                    stroke="var(--text-main)"
                    strokeWidth={1.6}
                    markerEnd="url(#concept-arrow)"
                    opacity={0.75}
                  />
                  <text
                    x={edge.mx}
                    y={edge.my - 6}
                    textAnchor="middle"
                    fontSize={10}
                    fontWeight={700}
                    fill="var(--text-muted)"
                    stroke="var(--bg-main)"
                    strokeWidth={3}
                    paintOrder="stroke"
                  >
                    {edge.relation}
                  </text>
                </g>
              ))}

              {layout.nodes.map((node) => {
                const selected = selectedId === node.id;
                return (
                  <g
                    key={node.id}
                    transform={`translate(${node.x} ${node.y})`}
                    onClick={(event) => {
                      event.stopPropagation();
                      onSelect?.(node.id);
                    }}
                    onDoubleClick={(event) => {
                      event.stopPropagation();
                      if (hasChildren(node.id)) toggleCollapse(node.id);
                    }}
                    style={{ cursor: 'pointer' }}
                  >
                    <rect
                      width={node.width}
                      height={node.height}
                      rx={16}
                      fill={NODE_FILL[node.kind] || NODE_FILL.concept}
                      stroke="var(--text-main)"
                      strokeWidth={selected ? 4 : 2}
                    />
                    {wrapLabel(node.label).map((line, index, lines) => (
                      <text
                        key={index}
                        x={12}
                        y={26 + index * 14 - (lines.length - 1) * 5}
                        fontSize={12}
                        fontWeight={800}
                        fill="var(--text-main)"
                      >
                        {line}
                      </text>
                    ))}
                    <text x={12} y={node.height - 10} fontSize={9} fontWeight={700} fill={node.source === 'document' ? 'var(--text-muted)' : 'var(--text-main)'}>
                      {sourceLabel(node.source)}
                    </text>
                    {hasChildren(node.id) && (
                      <g
                        transform={`translate(${node.width - 16} ${node.height - 14})`}
                        onClick={(event) => { event.stopPropagation(); toggleCollapse(node.id); }}
                      >
                        <circle r={9} fill="var(--bg-surface)" stroke="var(--text-main)" strokeWidth={1.5} />
                        <text textAnchor="middle" y={3.5} fontSize={11} fontWeight={900} fill="var(--text-main)">
                          {collapsedSet.has(node.id) ? '+' : '−'}
                        </text>
                      </g>
                    )}
                  </g>
                );
              })}
            </g>
          </svg>
        )}
      </div>
      <p className="border-t px-3 py-2 text-[11px]" style={{ borderColor: 'var(--border-main)', color: 'var(--text-main)' }}>
        Drag to pan. Double-click a node, or use its +/− button, to collapse a branch. Select a node to read its evidence.
      </p>
    </div>
  );
};

export default ConceptMapCanvas;
