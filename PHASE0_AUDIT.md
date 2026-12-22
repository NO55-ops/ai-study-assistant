# Phase 0 — Repository audit and implementation plan

**Date:** 12 December 2026
**Repository:** `NO55-ops/ai-study-assistant`
**Branch:** `freebuff/08535c64ca0720c4e7af29c4`
**HEAD:** `3813b9f` (`feat: protect quiz and flashcard generation`)
**State:** worktree is **dirty** (20 modified files, untracked migrations/tests/worktrees). No file was changed for this audit except this report. Nothing was staged, committed, pushed, merged or deployed.

> The audit is read-only. No application code, SQL, configuration or external service was modified.
> There are separate nested worktrees (`.release-p0-1-staging`, `.main-worktree`, `.main-quiz-fix`). They were **not** changed and are **not** part of this audit. This audit covers the root worktree only.

---

## 1. Executive summary

The application is a working single-page study assistant with six real features: authentication, document upload, AI summary, AI tutor, quiz, and flashcards, plus revision, notes, progress/streaks and a small Library reader.

Most of the program in the directive is **not built yet**:

| Area | Reality in this branch |
| --- | --- |
| Study planner | Backend can generate a plan, but **no page calls it and no page displays it**. There is no planner UI. |
| Calendar | Only a 35-day study-activity heatmap on the dashboard. No calendar events, views, or editing. |
| Concept maps | **Not present anywhere** in backend or frontend. |
| Revision workspace | One page with a topic briefing and one question at a time. It is not a multi-tool workspace. |
| Question library | Backend "question sets" endpoints exist but **no page uses them**. Library has **1 qualification, 1 subject, 1 topic** (quadratic equations). |
| Mock exams | **Not present**. There is no separate interface, timer or exam data model. |
| Desmos | **Not present**. |
| Google Sign-In / Drive | **Not present**. |
| Confirm password | **Present and validated** on registration. |
| Streaks | **Present and tested**; ignores idle time and requires 5 real minutes. |

The single largest product risk is the gap between what the interface suggests and what the code does. Several "features" are backend endpoints with no screen, or static catalogue pages that show answers immediately.

**Phase 1 can start safely, but only after the architecture decisions in section 10 are agreed.**

---

## 2. Architecture map

### Stack

- Frontend: React 18 + CRA/craco, React Router 7, Tailwind, shadcn/Radix, lucide, sonner, framer-motion, recharts, KaTeX.
- Backend: FastAPI, one 6,858-line `backend/server.py`, Supabase PostgREST adapter (`SupabaseDatabase`/`SupabaseCollection`) with an in-memory fallback, python-jose JWT in HTTP-only cookies, bcrypt.
- AI: one `AsyncOpenAI` client. `OPENROUTER_API_KEY` takes precedence over `OPENAI_API_KEY`/`OPENAI_BASE_URL`; otherwise it falls back to Ollama at `localhost:11434`.
- Database: Supabase PostgreSQL. 19 tables are required by migration 003.
- Storage: local filesystem in development, private Supabase Storage bucket in production.
- Tests: 398 backend pytest tests (1 skipped); 5 frontend Jest test files.

### Frontend routes (`frontend/src/App.js`)

`/login`, `/forgot-password`, `/reset-password`, `/onboarding`, `/dashboard`, `/upload`, `/documents`, `/documents/:id`, `/tutor`, `/quiz`, `/revision`, `/flashcards`, `/library`, `/library/:qualificationSlug`, `/library/:qualificationSlug/:subjectSlug`, `/library/:qualificationSlug/:subjectSlug/:topicSlug`, `/admin/library-editor`, `/notes`, `/settings`.

There is no route for planner, calendar, concept map, mock exam, practice sets or mock-exam results.

### Backend route groups

- Auth: register, login, logout, me, onboarding, forgot-password, reset-password.
- Documents: upload, list, metadata, file stream (ownership-checked), soft delete.
- AI: summary, tutor (SSE), quiz, flashcards, study plan.
- Quiz results and performance: `POST /quizzes/{id}/results`, `GET /progress/quiz-performance`.
- Question library: `POST/GET /question-library/sets` (create/list only).
- Library: published catalogue reads + admin CRUD + default import.
- Progress: stats, summary, daily goal, sessions, log activity, dashboard.
- Revision: overview, recommendations, generate recommendations, sessions (start/get/answer/complete).
- Notes CRUD.
- Diagnostics (staging only): client IP.

### Database tables (required by migration 003)

`users`, `documents`, `summaries`, `quizzes`, `flashcard_sets`, `study_plans`, `streaks`, `notes`, `question_sets`, `question_set_questions`, `study_sessions`, `quiz_results`, `revision_sessions`, `revision_recommendations`, `library_qualifications`, `library_subjects`, `library_topics`, `library_resources`, `password_reset_tokens`.

There is **no** table for calendar events, plan sessions, concept maps, mock exams, mock answers, OAuth accounts, Drive imports or AI usage.

### Existing migrations

