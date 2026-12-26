import React, { useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, BookOpen, Brain, HelpCircle, Layers, Loader2, Network, NotebookPen, Sparkles } from 'lucide-react';
import StudyWorkspace from '../components/StudyWorkspace';
import RevisionTools from '../components/RevisionTools';
import { documentService } from '../services/api';

const TABS = [
  { key: 'summary', label: 'Summary', icon: Sparkles },
  { key: 'map', label: 'Concept map', icon: Network },
  { key: 'flashcards', label: 'Flashcards', icon: Layers },
  { key: 'quiz', label: 'Quiz', icon: HelpCircle },
  { key: 'tutor', label: 'AI Tutor', icon: Brain },
  { key: 'revision', label: 'Revision', icon: BookOpen },
];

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
  const [revisionTopic, setRevisionTopic] = useState(topicParam);

  useEffect(() => {
    setRevisionTopic(topicParam);
  }, [topicParam]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    documentService.get(id)
      .then((documentResponse) => {
        if (!active) return;
        setDocument(documentResponse.data);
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

  const setTab = (key) => {
    const next = new URLSearchParams(searchParams);
    next.set('tab', key);
    setSearchParams(next, { replace: true });
  };

  const updateTopic = (value) => {
    setRevisionTopic(value);
    const next = new URLSearchParams(searchParams);
    if (value.trim()) next.set('topic', value);
    else next.delete('topic');
    setSearchParams(next, { replace: true });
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
          <RevisionTools document={document} topic={revisionTopic} activeTab={activeTab} />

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
