import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import { documentService } from '../services/api';
import { Brain, Send } from 'lucide-react';
import { toast } from 'sonner';
import StudyWorkspace from '../components/StudyWorkspace';
import { BACKEND_BASE_URL } from '../config/backend';

const Tutor = ({ embedded = false, fixedDocumentId = null } = {}) => {
  const [searchParams] = useSearchParams();
  const docId = fixedDocumentId || searchParams.get('doc');
  const questionParam = searchParams.get('question');
  const [documents, setDocuments] = useState([]);
  const [selectedDoc, setSelectedDoc] = useState(docId || '');
  const [difficultyMode, setDifficultyMode] = useState('intermediate');
  const [question, setQuestion] = useState(questionParam || '');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);
  const [sessionId] = useState(() => Math.random().toString(36).substring(7));

  useEffect(() => {
    const fetchDocs = async () => {
      try {
        const { data } = await documentService.list();
        setDocuments(data);
        if (docId && data.find((d) => d.id === docId)) {
          setSelectedDoc(docId);
        } else if (data.length > 0) {
          setSelectedDoc(data[0].id);
        }
      } catch (e) {
        toast.error('Failed to load documents');
      }
    };
    fetchDocs();
  }, [docId]);

  useEffect(() => {
    if (questionParam) {
      setQuestion(questionParam);
    }
  }, [questionParam]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleAsk = async () => {
    if (!question.trim() || !selectedDoc) {
      toast.error('Please enter a question and select a document');
      return;
    }

    const userMessage = { id: `u-${Date.now()}`, role: 'user', content: question };
    setMessages((prev) => [...prev, userMessage]);
    setQuestion('');
    setLoading(true);

    const aiMessage = { id: `a-${Date.now()}`, role: 'assistant', content: '' };
    setMessages((prev) => [...prev, aiMessage]);

    try {
      const API = `${BACKEND_BASE_URL}/api`;
      const response = await fetch(`${API}/ai/tutor`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        credentials: 'include',
        body: JSON.stringify({
          document_id: selectedDoc,
          question: userMessage.content,
          difficulty_mode: difficultyMode,
          session_id: sessionId,
        }),
      });

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = JSON.parse(line.substring(6));
            if (data.content) {
              setMessages((prev) => {
                const newMessages = [...prev];
                const lastMsg = newMessages[newMessages.length - 1];
                if (lastMsg.role === 'assistant') {
                  lastMsg.content += data.content;
                }
                return newMessages;
              });
            }
          }
        }
      }
    } catch (e) {
      toast.error('Failed to get response from tutor');
      setMessages((prev) => prev.slice(0, -1));
    } finally {
      setLoading(false);
    }
  };

  const difficultyModes = [
    { value: 'beginner', label: 'Beginner' },
    { value: 'intermediate', label: 'Intermediate' },
    { value: 'advanced', label: 'Advanced' },
    { value: 'exam_prep', label: 'Exam Prep' },
  ];

  const selectedDocument = documents.find((doc) => doc.id === selectedDoc) || null;

  const tutorContent = (
    <div className="study-workspace__section">
          <div className="text-center mb-8">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-[var(--accent)] rounded-2xl border border-[color:var(--border-main)] neo-shadow mb-4">
              <Brain className="w-8 h-8 text-[color:var(--accent-ink)]" strokeWidth={2.5} />
            </div>
            <h1 className="text-5xl font-bold text-[color:var(--text-main)] tracking-tight mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>
              AI Tutor
            </h1>
            <p className="text-lg text-[color:var(--text-main)]" style={{ fontFamily: 'DM Sans, sans-serif' }}>
              Get personalized help with your study materials
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
            <div>
              <label className="block text-sm font-bold text-[color:var(--text-main)] mb-2 uppercase tracking-wide">Document</label>
              <select
                value={selectedDoc}
                onChange={(e) => { if (!embedded) setSelectedDoc(e.target.value); }}
                disabled={embedded}
                className="input-field"
                data-testid="select-document"
              >
                <option value="">Select a document</option>
                {documents.map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.original_filename}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-bold text-[color:var(--text-main)] mb-2 uppercase tracking-wide">Difficulty Mode</label>
              <div className="flex gap-2">
                {difficultyModes.map((mode) => (
                  <button
                    key={mode.value}
                    onClick={() => setDifficultyMode(mode.value)}
                    data-testid={`mode-${mode.value}-btn`}
                    className={`flex-1 py-2 px-3 rounded-xl border border-[color:var(--border-main)] font-semibold text-xs transition-all ${
                      difficultyMode === mode.value
                        ? 'text-[color:var(--accent-ink)]'
                        : 'bg-[var(--bg-surface)] text-[color:var(--text-main)] hover:-translate-y-1'
                    }`}
                    style={difficultyMode === mode.value ? { background: 'var(--accent)', borderColor: 'var(--accent-hover)' } : {}}
                  >
                    {mode.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="card mb-6" style={{ minHeight: '400px', maxHeight: '500px', overflowY: 'auto' }} data-testid="chat-container">
            {messages.length === 0 ? (
              <div className="text-center py-16">
                <Brain className="w-20 h-20 text-[color:var(--text-main)] mx-auto mb-4 opacity-20" strokeWidth={1.5} />
                <h3 className="text-xl font-bold text-[color:var(--text-main)] mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>
                  Ask me anything!
                </h3>
                <p className="text-[color:var(--text-main)]">I'm here to help you understand your study material</p>
              </div>
            ) : (
              <div className="space-y-4">
                {messages.map((msg, idx) => (
                  <div
                    key={msg.id}
                    className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                    data-testid={`message-${idx}`}
                  >
                    <div
                      className={`max-w-[80%] p-4 rounded-2xl border border-[color:var(--border-main)] ${
                        msg.role === 'user'
                          ? 'bg-[var(--accent)] text-[color:var(--accent-ink)]'
                          : 'bg-[var(--bg-surface)] text-[color:var(--text-main)]'
                      }`}
                    >
                      <p className="whitespace-pre-wrap" style={{ fontFamily: 'DM Sans, sans-serif' }}>
                        {msg.content}
                      </p>
                    </div>
                  </div>
                ))}
                <div ref={messagesEndRef} />
              </div>
            )}
          </div>

          <div className="flex gap-3">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && !loading && handleAsk()}
              placeholder="Ask a question about your document..."
              className="input-field flex-1"
              disabled={loading}
              data-testid="question-input"
            />
            <button
              onClick={handleAsk}
              disabled={loading || !selectedDoc}
              className="btn-primary px-6"
              data-testid="send-question-btn"
            >
              {loading ? (
                <div className="w-5 h-5 border border-[color:var(--accent-ink)] border-t-transparent rounded-full animate-spin"></div>
              ) : (
                <Send className="w-5 h-5" strokeWidth={2.5} />
              )}
            </button>
          </div>
    </div>
  );

  if (embedded) return tutorContent;

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <StudyWorkspace
        document={selectedDocument}
        title={selectedDocument ? selectedDocument.original_filename : 'No document selected'}
        subtitle="Study with the source material visible while you ask the tutor questions."
        sessionType="AI tutor session"
      >
        {tutorContent}
      </StudyWorkspace>
    </div>
  );
};

export default Tutor;
