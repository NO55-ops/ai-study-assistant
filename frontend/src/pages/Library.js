import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, ArrowRight, GraduationCap } from 'lucide-react';
import { libraryService } from '../services/api';

const Library = () => {
  const [qualifications, setQualifications] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchQualifications = async () => {
      try {
        const { data } = await libraryService.listQualifications();
        setQualifications(data || []);
      } catch (error) {
        setQualifications([]);
      } finally {
        setLoading(false);
      }
    };

    fetchQualifications();
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen" style={{ background: 'var(--bg-main)' }}>
        <div className="mx-auto max-w-6xl px-4 py-10">
          <div className="text-center text-[color:var(--text-main)] font-semibold">Loading Library...</div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen" style={{ background: 'var(--bg-main)' }}>
      <div className="mx-auto max-w-6xl px-4 py-10 md:px-8">
        <div className="mb-8 rounded-3xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] p-6 shadow-[6px_6px_0px_rgba(0,0,0,0.9)]">
          <div className="mb-4 flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-[color:var(--border-main)] bg-[var(--accent-soft)]">
              <BookOpen className="h-6 w-6 text-[color:var(--text-main)]" strokeWidth={2.5} />
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-[color:var(--text-main)]">Study AI</p>
              <h1 className="text-3xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>Library</h1>
            </div>
          </div>
          <p className="max-w-2xl text-base text-[color:var(--text-main)]">
            Explore published, curriculum-aligned study content. Start with a qualification and work through subjects and topics in a clear learning path.
          </p>
          <Link to="/question-bank" className="btn-primary mt-4 inline-flex items-center gap-2 py-2 px-4 text-sm" data-testid="open-question-bank-link">
            Open original practice question bank →
          </Link>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          {qualifications.map((qualification) => (
            <Link
              key={qualification.id}
              to={`/library/${qualification.slug}`}
              className="group rounded-3xl border border-[color:var(--border-main)] bg-[var(--bg-subtle)] p-6 transition-transform hover:-translate-y-1 hover:shadow-[6px_6px_0px_rgba(0,0,0,0.9)]"
            >
              <div className="mb-4 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-[color:var(--border-main)] bg-[var(--accent)]">
                    <GraduationCap className="h-5 w-5 text-[color:var(--text-main)]" strokeWidth={2.5} />
                  </div>
                  <div>
                    <p className="text-xs font-bold uppercase tracking-[0.18em] text-[color:var(--text-main)]">Qualification</p>
                    <h2 className="text-2xl font-bold text-[color:var(--text-main)]" style={{ fontFamily: 'Outfit, sans-serif' }}>
                      {qualification.name}
                    </h2>
                  </div>
                </div>
                <ArrowRight className="h-5 w-5 text-[color:var(--text-main)] transition-transform group-hover:translate-x-1" strokeWidth={2.5} />
              </div>

              <p className="mb-4 text-sm text-[color:var(--text-main)] opacity-80">{qualification.description || 'Browse published study content.'}</p>

              <div className="flex items-center justify-between text-sm font-semibold text-[color:var(--text-main)]">
                <span>{(qualification.subjects || []).length} subjects</span>
                <span>Open</span>
              </div>
            </Link>
          ))}
        </div>

        {qualifications.length === 0 && (
          <div className="mt-8 rounded-3xl border border-dashed border-[color:var(--border-main)] bg-[var(--bg-subtle)] p-8 text-center text-[color:var(--text-main)]">
            No published catalog entries are available yet.
          </div>
        )}
      </div>
    </div>
  );
};

export default Library;
