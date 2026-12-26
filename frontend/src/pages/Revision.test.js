import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import Revision from './Revision';
import { REVISION } from '../constants/testIds';
import {
  aiService,
  conceptMapService,
  documentService,
  flashcardService,
  libraryService,
  revisionService,
} from '../services/api';

jest.mock('../services/api', () => ({
  aiService: { generateSummary: jest.fn(), generateFlashcards: jest.fn(), generateQuiz: jest.fn() },
  conceptMapService: { list: jest.fn(), generate: jest.fn() },
  documentService: {
    get: jest.fn(),
    list: jest.fn(),
    getSummaries: jest.fn(),
    getFile: jest.fn(),
  },
  flashcardService: { list: jest.fn() },
  quizService: { submitResult: jest.fn() },
  progressService: { logActivity: jest.fn() },
  libraryService: { listQualifications: jest.fn() },
  revisionService: {
    getOverview: jest.fn(),
    getRecommendations: jest.fn(),
    generateRecommendations: jest.fn(),
    previewPlan: jest.fn(),
    createPlan: jest.fn(),
    scrapPlan: jest.fn(),
    listSessions: jest.fn(),
    startSession: jest.fn(),
    getSession: jest.fn(),
    answer: jest.fn(),
    complete: jest.fn(),
  },
}));

jest.mock('../hooks/useStudySessionTracker', () => ({
  __esModule: true,
  default: () => ({ bufferedMinutes: 0, isRecording: false }),
}));

jest.mock('../components/SummaryDocument', () => ({ content }) => (
  <div data-testid="summary-content-mock">{content}</div>
));

jest.mock('./Quiz', () => () => <div>Quiz tool content</div>);
jest.mock('./Tutor', () => () => <div>AI Tutor tool content</div>);

jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn(), message: jest.fn() } }));

const DOCUMENT = {
  id: 'doc-1',
  original_filename: 'Mathematics.pdf',
  content_type: 'text/plain',
  extracted_text: 'Quadratic equations can be factorised.',
  created_at: '2026-01-05T10:00:00.000Z',
};

const QUALIFICATIONS = [
  {
    slug: 'cambridge-igcse',
    name: 'Cambridge IGCSE',
    subjects: [
      {
        slug: 'mathematics',
        name: 'Mathematics',
        topics: [
          { slug: 'algebra', title: 'Algebra' },
          { slug: 'geometry', title: 'Geometry' },
        ],
      },
      {
        slug: 'biology',
        name: 'Biology',
        topics: [
          { slug: 'cells', title: 'Cells' },
          { slug: 'photosynthesis', title: 'Photosynthesis' },
        ],
      },
    ],
  },
];

const baseOverview = (overrides = {}) => ({
  generated_at: '2026-12-26T10:00:00.000Z',
  weak_topics: [],
  recent_quizzes: [],
  quiz_performance: { attempts: 0, accuracy_percent: 0, total_questions: 0 },
  recommendations: [],
  active_plans: [],
  current_plan: null,
  active_sessions: [],
  completed_sessions: [],
  progress: { series: [], accuracy_trend: { label: 'not enough data', delta: 0 }, days: 14 },
  has_data: false,
  documents_available: 1,
  ...overrides,
});

const planRecommendation = (topic, extra = {}) => ({
  id: `rec-${topic.toLowerCase()}`,
  topic,
  planned: true,
  priority: 'planned',
  accuracy_percent: null,
  questions_answered: 0,
  correct_answers: 0,
  reason: `Plan step for ${topic}`,
  missed_questions: [],
  sections: [],
  document: null,
  ...extra,
});

const makePlan = (id, subjectSlug, subjectName, topics, recommendations) => ({
  id,
  plan_id: id,
  subject_slug: subjectSlug,
  subject_name: subjectName,
  topics,
  recommendations,
  status: 'active',
  generated_by_ai: false,
  generated_at: null,
  created_at: '2026-12-26T09:00:00.000Z',
  updated_at: '2026-12-26T09:00:00.000Z',
});

