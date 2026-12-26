import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Layers, Loader2, Network, RefreshCw } from 'lucide-react';
import { toast } from 'sonner';
import SummaryDocument from './SummaryDocument';
import Quiz from '../pages/Quiz';
import Tutor from '../pages/Tutor';
import { aiService, conceptMapService, documentService, flashcardService } from '../services/api';
import { isEvidenceLinked } from '../lib/conceptMap';

const SUMMARY_TYPES = ['short', 'detailed', 'bullet_points', 'timeline'];

// Shared tool panels used by both the document study workspace and the central
// Revision page. The document and topic stay selected while switching tools.
const RevisionTools = ({ document, topic = '', activeTab = 'summary' }) => {
  const documentId = document?.id || null;

  const [maps, setMaps] = useState([]);
  const [generatingMap, setGeneratingMap] = useState(false);

  const [summaries, setSummaries] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loadingSummaries, setLoadingSummaries] = useState(true);
  const [summaryError, setSummaryError] = useState(null);
  const [loadingSummary, setLoadingSummary] = useState(false);

  const [flashcardSets, setFlashcardSets] = useState([]);
  const [loadingFlashcards, setLoadingFlashcards] = useState(true);
  const [flashcardError, setFlashcardError] = useState(null);
  const [generatingFlashcards, setGeneratingFlashcards] = useState(false);
  const [flashcardState, setFlashcardState] = useState(null);
  const [flashcardSetName, setFlashcardSetName] = useState('');

  const [visitedTabs, setVisitedTabs] = useState(() => new Set([activeTab]));

  useEffect(() => {
    setVisitedTabs((current) => {
      if (current.has(activeTab)) return current;
      const next = new Set(current);
      next.add(activeTab);
      return next;
    });
  }, [activeTab]);

  useEffect(() => {
    let active = true;
    if (!documentId) {
      setMaps([]);
      return undefined;
    }
    conceptMapService.list()
      .then((response) => {
        if (!active) return;
        const list = response.data?.concept_maps || [];
        setMaps(list.filter((map) => String(map.document_id) === String(documentId)));
      })
      .catch(() => { if (active) setMaps([]); });
    return () => { active = false; };
  }, [documentId]);

  const loadSummaries = useCallback(async () => {
    let active = true;
    setLoadingSummaries(true);
    setSummaryError(null);
    if (!documentId) {
      setSummaries([]);
      setSummary(null);
      setLoadingSummaries(false);
      return undefined;
    }
    try {
      const { data } = await documentService.getSummaries(documentId);
      if (!active) return undefined;
      const list = Array.isArray(data?.summaries) ? data.summaries : [];
      setSummaries(list);
      setSummary(list[0] || null);
    } catch (requestError) {
      if (!active) return undefined;
      setSummaryError(requestError?.response?.data?.detail || 'Could not load saved summaries.');
    } finally {
      if (active) setLoadingSummaries(false);
    }
    return () => { active = false; };
  }, [documentId]);

  useEffect(() => {
    let active = true;
    loadSummaries().then(() => {}).catch(() => {});
    return () => { active = false; };
  }, [loadSummaries]);

  const loadFlashcards = useCallback(async () => {
    let active = true;
    setLoadingFlashcards(true);
    setFlashcardError(null);
    if (!documentId) {
      setFlashcardSets([]);
      setLoadingFlashcards(false);
      return undefined;
    }
    try {
      const { data } = await flashcardService.list(documentId);
      if (!active) return undefined;
      const list = Array.isArray(data) ? data : [];
      setFlashcardSets(list.filter((set) => String(set.document_id) === String(documentId)));
    } catch (requestError) {
      if (!active) return undefined;
      setFlashcardError(requestError?.response?.data?.detail || 'Could not load flashcard sets.');
    } finally {
      if (active) setLoadingFlashcards(false);
    }
    return () => { active = false; };
  }, [documentId]);

  useEffect(() => {
    let active = true;
    loadFlashcards().then(() => {}).catch(() => {});
    return () => { active = false; };
  }, [loadFlashcards]);

  const documentMaps = useMemo(
    () => maps.filter((map) => String(map.document_id) === String(documentId)),
    [maps, documentId],
  );

  const generateSummary = async (type) => {
    if (loadingSummary || !documentId) return;
    const existing = summaries.find((item) => item.summary_type === type);
    if (existing) {
      setSummary(existing);
      return;
    }
    setLoadingSummary(true);
    try {
      const { data } = await aiService.generateSummary(documentId, type);
      setSummary(data);
      setSummaries((current) => [
        data,
        ...current.filter((item) => item.id !== data.id && item.summary_type !== data.summary_type),
      ]);
      toast.success('Summary ready.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not generate the summary.');
    } finally {
      setLoadingSummary(false);
    }
  };

  const generateMap = async () => {
    if (generatingMap || !documentId) return;
    setGeneratingMap(true);
    try {
      const { data } = await conceptMapService.generate(documentId, topic.trim() || null);
      setMaps((current) => [data, ...current]);
      toast.success('Concept map ready.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not generate the concept map.');
    } finally {
      setGeneratingMap(false);
    }
  };

  const generateFlashcards = async () => {
    if (generatingFlashcards || !documentId) return;
    if (!flashcardSetName.trim()) {
      toast.error('Name the flashcard set before creating it.');
      return;
    }
    setGeneratingFlashcards(true);
    try {
      const { data } = await aiService.generateFlashcards(documentId, flashcardSetName.trim());
      const count = Array.isArray(data?.flashcards) ? data.flashcards.length : 0;
      setFlashcardState({ id: data?.id, count });
      if (data?.id) {
        setFlashcardSets((current) => [data, ...current.filter((item) => item.id !== data.id)]);
      }
      toast.success(count ? `${count} flashcards created.` : 'No flashcards were created.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not create flashcards.');
    } finally {
      setGeneratingFlashcards(false);
    }
  };

  return (
    <>
      {activeTab === 'summary' && (
        <div className="card" data-testid="workspace-summary">
          <div className="flex flex-wrap gap-2 mb-4">
            {SUMMARY_TYPES.map((type) => {
              const saved = summaries.find((item) => item.summary_type === type);
              const active = summary?.summary_type === type;
              return (
                <button
                  key={type}
                  type="button"
                  onClick={() => generateSummary(type)}
                  disabled={loadingSummary || loadingSummaries}
                  className="px-3 py-2 rounded-xl border text-sm font-bold"
                  style={{
                    borderColor: 'var(--border-main)',
                    background: active ? 'var(--accent)' : 'var(--bg-surface)',
                    color: active ? 'var(--accent-ink)' : 'var(--text-main)',
                  }}
                >
                  {type.replace('_', ' ')}
                  {saved ? ' ✓' : ''}
                </button>
              );
            })}
          </div>
          {loadingSummaries ? (
            <p className="text-sm" style={{ color: 'var(--text-main)' }}>Loading saved summaries...</p>
          ) : summaryError ? (
            <div className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: 'var(--border-main)' }}>
              <p>{summaryError}</p>
              <button type="button" onClick={() => { loadSummaries(); }} className="underline font-bold mt-2 inline-flex items-center gap-1">
                <RefreshCw size={12} /> Try again
              </button>
            </div>
          ) : loadingSummary ? (
            <p className="text-sm" style={{ color: 'var(--text-main)' }}>Generating summary...</p>
          ) : summary ? (
            <div className="rounded-xl border p-4" style={{ borderColor: 'var(--border-main)' }}>
              <p className="text-xs mb-2 inline-flex items-center gap-1" style={{ color: 'var(--text-main)' }}>
                <CheckCircle2 size={12} /> Saved {String(summary.summary_type || '').replace('_', ' ')} summary
              </p>
              <SummaryDocument content={summary.content} />
            </div>
          ) : (
            <p className="text-sm" style={{ color: 'var(--text-main)' }}>
              No saved summary for this document yet. Pick a summary type to create one.
            </p>
          )}
        </div>
      )}

      {activeTab === 'map' && (
        <div className="card" data-testid="workspace-map">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <h2 className="text-xl font-bold" style={{ fontFamily: 'Outfit, sans-serif' }}>Concept maps</h2>
            <button type="button" className="btn-primary py-2 px-4 text-sm inline-flex items-center gap-1" onClick={generateMap} disabled={generatingMap}>
              {generatingMap ? <Loader2 size={14} className="animate-spin" /> : <Network size={14} />}
              {generatingMap ? 'Building...' : 'Generate map'}
            </button>
          </div>
          {documentMaps.length === 0 ? (
            <p className="text-sm" style={{ color: 'var(--text-main)' }}>No map for this document yet. Generate one to see how the ideas connect.</p>
          ) : (
            <ul className="space-y-2">
              {documentMaps.map((map) => {
                const linked = isEvidenceLinked(map);
                return (
                  <li key={map.id}>
                    <Link to={`/concept-maps/${map.id}`} className="flex items-center justify-between rounded-xl border px-3 py-2 text-sm font-bold" style={{ borderColor: 'var(--border-main)' }}>
                      <span>
                        {map.title}
                        {!linked && (
                          <span className="block text-xs font-normal mt-1" data-testid="workspace-map-status">
                            Source document unavailable · old quotes are not verified
                          </span>
                        )}
                      </span>
                      <span className="text-xs font-normal">{map.stats?.nodes || 0} nodes →</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}

      {activeTab === 'flashcards' && (
        <div className="card" data-testid="workspace-flashcards">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
            <h2 className="text-xl font-bold" style={{ fontFamily: 'Outfit, sans-serif' }}>Flashcards</h2>
            <Link to="/flashcards" className="btn-secondary py-2 px-4 text-sm">All flashcard sets</Link>
          </div>
          <p className="text-sm mb-3" style={{ color: 'var(--text-main)' }}>
            Your existing sets for this document are listed below. Name a new set before creating it; creating a new set adds another set and does not replace them.
          </p>
          <div className="flex flex-col sm:flex-row gap-2 mb-4">
            <input
              className="input-field flex-1"
              value={flashcardSetName}
              onChange={(event) => setFlashcardSetName(event.target.value)}
              maxLength={120}
              placeholder="New set name, e.g. Biology Unit 1"
              data-testid="workspace-flashcard-name-input"
            />
            <button type="button" className="btn-primary py-2 px-4 text-sm inline-flex items-center justify-center gap-1" onClick={generateFlashcards} disabled={generatingFlashcards}>
              {generatingFlashcards ? <Loader2 size={14} className="animate-spin" /> : <Layers size={14} />}
              {generatingFlashcards ? 'Creating...' : 'Create new set'}
            </button>
          </div>
          {topic.trim() && (
            <p className="text-xs mb-3" style={{ color: 'var(--text-main)' }}>
              Topic in use: <strong>{topic.trim()}</strong>
            </p>
          )}
          {flashcardState && (
            <div className="mb-4 rounded-xl border px-3 py-2 text-sm" style={{ borderColor: 'var(--border-main)' }}>
              {flashcardState.count ? (
                <span>
                  {flashcardState.count} cards created.{' '}
                  <Link to={`/flashcards?set=${flashcardState.id}`} className="underline font-bold">Open the set →</Link>
                </span>
              ) : (
                <span>No cards were created. Your existing sets are unchanged.</span>
              )}
            </div>
          )}
          {loadingFlashcards ? (
            <p className="text-sm" style={{ color: 'var(--text-main)' }}>Loading saved flashcards...</p>
          ) : flashcardError ? (
            <div className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: 'var(--border-main)' }}>
              <p>{flashcardError}</p>
              <button type="button" onClick={() => { loadFlashcards(); }} className="underline font-bold mt-2 inline-flex items-center gap-1">
                <RefreshCw size={12} /> Try again
              </button>
            </div>
          ) : flashcardSets.length === 0 ? (
            <p className="text-sm" style={{ color: 'var(--text-main)' }}>No flashcard sets for this document yet. Create one to start reviewing.</p>
          ) : (
            <ul className="space-y-2">
              {flashcardSets.map((set) => (
                <li key={set.id}>
                  <Link to={`/flashcards?set=${set.id}`} className="flex items-center justify-between rounded-xl border px-3 py-2 text-sm font-bold" style={{ borderColor: 'var(--border-main)' }}>
                    <span>{set.name || set.document_name || document?.original_filename}</span>
                    <span className="text-xs font-normal">{Array.isArray(set.flashcards) ? set.flashcards.length : 0} cards →</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {visitedTabs.has('quiz') && documentId && (
        <div hidden={activeTab !== 'quiz'} data-testid="workspace-quiz">
          <Quiz key={documentId} embedded fixedDocumentId={documentId} topic={topic.trim() || null} enableDraft />
        </div>
      )}

      {visitedTabs.has('tutor') && documentId && (
        <div hidden={activeTab !== 'tutor'} data-testid="workspace-tutor">
          <Tutor key={documentId} embedded fixedDocumentId={documentId} />
        </div>
      )}
    </>
  );
};

export default RevisionTools;
