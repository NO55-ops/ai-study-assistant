import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import {
  BookOpen, Home, FileText, Brain, HelpCircle, Layers, LogOut, Menu, X,
  Settings, NotebookPen, Sparkles, CalendarDays, Network, ClipboardCheck,
  Library, ChevronDown,
} from 'lucide-react';

const revisionItems = [
  { path: '/revision', label: 'Revision overview', description: 'Your revision progress and recommended sessions.', icon: Sparkles },
  { path: '/planner', label: 'Planner', description: 'Build a study plan and manage your calendar.', icon: CalendarDays },
  { path: '/documents', label: 'Documents', description: 'Upload and manage your study materials.', icon: FileText },
  { path: '/knowledge-graph', label: 'Concept maps', description: 'Build connected concept maps from your study material.', icon: Network },
  { path: '/tutor', label: 'AI Tutor', description: 'Ask questions and get help studying.', icon: Brain },
  { path: '/tests', label: 'Tests', description: 'Take quizzes and mock exams and review results.', icon: ClipboardCheck },
  { path: '/quiz', label: 'Quiz', description: 'Generate and take practice quizzes.', icon: HelpCircle },
  { path: '/flashcards', label: 'Flashcards', description: 'Review and memorise key concepts.', icon: Layers },
];

const standaloneItems = [
  { path: '/dashboard', label: 'Dashboard', description: 'View your study progress and overview.', icon: Home },
  { path: '/notes', label: 'Notes', description: 'Create and review study notes.', icon: NotebookPen },
  { path: '/library', label: 'Library', description: 'Browse a curated collection of study content.', icon: BookOpen },
  { path: '/question-bank', label: 'Question Bank', description: 'Practise original questions across subjects.', icon: Library },
];