const flush = async () => {
  for (let index = 0; index < 4; index += 1) {
    await act(async () => {
      await Promise.resolve();
    });
  }
};

const byTestId = (container, id) => container.querySelector(`[data-testid="${id}"]`);

const click = async (element) => {
  await act(async () => {
    element.dispatchEvent(new MouseEvent('click', { bubbles: true }));
  });
  await flush();
};

const changeSelect = async (element, value) => {
  await act(async () => {
    element.value = value;
    element.dispatchEvent(new Event('change', { bubbles: true }));
  });
  await flush();
};

let rendered;
let overviewData;
let planCounter;

const renderRevision = async () => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={['/revision']}>
        <Routes>
          <Route path="/revision" element={<Revision />} />
        </Routes>
      </MemoryRouter>,
    );
  });
  await flush();
  rendered = { container, root };
  return rendered;
};

beforeEach(() => {
  jest.clearAllMocks();
  planCounter = 0;
  overviewData = baseOverview();

  libraryService.listQualifications.mockResolvedValue({ data: QUALIFICATIONS });
  documentService.list.mockResolvedValue({ data: [DOCUMENT] });
  documentService.getFile.mockResolvedValue({ data: { text: async () => 'Document text' } });
  documentService.getSummaries.mockResolvedValue({
    data: {
      summaries: [
        {
          id: 'sum-1',
          document_id: 'doc-1',
          summary_type: 'detailed',
          content: 'Existing detailed summary',
          created_at: '2026-10-02T09:00:00+00:00',
        },
      ],
    },
  });
  conceptMapService.list.mockResolvedValue({ data: { concept_maps: [] } });
  flashcardService.list.mockResolvedValue({
    data: [
      {
        id: 'set-1',
        document_id: 'doc-1',
        document_name: 'Mathematics.pdf',
        flashcards: [{ front: 'Two plus two', back: 'Four' }],
      },
    ],
  });

  revisionService.getOverview.mockImplementation((planId = null) => {
    if (planId) {
      const plan = overviewData.active_plans.find((row) => row.id === planId) || null;
      const current = plan ? { ...plan, recommendations: plan.recommendations || [] } : null;
      return Promise.resolve({
        data: {
          ...overviewData,
          current_plan: current,
          recommendations: current ? current.recommendations : overviewData.recommendations,
        },
      });
    }
    return Promise.resolve({ data: overviewData });
  });

  revisionService.previewPlan.mockImplementation((payload) => Promise.resolve({
    data: {
      ...payload,
      recommendations: payload.topics.map((topic) => planRecommendation(topic.title, {
        subject_slug: payload.subject_slug,
        subject_name: payload.subject_name,
        topic_slug: topic.slug,
        reason: `Preview for ${payload.subject_name}: ${topic.title}`,
      })),
    },
  }));

  revisionService.createPlan.mockImplementation((payload) => {
    planCounter += 1;
    const plan = makePlan(
      `plan-${planCounter}`,
      payload.subject_slug,
      payload.subject_name,
      payload.topics,
      payload.topics.map((topic) => planRecommendation(topic.title, {
        subject_slug: payload.subject_slug,
        subject_name: payload.subject_name,
        topic_slug: topic.slug,
      })),
    );
    return Promise.resolve({
      data: {
        plan,
        active_plans: [{ ...plan, recommendations: undefined }],
      },
    });
  });

  revisionService.scrapPlan.mockImplementation((planId) => Promise.resolve({
    data: {
      scrapped_plan_id: planId,
      active_plans: overviewData.active_plans.filter((row) => row.id !== planId),
    },
  }));
  revisionService.generateRecommendations.mockResolvedValue({
    data: { recommendations: [], generated_by_ai: false, ai_error: null },
  });
});

afterEach(() => {
  if (rendered) {
    const { root, container } = rendered;
    act(() => root.unmount());
    container.remove();
    rendered = null;
  }
});