| File | Purpose |
| --- | --- |
| `20261124_001_password_reset_hardening.sql` | reset token hardening, `password_changed_at`, versioned RPC |
| `20261124_002_users_email_unique.sql` | case-insensitive unique email |
| `20261124_003_required_tables.sql` | read-only preflight of 19 tables |
| `20261124_004_create_wave3_tables.sql` | `quiz_results`, `revision_sessions`, `revision_recommendations`, `study_sessions`, `users.daily_study_goal` |
| `20261127_005_rate_limit_buckets.sql` | durable rate-limit counters |

All five are additive and idempotent by design. No migration adds planner, calendar, concept map or mock exam structures.

---

## 3. Feature-by-feature audit

Status values: WORKING / PARTIALLY WORKING / BROKEN / NOT IMPLEMENTED / NEEDS EXTERNAL CONFIGURATION / REQUIRES PRODUCT DECISION.

### 3.1 Study planner and calendar (Part 3)

**Status: NOT IMPLEMENTED (user-facing planner and calendar); PARTIALLY WORKING (one backend endpoint).**

What exists:

- `POST /api/ai/study-plan` (`server.py` ~4788) calls the LLM, parses `{weeks:[{days:[{tasks}]}]}`, stores the result in `study_plans`, and returns it.
- `GET /api/study-plan/current` (~4853) returns the newest plan.
- `apiService.generateStudyPlan` exists in `frontend/src/services/api.js`, but **no component calls it**.
- `dashboardService.getCurrentStudyPlan` exists, but **no component calls it**.
- No planner page, route, navigation item, calendar view, edit action or approval step exists.
- Dashboard "Calendar" card is a 35-day activity heatmap built from logged study minutes (`Dashboard.js` ~318–390). It is not a calendar of planned sessions.

What is missing against the requirement:

1. Automatic calendar events from an approved plan — none.
2. Calendar display with day/week/month views — none.
3. Edit, move, delete, add a session — none.
4. Change the plan midway — none.
5. Re-organise after a missed session — none.
6. Adapt to changed deadlines — none.
7. Preserve completed sessions when rescheduling — none (no session status exists).
8. Prevent duplicate events — none (no event table).
9. Keep plan and calendar in sync — none.
10. Approve changes before applying — none.

Data model: `study_plans.plan_data` is a single opaque JSON blob. There are no per-session rows, no stable session ids, no completion state, and no start/end timestamps. A calendar cannot be built reliably on this blob.

Tests: no planner or calendar tests exist.

Proposed solution:

1. Add `study_plan_sessions` (one row per planned session) with `plan_id`, `user_id`, title, subject, topic, `start_at`, `end_at`, duration, status (`planned|completed|missed|rescheduled`), `completed_at`, `source`, and a dedupe key. This is the single source of truth for both the plan and the calendar.
2. Keep `study_plans.plan_data` for backward compatibility, but generate sessions when a plan is approved.
3. Add endpoints: list/read plan, approve plan, update a session, add/delete a session, reschedule missed sessions, regenerate remaining plan. Every mutation is ownership-filtered.
4. Add a `/planner` page with calendar day/week/month views, a session editor, and an explicit "Review changes → Apply" dialog for AI reschedules.
5. Reschedule algorithm: keep completed sessions untouched, only move `planned|missed` sessions after "today", respect daily study minutes, exam dates and breaks, and never create two sessions with the same `(user_id, start_at, plan_id, topic)`.
6. Optional Google Calendar sync in Phase 3; the in-app calendar is the source of truth.

Acceptance criteria:

- Generate → review → approve creates exactly N session rows and N calendar entries.
- Re-approving the same plan creates no duplicates.
- Editing a session updates one row; deleting removes one row.
- A missed session can be rescheduled; completed sessions keep their timestamps.
- The calendar shows the plan in day, week and month views on desktop and mobile.

Dependencies: AI provider reliability; `study_plans` table; new migration; revision/progress for "previously completed work".

---

### 3.2 Concept maps (Part 4)

**Status: NOT IMPLEMENTED.**

- A repository-wide search for `concept_map`, `conceptMap`, `mind_map`, `mindmap` returns zero matches.
- The Revision page renders `brief.key_concepts` as a definition list. That is a glossary, not a concept map. It has no nodes, edges, layout, zoom or navigation.
- No table, endpoint, generator prompt, renderer or tests exist.

Proposed solution:

1. Add `concept_maps` table: `id`, `user_id`, `document_id`, `version`, `map_data` (nodes/edges/sections), `source_map` (which nodes/claims come from the document), `status`, `created_at`.
2. Generate from the document text with a strict JSON schema: central concept, sections, subtopics, definitions, typed relationships, and `evidence` (quote or section reference) for each node/edge. Mark AI-added explanations separately.
3. Validate and repair: reject empty labels, duplicate nodes, self-loops, dangling edges; cap node count per section; split large maps into sections.
4. Render with zoom, pan, expand/collapse, node selection, and a side panel that links to the relevant document section. Use a stable layout algorithm to avoid overlap.
5. Add "regenerate this section" that only replaces that section and preserves the rest.
6. Add "Start revision" that opens the revision workspace with the document and map context.

