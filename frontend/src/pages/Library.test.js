import React from 'react';
import { createRoot } from 'react-dom/client';
import { act } from 'react-dom/test-utils';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import Library from './Library';
import LibraryQualification from './LibraryQualification';
import LibrarySubject from './LibrarySubject';
import LibraryTopic from './LibraryTopic';
import { libraryService } from '../services/api';

jest.mock('../services/api', () => ({
  libraryService: {
    listQualifications: jest.fn(),
    getQualification: jest.fn(),
    getSubject: jest.fn(),
    getTopic: jest.fn(),
  },
}));

const BIOLOGY_TOPICS = [
  { id: 'cell-structure-organisation', slug: 'cell-structure-organisation', title: 'Cell structure and organisation', summary: 'Explain cell structures and their functions.' },
  { id: 'movement-substances', slug: 'movement-substances', title: 'Movement of substances', summary: 'Describe diffusion, osmosis and active transport.' },
  { id: 'biological-molecules-enzymes', slug: 'biological-molecules-enzymes', title: 'Biological molecules and enzymes', summary: 'Explain enzymes and their action.' },
  { id: 'plant-nutrition-transport', slug: 'plant-nutrition-transport', title: 'Plant nutrition and transport', summary: 'Describe photosynthesis and transport in plants.' },
  { id: 'human-nutrition-digestion', slug: 'human-nutrition-digestion', title: 'Human nutrition and digestion', summary: 'Explain digestion and absorption.' },
  { id: 'respiration-gas-exchange', slug: 'respiration-gas-exchange', title: 'Respiration and gas exchange', summary: 'Compare aerobic and anaerobic respiration.' },
  { id: 'inheritance-evolution', slug: 'inheritance-evolution', title: 'Inheritance and evolution', summary: 'Explain inheritance and natural selection.' },
];

const SUBJECTS = [
  {
    id: 'international-mathematics-0607-extended',
    slug: 'international-mathematics-0607-extended',
    name: 'International Mathematics 0607 Extended',
    description: 'Mathematics description',
    topics: [{ id: 'quadratic-equations', slug: 'quadratic-equations', title: 'Quadratic Equations', summary: 'Solve quadratic equations.' }],
  },
  {
    id: 'biology-0610',
    slug: 'biology-0610',
    name: 'Biology (0610)',
    description: 'Cambridge IGCSE Biology (0610): cells, transport, enzymes, plant and human physiology, respiration and inheritance.',
    topics: BIOLOGY_TOPICS,
  },
  { id: 'english-language-0500', slug: 'english-language-0500', name: 'English Language (0500)', description: 'English description', topics: [] },
  { id: 'chemistry-0620', slug: 'chemistry-0620', name: 'Chemistry (0620)', description: 'Chemistry description', topics: [] },
  { id: 'physics-0625', slug: 'physics-0625', name: 'Physics (0625)', description: 'Physics description', topics: [] },
  { id: 'history-0470', slug: 'history-0470', name: 'History (0470)', description: 'History description', topics: [] },
  { id: 'geography-0460', slug: 'geography-0460', name: 'Geography (0460)', description: 'Geography description', topics: [] },
  { id: 'economics-0455', slug: 'economics-0455', name: 'Economics (0455)', description: 'Economics description', topics: [] },
  { id: 'computer-science-0478', slug: 'computer-science-0478', name: 'Computer Science (0478)', description: 'Computer Science description', topics: [] },
];

const QUALIFICATION = {
  id: 'cambridge-igcse',
  slug: 'cambridge-igcse',
  name: 'Cambridge IGCSE',
  description: 'Cambridge IGCSE qualification description',
  subjects: SUBJECTS,
};

const BIOLOGY_SUBJECT = SUBJECTS[1];

const CELL_TOPIC = {
  id: 'cell-structure-organisation',
  slug: 'cell-structure-organisation',
  title: 'Cell structure and organisation',
  summary: 'Explain cell structures and their functions.',
  syllabus_note: 'Draft revision guidance aligned to the Cambridge IGCSE syllabus structure.',
  notes: [
    { heading: 'Cell structures', content: ['Plant cells have a cell wall.', 'Animal cells do not have a cell wall.'] },
  ],
  formulae: ['Mitochondria release energy by respiration.'],
  worked_examples: [
    { question: 'Name the organelle that controls the cell.', steps: ['Recall that the nucleus contains DNA.', 'Identify the nucleus as the control centre.'], answer: 'The nucleus.' },
  ],
  exam_tips: ['Learn the function of each organelle.'],
  common_mistakes: ['Confusing the cell wall with the cell membrane.'],
  flashcards: [{ front: 'Function of mitochondria?', back: 'Release energy by respiration.' }],
  practice_questions: [
    { question: 'Which organelle releases energy?', options: ['Nucleus', 'Mitochondrion', 'Ribosome', 'Vacuole'], correct_answer: 'B', answer: 'Mitochondrion', explanation: 'Mitochondria carry out respiration.' },
  ],
};

