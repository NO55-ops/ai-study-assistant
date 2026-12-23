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
        data-testid={`nav-${item.label.toLowerCase().replace(/\\s+/g, '-')}`}
        className="group relative flex items-center justify-center w-12 h-12 rounded-xl border-2 transition-all duration-200 ease-out overflow-visible focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2"
        style={{
          background: active ? 'var(--accent)' : 'var(--bg-surface)',
          color: active ? '#FDFBF7' : 'var(--text-main)',
          borderColor: 'var(--border-main)',
          boxShadow: active ? '4px 4px 0px var(--shadow-color)' : 'none',
        }}
      >
        <span className="sr-only">{item.label}</span>
        <Icon className="w-5 h-5" strokeWidth={2.5} />
        <span
          className="pointer-events-none absolute left-full top-1/2 z-[60] ml-3 -translate-y-1/2 translate-x-1 whitespace-nowrap rounded-xl border-2 px-3 py-2 text-left opacity-0 transition-all duration-200 group-hover:translate-x-0 group-hover:opacity-100 group-focus-within:translate-x-0 group-focus-within:opacity-100"
          style={{ background: 'var(--bg-surface)', borderColor: 'var(--border-main)', boxShadow: '4px 4px 0px var(--shadow-color)', color: 'var(--text-main)', minWidth: '185px' }}
        >
          <span className="block text-[10px] font-black uppercase tracking-[0.08em]">{item.label}</span>
          <span className="mt-1 block text-[10px] leading-tight opacity-80">{item.description}</span>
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
        className="flex items-center gap-3 px-4 py-3 rounded-xl border-2 font-semibold"
        style={{ background: active ? 'var(--accent)' : 'var(--bg-surface)', color: active ? '#FDFBF7' : 'var(--text-main)', borderColor: 'var(--border-main)' }}
      >
        <Icon className="w-5 h-5" strokeWidth={2.5} />
        {item.label}
      </Link>
    );
  };

  return (
    <>
      <nav
        className="hidden md:flex fixed left-0 top-0 z-50 h-screen w-24 flex-col justify-between overflow-visible border-r-2 bg-[var(--bg-main)]/95 backdrop-blur-xl"
        style={{ background: 'var(--bg-main)', borderRight: '2px solid var(--border-main)', boxShadow: '4px 0 0 var(--shadow-color)', opacity: 0.98 }}
        data-testid="navbar"
      >
        <div className="flex flex-col items-center gap-4 p-4 pt-5">
          <Link to="/dashboard" className="flex flex-col items-center justify-center gap-2 font-black text-xs" style={{ fontFamily: 'Outfit, sans-serif', color: 'var(--text-main)' }} data-testid="nav-logo">
            <div className="w-12 h-12 rounded-xl flex items-center justify-center border-2 neo-shadow" style={{ background: 'var(--accent)', borderColor: 'var(--border-main)' }}>
              <BookOpen className="w-5 h-5" style={{ color: '#FDFBF7' }} strokeWidth={2.5} />
            </div>
            <span className="sr-only">Study AI</span>
          </Link>

          <div className="mt-3 flex w-full flex-col items-center gap-3 overflow-visible">
            {renderDesktopLink(standaloneItems[0])}
            <div className="relative flex flex-col items-center">
              <button
                type="button"
                onClick={() => setRevisionOpen((open) => !open)}
                aria-expanded={revisionOpen}
                aria-label="Toggle Revision menu"
                data-testid="nav-revision-toggle"
                title="Revision — study tools"
                className="group relative flex items-center justify-center w-12 h-12 rounded-xl border-2 transition-all duration-200"
                style={{ background: revisionItems.some((item) => isActive(item.path)) ? 'var(--accent)' : 'var(--bg-surface)', color: revisionItems.some((item) => isActive(item.path)) ? '#FDFBF7' : 'var(--text-main)', borderColor: 'var(--border-main)', boxShadow: revisionOpen ? '4px 4px 0px var(--shadow-color)' : 'none' }}
              >
                <Sparkles className="w-5 h-5" strokeWidth={2.5} />
                <span className="pointer-events-none absolute left-full top-1/2 z-[60] ml-3 -translate-y-1/2 whitespace-nowrap rounded-xl border-2 px-3 py-2 text-[10px] font-black uppercase opacity-0 transition-opacity group-hover:opacity-100" style={{ background: 'var(--bg-surface)', borderColor: 'var(--border-main)', boxShadow: '4px 4px 0px var(--shadow-color)', color: 'var(--text-main)' }}>Revision · open tools</span>
              </button>
              {revisionOpen && (
                <div className="absolute left-full top-0 z-[70] ml-3 flex w-56 flex-col gap-2 rounded-2xl border-2 p-3 shadow-xl" style={{ background: 'var(--bg-surface)', borderColor: 'var(--border-main)', boxShadow: '5px 5px 0 var(--shadow-color)' }} data-testid="desktop-revision-menu">
                  <div className="px-2 pb-1 text-xs font-black uppercase tracking-wider" style={{ color: 'var(--text-muted, var(--text-main))' }}>Revision tools</div>
                  {revisionItems.map((item) => {
                    const Icon = item.icon;
                    const active = isActive(item.path);
                    return (
                      <Link key={item.path} to={item.path} title={item.description} className="flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-semibold transition-colors" style={{ background: active ? 'var(--accent)' : 'transparent', color: active ? '#FDFBF7' : 'var(--text-main)' }}>
                        <Icon size={17} />{item.label}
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

        <div className="flex flex-col items-center gap-3 p-4 pb-6">
          {renderDesktopLink({ path: '/settings', label: 'Settings', description: 'Manage your account and preferences.', icon: Settings })}
          {user && (
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border-2 text-[10px] font-black" style={{ background: '#CDB4DB', color: '#0A0A0A', borderColor: 'var(--border-main)' }} aria-label={`Signed in as ${user.name}`}>
              {user.name?.charAt(0)?.toUpperCase() || 'U'}
            </div>
          )}
          <button onClick={handleLogout} className="flex items-center justify-center w-12 h-12 rounded-xl border-2 transition-all duration-200" style={{ background: '#FF865E', color: '#0A0A0A', borderColor: 'var(--border-main)' }} data-testid="logout-btn" aria-label="Logout">
            <LogOut className="w-4 h-4" strokeWidth={2.5} />
          </button>
        </div>
      </nav>

      <nav className="sticky top-0 z-50 backdrop-blur-xl md:hidden" style={{ background: 'var(--bg-main)', borderBottom: '2px solid var(--border-main)', opacity: 0.98 }} data-testid="navbar">
        <div className="max-w-7xl mx-auto px-4">
          <div className="flex items-center justify-between h-16">
            <Link to="/dashboard" className="flex items-center gap-2 font-black text-xl" style={{ fontFamily: 'Outfit, sans-serif', color: 'var(--text-main)' }} data-testid="nav-logo">
              <div className="w-10 h-10 rounded-xl flex items-center justify-center border-2 neo-shadow" style={{ background: 'var(--accent)', borderColor: 'var(--border-main)' }}>
                <BookOpen className="w-5 h-5" style={{ color: '#FDFBF7' }} strokeWidth={2.5} />
              </div>
              Study AI
            </Link>
            <button onClick={() => setMobileMenuOpen(!mobileMenuOpen)} className="p-2 rounded-lg border-2" style={{ background: 'var(--bg-surface)', color: 'var(--text-main)', borderColor: 'var(--border-main)' }} data-testid="mobile-menu-btn" aria-label="Toggle navigation menu" aria-expanded={mobileMenuOpen}>
              {mobileMenuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
            </button>
          </div>
          {mobileMenuOpen && (
            <div className="py-4 space-y-2 border-t-2" style={{ borderColor: 'var(--border-main)' }} data-testid="mobile-menu">
              {renderMobileLink(standaloneItems[0])}
              <div className="rounded-xl border-2 p-2" style={{ borderColor: 'var(--border-main)', background: 'var(--bg-surface)' }}>
                <button type="button" onClick={() => setRevisionOpen((open) => !open)} className="flex w-full items-center justify-between rounded-lg px-3 py-2 font-bold" style={{ color: 'var(--text-main)' }} aria-expanded={revisionOpen} data-testid="mobile-revision-toggle">
                  <span className="flex items-center gap-3"><Sparkles size={19} />Revision</span>
                  <ChevronDown size={18} className={`transition-transform duration-200 ${revisionOpen ? 'rotate-180' : ''}`} />
                </button>
                {revisionOpen && <div className="mt-1 space-y-1 border-l-2 pl-3 ml-3" style={{ borderColor: 'var(--border-main)' }}>{revisionItems.map(renderMobileLink)}</div>}
              </div>
              {standaloneItems.slice(1).map(renderMobileLink)}
              {adminNavItems.map(renderMobileLink)}
              {renderMobileLink({ path: '/settings', label: 'Settings', description: 'Manage your account and preferences.', icon: Settings })}
              <button onClick={handleLogout} className="w-full flex items-center gap-3 px-4 py-3 rounded-xl border-2 font-semibold" style={{ background: '#FF865E', color: '#0A0A0A', borderColor: 'var(--border-main)' }}>
                <LogOut className="w-5 h-5" strokeWidth={2.5} />Logout
              </button>
            </div>
          )}
        </div>
      </nav>
    </>
  );
};

export default Navbar;