Renderer decision is required: add a graph library (for example `@xyflow/react`) or build a custom SVG canvas. The project does not currently use a graph library. Recommendation: `@xyflow/react` for interaction quality; confirm the dependency before Phase 1.

Acceptance criteria:

- A map generated from a document has meaningful parent/child and typed edges; generic "related to" edges are rejected.
- Every node shows whether it is explicit in the document or AI-added.
- 100+ node maps are split into sections and remain readable.
- Zoom, pan, collapse, select and "open source section" work.
- Regenerating one section leaves the others byte-identical.
- Tests cover schema validation, layout stability and source-context hand-off.

---

### 3.3 Revision workspace (Part 5)

**Status: PARTIALLY WORKING.**

What exists:

- `/revision` lists weak topics computed from real quiz results and study sessions.
- Starting a session generates a topic briefing (`brief`) and one adaptive question at a time; answers are graded; the session is saved (`revision_sessions`).
- `StudyWorkspace` shows the source document beside the session (PDF iframe with zoom, or extracted text preview) and records study time.
- "Finish session" and "Revise this topic again" work.

What is missing:

- No "Start revision" action from a document page or concept map. `DocumentView.js` links only to Tutor, Quiz and Flashcards.
- No AI Tutor inside the workspace.
- No summaries, concept maps, flashcards, quizzes, practice questions, mock exams or notes in the workspace.
- No topic-completion view; only weak topics and sessions.
- No single workspace that keeps the selected document across tools.
- The workspace links to a quiz but does not carry a "revision context" object.

Proposed solution:

1. Introduce a `StudyContext` (document id, topic, concept-map id, weak topics) carried in the URL and a small context provider.
2. Make `/documents/:id/revise` (or `/revision?doc=...&topic=...`) the workspace entry point, and add "Start revision" to DocumentView and concept-map nodes.
3. Build a tabbed workspace: Tutor, Summary, Concept map, Flashcards, Quiz, Practice, Mock exam, Notes, Progress. Render a tab only when data or a generator exists.
4. Reuse existing components (`StudyWorkspace`, Quiz, Flashcards) instead of duplicating them. Tools receive the document id and topic through props/context.
5. Show "revised" state per topic from completed revision sessions and quiz performance.

Acceptance criteria:

- Starting revision from a document opens the workspace with that document already loaded.
- Switching tools keeps the same document and topic.
- No empty tab is shown.
- Completing a quiz/revision session updates the topic's revised state.

Dependencies: mock exams, concept maps, practice sets, summaries, flashcard improvements.

---

### 3.4 Question library (Part 6)

**Status: PARTIALLY WORKING; content effectively missing.**

What exists:

- Library reader pages: qualification → subject → topic, with notes, formulae, worked examples, exam tips, common mistakes, static flashcards and static practice questions.
- Admin CRUD for qualifications, subjects, topics and resources, plus a default import.
- Default catalogue contains **one** qualification (Cambridge IGCSE), **one** subject (International Mathematics 0607 Extended) and **one** topic (Quadratic Equations). It is explicitly marked as sample/draft content.
- `question_sets` / `question_set_questions` tables and `POST/GET /api/question-library/sets` exist, but **no frontend page calls them**.
- There is no browse-by-difficulty, filter, custom set builder, completion tracking, incorrect-answer review, or weak-topic view in the Library.
- Practice questions are rendered with the answer and explanation visible immediately (not interactive).

Problems:

- Coverage is far below the requirement (no Physics, Chemistry, Biology, English, History, etc.).
- Subject/topic structure has three levels, not four; no subtopics.
- Questions are embedded in topic resources, not a queryable bank.
- No curriculum/level metadata beyond one qualification.
- No distinction between verified and AI-generated questions.

Proposed solution:

1. Extend the catalogue with `library_topics.parent_slug` (additive) or a `library_subtopics` table; keep ownership in admin-only tables.
2. Seed a structured catalogue: multiple qualifications/levels (for example Cambridge IGCSE, A-Level, IB, AP, SAT) and the listed subjects. Add Mathematics topics in the order given in the brief. Mark every item with `source` and `verification` metadata.
3. Build a question bank table (or reuse `question_sets` plus a `library_questions` table) with `subject`, `topic`, `subtopic`, `difficulty`, `type`, `marks`, `source`, `verified`.
4. Add endpoints: browse/filter questions, generate a custom set from filters, save a named set, list sets, record attempts.
5. Add UI: browse, filters, set builder, set name, saved sets, resume, review incorrect answers, weak topics.
6. Label all AI-generated questions clearly: "AI-generated practice — not an official examination question."

Acceptance criteria:

- At least the required subjects exist as configurable records.
- Mathematics has the listed topic coverage.
- A student can filter by subject/topic/difficulty/type, create a named set, save it, reopen it, answer it and see mistakes.
- Official-exam claims appear only on verified sources.

Dependencies: content authoring/verification decision; admin permissions; quiz grading.

---

### 3.5 Flashcards (Part 7)

**Status: PARTIALLY WORKING.**

What exists:

- `POST /api/ai/flashcards` generates 10–15 cards from one document and stores a `flashcard_sets` row.
- `GET /api/flashcards` lists the user's sets.
- Flashcards page: select set, flip, next/previous, shuffle, source document sidebar.
- Document page can generate a set and link to it.
- Tests: `DocumentView.flashcards.test.js`, `Flashcards.sort.test.js`.

