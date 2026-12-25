import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft, BookOpen, Brain, CheckCircle2, HelpCircle, Layers, Loader2, Network,
  NotebookPen, RefreshCw, Sparkles,
} from 'lucide-react';
import { toast } from 'sonner';
import StudyWorkspace from '../components/StudyWorkspace';
import SummaryDocument from '../components/SummaryDocument';
import Quiz from './Quiz';
import Tutor from './Tutor';
import { aiService, conceptMapService, documentService, flashcardService } from '../services/api';
import { isEvidenceLinked } from '../lib/conceptMap';

const TABS = [
  { key: 'summary', label: 'Summary', icon: Sparkles },
  { key: 'map', label: 'Concept map', icon: Network },
  { key: 'flashcards', label: 'Flashcards', icon: Layers },
  { key: 'quiz', label: 'Quiz', icon: HelpCircle },
  { key: 'tutor', label: 'AI Tutor', icon: Brain },
  { key: 'revision', label: 'Revision', icon: BookOpen },
];

const SUMMARY_TYPES = ['short', 'detailed', 'bullet_points', 'timeline'];

const RevisionWorkspace = () => {
  const { id } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const topicParam = searchParams.get('topic') || '';
  const activeTab = TABS.some((tab) => tab.key === searchParams.get('tab'))
    ? searchParams.get('tab')
    : 'summary';

  const [document, setDocument] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [maps, setMaps] = useState([]);
  const [generatingMap, setGeneratingMap] = useState(false);

  const [summaries, setSummaries] = useState([]);
  const [summary, setSummary] = useState(null);
  const [summaryType, setSummaryType] = useState('detailed');
  const [loadingSummaries, setLoadingSummaries] = useState(true);
  const [summaryError, setSummaryError] = useState(null);
  const [loadingSummary, setLoadingSummary] = useState(false);

  const [flashcardSets, setFlashcardSets] = useState([]);
  const [loadingFlashcards, setLoadingFlashcards] = useState(true);
  const [flashcardError, setFlashcardError] = useState(null);
  const [generatingFlashcards, setGeneratingFlashcards] = useState(false);
  const [flashcardState, setFlashcardState] = useState(null);
  const [flashcardSetName, setFlashcardSetName] = useState('');

  const [revisionTopic, setRevisionTopic] = useState(topicParam);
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
    setRevisionTopic(topicParam);
  }, [topicParam]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([
      documentService.get(id),
      conceptMapService.list().catch(() => ({ data: { concept_maps: [] } })),
    ])
      .then(([documentResponse, mapResponse]) => {
        if (!active) return;
        setDocument(documentResponse.data);
        setMaps((mapResponse.data?.concept_maps || []).filter((map) => map.document_id === id));
        setError(null);
      })
      .catch((requestError) => {
        if (!active) return;
        setError(requestError?.response?.data?.detail || 'Could not load this document.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [id]);

  const loadSummaries = useCallback(async () => {
    let active = true;
    setLoadingSummaries(true);
    setSummaryError(null);
    try {
      const { data } = await documentService.getSummaries(id);
      if (!active) return;
      const list = Array.isArray(data?.summaries) ? data.summaries : [];
      setSummaries(list);
      if (list.length > 0) {
        setSummary(list[0]);
        if (list[0].summary_type) setSummaryType(list[0].summary_type);
      } else {
        setSummary(null);
      }
    } catch (requestError) {
      if (!active) return;
      setSummaryError(requestError?.response?.data?.detail || 'Could not load saved summaries.');
    } finally {
      if (active) setLoadingSummaries(false);
    }
    return () => { active = false; };
  }, [id]);

  useEffect(() => {
    let active = true;
    loadSummaries().then(() => {}).catch(() => {});
    return () => { active = false; };
  }, [loadSummaries]);

  const loadFlashcards = useCallback(async () => {
    let active = true;
    setLoadingFlashcards(true);
    setFlashcardError(null);
    try {
      const { data } = await flashcardService.list(id);
      if (!active) return;
      const list = Array.isArray(data) ? data : [];
      setFlashcardSets(list.filter((set) => String(set.document_id) === String(id)));
    } catch (requestError) {
      if (!active) return;
      setFlashcardError(requestError?.response?.data?.detail || 'Could not load flashcard sets.');
    } finally {
      if (active) setLoadingFlashcards(false);
    }
    return () => { active = false; };
  }, [id]);

  useEffect(() => {
    let active = true;
    loadFlashcards().then(() => {}).catch(() => {});
    return () => { active = false; };
  }, [loadFlashcards]);

  const setTab = (key) => {
    const next = new URLSearchParams(searchParams);
    next.set('tab', key);
    setSearchParams(next, { replace: true });
  };

  const documentMaps = useMemo(
    () => maps.filter((map) => map.document_id === id),
    [maps, id],
  );

  const generateSummary = async (type) => {
    if (loadingSummary) return;
    const existing = summaries.find((item) => item.summary_type === type);
    if (existing) {
      setSummary(existing);
      setSummaryType(type);
      return;
    }
    setSummaryType(type);
    setLoadingSummary(true);
    try {
      const { data } = await aiService.generateSummary(id, type);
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
    if (generatingMap) return;
    setGeneratingMap(true);
    try {
      const { data } = await conceptMapService.generate(id, revisionTopic.trim() || null);
      setMaps((current) => [data, ...current]);
      toast.success('Concept map ready.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not generate the concept map.');
    } finally {
      setGeneratingMap(false);
    }
  };

  const updateTopic = (value) => {
    setRevisionTopic(value);
    const next = new URLSearchParams(searchParams);
    if (value.trim()) next.set('topic', value);
    else next.delete('topic');
    setSearchParams(next, { replace: true });
  };

  const generateFlashcards = async () => {
    if (generatingFlashcards) return;
    if (!flashcardSetName.trim()) {
      toast.error('Name the flashcard set before creating it.');
      return;
    }
    setGeneratingFlashcards(true);
    try {
      const { data } = await aiService.generateFlashcards(id, flashcardSetName.trim());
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

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--bg-main)' }}>
        <Loader2 className="w-8 h-8 animate-spin" style={{ color: 'var(--accent)' }} />
      </div>
    );
  }

  if (error || !document) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--bg-main)' }}>
        <div className="text-center">
          <p className="text-lg font-bold mb-4" style={{ color: 'var(--text-main)' }}>{error || 'Document not found.'}</p>
          <Link to="/documents" className="btn-primary inline-block">Back to documents</Link>
        </div>
      </div>
    );
  }

  const encode = (value) => encodeURIComponent(value);

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="max-w-7xl mx-auto px-4 py-8">
        <Link to={`/documents/${id}`} className="inline-flex items-center gap-1 text-sm font-bold underline mb-4" style={{ color: 'var(--accent)' }}>
          <ArrowLeft size={14} /> Back to document
        </Link>

        <div className="mb-5">
          <h1 className="text-4xl font-bold" style={{ fontFamily: 'Outfit, sans-serif', color: 'var(--text-main)' }}>Study workspace</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-main)' }}>
            One document and topic stay selected while you move between tools.
          </p>
          <label className="mt-3 block max-w-md text-sm font-bold" style={{ color: 'var(--text-main)' }}>
            Topic for this study session (optional)
            <input
              className="input-field mt-1 w-full"
              value={revisionTopic}
              onChange={(event) => updateTopic(event.target.value)}
              maxLength={120}
              placeholder="For example: quadratic equations"
              data-testid="workspace-topic-input"
            />
          </label>
        </div>

        <div className="mb-4 flex flex-wrap gap-2" role="tablist" aria-label="Study tools">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const selected = activeTab === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                role="tab"
                aria-selected={selected}
                onClick={() => setTab(tab.key)}
                className="inline-flex items-center gap-1 px-3 py-2 rounded-xl border text-sm font-bold"
                style={{
                  borderColor: 'var(--border-main)',
                  background: selected ? 'var(--accent)' : 'var(--bg-surface)',
                  color: selected ? 'var(--accent-ink)' : 'var(--text-main)',
                }}
              >
                <Icon size={14} /> {tab.label}
              </button>
            );
          })}
        </div>

        <StudyWorkspace document={document} title={document.original_filename} sessionType="revision">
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
            <div className="card">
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
              {revisionTopic.trim() && (
                <p className="text-xs mb-3" style={{ color: 'var(--text-main)' }}>
                  Topic in use: <strong>{revisionTopic.trim()}</strong>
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
                        <span>{set.name || set.document_name || document.original_filename}</span>
                        <span className="text-xs font-normal">{Array.isArray(set.flashcards) ? set.flashcards.length : 0} cards →</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {visitedTabs.has('quiz') && (
            <div hidden={activeTab !== 'quiz'} data-testid="workspace-quiz">
              <Quiz key={id} embedded fixedDocumentId={id} topic={revisionTopic.trim() || null} enableDraft />
            </div>
          )}

          {visitedTabs.has('tutor') && (
            <div hidden={activeTab !== 'tutor'} data-testid="workspace-tutor">
              <Tutor key={id} embedded fixedDocumentId={id} />
            </div>
          )}

          {activeTab === 'revision' && (
            <div className="card">
              <h2 className="text-xl font-bold mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>Start a revision session</h2>
              <p className="text-sm mb-4" style={{ color: 'var(--text-main)' }}>
                Name the topic you want to revise. An active session for this document and topic is reused, so a refresh does not create a duplicate.
              </p>
              <div className="flex flex-wrap gap-2 items-end">
                <label className="text-sm font-bold flex-1 min-w-[220px]" style={{ color: 'var(--text-main)' }}>
                  Topic
                  <input
                    className="input-field mt-1 w-full"
                    value={revisionTopic}
                    onChange={(event) => updateTopic(event.target.value)}
                    maxLength={120}
                    placeholder="For example: quadratic equations"
                    data-testid="revision-topic-input"
                  />
                </label>
                <Link
                  to={`/revision?doc=${encode(id)}&topic=${encode(revisionTopic.trim())}`}
                  className={`btn-primary py-2 px-4 text-sm ${revisionTopic.trim() ? '' : 'pointer-events-none opacity-50'}`}
                  aria-disabled={!revisionTopic.trim()}
                >
                  <NotebookPen size={14} className="inline mr-1" /> Start revision
                </Link>
              </div>
            </div>
          )}
        </StudyWorkspace>
      </div>
    </div>
  );
};

export default RevisionWorkspace;
