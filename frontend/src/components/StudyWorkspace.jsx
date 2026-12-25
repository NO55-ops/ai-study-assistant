import React, { useEffect, useMemo, useState } from 'react';
import { ChevronDown, ChevronUp, FileText, Timer, ZoomIn, ZoomOut } from 'lucide-react';
import { documentService } from '../services/api';
import useStudySessionTracker from '../hooks/useStudySessionTracker';
import { PROGRESS } from '../constants/testIds';

const StudyWorkspace = ({ document, title, subtitle, sessionType = 'study', children }) => {
  const [mobileOpen, setMobileOpen] = useState(true);
  const [zoomLevel, setZoomLevel] = useState(100);
  const [pdfUrl, setPdfUrl] = useState(null);
  const [fetchedText, setFetchedText] = useState('');
  // Study time spent here is logged as a study session, which feeds the streak,
  // daily goal and weekly activity shown on the dashboard.
  const { bufferedMinutes, isRecording } = useStudySessionTracker({ sessionType });

  const mimeType = typeof document?.content_type === 'string' ? document.content_type.toLowerCase() : '';
  const fileName = typeof document?.original_filename === 'string' ? document.original_filename.toLowerCase() : '';
  const isPdf = mimeType.includes('pdf') || fileName.endsWith('.pdf');

  useEffect(() => {
    let active = true;
    let objectUrl = null;

    if (!document?.id || !isPdf) {
      setPdfUrl(null);
      return undefined;
    }

    documentService.getFile(document.id)
      .then(({ data }) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(data);
        setPdfUrl((current) => {
          if (current) {
            URL.revokeObjectURL(current);
          }
          return objectUrl;
        });
      })
      .catch(() => {
        if (active) {
          setPdfUrl(null);
        }
      });

    return () => {
      active = false;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [document?.id, isPdf]);

  // The document metadata endpoint omits the extracted text, so a text document
  // would otherwise show no preview. Read the stored file once for this panel.
  useEffect(() => {
    if (!document?.id || isPdf) {
      setFetchedText('');
      return undefined;
    }
    if (document.extracted_text || document.summary) {
      setFetchedText('');
      return undefined;
    }
    let active = true;
    documentService.getFile(document.id)
      .then(({ data }) => data.text())
      .then((text) => { if (active) setFetchedText(text || ''); })
      .catch(() => { if (active) setFetchedText(''); });
    return () => { active = false; };
  }, [document?.id, document?.extracted_text, document?.summary, isPdf]);

  const preview = useMemo(() => {
    if (!document) {
      return 'Select a document to keep it visible while you study, quiz, and ask the tutor questions.';
    }

    if (isPdf) {
      return '';
    }

    const sourceText = document.extracted_text || document.summary || fetchedText;
    if (!sourceText) {
      return 'This document is ready for study mode.';
    }

    const compactText = sourceText.replace(/\s+/g, ' ').trim();
    return compactText.length > 1800 ? `${compactText.slice(0, 1800)}...` : compactText;
  }, [document, isPdf, fetchedText]);

  const pdfFrameStyle = {
    width: `${zoomLevel}%`,
    height: '100%',
    maxWidth: '100%',
    display: 'block',
    margin: '0 auto',
    border: 'none',
    background: 'var(--preview-light-bg)',
  };

  return (
    <div className="study-workspace" data-testid="study-workspace">
      <aside className={`study-workspace__sidebar ${mobileOpen ? 'open' : 'collapsed'}`}>
        <div className="study-workspace__sidebar-header">
          <div className="study-workspace__icon-wrap">
            <FileText className="study-workspace__icon" strokeWidth={2.5} />
          </div>
          <div>
            <p className="study-workspace__eyebrow">Source Document</p>
            <h3 className="study-workspace__title">
              {document?.original_filename || document?.name || title || 'No document selected'}
            </h3>
          </div>
        </div>

        <div className="study-workspace__meta">
          {document ? (
            <>
              <span>{document.content_type || 'document'}</span>
              {document.created_at && (
                <span>{new Date(document.created_at).toLocaleDateString()}</span>
              )}
            </>
          ) : (
            <span>No document loaded</span>
          )}
        </div>

        {isPdf && pdfUrl ? (
          <div className="study-workspace__pdf-panel">
            <div className="study-workspace__pdf-toolbar">
              <button type="button" onClick={() => setZoomLevel((value) => Math.max(70, value - 10))} aria-label="Zoom out">
                <ZoomOut size={16} />
              </button>
              <span>{zoomLevel}%</span>
              <button type="button" onClick={() => setZoomLevel((value) => Math.min(200, value + 10))} aria-label="Zoom in">
                <ZoomIn size={16} />
              </button>
            </div>

            <div className="study-workspace__pdf-scroll">
              <iframe
                src={pdfUrl}
                title={document?.original_filename || 'Study document'}
                className="study-workspace__pdf-frame"
                style={pdfFrameStyle}
              />
            </div>
          </div>
        ) : (
          <div className="study-workspace__preview">
            {preview ? <p>{preview}</p> : <p className="study-workspace__empty">No document preview available.</p>}
          </div>
        )}

        <div className="study-workspace__footer">
          {document && <span className="badge badge-mint">Ready to study</span>}
          {isRecording && (
            <span
              className="badge badge-peach"
              data-testid={PROGRESS.trackingBadge}
              title="Study time is recorded automatically while you are active on this page"
              style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}
            >
              <Timer size={12} strokeWidth={2.5} />
              {bufferedMinutes > 0 ? ` Recording \u00b7 ${bufferedMinutes}m` : ' Recording study time'}
            </span>
          )}
        </div>
      </aside>

      <div className="study-workspace__content">
        <div className="study-workspace__mobile-toggle">
          <button type="button" onClick={() => setMobileOpen((value) => !value)}>
            {mobileOpen ? 'Hide document' : 'Show document'}
            {mobileOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>
        </div>

        {subtitle && <p className="study-workspace__subtitle">{subtitle}</p>}
        {children}
      </div>
    </div>
  );
};

export default StudyWorkspace;