What is missing:

1. No set name before generation; the name is copied from the document.
2. No card count or generation preferences.
3. No review/edit step before saving.
4. No rename, edit card, delete card or delete set endpoints.
5. No organisation (folders/tags) and no study progress per set.
6. No "start from topic" path.

Proposed solution:

1. Extend `flashcard_sets` with `name`, `updated_at`, `card_count`, `source_type`, `topic` (additive columns).
2. Accept `name`, `card_count`, `difficulty`/`focus` in the generation request with validation and sane limits.
3. Add `PUT /flashcards/{id}` (rename), `PUT /flashcards/{id}/cards/{card_id}`, `DELETE` card/set.
4. Add a generation wizard: choose source → name → count/preferences → generate → review/edit → save.
5. Persist per-card review state (`known|needs_review`) for progress.

Acceptance criteria:

- A user must enter a name before generation.
- Generated cards can be edited, deleted and saved.
- Sets can be renamed and reopened.
- Existing generation and review behaviour still passes its tests.

---

### 3.6 Quiz system (Part 8)

**Status: PARTIALLY WORKING.**

What exists:

- `POST /api/ai/quiz` generates 3–8 questions from up to 3 documents (1,200 chars each, 3,200 total), supports `multiple_choice`, `true_false`, `short_answer`, `fill_in_blank`, four difficulty labels (`easy`, `medium`, `hard`, `exam_level`), and sanitises invalid/duplicate questions.
- `POST /api/quizzes/{id}/results` grades and stores an idempotent attempt (`attempt_id`).
- Quiz UI: setup, question navigation, MCQ/true-false buttons, typed input for short answer and fill-in-the-blank, submit, score, explanations, weak topics, retry save.
- Tests: backend quiz grading/idempotency/performance; frontend `Quiz.grading.test.js`, `Quiz.generation.test.js`.

Problems / reliability risks:

- One LLM call, strict JSON, no retry and no second attempt on parse failure. Any malformed response becomes 502.
- The default model is `openrouter/free` when `OPENROUTER_API_KEY` is set. That is not a guaranteed model id, so generation can fail by configuration.
- No client timeout on the AI request; a slow model can hold a worker.
- Context is truncated to 3,200 characters, so questions may miss later material.
- Hard cap of 8 questions, even if the student asks for more.
- No matching questions (required minimum list includes matching "where appropriate").
- Short-answer and fill-in-the-blank are graded by exact/substring match, not AI evaluation. Subjective answers are marked wrong when wording differs.
- No "reopen a previous quiz" list; saved results are summarised only through performance endpoints.

Proposed solution:

1. Add a provider-level retry/repair step: one retry with a stricter prompt, then a deterministic fallback error with actionable text.
2. Add timeouts and bounded retries in the AI client.
3. Raise context intelligently (chunk + select relevant sections for the requested topics) and allow up to a configurable maximum.
4. Add `matching` type with schema, grading and UI.
5. Add AI-assisted evaluation for subjective answers, with a transparent "AI marked this answer" label and the rubric shown. Keep exact-match grading as a fast path.
6. Add "My quizzes" history with reopen and review.

Acceptance criteria:

- Generation succeeds or returns a clear retryable error; a malformed response does not crash the page.
- All four current types plus matching can be generated, answered and graded.
- Typed answers accept reasonable paraphrases for subjective questions and say who graded them.
- Results persist, reopen and roll into topic performance.

---

### 3.7 Mock examinations (Part 9)

**Status: NOT IMPLEMENTED.**

- No code, route, table or component for mock exams.
- Quiz has no timer, sections, marks, flags, autosave, exam instructions or final submission.
- The word "mock" appears nowhere in the frontend or backend.
- No document-level exam list.

Proposed solution:

1. New tables: `mock_exams` (owner, title, duration, total marks, instructions, status, source document/topic), `mock_exam_sections`, `mock_exam_questions` (marks, order), `mock_exam_attempts` (started/expires/submitted, score), `mock_exam_answers` (autosave, flagged).
2. Generation endpoint with exam blueprint: sections, marks, difficulty mix, time budget, instructions. This is separate from the quiz generator.
3. Exam UI: separate layout, countdown, question navigator, flag for review, autosave every change, section instructions, submit confirmation, auto-submit on expiry.
4. Results: total marks, per-section and per-topic marks, grade boundary (configurable), feedback, review of wrong answers.
5. Placement: Tests section, document page, revision workspace, subject/topic pages.
6. Reuse grading primitives but keep the attempt model separate.

Acceptance criteria:

- A mock exam can be generated with sections, marks and a duration.
- Refreshing the page resumes the same attempt from autosaved answers.
- The timer survives navigation and auto-submits at zero.
- Results show marks, per-topic analysis and a review of incorrect answers.
- The exam appears on its document's page and in the revision workspace.

Dependencies: AI provider; new migration; quiz grading; document context.

---

### 3.8 Desmos (Part 10)