const Navbar = () => {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [revisionOpen, setRevisionOpen] = useState(
    revisionItems.some((item) => location.pathname === item.path || location.pathname.startsWith(item.path + '/'))
  );

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const isActive = (path) => location.pathname === path || location.pathname.startsWith(path + '/');
  const revisionActive = revisionItems.some((item) => isActive(item.path));
  const adminNavItems = user && String(user.role || '').toLowerCase() === 'admin'
    ? [{ path: '/admin/library-editor', label: 'Admin Library', description: 'Manage shared Library content.', icon: BookOpen }]
    : [];

  const renderDesktopLink = (item) => {
    const Icon = item.icon;
    const active = isActive(item.path);
    return (
      <Link
        key={item.path}
        to={item.path}
        title={item.description}
        aria-label={item.label}
        aria-current={active ? 'page' : undefined}
        data-testid={`nav-${item.label.toLowerCase().replace(/\s+/g, '-')}`}
        className={`group nav-tile ${active ? 'is-active' : ''}`}
      >
        <span className="sr-only">{item.label}</span>
        <Icon className="w-5 h-5" strokeWidth={2} aria-hidden="true" />
        <span className="nav-tip">
          <span className="block text-[11px] font-bold">{item.label}</span>
          <span className="mt-1 block text-[11px] leading-snug text-[color:var(--text-muted)]">{item.description}</span>
        </span>
      </Link>
    );
  };

  const renderMobileLink = (item) => {
    const Icon = item.icon;
    const active = isActive(item.path);
    return (
      <Link
        key={item.path}
        to={item.path}
        onClick={() => setMobileMenuOpen(false)}
        aria-current={active ? 'page' : undefined}
        className={`nav-mobile-link ${active ? 'is-active' : ''}`}
      >
        <Icon className="w-5 h-5" strokeWidth={2} aria-hidden="true" />
        {item.label}
      </Link>
    );
  };

  return (
    <>
      <nav
        className="nav-rail hidden md:flex fixed left-0 top-0 z-50 h-screen flex-col justify-between"
        data-testid="navbar"
      >
        <div className="flex flex-col items-center gap-3 p-4 pt-5">
          <Link to="/dashboard" className="nav-logo" aria-label="Study AI dashboard" data-testid="nav-logo">
            <BookOpen className="w-5 h-5" strokeWidth={2.25} aria-hidden="true" />
          </Link>

          <div className="mt-3 flex w-full flex-col items-center gap-2">
            {renderDesktopLink(standaloneItems[0])}
            <div className="relative flex flex-col items-center">
              <button
                type="button"
                onClick={() => setRevisionOpen((open) => !open)}
                aria-expanded={revisionOpen}
                aria-label="Toggle Revision menu"
                data-testid="nav-revision-toggle"
                title="Revision — study tools"
                className={`group nav-tile ${revisionActive ? 'is-active' : ''}`}
              >
                <Sparkles className="w-5 h-5" strokeWidth={2} aria-hidden="true" />
                <span className="nav-tip">
                  <span className="block text-[11px] font-bold">Revision</span>
                  <span className="mt-1 block text-[11px] leading-snug text-[color:var(--text-muted)]">Open study tools</span>
                </span>
              </button>
              {revisionOpen && (
                <div className="nav-menu absolute left-full top-0 z-[70] ml-3 flex w-64 flex-col gap-1 p-2" data-testid="desktop-revision-menu">
                  <div className="px-2 pb-1 pt-1 text-[10px] font-bold uppercase tracking-[0.14em] text-[color:var(--text-muted)]">Revision tools</div>
                  {revisionItems.map((item) => {
                    const Icon = item.icon;
                    const active = isActive(item.path);
                    return (
                      <Link
                        key={item.path}
                        to={item.path}
                        title={item.description}
                        aria-current={active ? 'page' : undefined}
                        className={`nav-menu-link ${active ? 'is-active' : ''}`}
                      >
                        <Icon size={17} aria-hidden="true" />{item.label}
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
            {standaloneItems.slice(1).map(renderDesktopLink)}
            {adminNavItems.map(renderDesktopLink)}
          </div>
        </div>

        <div className="flex flex-col items-center gap-2 p-4 pb-6">
          {renderDesktopLink({ path: '/settings', label: 'Settings', description: 'Manage your account and preferences.', icon: Settings })}
          {user && (
            <div className="flex h-10 w-10 items-center justify-center rounded-[var(--ui-radius-control)] border border-[color:var(--border-main)] bg-[var(--bg-subtle)] text-[11px] font-bold text-[color:var(--text-main)]" aria-label={`Signed in as ${user.name}`}>
              {user.name?.charAt(0)?.toUpperCase() || 'U'}
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            className="nav-tile hover:text-[color:var(--danger)]"
            data-testid="logout-btn"
            aria-label="Logout"
            title="Logout"
          >
            <LogOut className="w-5 h-5" strokeWidth={2} aria-hidden="true" />
          </button>
        </div>
      </nav>

      <nav
        className="sticky top-0 z-50 border-b border-[color:var(--border-main)] bg-[var(--bg-surface)] md:hidden"
        data-testid="navbar"
      >
        <div className="max-w-7xl mx-auto px-4">
          <div className="flex items-center justify-between h-16">
            <Link to="/dashboard" className="flex items-center gap-2.5 font-bold text-lg text-[color:var(--text-main)]" data-testid="nav-logo">
              <span className="nav-logo !h-10 !w-10">
                <BookOpen className="w-5 h-5" strokeWidth={2.25} aria-hidden="true" />
              </span>
              Study AI
            </Link>
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="p-2 rounded-[var(--ui-radius-control)] border border-[color:var(--border-main)] bg-[var(--bg-surface)] text-[color:var(--text-main)]"
              data-testid="mobile-menu-btn"
              aria-label="Toggle navigation menu"
              aria-expanded={mobileMenuOpen}
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
          {mobileMenuOpen && (
            <div className="py-4 space-y-1.5 border-t border-[color:var(--border-main)]" data-testid="mobile-menu">
              {renderMobileLink(standaloneItems[0])}
              <div className="rounded-[var(--ui-radius-inner)] border border-[color:var(--border-main)] p-1.5">
                <button
                  type="button"
                  onClick={() => setRevisionOpen((open) => !open)}
                  className="flex w-full items-center justify-between rounded-[var(--ui-radius-control)] px-3 py-2.5 font-semibold text-[color:var(--text-main)]"
                  aria-expanded={revisionOpen}
                  data-testid="mobile-revision-toggle"
                >
                  <span className="flex items-center gap-3"><Sparkles size={19} aria-hidden="true" />Revision</span>
                  <ChevronDown size={18} className={`transition-transform duration-200 ${revisionOpen ? 'rotate-180' : ''}`} aria-hidden="true" />
                </button>
                {revisionOpen && (
                  <div className="mt-1 space-y-1 border-l border-[color:var(--border-main)] pl-2 ml-3">
                    {revisionItems.map(renderMobileLink)}
                  </div>
                )}
              </div>
              {standaloneItems.slice(1).map(renderMobileLink)}
              {adminNavItems.map(renderMobileLink)}
              {renderMobileLink({ path: '/settings', label: 'Settings', description: 'Manage your account and preferences.', icon: Settings })}
              <button
                type="button"
                onClick={handleLogout}
                className="nav-mobile-link w-full text-[color:var(--danger)]"
              >
                <LogOut className="w-5 h-5" strokeWidth={2} aria-hidden="true" />Logout
              </button>
            </div>
          )}
        </div>
      </nav>
    </>
  );
};

export default Navbar;