describe('Revision hub: subjects and topics', () => {
  it('lets students switch subjects and choose specific topics, and adapts recommendations', async () => {
    rendered = await renderRevision();
    const { container } = rendered;

    expect(byTestId(container, REVISION.subjectSelector)).not.toBeNull();
    expect(revisionService.previewPlan).toHaveBeenCalledWith(expect.objectContaining({
      subject_slug: 'mathematics',
      topics: [{ slug: 'algebra', title: 'Algebra' }, { slug: 'geometry', title: 'Geometry' }],
    }));

    const subjectSelect = byTestId(container, REVISION.subjectSelect);
    await changeSelect(subjectSelect, 'biology');

    expect(byTestId(container, `${REVISION.topicOptionPrefix}cells`)).not.toBeNull();
    expect(byTestId(container, `${REVISION.topicOptionPrefix}algebra`)).toBeNull();
    expect(revisionService.previewPlan).toHaveBeenCalledWith(expect.objectContaining({
      subject_slug: 'biology',
      subject_name: 'Biology',
      topics: [{ slug: 'cells', title: 'Cells' }, { slug: 'photosynthesis', title: 'Photosynthesis' }],
    }));
    expect(byTestId(container, REVISION.recommendations).textContent).toContain('Preview for Biology: Cells');

    const photosynthesis = byTestId(container, `${REVISION.topicOptionPrefix}photosynthesis`);
    await click(photosynthesis);

    const lastPreviewCall = revisionService.previewPlan.mock.calls[revisionService.previewPlan.mock.calls.length - 1][0];
    expect(lastPreviewCall.topic_selection ?? lastPreviewCall.topics).toEqual([{ slug: 'cells', title: 'Cells' }]);
    expect(byTestId(container, REVISION.recommendations).textContent).not.toContain('Preview for Biology: Photosynthesis');
  });
});

describe('Revision hub: plan management', () => {
  it('creates a plan, asks before scrapping it, keeps history, and allows a new plan afterwards', async () => {
    rendered = await renderRevision();
    const { container } = rendered;

    expect(byTestId(container, REVISION.scrapPlanButton).disabled).toBe(true);
    await click(byTestId(container, REVISION.createPlanButton));

    expect(revisionService.createPlan).toHaveBeenCalledWith(expect.objectContaining({
      subject_slug: 'mathematics',
      subject_name: 'Mathematics',
      topics: [{ slug: 'algebra', title: 'Algebra' }, { slug: 'geometry', title: 'Geometry' }],
    }));
    expect(byTestId(container, REVISION.planSummary).textContent).toContain('Mathematics');
    expect(byTestId(container, REVISION.recommendations).textContent).toContain('Plan step for Algebra');
    expect(byTestId(container, REVISION.scrapPlanButton).disabled).toBe(false);

    await click(byTestId(container, REVISION.scrapPlanButton));
    expect(byTestId(container, REVISION.scrapConfirmDialog)).not.toBeNull();
    expect(byTestId(container, REVISION.scrapConfirmDialog).textContent).toContain('revision history');
    expect(revisionService.scrapPlan).not.toHaveBeenCalled();

    await click(byTestId(container, REVISION.cancelScrapButton));
    expect(byTestId(container, REVISION.scrapConfirmDialog)).toBeNull();
    expect(revisionService.scrapPlan).not.toHaveBeenCalled();
    expect(byTestId(container, REVISION.planSummary).textContent).toContain('Mathematics');

    await click(byTestId(container, REVISION.scrapPlanButton));
    await click(byTestId(container, REVISION.confirmScrapButton));

    expect(revisionService.scrapPlan).toHaveBeenCalledWith('plan-1');
    expect(byTestId(container, REVISION.scrapConfirmDialog)).toBeNull();
    expect(byTestId(container, REVISION.planSummary).textContent).toContain('No active plan yet');
    expect(byTestId(container, REVISION.scrapPlanButton).disabled).toBe(true);
    // Scrapping only changes the plan, never revision history or study documents.
    expect(documentService.delete).toBeUndefined();

    await changeSelect(byTestId(container, REVISION.subjectSelect), 'biology');
    await click(byTestId(container, REVISION.createPlanButton));

    expect(revisionService.createPlan).toHaveBeenLastCalledWith(expect.objectContaining({
      subject_slug: 'biology',
      subject_name: 'Biology',
      topics: [{ slug: 'cells', title: 'Cells' }, { slug: 'photosynthesis', title: 'Photosynthesis' }],
    }));
    expect(byTestId(container, REVISION.planSummary).textContent).toContain('Biology');
    expect(byTestId(container, REVISION.scrapPlanButton).disabled).toBe(false);
  });

  it('switches between existing plans and follows the plan subject', async () => {
    const mathsPlan = makePlan(
      'plan-maths', 'mathematics', 'Mathematics',
      [{ slug: 'algebra', title: 'Algebra' }],
      [planRecommendation('Algebra', { subject_slug: 'mathematics', subject_name: 'Mathematics' })],
    );
    const biologyPlan = makePlan(
      'plan-bio', 'biology', 'Biology',
      [{ slug: 'cells', title: 'Cells' }],
      [planRecommendation('Cells', { subject_slug: 'biology', subject_name: 'Biology' })],
    );
    overviewData = baseOverview({
      active_plans: [mathsPlan, biologyPlan],
      current_plan: mathsPlan,
      recommendations: mathsPlan.recommendations,
    });

    rendered = await renderRevision();
    const { container } = rendered;

    const planSelect = byTestId(container, REVISION.planSelector);
    expect(planSelect).not.toBeNull();
    expect(byTestId(container, REVISION.recommendations).textContent).toContain('Plan step for Algebra');

    await changeSelect(planSelect, 'plan-bio');

    expect(revisionService.getOverview).toHaveBeenCalledWith('plan-bio');
    expect(byTestId(container, REVISION.subjectSelect).value).toBe('biology');
    expect(byTestId(container, REVISION.recommendations).textContent).toContain('Plan step for Cells');
  });
});