**Status: NOT IMPLEMENTED; NEEDS EXTERNAL CONFIGURATION.**

- No Desmos script, component or key.
- No mathematics question renderer beyond KaTeX in summaries/topics.

Proposed solution (after official-terms review):

1. Confirm the current official Desmos embed/API terms and allowed usage.
2. Add a reusable `GraphingCalculator` panel that loads the official embed on demand (not on every question).
3. Show it only for graph-related mathematics questions and revision screens; keep state per question when useful.
4. Responsive panel (drawer on mobile, side panel on desktop) that does not cover the question.
5. Document the external key/domain configuration if the official API requires it.

Acceptance criteria:

- The calculator loads only where relevant, works on desktop and mobile, and does not block answering.
- No Desmos secret is placed in the frontend.

---

### 3.9 AI provider (Part 11)

**Status: PARTIALLY WORKING; REQUIRES PRODUCT DECISION.**

What exists:

- One `AsyncOpenAI` client configured by environment variables.
- Precedence: `OPENROUTER_API_KEY` → OpenRouter base URL, model default `openrouter/free`; else an explicit `OPENAI_BASE_URL`; else Ollama local with `gemma4:12b`.
- All features call `llm_generate` or `llm_stream` directly; there is no provider interface.
- No request timeout, retry, fallback, usage metering, cost cap or per-provider error mapping.
- Secrets are server-side only (good).

Problems:

- A single point of failure; a provider outage breaks every AI feature.
- The default model ids are unsafe defaults and may not exist.
- No structured-output mode (JSON schema), so all JSON parsing is prompt-dependent.
- No token/usage accounting or cost control.
- No documented provider evaluation or commercial terms in the repo.

Proposed solution:

1. Introduce a small provider interface (`generate`, `stream`, `health`) with one adapter per provider. Keep OpenAI-compatible as the default adapter.
2. Move model/timeout/retry/fallback settings into explicit configuration with safe defaults and startup validation.
3. Add structured-output support where the provider offers it, plus a validate-and-repair layer.
4. Add per-user and global usage counters (new `ai_usage` table or in-memory + durable counters), cost estimates and a daily cap.
5. Evaluate at least three production providers on quality, latency, context, structured output, privacy, licensing and cost; present the comparison before switching.

Acceptance criteria:

- Switching providers requires configuration, not code changes in every endpoint.
- Timeouts and bounded retries are enforced.
- Usage and estimated cost are visible to the operator.
- No provider key reaches the browser.

---

### 3.10 Design and UX (Part 12)

**Status: PARTIALLY WORKING.**

- A clear neo-brutalist system exists in `design_guidelines.json`, `App.css`/`index.css` and shared classes (`card`, `btn-primary`, `input-field`, badges, hard shadows).
- Pages use Tailwind responsive grids; `StudyWorkspace` has a mobile toggle.
- Problems: many hardcoded hex colours and one-off styles; inconsistent page shells; dashboard heading contains an emoji (against the design guidelines); no shared calendar, planner or exam components; no visual verification in this audit.
- No screenshot or browser review was done, so visual quality is unverified.

Proposed solution:

1. Extract tokens/components for page shell, section header, card, button, input, badge, empty/loading/error states.
2. Replace hardcoded colours progressively, starting with pages touched in Phase 1.
3. Define the planner, concept-map and exam visual language before building them.
4. Check the key flows at 360 px, 768 px and 1280 px.

Acceptance criteria:

- New screens use only shared tokens/components.
- No regressions in existing screens; keyboard focus states remain visible.

---

### 3.11 Google Sign-In (Part 13)

**Status: NOT IMPLEMENTED; NEEDS EXTERNAL CONFIGURATION.**

- Auth is custom: email + bcrypt + HS256 JWT cookies (`access_token`, `refresh_token`), CSRF/Origin checks, password reset tokens.
- No OAuth routes, state handling, account-linking table or Google client configuration.

Proposed solution:

1. Add `oauth_accounts` (`provider`, `provider_subject`, `user_id`, unique `(provider, provider_subject)`) and optional `users.email_verified`.
2. Server-side OAuth 2.0 authorization-code flow with PKCE, signed short-lived `state`, and a one-time nonce cookie. Callback exchanges the code server-side.
3. Linking rules: if the verified Google email matches an existing account, require an explicit "link this account" confirmation (or sign in and link) rather than silently merging. Never create a duplicate user for the same normalized email.
4. Reuse the existing cookie/JWT session issuance; add provider metadata only.
5. Document Google Cloud setup: OAuth consent screen, client id/secret, authorised redirect URIs, test users, verification requirements.

Acceptance criteria:

- State mismatch or replayed callback is rejected.
- Existing password account is not duplicated.
- Logout clears both the app session and any OAuth transient state.
- Requires a real Google test client before it can be called operational.

---

### 3.12 Google Drive (Part 14)

**Status: NOT IMPLEMENTED; NEEDS EXTERNAL CONFIGURATION.**

Proposed solution:

