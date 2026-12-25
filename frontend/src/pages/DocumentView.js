import React, { useEffect, useRef, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { documentService, aiService } from '../services/api';
import { FileText, Brain, HelpCircle, Layers, Sparkles } from 'lucide-react';
import { toast } from 'sonner';
import SummaryDocument from '../components/SummaryDocument';

const DocumentView = () => {
  const { id } = useParams();
  const [document, setDocument] = useState(null);
  const [summaryType, setSummaryType] = useState('detailed');
  const [summary, setSummary] = useState(null);
  const [loadingSummary, setLoadingSummary] = useState(false);
  const [generatingFlashcards, setGeneratingFlashcards] = useState(false);
  const [createdFlashcardSet, setCreatedFlashcardSet] = useState(null);
  const [flashcardSetName, setFlashcardSetName] = useState('');
  const [loading, setLoading] = useState(true);
  // Set synchronously on click so a second click in the same tick cannot start
  // another AI request before React has re-rendered the disabled button.
  const flashcardRequestRef = useRef(false);

  useEffect(() => {
    const fetchDocument = async () => {
      try {
        const { data } = await documentService.get(id);
        setDocument(data);
      } catch (e) {
        toast.error('Failed to load document');
      } finally {
        setLoading(false);
      }
    };
    fetchDocument();
  }, [id]);

  const generateSummary = async (type) => {
    setLoadingSummary(true);
    setSummaryType(type);
    try {
      const { data } = await aiService.generateSummary(id, type);
      setSummary(data);
      toast.success('Summary generated!');
    } catch (e) {
      toast.error('Failed to generate summary');
    } finally {
      setLoadingSummary(false);
    }
  };

  const generateFlashcards = async () => {
    if (flashcardRequestRef.current) return;

    flashcardRequestRef.current = true;
    setGeneratingFlashcards(true);
    try {
      const typedName = flashcardSetName.trim();
      const { data } = typedName
        ? await aiService.generateFlashcards(id, typedName)
        : await aiService.generateFlashcards(id);
      const cardCount = Array.isArray(data?.flashcards) ? data.flashcards.length : 0;
      // A brand-new set is added alongside the existing ones; nothing is replaced.
      setCreatedFlashcardSet({
        id: data?.id,
        name: data?.name || typedName || data?.document_name || document?.original_filename,
        cardCount,
      });
      setFlashcardSetName('');
      toast.success(
        cardCount > 0
          ? `New flashcard set created with ${cardCount} cards.`
          : 'No flashcards were created for this document.',
      );
    } catch (e) {
      toast.error('Could not create flashcards. Your existing sets are unchanged. Please try again.');
    } finally {
      flashcardRequestRef.current = false;
      setGeneratingFlashcards(false);
    }
  };

  // A set can come back empty when the AI response has no usable cards. It is
  // kept as-is, but there is nothing to open, so the notice explains that
  // instead of linking to a blank review screen.
  const createdSetIsEmpty = createdFlashcardSet?.cardCount === 0;

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen" style={{ background: 'var(--bg-main)' }}>
        <div className="text-center">
          <div className="spinner mx-auto"></div>
          <p className="mt-4 text-[color:var(--text-main)] font-semibold">Loading document...</p>
        </div>
      </div>
    );
  }

  if (!document) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--bg-main)' }}>
        <div className="text-center">
          <h2 className="text-2xl font-bold text-[color:var(--text-main)]">Document not found</h2>
          <Link to="/documents" className="btn-primary mt-4 inline-block">
            Back to Documents
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="max-w-6xl mx-auto px-4 py-12">
        <div className="mb-8">
          <Link to="/documents" className="text-sm font-semibold link-accent mb-4 inline-block">
            ← Back to Documents
          </Link>
          <h1 className="text-5xl font-bold text-[color:var(--text-main)] tracking-tight mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>
            {document.original_filename}
          </h1>
          <p className="text-lg text-[color:var(--text-main)]" style={{ fontFamily: 'DM Sans, sans-serif' }}>
            Uploaded {new Date(document.created_at).toLocaleDateString()}
          </p>
        </div>

        <div className="mb-4 max-w-md">
          <label className="block text-sm font-bold text-[color:var(--text-main)]" htmlFor="document-flashcard-set-name">
            Flashcard set name (optional)
            <input
              id="document-flashcard-set-name"
              type="text"
              className="input-field mt-1 w-full"
              value={flashcardSetName}
              maxLength={120}
              onChange={(event) => setFlashcardSetName(event.target.value)}
              placeholder="e.g. Biology Unit 1 — defaults to the document name"
              data-testid="document-flashcard-set-name-input"
            />
          </label>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
          <Link
            to={`/tutor?doc=${id}`}
            className="card text-center hover:-translate-y-2 transition-all cursor-pointer"
            data-testid="ask-tutor-btn"
          >
            <Brain className="w-12 h-12 text-[color:var(--text-main)] mx-auto mb-3" strokeWidth={2.5} />
            <h3 className="font-bold text-[color:var(--text-main)] mb-1">Ask AI Tutor</h3>
            <p className="text-sm text-[color:var(--text-main)]">Get personalized help</p>
          </Link>

          <Link
            to={`/quiz?doc=${id}`}
            className="card text-center hover:-translate-y-2 transition-all cursor-pointer"
            data-testid="generate-quiz-btn"
          >
            <HelpCircle className="w-12 h-12 text-[color:var(--text-main)] mx-auto mb-3" strokeWidth={2.5} />
            <h3 className="font-bold text-[color:var(--text-main)] mb-1">Generate Quiz</h3>
            <p className="text-sm text-[color:var(--text-main)]">Test your knowledge</p>
          </Link>

          <button
            type="button"
            onClick={generateFlashcards}
            disabled={generatingFlashcards}
            aria-busy={generatingFlashcards}
            className={`card text-center transition-all ${
              generatingFlashcards
                ? 'cursor-wait opacity-60'
                : 'hover:-translate-y-2 cursor-pointer'
            }`}
            data-testid="generate-flashcards-btn"
          >
            <Layers className="w-12 h-12 text-[color:var(--text-main)] mx-auto mb-3" strokeWidth={2.5} />
            <h3 className="font-bold text-[color:var(--text-main)] mb-1">
              {generatingFlashcards ? 'Creating flashcards...' : 'Create Flashcards'}
            </h3>
            <p className="text-sm text-[color:var(--text-main)]">
              {generatingFlashcards ? 'This can take a moment.' : 'Review key concepts'}
            </p>
          </button>
        </div>

        <div className="mb-8 flex flex-wrap items-center gap-3 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] px-5 py-4">
          <div className="flex-1 min-w-[220px]">
            <p className="font-bold text-[color:var(--text-main)]">Study workspace</p>
            <p className="text-sm text-[color:var(--text-muted)]">Keep this document open while you use the summary, concept map, flashcards, quiz, tutor and revision tools.</p>
          </div>
          <Link to={`/documents/${id}/revise`} className="btn-primary py-2 px-4 text-sm" data-testid="start-revision-btn">
            Start revision →
          </Link>
        </div>

        {createdFlashcardSet && (
          <div
            className={`mb-8 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[color:var(--border-main)] px-5 py-4 ${
              createdSetIsEmpty ? 'bg-[var(--muted-bg)]' : 'bg-[var(--accent-soft)]'
            }`}
            data-testid="flashcards-created-notice"
            role="status"
          >
            <div>
              <p className="font-bold text-[color:var(--text-main)]">
                {createdSetIsEmpty ? 'No flashcards were created' : 'New flashcard set created'}
              </p>
              <p
                className="text-sm text-[color:var(--text-muted)]"
                data-testid={createdSetIsEmpty ? 'flashcards-empty-state' : undefined}
              >
                {createdSetIsEmpty
                  ? `${createdFlashcardSet.name} did not produce any cards, so there is nothing to review yet. Your existing sets are unchanged - try again or pick another document.`
                  : `${createdFlashcardSet.name} · ${createdFlashcardSet.cardCount} cards · your existing sets are still available.`}
              </p>
            </div>
            {!createdSetIsEmpty && (
              <Link
                to={`/flashcards?set=${createdFlashcardSet.id}`}
                className="btn-primary py-2 px-4 text-sm"
                data-testid="open-new-flashcards-link"
              >
                Open flashcards →
              </Link>
            )}
          </div>
        )}

        <div className="card" data-testid="summary-section">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-3xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
              AI Summary
            </h2>
            <Sparkles className="w-8 h-8 text-[color:var(--text-main)]" strokeWidth={2.5} />
          </div>

          <div className="flex flex-wrap gap-3 mb-6">
            {['short', 'detailed', 'bullet_points', 'timeline'].map((type) => (
              <button
                key={type}
                onClick={() => generateSummary(type)}
                disabled={loadingSummary}
                className={`py-2 px-4 rounded-xl border border-[color:var(--border-main)] font-semibold transition-all ${
                  summaryType === type && summary
                    ? 'bg-[var(--accent)] text-[color:var(--accent-ink)] neo-shadow'
                    : 'bg-[var(--bg-surface)] text-[color:var(--text-main)] hover:-translate-y-1 hover:neo-shadow'
                }`}
                data-testid={`summary-type-${type}-btn`}
              >
                {type.replace('_', ' ').toUpperCase()}
              </button>
            ))}
          </div>

          {loadingSummary && (
            <div className="text-center py-12">
              <div className="spinner !h-12 !w-12 mx-auto mb-4" />
              <p className="text-[color:var(--text-main)] font-semibold">Generating summary...</p>
            </div>
          )}

          {summary && !loadingSummary && (
            <div
              className="bg-[var(--bg-subtle)] rounded-xl border border-[color:var(--border-main)] p-6 md:p-9"
              data-testid="summary-content"
              style={{ fontFamily: 'DM Sans, sans-serif' }}
            >
              <SummaryDocument content={summary.content} />
            </div>
          )}

          {!summary && !loadingSummary && (
            <div className="text-center py-12 bg-[var(--bg-subtle)] rounded-xl border border-[color:var(--border-main)]" data-testid="no-summary-state">
              <FileText className="w-16 h-16 text-[color:var(--text-main)] mx-auto mb-4 opacity-20" />
              <p className="text-[color:var(--text-main)]">Select a summary type above to get started</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default DocumentView;