const TOPIC_PAYLOAD = {
  qualification: QUALIFICATION,
  subject: BIOLOGY_SUBJECT,
  topic: CELL_TOPIC,
};

const flush = async () => {
  for (let i = 0; i < 4; i += 1) {
    // eslint-disable-next-line no-await-in-loop
    await act(async () => { await Promise.resolve(); });
  }
};

const click = async (element) => {
  await act(async () => { element.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true })); });
  await flush();
};

const renderLibrary = async (initialEntry) => {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={[initialEntry]}>
        <Routes>
          <Route path="/library" element={<Library />} />
          <Route path="/library/:qualificationSlug" element={<LibraryQualification />} />
          <Route path="/library/:qualificationSlug/:subjectSlug" element={<LibrarySubject />} />
          <Route path="/library/:qualificationSlug/:subjectSlug/:topicSlug" element={<LibraryTopic />} />
        </Routes>
      </MemoryRouter>,
    );
  });
  await flush();
  return { container, root };
};

let rendered;

beforeEach(() => {
  jest.clearAllMocks();
  libraryService.listQualifications.mockResolvedValue({ data: [QUALIFICATION] });
  libraryService.getQualification.mockResolvedValue({ data: QUALIFICATION });
  libraryService.getSubject.mockImplementation(async (qualificationSlug, subjectSlug) => {
    if (qualificationSlug === 'cambridge-igcse' && subjectSlug === 'biology-0610') {
      return { data: BIOLOGY_SUBJECT };
    }
    return { data: null };
  });
  libraryService.getTopic.mockResolvedValue({ data: TOPIC_PAYLOAD });
});

afterEach(() => {
  if (rendered) {
    act(() => rendered.root.unmount());
    rendered.container.remove();
    rendered = null;
  }
});

describe('library navigation', () => {
  it('navigates from qualification to subject to a topic with full study content', async () => {
    rendered = await renderLibrary('/library');
    const { container } = rendered;

    expect(container.textContent).toContain('Cambridge IGCSE');
    expect(container.textContent).toContain('9 subjects');
    const qualificationLink = container.querySelector('a[href="/library/cambridge-igcse"]');
    expect(qualificationLink).not.toBeNull();
    await click(qualificationLink);

    expect(container.textContent).toContain('Cambridge IGCSE qualification description');
    expect(container.querySelectorAll('a[href^="/library/cambridge-igcse/"]').length).toBe(9);
    const biologyLink = container.querySelector('a[href="/library/cambridge-igcse/biology-0610"]');
    expect(biologyLink).not.toBeNull();
    await click(biologyLink);

    expect(libraryService.getSubject).toHaveBeenCalledWith('cambridge-igcse', 'biology-0610');
    expect(container.textContent).toContain('Biology (0610)');
    expect(container.textContent).toContain('Cambridge IGCSE Biology (0610)');
    expect(container.querySelectorAll('a[href^="/library/cambridge-igcse/biology-0610/"]').length).toBe(7);
    BIOLOGY_TOPICS.forEach((topic) => {
      expect(container.textContent).toContain(topic.title);
      expect(container.textContent).toContain(topic.summary);
    });

    const topicLink = container.querySelector('a[href="/library/cambridge-igcse/biology-0610/cell-structure-organisation"]');
    expect(topicLink).not.toBeNull();
    await click(topicLink);

    expect(libraryService.getTopic).toHaveBeenCalledWith('cambridge-igcse', 'biology-0610', 'cell-structure-organisation');
    expect(container.textContent).toContain('Cell structure and organisation');
    expect(container.textContent).toContain('Explain cell structures and their functions.');
    expect(container.textContent).toContain('Draft revision guidance aligned to the Cambridge IGCSE syllabus structure.');
    expect(container.textContent).not.toContain('This is a sample catalog entry.');
    expect(container.textContent).toContain('Cell structures');
    expect(container.textContent).toContain('Plant cells have a cell wall.');
    expect(container.textContent).toContain('Mitochondria release energy by respiration.');
    expect(container.textContent).toContain('Name the organelle that controls the cell.');
    expect(container.textContent).toContain('Answer: The nucleus.');
    expect(container.textContent).toContain('Learn the function of each organelle.');
    expect(container.textContent).toContain('Confusing the cell wall with the cell membrane.');
    expect(container.textContent).toContain('Function of mitochondria?');
    expect(container.textContent).toContain('Release energy by respiration.');
    expect(container.textContent).toContain('Which organelle releases energy?');
    expect(container.textContent).toContain('Answer: Mitochondrion');
    expect(container.querySelector('a[href="/library/cambridge-igcse/biology-0610"]')).not.toBeNull();
  });
});