1. Separate OAuth grant for Drive with least-privilege scope (`drive.file` preferred; `drive.readonly` only if required and explained).
2. Store refresh tokens encrypted at rest, per user, with revocation handling.
3. File picker → list supported types → download server-side → run the existing extractor → create a `documents` row with `source=google_drive` and `external_file_id` to prevent duplicates.
4. Import progress and explicit unsupported-format errors.
5. Reuse ownership checks and storage path rules.

Acceptance criteria:

- Only user-selected files are read.
- Revoked/expired tokens produce a clear reconnect message.
- Re-importing the same Drive file does not create a duplicate document.
- Imported files appear in the normal library and can be deleted normally.

---

### 3.13 Confirm password (Part 15)

**Status: WORKING.**

- `Login.js` has password and confirm-password fields, independent visibility toggles, mismatch validation and submission blocking.
- Test ids exist (`register-password-confirm-input`, `reset-password-confirm-input`).
- Password policy (8–72) and hashing are unchanged.
- Gap: no dedicated frontend test file for the registration form.

Proposed solution: add a focused test; no product change needed.

---

### 3.14 Streaks and progress (Part 16)

**Status: WORKING (implementation and backend tests); minor verification gaps.**

- `study_sessions` stores started/ended timestamps, duration, local date and type.
- `useStudySessionTracker` records only after 5 minutes, pauses after 2 minutes idle, resets the buffer daily, keeps the buffer on failed saves, and does not count simply opening a page.
- Backend rejects sessions shorter than 5 minutes and validates timestamps.
- Streak/daily-goal/weekly summaries are computed and shown on the dashboard.
- Tests: `test_progress_tracking.py`, `test_quiz_progress.py`, `test_revision.py`.
- Not verified: duplicate-session prevention under retries and timezone boundary behaviour across DST. These need explicit tests, not a rebuild.

Proposed solution: add tests for retry duplication and a DST boundary; preserve the current implementation.

---

### 3.15 Data architecture (Part 17)

**Status: WORKING for existing tables; new structures required.**

- Existing tables are verified by migration 003; RLS is applied by `supabase_rls.sql`.
- New features must extend, not duplicate: `study_plans`, `flashcard_sets`, `question_sets`, `library_*`, `documents`.
- No destructive change is needed.
- Migration 006 (login reservations) exists only in the nested release worktree and is **not part of this branch**; do not mix the two lines of work.

Proposed additive migrations (one per feature, applied in order and never destructive):

1. `..._study_plan_sessions.sql` — session rows, indexes, RLS/service_role grants.
2. `..._concept_maps.sql` — maps and versions.
3. `..._mock_exams.sql` — exams, sections, questions, attempts, answers.
4. `..._library_expansion.sql` — subtopic support and question-bank metadata.
5. `..._flashcard_management.sql` — name/update/card state columns.
6. `..._oauth_accounts.sql` — provider links and Drive import references.
7. `..._ai_usage.sql` — usage/cost counters.

Each must be idempotent, have `SECURITY DEFINER` functions with pinned `search_path` where RPCs are used, RLS on with service_role-only access (matching the existing pattern), and tests.

---

### 3.16 Security, privacy, commercial readiness (Part 18)

**Status: WORKING baseline; new work must extend it.**

Already present:

- JWT cookies, bcrypt, CSRF/Origin validation, CORS allow-list.
- Tenant-scoped document/quiz/revision lookups; 404 for another user's id.
- Private Supabase Storage with ownership check; upload type/size limits.
- Durable rate limits; login, registration, AI scopes.
- RLS on 19 tables and least-privilege grants.
- No secrets in the frontend; reset tokens single-use and hashed.

Risks to manage in later phases:

- OAuth tokens and Drive tokens are high-value secrets: encrypt at rest, never log.
- Concept maps and mock exams must filter by `user_id` on every read and write.
- AI-generated content must not quote another user's document. The generator must receive only the current user's text.
- Error messages must not include provider keys or raw provider responses.
- Logging of document contents must stay off.
- External terms (Google, Desmos, AI provider) must be reviewed, not assumed.

---

## 4. Dependencies between features

| Feature | Depends on |
| --- | --- |
| Revision workspace | Concept maps, mock exams, flashcards management, practice sets, document context |
| Calendar/planner | Plan-session data model, progress/streaks |
| Mock exams | Quiz grading primitives, AI provider, document context |
| Concept maps | Document text extraction, AI structured output, a graph renderer |
| Question library | Library data model, admin content, quiz grading |
| Desmos | Mathematics question UI |
| Google Drive | Documents/upload pipeline, OAuth |
| Google Sign-In | Auth/session, `users` linking |
| AI abstraction | Every AI feature; should land early to stabilise failures |

Recommended build order inside the phases: **AI abstraction and reliability → planner/calendar → revision workspace + concept maps → quiz/mock exams → library expansion → integrations → design polish**.

---

## 5. Regression risks

