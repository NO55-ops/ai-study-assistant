import axios from 'axios';
import { BACKEND_BASE_URL, BACKEND_URL_ERROR } from '../config/backend';

const API = `${BACKEND_BASE_URL}/api`;

const api = axios.create({
  baseURL: API,
  withCredentials: true,
});

// The access cookie lasts 15 minutes. When it expires, refresh once and retry
// the request so an open page keeps working without sending the student to login.
let refreshPromise = null;
const refreshSession = () => {
  if (!refreshPromise) {
    refreshPromise = axios
      .post(`${API}/auth/refresh`, {}, { withCredentials: true })
      .finally(() => { refreshPromise = null; });
  }
  return refreshPromise;
};
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error?.config;
    const status = error?.response?.status;
    if (
      status !== 401 ||
      !original ||
      original._retry ||
      String(original.url || '').includes('/auth/refresh')
    ) {
      return Promise.reject(error);
    }
    original._retry = true;
    try {
      await refreshSession();
      return api(original);
    } catch (refreshError) {
      return Promise.reject(error);
    }
  },
);
if (BACKEND_URL_ERROR) {
  // Fail fast and loudly: never let a request silently target the user's own machine.
  api.interceptors.request.use(() => Promise.reject(new Error(BACKEND_URL_ERROR)));
}

function ensureArray(value, name) {
  if (!Array.isArray(value)) {
    throw new Error(`Unexpected ${name} response: expected array`);
  }
  return value;
}

function ensureQuizShape(obj) {
  if (!obj || typeof obj !== 'object') throw new Error('Unexpected quiz response');
  if (!obj.quiz_data || !Array.isArray(obj.quiz_data.questions)) throw new Error('Quiz response missing questions array');
  return obj;
}

export const authService = {
  forgotPassword: (email) => api.post('/auth/forgot-password', { email }),
  resetPassword: (token, newPassword) =>
    api.post('/auth/reset-password', { token, new_password: newPassword }),
  requestPasswordReset: (email) => api.post('/auth/password-reset/request', { email }),
  confirmPasswordReset: (email, token, newPassword) => api.post('/auth/password-reset/confirm', {
    email,
    token,
    new_password: newPassword,
  }),
};

export const quizService = {
  // attemptId lets a retried save be stored exactly once on the server.
  submitResult: (quizId, answers, attemptId) =>
    api.post(
      `/quizzes/${quizId}/results`,
      attemptId ? { answers, attempt_id: attemptId } : { answers },
    ),
  get: (quizId) => api.get(`/quizzes/${quizId}`),
  listAttempts: () => api.get('/quiz-attempts'),
  getAttempt: (attemptId) => api.get(`/quiz-attempts/${attemptId}`),
  getPerformance: () => api.get('/progress/quiz-performance'),
};

export const mockExamService = {
  generate: (payload) => api.post('/mock-exams/generate', payload),
  list: async () => {
    const resp = await api.get('/mock-exams');
    ensureArray(resp.data?.mock_exams, 'mock exams');
    return resp;
  },
  get: (examId) => api.get(`/mock-exams/${examId}`),
  startAttempt: (examId) => api.post(`/mock-exams/${examId}/attempts`),
  saveAttempt: (attemptId, answers, flags = []) =>
    api.put(`/mock-exams/attempts/${attemptId}`, { answers, flags }),
  submitAttempt: (attemptId, answers, flags = []) =>
    api.post(`/mock-exams/attempts/${attemptId}/submit`, { answers, flags }),
  listAttempts: (status = null) =>
    api.get('/mock-exams/attempts', status ? { params: { status } } : undefined),
  getAttempt: (attemptId) => api.get(`/mock-exams/attempts/${attemptId}`),
};

export const questionBankService = {
  listSubjects: () => api.get('/question-bank/subjects'),
  listQuestions: (params = {}) => api.get('/question-bank/questions', { params }),
  practiceSet: (params = {}) => api.get('/question-bank/practice-set', { params }),
  grade: (answers) => api.post('/question-bank/grade', { answers }),
  listSets: () => api.get('/question-library/sets'),
  createSet: (payload) => api.post('/question-library/sets', payload),
  deleteSet: (setId) => api.delete(`/question-library/sets/${setId}`),
};

