# Phase 1A report — AI reliability layer and planner/calendar

Status: **implemented and locally verified; stopped for review.**
No commit, push, deploy, or external migration was made. The pre-existing dirty
worktree and the nested worktrees were left untouched.

## 1. AI reliability layer

New `backend/ai_provider.py`:

- Provider profiles in precedence order: OpenRouter → custom OpenAI-compatible
  base URL → OpenAI → Ollama. `OPENAI_API_KEY` without a base URL now correctly
  uses `https://api.openai.com/v1`.
- Per-request timeout (`AI_REQUEST_TIMEOUT_SECONDS`, default 60, clamped 5–300)
  and bounded retries (`AI_MAX_RETRIES`, default 2, clamped 0–5) for timeouts,
  429 and 5xx, with exponential backoff (`AI_RETRY_BACKOFF_SECONDS`).
- Optional fallback: a second model on the same account (`AI_FALLBACK_MODEL`) or
  a separate provider (`AI_FALLBACK_BASE_URL` + `AI_FALLBACK_API_KEY`).
- JSON path: generate → strip code fences → parse → validate → one repair
  attempt → typed error. No raw provider payloads or keys are logged.
- Process-local usage counters (requests, failures, retries, fallbacks) for
  diagnostics; they reset on restart and are not shared between instances.
- `server.py` keeps `openai_client` and `llm_generate` / `llm_stream`; all AI
  endpoints now call the provider. Existing monkeypatch-based tests still pass.

`/api/ai/study-plan` now returns the old top-level plan fields **and** a nested
`plan` object plus `warnings`, so existing clients keep working.

Settings are documented in `README.md` (`AI_MODEL`, timeout, retries, backoff,
fallback). The root repo has no `backend/.env.example`, so no env file was added.

## 2. Planner and calendar

New table `study_plan_sessions` (migration 006): per-session rows with owner,
plan link, stable `dedupe_key`, UTC start/end, duration, status, source, notes,
timestamps. Constraints reject zero/negative durations, bad status, and
`end_at <= start_at`; RLS is enabled with no client policy (service_role only).
Unique `(user_id, dedupe_key)` makes approval idempotent.

Backend (`backend/planner.py` + `server.py`):

- `POST /api/ai/study-plan` validates and stores a draft with normalized days,
  dates, durations and warnings; nothing is added to the calendar.
- `POST /api/planner/plans/{id}/approve` creates sessions only on explicit
  approval, skips duplicates, and is safe to call again.
- `GET /api/planner/plan` returns the latest plan, its sessions, and calendar
  counts (manual sessions included).
- `GET /api/planner/calendar?start=&end=` returns only the user's sessions in
  the window.
- `POST /api/planner/sessions`, `PUT`/`DELETE /api/planner/sessions/{id}`,
  `POST .../complete`: owner-checked create/edit/delete/complete, overlap
  conflicts return 409, completed sessions cannot move, stale edits are refused.
- `POST /api/planner/reschedule/preview` and `/apply`: preview then apply,
  completed sessions never move, optimistic `updated_at` check per change.
- Missing table returns 503 with a migration hint instead of a 500.

Frontend:

- New `/planner` route and Navbar item (`CalendarDays`).
- Custom day/week/month views, no external calendar library; local date helpers
  in `frontend/src/lib/planner.js`.
- Draft generation → review → approve; add/edit/delete/complete sessions;
  reschedule preview → apply; month/week navigation.

## 3. Database and security docs

- `backend/migrations/20261212_006_study_plan_sessions.sql` — table, indexes,
  RLS, grants, post-check, `notify pgrst`.
- `backend/supabase_rls.sql` — now 20 tables (6 backend-only), including
  `study_plan_sessions` in the required, policy-detection and verification lists.
- `backend/tests/test_database_security.py` — 20-table/6-backend-only expectations.
- `backend/tests/verify_wave2_sql.sh` — fixture, table list, counts (20), and
  backend-only policy check updated.
- `backend/tests/deployment_preflight.sh` — 21-table probe list (includes the
  new table and `rate_limit_buckets`).
- `DEPLOYMENT_CHECKLIST.md` — new step S5c for migration 006 **before** RLS;
  probes and RLS notice updated to 21/20 tables.

## 4. Verification

Run in this workspace:

| Check | Result |
|---|---|
| New backend tests: `test_ai_provider.py`, `test_planner.py`, `test_planner_sql.py` | **35 passed** (includes 5 real PostgreSQL tests via `pgserver`) |
| Full backend suite (excluding `backend_test.py`) | **434 passed**, 0 failed |
| RLS/security + deployment-readiness tests | **23 passed** |
| Frontend suite (`craco test`) | **52 passed**, 6 suites |
| Frontend production build (`craco build`) | **compiled successfully** |
| `bash -n backend/tests/verify_wave2_sql.sh` | syntax OK |
| Live UI, in-memory backend | `/planner` renders; add session; mark complete; counters move planned 1 → completed 1; month grid shows the session; all planner API calls 200 |

The live UI check used the local in-memory store and a development admin
account. It did **not** exercise AI plan generation (no live AI key or Ollama
here), a real Supabase database, Google/Desmos, or the real migration.

`verify_wave2_sql.sh` was not executed (it needs a disposable PostgreSQL and
`psql`); only its syntax was checked. Migration 006 was exercised by the pytest
SQL tests on a temporary PostgreSQL 16 instance.

## 5. Remaining problems and external actions

1. **Apply migration 006 before `supabase_rls.sql`.** The RLS file now expects
   `study_plan_sessions`; running it earlier fails with a clear message. Follow
   `DEPLOYMENT_CHECKLIST.md` S5c → S5b/S6 → S7.
2. **AI generation is unverified end to end.** Set a live key or run Ollama, then
   generate a plan, approve it, and complete a session against Supabase.
3. **Real database path is unverified.** All planner behavior was tested against
   a fake DB and real PostgreSQL DDL, not the live project.
4. **Usage counters are per process.** With multiple Render instances the numbers
   are not global; this is diagnostic only.
5. **Default model warning.** If `OPENROUTER_API_KEY` is used without `AI_MODEL`,
   the old `openrouter/free` model is still selected and the server logs a
   warning. Set `AI_MODEL` to a supported model before release.
6. **No commit.** All Phase 1A files are uncommitted in the root repo; nested
   worktrees are unchanged.