1. **`server.py` is one 6,858-line module.** New features must be added as separate modules or carefully scoped sections; one bad edit affects every endpoint.
2. **The worktree is dirty.** Twenty tracked files are modified and several directories are untracked. Do not run `git add -A`, reset or clean. Preserve the current changes.
3. **Existing response contracts.** Quiz, revision and flashcard pages and tests depend on current shapes. Extend responses; do not rename fields.
4. **Rate limits.** Revision start and every answer call AI and share the 30/5 min and 400/day budget. Mock exams and the revision workspace will make this tight; plan a separate AI scope or higher limit.
5. **Question cap.** `MAX_QUIZ_QUESTIONS = 8` is enforced server-side; mock exams need their own limit and endpoint.
6. **Frontend tests mock `StudyWorkspace`.** Changing its props/shape can break `Quiz.*.test.js`.
7. **Library fallback.** `ALLOW_LOCAL_LIBRARY_FALLBACK` is off by default; the catalogue raises when the DB is not configured. New pages must handle empty/error states.
8. **AI configuration.** The default model is unsafe (`openrouter/free` / local Ollama). Without a real key, every AI flow fails; do not treat that as a product bug in tests.
9. **Migrations 001–005 are not applied by this branch.** New migrations must assume they exist but must fail clearly if they do not.
10. **No browser verification in this audit.** Visual and responsive claims are unverified.

---

## 6. Test coverage today

### Backend

- Command run: `APP_ENV=test JWT_SECRET=... RATE_LIMIT_ENABLED=0 .venv/bin/python -m pytest tests -q --ignore=tests/backend_test.py`
- Result: **398 passed, 1 skipped, 153 warnings in 19.48 s**, exit 0.
- Relevant coverage: auth, password reset/policy, CSRF, tenant isolation, rate limits, storage, AI endpoint contracts (mocked), quiz grading/idempotency/performance, revision, progress/streaks, database security, deployment readiness, migration SQL verification.
- Not run: `tests/backend_test.py` (needs a live server on port 8001 and a seeded admin).

### Frontend

- Five Jest files: Quiz grading, Quiz generation, DocumentView flashcards, Flashcards sorting, SummaryDocument rendering.
- **Not run:** `frontend/node_modules` is absent. Installing the full CRA tree was not done in this audit.
- No tests exist for planner, calendar, concept maps, mock exams, Library practice, revision workspace, Google OAuth, Drive or Desmos.

### External / live

- No Supabase, Render, OpenAI/OpenRouter, Google or Desmos credentials were available.
- No AI call, OAuth flow, Drive import or Desmos embed was exercised.
- No browser or screenshot review was done.

---

## 7. External configuration that will be required

| Area | Required setup | Can I do it? |
| --- | --- | --- |
| AI provider | API key, base URL, model id, quota/billing | No — needs your account/key |
| Google Sign-In | Google Cloud project, OAuth consent screen, client id/secret, redirect URIs, test users, possible verification | No |
| Google Drive | Drive API enablement, OAuth scopes, consent-screen verification for sensitive scopes | No |
| Google Calendar (optional) | Calendar API + OAuth scope | No |
| Desmos | Confirm official embed/API terms and any key/domain allow-list | No — terms review needed |
| Supabase | Apply new additive migrations, confirm RLS/grants | No — you forbade applying migrations |
| Resend | Already configured for password reset | Existing |

---

## 8. What is genuinely working today

1. Registration with confirm-password, login, logout, JWT cookies, CSRF, password reset.
2. Document upload (PDF/DOCX/PPTX/TXT/MD), ownership-checked download, soft delete.
3. AI summary (four types) with KaTeX rendering.
4. AI tutor streaming.
5. Quiz generation (4 types), typed and fill-in-the-blank answers, grading, saved results, weak topics.
6. Flashcards generation, listing, flipping, shuffling, document sidebar.
7. Revision recommendations from real quiz data, topic briefings, adaptive questions, saved sessions.
8. Notes CRUD and floating notes widget.
9. Progress: real study sessions, idle-aware tracking, daily goal, weekly summary, streaks, activity heatmap.
10. Library reader and admin CRUD (small seeded catalogue).
11. Security baseline: RLS, tenant isolation, rate limits, private storage, deployment preflight.
12. Backend test suite green.

---

## 9. Broken or misleading today

1. **Planner is unreachable.** The API can generate a plan, but no screen calls it. A student cannot generate, see or edit a plan.
2. **No calendar of planned study.** The dashboard "calendar" is a heatmap of past minutes.
3. **No concept maps at all.**
4. **"Start Revision" is not on documents or maps.** Revision starts only from weak-topic cards on `/revision`, and it is a Q&A screen, not a workspace.
5. **Library looks like a curriculum but is one sample topic.** Practice questions reveal answers; there is no question bank or set builder.
6. **Mock exams do not exist.** Nothing can be "renamed" into an exam because there is no exam code.
7. **Question sets API is dead code.** No UI.
8. **Flashcard generation has no naming/editing workflow.**
9. **Quiz generation is single-shot and fragile.** A malformed model response is a 502; the default model id is unsafe.
10. **AI has no timeout/retry/fallback.** One provider failure stops every AI feature.

---

## 10. Architectural decisions needed before Phase 1

I recommend one option for each. Please approve or change them.

1. **Calendar source of truth.** In-app calendar with a new `study_plan_sessions` table; Google Calendar sync is an optional later adapter.
   *Recommended: in-app first.*
2. **Plan model.** Per-session rows (not a JSON blob) as the canonical plan; keep `plan_data` for compatibility.
   *Recommended: per-session rows.*
