# Phase 1B report — revision workspace and concept maps

Status: **implemented and locally verified; stopped for review.**
No commit, push, deploy, or external migration was made. The pre-existing dirty
worktree and the nested worktrees are untouched.

## 1. Concept maps

New pure module `backend/concept_maps.py`:

- Validates a generated map before it is stored: unique node ids, no duplicate
  labels, no self-loops, no dangling edges, no generic "related to" edges.
- A node is `source: document` only when it carries a short quoted excerpt;
  otherwise it becomes `source: ai`. The browser therefore never presents an
  AI-added explanation as document text.
- Drops sections with no usable nodes and reports the drop as a warning.
- Caps maps at 12 sections, 30 nodes and 60 edges per section.
- `replace_section` swaps exactly one section and copies the others unchanged.

New table `concept_maps` (migration `20261213_007_concept_maps.sql`): owner,
optional document link, title, topic, version, status, validated `map_data`
JSONB, timestamps; JSON-object check; two indexes; RLS on with no policy and
service-role-only grants. Additive, idempotent and reversible.

Backend endpoints:

- `POST /api/ai/concept-map` — generate from one owned document (rate limited).
- `GET /api/concept-maps` — list summaries (no graph payload).
- `GET /api/concept-maps/{id}` — full map plus node/edge counts.
- `POST /api/concept-maps/{id}/sections/{key}/regenerate` — replace one section
  and bump the version.
- `DELETE /api/concept-maps/{id}` — owner-checked delete.
- Every read and write filters by `user_id`; another user's map is a 404.
- Missing table returns 503 with the migration filename instead of a 500.

Frontend:

- `/concept-maps` — generate form (document + optional topic) and map list.
- `/concept-maps/{id}` — custom SVG canvas with pan, zoom, branch collapse,
  typed edge labels, node selection, source badge and evidence quote.
- `frontend/src/lib/conceptMap.js` — deterministic layered layout, collapse and
  label wrapping, unit tested without React.
- Navbar item `Concept maps` with the `Network` icon.
- A custom SVG renderer was chosen instead of adding `@xyflow/react`: it avoids
  a new dependency, keeps the bundle small and the layout is unit tested. The
  trade-off is a simpler interaction model (no minimap or node dragging).

## 2. Revision workspace

- New `/documents/{id}/revise` page (`RevisionWorkspace.js`) that keeps one
  document visible in `StudyWorkspace` while switching tabs: Summary, Concept
  map, Flashcards, Quiz, AI Tutor, Revision.
- Quiz, tutor and revision links carry the document id; the revision tab also
  carries the topic.
- `/revision?doc=...&topic=...` now starts a revision session once, with the
  document attached. A refresh does not start a second session.
- `DocumentView` has a new "Start revision →" entry that opens the workspace.
- `StudyWorkspace` now fetches the stored file for a text document when the
  metadata response has no extracted text, so the source panel shows real text
  instead of a generic placeholder.

## 3. Database and security docs

- `backend/supabase_rls.sql` — 21 tables (7 backend-only), including
  `concept_maps`, in the required, policy-detection and verification lists.
- `backend/tests/test_database_security.py` — 21-table/7-backend-only expectations.
- `backend/tests/verify_wave2_sql.sh` — fixture, table list, RLS count 21 and
  backend-only policy check updated. `bash -n` passes; it needs a disposable
  PostgreSQL and was not executed here.
- `backend/tests/deployment_preflight.sh` — 22-table probe list.
- `DEPLOYMENT_CHECKLIST.md` — new step S5d for migration 007 before RLS; probe
  and RLS counts updated to 22/21.
- `README.md` — planner/concept-map endpoints, migration order and a short
  concept-map/workspace section.

## 4. Verification

| Check | Result |
|---|---|
| New backend tests: `test_concept_maps.py` (13) and `test_concept_maps_sql.py` (3, real PostgreSQL via `pgserver`) | **16 passed** |
| Full backend suite (excluding `backend_test.py`) | **441 passed**, 3 skipped, 0 failed |
| RLS/security + deployment-readiness tests | passed in the full run |
| Frontend suite (`craco test`) | **59 passed**, 7 suites |
| Frontend production build (`craco build`) | **compiled successfully** |
| `bash -n backend/tests/verify_wave2_sql.sh` | syntax OK |
| Live UI: map list, map view, node evidence, section regeneration, workspace tabs | verified (details below) |

Live check setup: in-memory backend on port 8001, development admin, a temporary
`setupProxy.js` (deleted after the check), and a local OpenAI-compatible fake
provider on port 8010 so the real provider path (generate → validate → store)
could run without a paid key. With that setup:

- Uploaded a text document and generated a map through the real endpoint; the
  response contained 1 section, 4 nodes, 3 typed edges, 2 document nodes and 2
  AI nodes.
- `/concept-maps/{id}` rendered the graph, labels, typed edges and source
  badges; selecting a document-backed node showed its evidence quote, and
  selecting an AI node showed the "AI explanation" note.
- "Regenerate this section" replaced the section through the API; the page
  moved from version 1 to version 2 and showed the success message.
- `/documents/{id}/revise` showed the document text, all six tabs, and the
  existing map under the Concept map tab; the tab survives in the URL.

Screenshots: `verification/concept-maps-list.png`,
`verification/concept-map-live.png`, `verification/revision-workspace.png`.

## 5. Remaining problems and external actions

1. **Apply migration 007 before `supabase_rls.sql`.** Run S5d in
   `DEPLOYMENT_CHECKLIST.md`, then S6 (schema-cache reload) and S7 (RLS).
2. **AI generation is unverified with a real model.** All live AI calls used the
   local fake provider. Quality of real maps, latency and repair behaviour need a
   live key and a supported `AI_MODEL`.
3. **Real database path is unverified.** The endpoint logic ran against an
   in-memory store; migration 007 ran on a temporary PostgreSQL 16 instance, not
   the Supabase project.
4. **Regenerating with several sections was only unit tested.** The live map had
   one section, so "other sections stay byte-identical" is proven by tests, not
   by the browser.
5. **Long documents are truncated** to the first 6,000 characters for mapping.
   Chunked selection is future work.
6. **Usage counters remain per process**, as in Phase 1A.
7. **No commit.** All Phase 1B files are uncommitted in the root repo.
