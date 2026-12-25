import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { aiService, flashcardService, documentService } from '../services/api';
import { Layers, ArrowLeft, ArrowRight, RefreshCw, Pencil, Trash2, Plus, Save, X, Check } from 'lucide-react';
import { toast } from 'sonner';
import StudyWorkspace from '../components/StudyWorkspace';

// Newest sets first so a freshly generated set is the one on screen; sets
// without a usable timestamp keep their relative order at the end.
const sortFlashcardSets = (sets) =>
  [...sets].sort((a, b) => {
    const aTime = Date.parse(a?.created_at || '');
    const bTime = Date.parse(b?.created_at || '');
    const aValid = Number.isFinite(aTime);
    const bValid = Number.isFinite(bTime);
    if (aValid && bValid) return bTime - aTime;
    if (aValid) return -1;
    if (bValid) return 1;
    return 0;
  });

const setIdOf = (set) => set?.id;
const progressFor = (set) => (set?.study_progress && typeof set.study_progress === 'object' ? set.study_progress : {});

const Flashcards = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const requestedSetId = searchParams.get('set');

  const [flashcardSets, setFlashcardSets] = useState([]);
  const [selectedSet, setSelectedSet] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [onlyDifficult, setOnlyDifficult] = useState(false);
  const [studyDeck, setStudyDeck] = useState(null);
  const [progressSaving, setProgressSaving] = useState(false);

  const [editing, setEditing] = useState(false);
  const [editName, setEditName] = useState('');
  const [editCards, setEditCards] = useState([]);
  const [savingEdit, setSavingEdit] = useState(false);

  const [newSetDocument, setNewSetDocument] = useState('');
  const [newSetName, setNewSetName] = useState('');
  const [creatingSet, setCreatingSet] = useState(false);

  const fetchFlashcards = useCallback(async () => {
    try {
      const [flashcardsResponse, documentsResponse] = await Promise.all([
        flashcardService.list(),
        documentService.list().catch(() => ({ data: [] })),
      ]);
      const flashcardsData = flashcardsResponse?.data || [];
      const documentsData = documentsResponse?.data || [];
      setDocuments(Array.isArray(documentsData) ? documentsData : []);
      const orderedSets = sortFlashcardSets(flashcardsData);
      setFlashcardSets(orderedSets);
      const requestedSet = orderedSets.find((set) => set.id === requestedSetId);
      // Link straight to a just-generated set when one is requested, otherwise
      // default to the newest set.
      setSelectedSet(requestedSet || orderedSets[0] || null);
      setError(null);
    } catch (e) {
      setError(e?.response?.data?.detail || 'Failed to load flashcards');
      toast.error('Failed to load flashcards');
    } finally {
      setLoading(false);
    }
  }, [requestedSetId]);

  useEffect(() => {
    fetchFlashcards();
  }, [fetchFlashcards]);

  const setProgress = useMemo(() => progressFor(selectedSet), [selectedSet]);
  const allCards = useMemo(() => selectedSet?.flashcards || [], [selectedSet]);
  const difficultIndexes = useMemo(
    () => allCards.map((_, index) => index).filter((index) => setProgress[String(index)]?.status === 'difficult'),
    [allCards, setProgress],
  );
  const deckIndexes = useMemo(() => {
    if (onlyDifficult) return difficultIndexes;
    return allCards.map((_, index) => index);
  }, [allCards, onlyDifficult, difficultIndexes]);

  const activeIndex = deckIndexes[currentIndex];
  const currentCard = activeIndex !== undefined ? allCards[activeIndex] : null;
  const selectedDocument = documents.find((doc) => doc.id === selectedSet?.document_id) || null;
  const knownCount = Object.values(setProgress).filter((entry) => entry?.status === 'known').length;
  const difficultCount = Object.values(setProgress).filter((entry) => entry?.status === 'difficult').length;
  const reviewedCount = Object.keys(setProgress).length;
  const progressPercent = allCards.length ? Math.round((reviewedCount / allCards.length) * 100) : 0;

  const selectSet = (set) => {
    setSelectedSet(set);
    setCurrentIndex(0);
    setFlipped(false);
    setOnlyDifficult(false);
    setStudyDeck(null);
    setEditing(false);
  };

  const nextCard = () => {
    if (!selectedSet || deckIndexes.length === 0) return;
    if (currentIndex < deckIndexes.length - 1) {
      setCurrentIndex(currentIndex + 1);
      setFlipped(false);
    }
  };

  const prevCard = () => {
    if (currentIndex > 0) {
      setCurrentIndex(currentIndex - 1);
      setFlipped(false);
    }
  };

  const shuffle = () => {
    if (!selectedSet || deckIndexes.length === 0) return;
    // Shuffle only the order shown on screen; the stored set is untouched.
    const shuffled = [...deckIndexes].sort(() => Math.random() - 0.5);
    setStudyDeck(shuffled);
    setCurrentIndex(0);
    setFlipped(false);
    toast.success('Flashcards shuffled!');
  };

  const visibleDeck = studyDeck && !onlyDifficult ? studyDeck : deckIndexes;
  const visibleIndex = studyDeck && !onlyDifficult ? visibleDeck[currentIndex] : activeIndex;
  const visibleCard = visibleIndex !== undefined ? allCards[visibleIndex] : null;

  const markCard = async (result) => {
    if (!selectedSet || activeIndex === undefined || progressSaving) return;
    if (typeof flashcardService.saveProgress !== 'function') {
      toast.error('Progress saving is unavailable right now.');
      return;
    }
    setProgressSaving(true);
    try {
      const { data } = await flashcardService.saveProgress(selectedSet.id, activeIndex, result);
      const updated = { ...selectedSet, study_progress: data?.study_progress || { ...setProgress } };
      setSelectedSet(updated);
      setFlashcardSets((sets) => sets.map((set) => (set.id === updated.id ? updated : set)));
      toast.success(result === 'known' ? 'Marked as known.' : 'Marked for review.');
      if (currentIndex < visibleDeck.length - 1) {
        setCurrentIndex(currentIndex + 1);
        setFlipped(false);
      }
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not save card progress.');
    } finally {
      setProgressSaving(false);
    }
  };

  const startEditing = () => {
    if (!selectedSet) return;
    setEditName(selectedSet.name || selectedSet.document_name || 'Flashcard set');
    setEditCards((selectedSet.flashcards || []).map((card) => ({ front: card.front || '', back: card.back || '', hint: card.hint || '' })));
    setEditing(true);
  };

  const saveEdits = async () => {
    if (!selectedSet || savingEdit) return;
    if (!editName.trim()) {
      toast.error('Give the flashcard set a name.');
      return;
    }
    const cleaned = editCards.map((card) => ({
      front: card.front.trim(),
      back: card.back.trim(),
      ...(card.hint || '').trim() ? { hint: card.hint.trim() } : {},
    }));
    if (cleaned.length === 0 || cleaned.some((card) => !card.front || !card.back)) {
      toast.error('Every card needs a front and a back.');
      return;
    }
    if (typeof flashcardService.update !== 'function') {
      toast.error('Editing is unavailable right now.');
      return;
    }
    setSavingEdit(true);
    try {
      const { data } = await flashcardService.update(selectedSet.id, { name: editName.trim(), flashcards: cleaned });
      const updated = { ...selectedSet, ...data };
      setSelectedSet(updated);
      setFlashcardSets((sets) => sets.map((set) => (set.id === updated.id ? updated : set)));
      setEditing(false);
      setCurrentIndex(0);
      setFlipped(false);
      toast.success('Flashcard set updated.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not update the flashcard set.');
    } finally {
      setSavingEdit(false);
    }
  };

  const deleteSelectedSet = async () => {
    if (!selectedSet) return;
    if (typeof flashcardService.delete !== 'function') {
      toast.error('Deleting is unavailable right now.');
      return;
    }
    if (typeof window !== 'undefined' && typeof window.confirm === 'function' && !window.confirm(`Delete "${selectedSet.name || selectedSet.document_name}"? This cannot be undone.`)) {
      return;
    }
    try {
      await flashcardService.delete(selectedSet.id);
      const remaining = flashcardSets.filter((set) => set.id !== selectedSet.id);
      setFlashcardSets(remaining);
      selectSet(remaining[0] || null);
      toast.success('Flashcard set deleted.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not delete the flashcard set.');
    }
  };

  const createSet = async () => {
    if (creatingSet) return;
    if (!newSetDocument) {
      toast.error('Choose a document first.');
      return;
    }
    if (!newSetName.trim()) {
      toast.error('Name the flashcard set before creating it.');
      return;
    }
    if (typeof aiService.generateFlashcards !== 'function') {
      toast.error('Creating flashcards is unavailable right now.');
      return;
    }
    setCreatingSet(true);
    try {
      const { data } = await aiService.generateFlashcards(newSetDocument, newSetName.trim());
      const created = { ...data, name: data?.name || newSetName.trim(), study_progress: data?.study_progress || {}, flashcards: data?.flashcards || [] };
      const nextSets = sortFlashcardSets([created, ...flashcardSets.filter((set) => set.id !== created.id)]);
      setFlashcardSets(nextSets);
      selectSet(created);
      setNewSetName('');
      toast.success(created.flashcards.length ? `Flashcard set created with ${created.flashcards.length} cards.` : 'No flashcards were created.');
    } catch (requestError) {
      toast.error(requestError?.response?.data?.detail || 'Could not create the flashcard set.');
    } finally {
      setCreatingSet(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen" style={{ background: 'var(--bg-main)' }}>
        <div className="text-center">
          <div className="spinner mx-auto"></div>
          <p className="mt-4 text-[color:var(--text-main)] font-semibold">Loading flashcards...</p>
        </div>
      </div>
    );
  }

  const createPanel = (
    <div className="card mb-6" data-testid="create-flashcard-set-card">
      <h2 className="text-xl font-bold text-[color:var(--text-main)] mb-3" style={{ fontFamily: 'Outfit, sans-serif' }}>Create a new set</h2>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <label className="text-sm font-bold text-[color:var(--text-main)]">Document
          <select className="input-field mt-1 w-full" value={newSetDocument} onChange={(event) => setNewSetDocument(event.target.value)} data-testid="flashcard-document-select">
            <option value="">Choose a document</option>
            {documents.map((doc) => <option key={doc.id} value={doc.id}>{doc.original_filename}</option>)}
          </select>
        </label>
        <label className="text-sm font-bold text-[color:var(--text-main)]">Set name
          <input className="input-field mt-1 w-full" value={newSetName} maxLength={120} placeholder="e.g. Biology Unit 1" onChange={(event) => setNewSetName(event.target.value)} data-testid="flashcard-set-name-input" />
        </label>
        <div className="flex items-end">
          <button type="button" className="btn-primary w-full py-2 px-4 text-sm inline-flex items-center justify-center gap-2" onClick={createSet} disabled={creatingSet} data-testid="create-flashcard-set-btn">
            {creatingSet ? <RefreshCw size={14} className="animate-spin" /> : <Plus size={14} />}
            {creatingSet ? 'Creating...' : 'Create set'}
          </button>
        </div>
      </div>
    </div>
  );

  if (flashcardSets.length === 0) {
    return (
      <div className="min-h-screen noise-overlay px-4 py-10" style={{ background: 'var(--bg-main)' }}>
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-8">
            <Layers className="w-24 h-24 text-[color:var(--text-main)] mx-auto mb-6 opacity-20" strokeWidth={1.5} />
            <h2 className="text-3xl font-bold text-[color:var(--text-main)] mb-4" style={{ fontFamily: 'Outfit, sans-serif' }}>
              No Flashcards Yet
            </h2>
            <p className="text-[color:var(--text-main)]">Generate flashcards from your documents to get started</p>
          </div>
          {error && <p className="text-center text-sm font-semibold mb-4">{error}</p>}
          {createPanel}
        </div>
      </div>
    );
  }

  const setTitle = selectedSet ? selectedSet.name || selectedSet.document_name || 'Flashcards' : 'Flashcards';

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <StudyWorkspace
        document={selectedDocument}
        title={setTitle}
        subtitle="Review key concepts while keeping the original material visible beside your study set."
        sessionType="Flashcard review"
      >
        <div className="study-workspace__section">
          <div className="text-center mb-8">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-[var(--accent-soft)] rounded-2xl border border-[color:var(--border-main)] neo-shadow mb-4">
              <Layers className="w-8 h-8 text-[color:var(--text-main)]" strokeWidth={2.5} />
            </div>
            <h1 className="text-5xl font-bold text-[color:var(--text-main)] tracking-tight mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>
              Flashcards
            </h1>
            <p className="text-lg text-[color:var(--text-main)]" style={{ fontFamily: 'DM Sans, sans-serif' }}>
              Review and master key concepts
            </p>
          </div>

          <div className="card mb-6">
            <label className="block text-sm font-bold text-[color:var(--text-main)] mb-2 uppercase tracking-wide">Select Set</label>
            <div className="flex flex-col md:flex-row gap-3 md:items-center">
              <select
                value={selectedSet?.id || ''}
                onChange={(e) => {
                  const set = flashcardSets.find((s) => s.id === e.target.value);
                  selectSet(set || null);
                }}
                className="input-field flex-1"
                data-testid="select-flashcard-set"
              >
                {flashcardSets.map((set, idx) => (
                  <option key={set.id} value={set.id}>
                    {set.name || set.document_name || `Set ${idx + 1}`}
                  </option>
                ))}
              </select>
              {selectedSet && (
                <div className="flex flex-wrap gap-2">
                  <button type="button" className="btn-secondary py-2 px-3 text-sm inline-flex items-center gap-1" onClick={startEditing} data-testid="edit-flashcard-set-btn">
                    <Pencil size={14} /> Edit set
                  </button>
                  <button type="button" className="btn-secondary py-2 px-3 text-sm inline-flex items-center gap-1" onClick={deleteSelectedSet} data-testid="delete-flashcard-set-btn">
                    <Trash2 size={14} /> Delete set
                  </button>
                </div>
              )}
            </div>
          </div>

          {editing && selectedSet ? (
            <div className="card mb-6" data-testid="flashcard-edit-panel">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>Edit set</h2>
                <div className="flex gap-2">
                  <button type="button" className="btn-secondary py-2 px-3 text-sm inline-flex items-center gap-1" onClick={() => setEditing(false)}>
                    <X size={14} /> Cancel
                  </button>
                  <button type="button" className="btn-primary py-2 px-4 text-sm inline-flex items-center gap-1" onClick={saveEdits} disabled={savingEdit} data-testid="save-flashcard-set-btn">
                    <Save size={14} /> {savingEdit ? 'Saving...' : 'Save changes'}
                  </button>
                </div>
              </div>
              <label className="block text-sm font-bold text-[color:var(--text-main)] mb-3">Set name
                <input className="input-field mt-1 w-full" value={editName} maxLength={120} onChange={(event) => setEditName(event.target.value)} data-testid="edit-flashcard-name-input" />
              </label>
              <div className="space-y-3">
                {editCards.map((card, index) => (
                  <div key={index} className="rounded-xl border p-3" style={{ borderColor: 'var(--border-main)' }}>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-bold uppercase">Card {index + 1}</span>
                      <button type="button" className="text-xs font-bold underline" onClick={() => setEditCards((cards) => cards.filter((_, cardIndex) => cardIndex !== index))}>
                        Remove card
                      </button>
                    </div>
                    <input className="input-field w-full mb-2" placeholder="Front" value={card.front} onChange={(event) => setEditCards((cards) => cards.map((item, i) => (i === index ? { ...item, front: event.target.value } : item)))} />
                    <textarea className="input-field w-full" rows={2} placeholder="Back" value={card.back} onChange={(event) => setEditCards((cards) => cards.map((item, i) => (i === index ? { ...item, back: event.target.value } : item)))} />
                    <input className="input-field w-full mt-2" placeholder="Hint (optional)" value={card.hint || ''} onChange={(event) => setEditCards((cards) => cards.map((item, i) => (i === index ? { ...item, hint: event.target.value } : item)))} />
                  </div>
                ))}
              </div>
              <button type="button" className="btn-secondary mt-3 py-2 px-4 text-sm inline-flex items-center gap-1" onClick={() => setEditCards((cards) => [...cards, { front: '', back: '', hint: '' }])}>
                <Plus size={14} /> Add card
              </button>
            </div>
          ) : null}

          {selectedSet && currentCard && (
            <>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                    {setTitle}
                  </h2>
                  <p className="text-sm text-[color:var(--text-muted)]">
                    {selectedSet.document_name ? `From ${selectedSet.document_name}` : 'Flashcards from this document'}
                  </p>
                </div>
                {selectedSet.document_id && (
                  <button onClick={() => navigate(`/documents/${selectedSet.document_id}`)} className="btn-secondary py-2 px-4 text-sm">
                    View Source Document
                  </button>
                )}
              </div>

              <div className="mb-4 rounded-xl border px-4 py-3" style={{ borderColor: 'var(--border-main)' }}>
                <div className="flex flex-wrap items-center justify-between gap-2 text-sm font-semibold text-[color:var(--text-main)] mb-2">
                  <span>Progress: {reviewedCount} of {allCards.length} cards reviewed ({progressPercent}%)</span>
                  <span>{knownCount} known · {difficultCount} difficult</span>
                </div>
                <div className="h-3 bg-[var(--muted-bg)] border border-[color:var(--border-main)] rounded-full overflow-hidden">
                  <div className="h-full bg-[var(--accent)]" style={{ width: `${progressPercent}%` }} />
                </div>
              </div>

              <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="badge badge-butter">
                    {currentIndex + 1} / {visibleDeck.length}
                  </span>
                  <label className="inline-flex items-center gap-2 text-sm font-semibold text-[color:var(--text-main)]">
                    <input type="checkbox" checked={onlyDifficult} onChange={(event) => { setOnlyDifficult(event.target.checked); setStudyDeck(null); setCurrentIndex(0); setFlipped(false); }} />
                    Study difficult cards only ({difficultCount})
                  </label>
                </div>
                <button onClick={shuffle} className="btn-secondary py-2 px-4 text-sm flex items-center gap-2" data-testid="shuffle-btn">
                  <RefreshCw className="w-4 h-4" strokeWidth={2.5} />
                  Shuffle
                </button>
              </div>

              {onlyDifficult && visibleDeck.length === 0 ? (
                <div className="card text-center py-10" data-testid="no-difficult-cards">
                  <p className="font-bold text-[color:var(--text-main)]">No difficult cards yet.</p>
                  <p className="text-sm mt-1">Mark cards as difficult while studying to review them here.</p>
                </div>
              ) : (
                <>
                  <div
                    onClick={() => setFlipped(!flipped)}
                    className="card cursor-pointer min-h-[400px] flex items-center justify-center transition-all hover:-translate-y-2"
                    data-testid="flashcard"
                    style={{ perspective: '1000px' }}
                  >
                    <div className="text-center px-8">
                      <div className="mb-6 flex flex-wrap items-center justify-center gap-2">
                        <span className="badge">{flipped ? 'ANSWER' : 'QUESTION'}</span>
                        {setProgress[String(visibleIndex)]?.status === 'difficult' && <span className="badge badge-peach">Difficult</span>}
                        {setProgress[String(visibleIndex)]?.status === 'known' && <span className="badge badge-mint">Known</span>}
                      </div>
                      <p className="text-3xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                        {flipped ? visibleCard?.back : visibleCard?.front}
                      </p>
                      {!flipped && visibleCard?.hint && (
                        <p className="text-sm text-[color:var(--text-main)] mt-6 opacity-60">
                          Hint: {visibleCard.hint}
                        </p>
                      )}
                      <p className="text-sm text-[color:var(--text-main)] mt-8 opacity-40">
                        Click to flip
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-3 mt-4">
                    <button type="button" onClick={() => markCard('difficult')} disabled={progressSaving} className="btn-secondary py-3 text-sm inline-flex items-center justify-center gap-2" data-testid="mark-difficult-btn">
                      <RefreshCw size={15} /> Needs review
                    </button>
                    <button type="button" onClick={() => markCard('known')} disabled={progressSaving} className="btn-primary py-3 text-sm inline-flex items-center justify-center gap-2" data-testid="mark-known-btn">
                      <Check size={15} /> I know this
                    </button>
                  </div>

                  <div className="flex gap-4 mt-4">
                    <button onClick={prevCard} disabled={currentIndex === 0} className="btn-secondary flex-1 py-3 flex items-center justify-center gap-2 disabled:opacity-30" data-testid="prev-card-btn">
                      <ArrowLeft className="w-5 h-5" strokeWidth={2.5} />
                      Previous
                    </button>
                    <button onClick={nextCard} disabled={currentIndex >= visibleDeck.length - 1} className="btn-primary flex-1 py-3 flex items-center justify-center gap-2 disabled:opacity-30" data-testid="next-card-btn">
                      Next
                      <ArrowRight className="w-5 h-5" strokeWidth={2.5} />
                    </button>
                  </div>
                </>
              )}
            </>
          )}

          {createPanel}
        </div>
      </StudyWorkspace>
    </div>
  );
};

export { sortFlashcardSets, progressFor, setIdOf };
export default Flashcards;