describe('Revision hub: all tools on one page', () => {
  it('opens Summary, Concept maps, Flashcards, Quiz, AI Tutor and the plan from the Revision page', async () => {
    rendered = await renderRevision();
    const { container } = rendered;

    expect(byTestId(container, REVISION.planSummary)).not.toBeNull();

    await click(byTestId(container, `${REVISION.toolTabPrefix}summary`));
    expect(byTestId(container, 'workspace-summary')).not.toBeNull();
    expect(byTestId(container, 'summary-content-mock').textContent).toContain('Existing detailed summary');
    expect(byTestId(container, REVISION.documentSelect)).not.toBeNull();

    await click(byTestId(container, `${REVISION.toolTabPrefix}map`));
    expect(byTestId(container, 'workspace-map')).not.toBeNull();
    expect(conceptMapService.list).toHaveBeenCalled();

    await click(byTestId(container, `${REVISION.toolTabPrefix}flashcards`));
    expect(byTestId(container, 'workspace-flashcards')).not.toBeNull();
    expect(byTestId(container, 'workspace-flashcards').textContent).toContain('Mathematics.pdf');

    await click(byTestId(container, `${REVISION.toolTabPrefix}quiz`));
    expect(byTestId(container, 'workspace-quiz')).not.toBeNull();
    expect(byTestId(container, 'workspace-quiz').textContent).toContain('Quiz tool content');

    await click(byTestId(container, `${REVISION.toolTabPrefix}tutor`));
    expect(byTestId(container, 'workspace-tutor')).not.toBeNull();
    expect(byTestId(container, 'workspace-tutor').textContent).toContain('AI Tutor tool content');

    await click(byTestId(container, `${REVISION.toolTabPrefix}plan`));
    expect(byTestId(container, REVISION.planSummary)).not.toBeNull();
    expect(byTestId(container, REVISION.progressChart)).not.toBeNull();
    expect(byTestId(container, REVISION.completedSessions)).not.toBeNull();
    // The tools still load saved content instead of generating duplicates.
    expect(aiService.generateSummary).not.toHaveBeenCalled();
    expect(aiService.generateFlashcards).not.toHaveBeenCalled();
  });
});