export const documentService = {
  upload: (formData) => api.post('/documents/upload', formData),
  list: async () => {
    const resp = await api.get('/documents');
    ensureArray(resp.data, 'documents');
    return resp;
  },
  get: (id) => api.get(`/documents/${id}`),
  getSummaries: (id) => api.get(`/documents/${id}/summaries`),
  getFile: (id) => api.get(`/documents/${id}/file`, { responseType: 'blob' }),
  delete: (id) => api.delete(`/documents/${id}`),
};

export const aiService = {
  generateSummary: (documentId, summaryType = 'detailed') =>
    api.post('/ai/summary', { document_id: documentId, summary_type: summaryType }),
  askTutor: (documentId, question, difficultyMode = 'intermediate', sessionId = null) =>
    api.post('/ai/tutor', { document_id: documentId, question, difficulty_mode: difficultyMode, session_id: sessionId }, {
      responseType: 'text',
    }),
  generateQuiz: async (documentIds, questionTypes, difficulty = 'medium', numQuestions = 10, topic = null) => {
    const resp = await api.post('/ai/quiz', { document_ids: documentIds, question_types: questionTypes, difficulty, num_questions: numQuestions, topic });
    ensureQuizShape(resp.data);
    return resp;
  },
  generateMockExam: (payload) => api.post('/ai/mock-exam', payload),
  submitMockExam: (payload) => api.post('/mock-exams/submit', payload),
  generateFlashcards: (documentId, name = null) =>
    api.post('/ai/flashcards', name ? { document_id: documentId, name } : { document_id: documentId }),
  generateStudyPlan: (payloadOrExamDates, dailyStudyTime) => {
    const payload = Array.isArray(payloadOrExamDates)
      ? { exam_dates: payloadOrExamDates, daily_study_time: dailyStudyTime ?? 60 }
      : (payloadOrExamDates || {});
    return api.post('/ai/study-plan', payload);
  },
};

export const progressService = {
  getStats: () => api.get('/progress/stats'),
  getSummary: () => api.get('/progress/summary'),
  listSessions: () => api.get('/progress/sessions'),
  logActivity: (activityData) => api.post('/progress/log-activity', activityData),
  setDailyGoal: (dailyGoalMinutes) => api.put('/progress/daily-goal', { daily_goal_minutes: dailyGoalMinutes }),
  getQuizPerformance: () => api.get('/progress/quiz-performance'),
};

export const revisionService = {
  getOverview: (planId = null) =>
    api.get('/revision/overview', planId ? { params: { plan_id: planId } } : undefined),
  getRecommendations: () => api.get('/revision/recommendations'),
  generateRecommendations: (planId = null) => (
    planId
      ? api.post('/revision/recommendations/generate', {}, { params: { plan_id: planId } })
      : api.post('/revision/recommendations/generate')
  ),
  previewPlan: (payload) => api.post('/revision/plans/preview', payload),
  createPlan: (payload) => api.post('/revision/plans', payload),
  scrapPlan: (planId) => api.post(`/revision/plans/${planId}/scrap`),
  listSessions: () => api.get('/revision/sessions'),
  startSession: (payload) => api.post('/revision/sessions', payload),
  getSession: (sessionId) => api.get(`/revision/sessions/${sessionId}`),
  answer: (sessionId, answer) => api.post(`/revision/sessions/${sessionId}/answer`, { answer }),
  complete: (sessionId) => api.post(`/revision/sessions/${sessionId}/complete`),
};

export const dashboardService = {
  get: () => api.get('/dashboard'),
  getCurrentStudyPlan: () => api.get('/study-plan/current'),
  getAnalytics: () => api.get('/analytics/overview'),
};

export const knowledgeGraphService = {
  generate: (documentId, subject = '', topic = '') =>
    api.post('/knowledge-graph/generate', { document_id: documentId, subject, topic }),
  list: () => api.get('/knowledge-graph'),
  get: (mapId) => api.get(`/knowledge-graph/${mapId}`),
  saveProgress: (mapId, payload) => api.post(`/knowledge-graph/${mapId}/progress`, payload),
  getProgress: (mapId) => api.get(`/knowledge-graph/${mapId}/progress`),
  assess: (mapId, conceptId, questionType = 'short') =>
    api.post(`/knowledge-graph/${mapId}/assessment`, { concept_id: conceptId, question_type: questionType }),
};

