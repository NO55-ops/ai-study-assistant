import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, BookOpen, ArrowRight } from 'lucide-react';
import { libraryService } from '../services/api';

const LibraryQualification = () => {
  const { qualificationSlug } = useParams();
  const [qualification, setQualification] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchQualification = async () => {
      try {
        const { data } = await libraryService.getQualification(qualificationSlug);
        setQualification(data || null);
      } catch (error) {
        setQualification(null);
      } finally {
        setLoading(false);
      }
    };

    fetchQualification();
  }, [qualificationSlug]);

  if (loading) {
    return <div className="min-h-screen" style={{ background: 'var(--bg-main)' }}><div className="mx-auto max-w-6xl px-4 py-10 text-center text-[color:var(--text-main)]">Loading qualification...</div></div>;
  }

  if (!qualification) {
    return <div className="min-h-screen" style={{ background: 'var(--bg-main)' }}><div className="mx-auto max-w-6xl px-4 py-10 text-center text-[color:var(--text-main)]">Qualification not found.</div></div>;
  }

  return (
    <div className="min-h-screen" style={{ background: 'var(--bg-main)' }}>
      <div className="mx-auto max-w-6xl px-4 py-10 md:px-8">
        <div className="mb-6 flex items-center gap-3">
          <Link to="/library" className="inline-flex items-center gap-2 rounded-xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] px-3 py-2 font-semibold text-[color:var(--text-main)]">
            <ArrowLeft className="h-4 w-4" strokeWidth={2.5} />
            Back to Library
          </Link>
        </div>

        <div className="mb-8 rounded-3xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] p-6 shadow-[6px_6px_0px_rgba(0,0,0,0.9)]">
          <div className="mb-3 flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-[color:var(--border-main)] bg-[var(--accent-soft)]">
              <BookOpen className="h-6 w-6 text-[color:var(--text-main)]" strokeWidth={2.5} />
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-[color:var(--text-main)]">Qualification</p>
              <h1 className="text-3xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>{qualification.name}</h1>
            </div>
          </div>
          <p className="text-base text-[color:var(--text-main)]">{qualification.description || 'Published subject collections will appear here.'}</p>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          {(qualification.subjects || []).map((subject) => (
            <Link
              key={subject.id}
              to={`/library/${qualification.slug}/${subject.slug}`}
              className="group rounded-3xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] p-6 transition-transform hover:-translate-y-1 hover:shadow-[6px_6px_0px_rgba(0,0,0,0.9)]"
            >
              <div className="mb-4 flex items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-bold uppercase tracking-[0.18em] text-[color:var(--text-main)]">Subject</p>
                  <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>{subject.name}</h2>
                </div>
                <ArrowRight className="h-5 w-5 text-[color:var(--text-main)] transition-transform group-hover:translate-x-1" strokeWidth={2.5} />
              </div>
              <p className="text-sm text-[color:var(--text-main)] opacity-80">{subject.description || 'Browse published study topics.'}</p>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
};

export default LibraryQualification;
