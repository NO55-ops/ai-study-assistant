import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { FileText, Loader2, Network, Sparkles, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { conceptMapService, documentService } from '../services/api';
import { documentStatusMessage, isEvidenceLinked } from '../lib/conceptMap';

const ConceptMaps = () => {
  const navigate = useNavigate();
  const [maps, setMaps] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [documentId, setDocumentId] = useState('');
  const [topic, setTopic] = useState('');
  const [generating, setGenerating] = useState(false);
  const [busyId, setBusyId] = useState(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const [mapResponse, documentResponse] = await Promise.all([
          conceptMapService.list(),
          documentService.list(),
        ]);
        if (!active) return;
        setMaps(mapResponse.data.concept_maps);
        const rows = Array.isArray(documentResponse.data) ? documentResponse.data : [];
        setDocuments(rows);
        setDocumentId(rows[0]?.id || '');
        setError(null);
      } catch (requestError) {
        if (!active) return;
        setError(requestError?.response?.data?.detail || 'Could not load your concept maps.');
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => { active = false; };
  }, []);

  const generate = async () => {
    if (!documentId || generating) return;
    setGenerating(true);
    try {
      const { data } = await conceptMapService.generate(documentId, topic.trim() || null);
      toast.success('Concept map ready.');
      (data?.warnings || []).forEach((warning) => toast.message(warning));
      navigate(`/concept-maps/${data.id}`);
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not generate the concept map.');
    } finally {
      setGenerating(false);
    }
  };

  const remove = async (map) => {
    if (busyId) return;
    setBusyId(map.id);
    try {
      await conceptMapService.delete(map.id);
      setMaps((current) => current.filter((item) => item.id !== map.id));
      toast.success('Concept map deleted.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not delete the concept map.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="max-w-6xl mx-auto px-4 py-8">
        <div className="mb-8">
          <h1 className="text-4xl font-black" style={{ fontFamily: 'Outfit, sans-serif', color: 'var(--text-main)' }}>
            Concept maps
          </h1>
          <p className="mt-2 text-sm" style={{ color: 'var(--text-main)' }}>
            Turn one document into a linked map. Every node says whether it comes from the document or is an AI explanation.
          </p>
        </div>

        <div className="card mb-8">
          <h2 className="text-2xl font-black mb-4" style={{ fontFamily: 'Outfit, sans-serif' }}>Generate a map</h2>
          {documents.length === 0 ? (
            <p className="text-sm" style={{ color: 'var(--text-main)' }}>
              Upload a document first, then come back to map it. <Link to="/upload" className="underline font-bold">Upload a document</Link>.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
              <label className="text-sm font-bold md:col-span-1" style={{ color: 'var(--text-main)' }}>
                Document
                <select
                  className="input-field mt-1 w-full"
                  value={documentId}
                  onChange={(event) => setDocumentId(event.target.value)}
                >
                  {documents.map((document) => (
                    <option key={document.id} value={document.id}>{document.original_filename}</option>
                  ))}
                </select>
              </label>
              <label className="text-sm font-bold" style={{ color: 'var(--text-main)' }}>
                Focus topic (optional)
                <input
                  className="input-field mt-1 w-full"
                  value={topic}
                  onChange={(event) => setTopic(event.target.value)}
                  placeholder="For example: quadratic equations"
                  maxLength={120}
                />
              </label>
              <button type="button" className="btn-primary w-full" onClick={generate} disabled={generating || !documentId}>
                {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                {generating ? 'Building the map...' : 'Generate map'}
              </button>
            </div>
          )}
        </div>

        <h2 className="text-2xl font-black mb-4" style={{ fontFamily: 'Outfit, sans-serif' }}>Your maps</h2>
        {loading ? (
          <p className="text-sm" style={{ color: 'var(--text-main)' }}>Loading your maps...</p>
        ) : error ? (
          <div className="rounded-xl border-2 bg-[#FFE3DC] px-4 py-3 text-sm font-semibold" style={{ borderColor: 'var(--border-main)' }}>{error}</div>
        ) : maps.length === 0 ? (
          <div className="card text-center py-12">
            <Network className="w-14 h-14 mx-auto mb-3" style={{ color: 'var(--accent)' }} />
            <p className="font-bold" style={{ color: 'var(--text-main)' }}>No concept maps yet.</p>
            <p className="text-sm mt-1" style={{ color: 'var(--text-main)' }}>Generate one from a document above.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {maps.map((map) => {
              const linked = isEvidenceLinked(map);
              return (
              <div key={map.id} className="card flex flex-col justify-between">
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <Link to={`/concept-maps/${map.id}`} className="text-xl font-black hover:underline" style={{ fontFamily: 'Outfit, sans-serif' }}>
                      {map.title}
                    </Link>
                    <button
                      type="button"
                      onClick={() => remove(map)}
                      disabled={busyId === map.id}
                      className="p-2 rounded-lg border-2"
                      style={{ borderColor: 'var(--border-main)' }}
                      aria-label={`Delete ${map.title}`}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                  <p className="text-xs mt-1" style={{ color: 'var(--text-main)' }}>
                    {map.central ? `Central idea: ${map.central}` : null}
                  </p>
                  {!linked && (
                    <p className="text-xs font-semibold mt-2" data-testid="map-card-status" style={{ color: 'var(--text-main)' }}>
                      {documentStatusMessage(map.document_status)} Old quotes are not verified evidence.
                    </p>
                  )}
                  <p className="text-xs mt-2 flex items-center gap-1" style={{ color: 'var(--text-main)' }}>
                    <FileText size={12} /> {map.section_titles?.length || 0} sections · {map.stats?.nodes || 0} nodes · {map.stats?.edges || 0} links
                  </p>
                </div>
                <div className="mt-4 flex items-center justify-between text-xs">
                  {linked ? (
                    <span className="badge badge-mint">{map.stats?.document_nodes || 0} from document</span>
                  ) : (
                    <span className="badge badge-peach">{map.stats?.unverified_quotes || 0} old quotes — not verified</span>
                  )}
                  <span className="badge badge-peach">{map.stats?.ai_nodes || 0} AI-added</span>
                  <Link to={`/concept-maps/${map.id}`} className="underline font-bold">Open →</Link>
                </div>
              </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

export default ConceptMaps;