export const plannerService = {
  getPlan: () => api.get('/planner/plan'),
  generatePlan: (payload) => api.post('/ai/study-plan', payload),
  approvePlan: (planId) => api.post(`/planner/plans/${planId}/approve`),
  getCalendar: (start, end) => api.get('/planner/calendar', { params: { start, end } }),
  createSession: (payload) => api.post('/planner/sessions', payload),
  updateSession: (id, payload) => api.put(`/planner/sessions/${id}`, payload),
  deleteSession: (id) => api.delete(`/planner/sessions/${id}`),
  completeSession: (id) => api.post(`/planner/sessions/${id}/complete`),
  previewReschedule: (payload) => api.post('/planner/reschedule/preview', payload),
  applyReschedule: (changes) => api.post('/planner/reschedule/apply', { changes }),
};

export const conceptMapService = {
  list: async () => {
    const resp = await api.get('/concept-maps');
    ensureArray(resp.data?.concept_maps, 'concept maps');
    return resp;
  },
  get: (id) => api.get(`/concept-maps/${id}`),
  generate: (documentId, topic = null) =>
    api.post('/ai/concept-map', { document_id: documentId, topic }),
  regenerateSection: (id, sectionKey) =>
    api.post(`/concept-maps/${id}/sections/${sectionKey}/regenerate`),
  delete: (id) => api.delete(`/concept-maps/${id}`),
};

export const flashcardService = {
  list: async (documentId = null) => {
    const resp = await api.get('/flashcards', documentId ? { params: { document_id: documentId } } : undefined);
    ensureArray(resp.data, 'flashcards');
    return resp;
  },
  get: (setId) => api.get(`/flashcards/${setId}`),
  create: (payload) => api.post('/flashcards', payload),
  update: (setId, payload) => api.put(`/flashcards/${setId}`, payload),
  delete: (setId) => api.delete(`/flashcards/${setId}`),
  remove: (setId) => api.delete(`/flashcards/${setId}`),
  addCard: (setId, payload) => api.post(`/flashcards/${setId}/cards`, payload),
  removeCard: (setId, cardIndex) => api.delete(`/flashcards/${setId}/cards/${cardIndex}`),
  saveProgress: (setId, cardIndex, result) =>
    api.put(`/flashcards/${setId}/progress`, { card_index: cardIndex, result }),
};

export const libraryService = {
  listQualifications: () => api.get('/library/qualifications'),
  getQualification: (slug) => api.get(`/library/qualifications/${slug}`),
  listSubjects: (qualificationSlug) => api.get(`/library/qualifications/${qualificationSlug}/subjects`),
  getSubject: (qualificationSlug, subjectSlug) => api.get(`/library/qualifications/${qualificationSlug}/subjects/${subjectSlug}`),
  getTopic: (qualificationSlug, subjectSlug, topicSlug) => api.get(`/library/qualifications/${qualificationSlug}/subjects/${subjectSlug}/topics/${topicSlug}`),
  getAdminCatalog: () => api.get('/admin/library/catalog'),
  saveQualification: (payload) => api.post('/admin/library/qualifications', payload),
  saveSubject: (payload) => api.post('/admin/library/subjects', payload),
  saveTopic: (payload) => api.post('/admin/library/topics', payload),
  saveResource: (payload) => api.post('/admin/library/resources', payload),
  deleteQualification: (slug) => api.delete(`/admin/library/qualifications/${slug}`),
  deleteSubject: (slug) => api.delete(`/admin/library/subjects/${slug}`),
  deleteTopic: (slug) => api.delete(`/admin/library/topics/${slug}`),
  deleteResource: (slug) => api.delete(`/admin/library/resources/${slug}`),
};

export const notesService = {
  list: async () => {
    const resp = await api.get('/notes');
    ensureArray(resp.data, 'notes');
    return resp;
  },
  get: (id) => api.get(`/notes/${id}`),
  create: (note) => api.post('/notes', note),
  update: (id, note) => api.put(`/notes/${id}`, note),
  delete: (id) => api.delete(`/notes/${id}`),
};

export default api;
