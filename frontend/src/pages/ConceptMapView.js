import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, BookOpen, Loader2, RefreshCw, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { conceptMapService } from '../services/api';
import ConceptMapCanvas from '../components/ConceptMapCanvas';
import { documentStatusMessage, isEvidenceLinked, mapCounts, sourceLabel } from '../lib/conceptMap';

const kindBadge = {
  concept: 'badge-mint',
  definition: 'badge-butter',
  example: 'badge-mint',
  formula: 'badge-peach',
  process: 'badge-peach',
  fact: 'badge-butter',
};

const ConceptMapView = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [map, setMap] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeKey, setActiveKey] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [regenerating, setRegenerating] = useState(false);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    conceptMapService.get(id)
      .then(({ data }) => {
        if (!active) return;
        setMap(data);
        setActiveKey(data?.map_data?.sections?.[0]?.key || null);
        setSelectedId(null);
        setError(null);
      })
      .catch((requestError) => {
        if (!active) return;
        setError(requestError?.response?.data?.detail || 'Could not open this concept map.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [id]);

  const sections = useMemo(() => map?.map_data?.sections || [], [map]);
  const section = useMemo(
    () => sections.find((item) => item.key === activeKey) || sections[0] || null,
    [sections, activeKey],
  );
  const linked = isEvidenceLinked(map);
  const counts = mapCounts(map?.map_data);
  const selected = section?.nodes?.find((node) => node.id === selectedId) || null;
  const unverifiedQuotes = map?.stats?.unverified_quotes ?? (linked ? 0 : counts.documentNodes);
  const sectionDocumentNodes = (section?.nodes || []).filter((node) => node.source === 'document').length;

  const regenerate = async () => {
    if (!section || regenerating) return;
    setRegenerating(true);
    try {
      const { data } = await conceptMapService.regenerateSection(id, section.key);
      setMap(data.map);
      setSelectedId(null);
      toast.success(`Section "${section.title}" regenerated. Other sections are unchanged.`);
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not regenerate this section.');
    } finally {
      setRegenerating(false);
    }
  };

  const remove = async () => {
    if (deleting) return;
    setDeleting(true);
    try {
      await conceptMapService.delete(id);
      toast.success('Concept map deleted.');
      navigate('/concept-maps');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not delete this concept map.');
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--bg-main)' }}>
        <Loader2 className="w-8 h-8 animate-spin" style={{ color: 'var(--accent)' }} />
      </div>
    );
  }

  if (error || !map) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--bg-main)' }}>
        <div className="text-center">
          <p className="text-lg font-bold mb-4" style={{ color: 'var(--text-main)' }}>{error || 'Concept map not found.'}</p>
          <Link to="/concept-maps" className="btn-primary inline-block">Back to concept maps</Link>
        </div>
      </div>
    );
  }

  const revisionTopic = map.map_data?.central || section?.title || map.title;

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="max-w-7xl mx-auto px-4 py-8">
        <Link to="/concept-maps" className="inline-flex items-center gap-1 text-sm font-bold underline mb-4" style={{ color: 'var(--accent)' }}>
          <ArrowLeft size={14} /> All concept maps
        </Link>

        <div className="flex flex-wrap items-start justify-between gap-4 mb-6">
          <div>
            <h1 className="text-4xl font-bold" style={{ fontFamily: 'Outfit, sans-serif', color: 'var(--text-main)' }}>{map.title}</h1>
            <p className="mt-1 text-sm" style={{ color: 'var(--text-main)' }}>
              {map.map_data?.document_title || 'Document'} · {counts.sections} section{counts.sections === 1 ? '' : 's'} · {counts.nodes} node{counts.nodes === 1 ? '' : 's'} · {counts.edges} link{counts.edges === 1 ? '' : 's'} · version {map.version}
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {linked ? (
                <span className="badge badge-mint">{counts.documentNodes} from document</span>
              ) : (
                <span className="badge badge-peach" data-testid="map-unverified-badge">{unverifiedQuotes} old quotes — not verified</span>
              )}
              <span className="badge badge-peach">{counts.aiNodes} AI-added explanations</span>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {linked && map.document_id && (
              <Link
                to={`/documents/${map.document_id}/revise?topic=${encodeURIComponent(revisionTopic)}`}
                className="btn-primary py-2 px-4 text-sm inline-flex items-center gap-1"
              >
                <BookOpen size={14} /> Start revision
              </Link>
            )}
            <button type="button" className="btn-secondary py-2 px-4 text-sm inline-flex items-center gap-1" onClick={regenerate} disabled={regenerating || !section || !linked} title={linked ? undefined : 'The source document is unavailable, so this map cannot be regenerated.'}>
              {regenerating ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
              {regenerating ? 'Regenerating...' : 'Regenerate this section'}
            </button>
            <button type="button" className="py-2 px-4 text-sm rounded-xl border font-bold inline-flex items-center gap-1" style={{ borderColor: 'var(--border-main)', color: 'var(--text-main)' }} onClick={remove} disabled={deleting}>
              <Trash2 size={14} /> Delete
            </button>
          </div>
        </div>

        {!linked && (
          <div className="rounded-xl border px-4 py-3 mb-4 text-sm font-semibold" data-testid="map-evidence-status" style={{ borderColor: 'var(--border-main)', background: 'var(--muted-bg)' }}>
            {documentStatusMessage(map.document_status)} Old quotations are shown for reference only and are not verified evidence. Regeneration is disabled.
          </div>
        )}

        <div className="flex flex-wrap gap-2 mb-4" role="tablist" aria-label="Concept-map sections">
          {sections.map((item) => (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={section?.key === item.key}
              onClick={() => { setActiveKey(item.key); setSelectedId(null); }}
              className="px-3 py-2 rounded-xl border text-sm font-bold"
              style={{
                borderColor: 'var(--border-main)',
                background: section?.key === item.key ? 'var(--accent)' : 'var(--bg-surface)',
                color: section?.key === item.key ? 'var(--accent-ink)' : 'var(--text-main)',
              }}
            >
              {item.title}
              <span className="ml-2 text-xs opacity-80">{item.nodes.length}</span>
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="lg:col-span-2">
            {section && <ConceptMapCanvas section={section} selectedId={selectedId} onSelect={setSelectedId} />}
          </div>

          <div className="card">
            {selected ? (
              <>
                <span className={`badge ${kindBadge[selected.kind] || 'badge-mint'}`}>{selected.kind}</span>
                <h2 className="text-2xl font-bold mt-3 mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>{selected.label}</h2>
                <p className="text-sm mb-4" style={{ color: 'var(--text-main)' }}>{selected.description || 'No description.'}</p>
                <p className="text-xs font-bold uppercase tracking-wide mb-1" style={{ color: 'var(--text-main)' }}>Source</p>
                <p className="text-sm font-bold mb-3" data-testid="map-source-label">{sourceLabel(selected.source, linked)}</p>
                {selected.evidence ? (
                  <>
                    {!linked && (
                      <p className="text-xs font-semibold mb-2" data-testid="map-evidence-note" style={{ color: 'var(--text-main)' }}>
                        This quotation came from a source document that is no longer available. It is kept for reference only and is not verified evidence.
                      </p>
                    )}
                    <blockquote className="text-sm italic border-l-4 pl-3" data-testid="map-evidence-quote" style={{ borderColor: linked ? 'var(--accent)' : 'var(--border-main)' }}>
                      “{selected.evidence}”
                    </blockquote>
                  </>
                ) : (
                  <p className="text-xs" style={{ color: 'var(--text-main)' }}>
                    This is an AI explanation, not a direct quote from the document.
                  </p>
                )}
              </>
            ) : (
              <>
                <h2 className="text-xl font-bold mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>{section?.title || 'Section'}</h2>
                {map.map_data?.central && (
                  <p className="text-sm mb-3" style={{ color: 'var(--text-main)' }}>
                    <span className="font-bold">Central idea:</span> {map.map_data.central}
                  </p>
                )}
                <p className="text-sm mb-4" style={{ color: 'var(--text-main)' }}>{section?.summary || 'Select a node to read its description and source.'}</p>
                <p className="text-xs font-bold uppercase tracking-wide mb-2" style={{ color: 'var(--text-main)' }}>This section</p>
                <ul className="text-sm space-y-1" style={{ color: 'var(--text-main)' }}>
                  <li>{section?.nodes?.length || 0} nodes</li>
                  <li>{section?.edges?.length || 0} typed links</li>
                  <li data-testid="map-section-evidence-count">
                    {linked
                      ? `${sectionDocumentNodes} backed by a document quote`
                      : `${sectionDocumentNodes} old quotes (not verified)`}
                  </li>
                </ul>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ConceptMapView;