3. **Concept-map renderer.** Add `@xyflow/react` (new dependency) for zoom/pan/collapse and stable layout, or build a custom SVG canvas.
   *Recommended: `@xyflow/react`.*
4. **Mock exams.** Separate tables and endpoints from quizzes; reuse only the grading helper.
   *Recommended: separate model.*
5. **AI abstraction.** Introduce a provider interface and structured-output/repair layer before building more AI features; evaluate providers and present the comparison before switching.
   *Recommended: abstraction first, no switch yet.*
6. **Library content.** Curated static seed for the required subjects/topics plus AI-generated practice clearly labelled, or AI-only generation.
   *Recommended: curated seed + labelled AI practice. Needs a content-verification owner.*
7. **Google account linking.** Require explicit confirmation when a Google email matches an existing password account.
   *Recommended: explicit link confirmation, never silent merge.*
8. **Desmos.** Use the official embed only after confirming current terms; show it only on graph-relevant mathematics screens.
   *Recommended: conditional embed.*

---

## 11. Proposed phase plan

### Phase 0 — this audit

- Done: architecture, feature status, dependencies, risks, data proposals, external setup, tests.
- No code changed.

### Phase 1 — Core repairs and the missing study core

Order:

1. **AI reliability layer** (provider interface, timeouts, bounded retry, JSON repair, safe model defaults). This unblocks quiz/mock/concept generation.
2. **Planner + calendar** (`study_plan_sessions`, approval, day/week/month views, edit/move/delete, missed-session reschedule, duplicate protection).
3. **Revision workspace** (`/documents/:id/revise`, tool tabs, document/topic context, "revised" state).
4. **Concept maps** (generation schema, renderer, source evidence, section regeneration, navigation to source).
5. **Quiz reliability** (retry/repair, matching type, AI-assisted subjective grading, history/reopen).
6. **Mock exams** (separate model/UI/timer/autosave/results/placement).

This is larger than one safe change. I propose three review checkpoints:

- **1A:** AI layer + planner/calendar.
- **1B:** revision workspace + concept maps.
- **1C:** quiz reliability + mock exams.

Each checkpoint ends with a report and a green check before the next starts.

### Phase 2 — Study system expansion

- Library expansion (subjects, topics, subtopics, curricula).
- Question bank + custom practice sets + review.
- Flashcard naming/editing/organisation/progress.
- Typed subjective answers and matching questions (if not finished in 1C).
- Desmos conditional integration.

### Phase 3 — Integrations

- Google Sign-In.
- Google Drive import.
- Optional Google Calendar sync.
- Provider evaluation and, only with approval, a provider switch.

### Phase 4 — Design refinement

- Shared design tokens/components, progressive replacement of hardcoded styles, responsive checks on all key flows.

### Phase 5 — Testing and release readiness

- End-to-end acceptance tests from Part 21, full regression suite, release report, external-verification checklist.

---

## 12. Acceptance tests to add (mapped to Part 21)

| Area | Tests |
| --- | --- |
| Planner | generate, approve, save, create events, edit, reschedule missed, no duplicates |
| Calendar | day/week/month render, move/delete, completed preserved |
| Concept maps | generate from document, meaningful edges, source/AI distinction, zoom/collapse, section regenerate, start revision context |
| Revision | open document → workspace, all available tools, context preserved, revised state |
| Library | browse subjects/topics, filter, generate questions, save/reopen set, review mistakes |
| Flashcards | name before generation, generate/save, rename/edit/delete, reopen |
| Quiz | MCQ, typed, fill-in-blank, matching, submit, results, reopen |
| Mock exam | generate sections/marks, timed attempt, navigate, autosave, refresh-resume, submit, results, document placement |
| Integrations | OAuth state/link/error, Drive import/dedupe/revoke, calendar sync, Desmos load — external verification required |
| Existing | login, register, reset, upload, summary, tutor, flashcards, progress, streaks, security/rate limits |

---

## 13. Verification performed and limits

Performed:

- Read the backend routes, models, AI client, grading, revision, progress, library, flashcards and planner code.
- Read all frontend routes, pages, services, workspace and session tracker.
- Confirmed the absence of concept maps, mock exams, calendar events, Desmos, Google OAuth/Drive and planner UI by repository-wide search.
- Ran the backend suite: 398 passed, 1 skipped.
- Checked git branch, HEAD and worktree state.

Not verified:

- Frontend test suite (dependencies not installed).
- Any live AI generation (no provider key).
- Any Supabase/Render behaviour (no credentials; migrations were not applied).
- Any Google or Desmos flow.
- Browser rendering, responsiveness or accessibility.
- Whether the deployed production environment matches this branch.

---

## 14. Recommendation

**Phase 0 is complete. Phase 1 is safe to begin after you approve the decisions in section 10.**

Start with checkpoint 1A (AI reliability + planner/calendar). It is self-contained, adds no external dependency, fixes the most misleading gap (an unreachable planner), and gives the revision workspace something real to show.

Do not start with the design refresh or the Google integrations: neither unblocks the study core, and both add external configuration risk.
