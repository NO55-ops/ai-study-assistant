# Historical deployment checklist — multi-tenant hardening, Wave 1–3

**This is a historical planning document, not the current deployment status.**
The production Supabase migration chain and RLS setup have since been applied and
verified. Do NOT execute the SQL steps in this document against production again.
For the live state and remaining release blockers, use
[PRODUCTION_DEPLOYMENT_RUNBOOK.md](PRODUCTION_DEPLOYMENT_RUNBOOK.md), which is the
authoritative current record.

The remaining deployment work is focused on Render configuration verification,
trusted-proxy measurement, live storage/application checks, and release/rollback
readiness. The detailed sequence below is retained as historical implementation
documentation; its old status statements and manual SQL instructions are superseded.

It covers the backend hardening (Wave 1), the database security work (Wave 2) and the
deployment preparation for both (Wave 3):

- RLS and least-privilege grants on all application tables (24 total after the full chain);
- a versioned `reset_user_password` RPC, single-use reset tokens and
  `users.password_changed_at` session invalidation;
- a case-insensitive unique index on `users.email`, with duplicate registration
  answered as **HTTP 409**;
- fail-closed `JWT_SECRET` validation and admin seeding;
- CSRF/Origin validation for the cross-site Vercel → Render cookie;
- read-only preflight checks that verify the database before and after the deploy.

---

## 0. What is new in this branch

| Change | Where it matters | Deployment impact |
| --- | --- | --- |
| `backend/supabase_rls.sql` | Supabase | RLS on 23 tables, own-row policies for user data, backend-only tables have no client policies, `anon`/`authenticated` grants revoked |
| `backend/migrations/20261124_001_password_reset_hardening.sql` | Supabase | `used_at`, `created_at`, `password_changed_at`, versioned RPC; **revokes anon EXECUTE** |
| `backend/migrations/20261124_002_users_email_unique.sql` | Supabase | Unique index on `lower(btrim(email))`; aborts on duplicates |
| `backend/migrations/20261124_003_required_tables.sql` | Supabase | Read-only preflight: 19 tables, columns, index, roles, RPC privileges |
| `backend/migrations/20261124_004_create_wave3_tables.sql` | Supabase | Creates `quiz_results`, `revision_sessions`, `revision_recommendations`, `study_sessions` |
| `backend/server.py` | Render | JWT/startup fail-closed, CSRF middleware, upload limits, reset hardening, **409 on duplicate email**, quiz/revision endpoints |
| `backend/create_admin.py` | operator shell | Create-only production admin bootstrap |
| `frontend/` | Vercel | Quiz grading, dashboard accuracy, revision page, forgot/reset password |
| `backend/tests/deployment_preflight.sh` | operator shell | Read-only, zero-row verification of a deployed environment |

---

## 1. Preconditions and facts to confirm before changing anything

### 1a. Corrected order: the Render key changes **before** migration 001

Migration 001 revokes `EXECUTE` on `reset_user_password` from `PUBLIC`, `anon` and
`authenticated`, and grants it to `service_role` only. The backend calls that RPC with
`SUPABASE_KEY`. If Render is still on the anon key when 001 runs, password reset starts
failing immediately (`permission denied for function`), and the section 1 RLS file would
break every query the same way.

So the order is fixed:

1. switch the backend's `SUPABASE_KEY` to the **service_role** key in Render (step S2);
2. only then apply migrations 001 and 002, and later the RLS file.

Switching first is safe: `service_role` has `BYPASSRLS` and full table privileges, so it
behaves at least as well as the anon key before RLS exists. The key is server-side only;
it is never in the repository or the frontend bundle.

### 1b. PostgreSQL compatibility with Supabase

| Item | Position |
| --- | --- |
| Versions in use | Supabase runs PostgreSQL **15** or **17** (17 is the default for new projects; 14 support ended 1 July 2026 and those projects are auto-upgraded) |
| Target of this branch | 15–18; 15 and 17 are the realistic targets |
| Validated here | PostgreSQL **16.2** disposable cluster (`backend/tests/verify_wave2_sql.sh`, `verify_wave3_sql.sh`) |
| Not validated here | An actual Supabase 15/17 instance — migration 003 prints `server_version` so the operator records the real value |

The SQL avoids version-sensitive syntax on purpose:

- no `create policy if not exists` (a **syntax error** on 15–18); policies are
  `drop policy if exists` + `create policy` inside a `DO` block;
- `add column if not exists` (9.6+), `create index if not exists` (9.5+), functional
  unique index (9.0+), `to_regclass`/`to_regprocedure` (9.4+), `pg_proc.proconfig`
  (9.5+), `create or replace function ... security definer set search_path`, `DO`
  blocks and PL/pgSQL exception handling — all present in 15–18 and unchanged since;
- nothing relies on extensions, so the PG 17 removals (`pgjwt`, `plv8`, `plcoffee`,
  `plls`, `timescaledb`) do not apply.

If the project is upgraded 15 → 17 later, none of these files need to change. Record
`select version();` in step S0 so a future difference is visible.

### 1c. Production JWT and startup behaviour (no code change needed, verify it)

`validate_security_config()` runs on startup and `get_jwt_secret()` re-checks on token
operations, so a bad secret fails closed:

| `APP_ENV` | `JWT_SECRET` | Startup result |
| --- | --- | --- |
| unset / `production` / anything unknown | missing | **RuntimeError**, process exits, Render keeps the previous release |
| production | `dev-secret-key` | **RuntimeError** (“development default”) |
| production | shorter than 32 characters | **RuntimeError** (“at least 32 characters”) |
| production | ≥32 characters, not the default | starts |
| `development` / `test` / `local` | missing | falls back to `dev-secret-key` (local only) |

Covered by `backend/tests/test_security_config.py`. Two consequences for deployment:

- do **not** edit `JWT_SECRET` during this deploy — it is unchanged and rotating it signs
  every user out;
- a failed startup is a **safe** failure: Render reports a failed deploy, the previous
  instance keeps serving. Read the log line and fix the variable; do not shorten or
  remove the requirement.

`APP_ENV` unset means production after Wave 1. Do not set it to `development` on Render.

### 1d. Admin seeding

| `APP_ENV` | `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Startup |
| --- | --- | --- |
| production (or unset) | both set, password ≥16 chars | creates the admin **only if the email is absent**; never rewrites a password |
| production (or unset) | one or both missing | creates nothing, logs a warning; there is no default login |
| production (or unset) | both set, password <16 chars | refuses and logs an error |
| development/test/local | either | seeds `admin@studyai.com` / `admin123` and writes `backend/memory/test_credentials.md` (gitignored) |

Prefer `backend/create_admin.py` (section 5) and leave `ADMIN_*` unset on Render.

---

## 2. The SQL files, in execution order

All migration files and `supabase_rls.sql` run in the **Supabase SQL editor** (Dashboard → SQL Editor) or with `psql`.
Each is a single transaction: a failed precondition or post-check rolls the whole file
back, so a rejected run changes nothing. All are idempotent and safe to re-run.

| # | File | Writes? | What it does | Reversible? |
| --- | --- | --- | --- | --- |
| S0b | `20261217_000_hosted_baseline.sql` | additive DDL | verifies the 13 hosted legacy tables and their key/owner columns (aborts if any is missing, never creates or alters a legacy table); creates the 10 missing repository-owned tables with key columns mirroring the real TEXT/UUID type of `users.id` and `documents.id`; changes no existing table or row | yes — only tables it created can be dropped |
| S1 | `20261124_004_create_wave3_tables.sql` | additive DDL | creates the four Wave 3 tables if missing (TEXT/UUID-compatible) + `users.daily_study_goal` | yes — drop them only if you accept losing quiz/revision/study history |
| S3 | `20261124_001_password_reset_hardening.sql` | additive DDL + function | `used_at`, `created_at`, `password_changed_at`; versioned RPC; revokes anon EXECUTE, grants service_role | yes — but dropping the columns loses reset-token history and session stamps |
| S4 | `20261124_002_users_email_unique.sql` | one unique index | `users_email_normalized_key` on `lower(btrim(email))`; aborts on duplicate emails | yes — `drop index`; resolving duplicates is manual and not reversible |
| S5 | `20261124_003_required_tables.sql` | **nothing** (read-only) | proves 19/19 tables, required columns, unique index, roles, RPC privileges | not applicable — it changes nothing |
| S5b | `20261127_005_rate_limit_buckets.sql` | additive DDL + 2 functions | durable rate-limit counters for login/registration/AI; `consume_rate_limit` executable by `service_role` only | yes — drop the table and both functions |
| S5c | `20261212_006_study_plan_sessions.sql` | additive DDL | creates `study_plan_sessions`; RLS on, `service_role` only | yes — drop the table (loses planner sessions) |
| S5d | `20261213_007_concept_maps.sql` | additive DDL | creates `concept_maps`; FKs to `users` (cascade) and `documents` (set null); preflights table, columns and UUID types | yes — drop the table (loses maps); see the detached-map note below |
| S5e | `20261214_008_revision_session_dedupe.sql` | one partial unique index | closes duplicate active revision sessions; index on user, document and topic | yes — drop the index |
| S5f | `20261215_009_revision_topic_identity.sql` | function + replaces index | canonical topic identity shared with the backend; normalises legacy `topic_key` and closes remaining duplicates; works with or without 008 applied | yes — drop the index and function; the 008 index can be recreated by re-running 008 |
| S5g | `20261216_010_mock_exams_and_flashcards.sql` | tables + columns + indexes | creates backend-only `mock_exams` and `mock_exam_attempts`; adds `flashcard_sets.name` and `study_progress` | yes — drop the two new tables; flashcard columns are additive and can stay |
| S6 | `supabase_rls.sql` | RLS + policies + revokes | 23 tables verified by the script (plus `rate_limit_buckets`, locked down by 005 = 24 total), own-row user policies, no direct-client access | yes — but disabling RLS re-exposes all user data; see section 8 |
| S7 | *(no SQL file)* `notify pgrst, 'reload schema';` | cache reload only | refreshes PostgREST after the migration chain and RLS; table probes return 200 `[]` and `consume_rate_limit` answers 400 rather than 404 | n/a (cache reload only) |

### Hosted schema and RLS reconciliation (TEXT identifiers)

The hosted Supabase project reported PostgreSQL 17, 13 public tables, TEXT `users.id` and
`documents.id`, RLS enabled on all 13 tables with **no policies**, no `mock_exams` or
`mock_exam_attempts`, `flashcard_sets` without `name`/`study_progress`, and no migration
history. The empty history does not mean an empty database, so `20261217_000_hosted_baseline.sql`
creates only missing tables and never alters, drops or rewrites existing tables or rows.
Every new user/document key column mirrors the real type of `users.id`/`documents.id`;
new primary keys are TEXT with a UUID text default, so existing non-UUID hosted ids stay
valid. Migrations 004, 006, 007, 008, 009 and 010 were updated for the same reason;
revision-session uniqueness compares `document_id::text` instead of casting to UUID.

The missing RLS policies happened because `backend/supabase_rls.sql` had never been applied.
It now compares `auth.uid()::text` with `<owner>::text`, which works for both hosted TEXT
columns and older UUID columns, and creates all own-row policies plus the backend-only
revokes without changing existing data. Run it after the migration chain (step S6).

Why the thirteen legacy hosted tables get no creation DDL: `users`, `documents`,
`summaries`, `quizzes`, `flashcard_sets`, `study_plans`, `streaks`, `notes`,
`library_qualifications`, `library_subjects`, `library_topics`, `library_resources`
and `password_reset_tokens` already exist in the live project and their authoritative
definitions are **not** in this repository. Inventing DDL for them would either be a
silent no-op or create a wrongly shaped table. The hosted baseline
(`20261217_000_hosted_baseline.sql`) therefore only *verifies* those 13 tables and
their required key/owner columns; if one is missing it aborts before changing anything
and tells the operator to restore the live schema (`pg_dump --schema-only`, or Supabase
Dashboard → Database → Backups). It never creates or alters a legacy table. It creates
only the 10 tables absent from the hosted 13-table starting point: `question_sets`,
`question_set_questions`, `study_sessions`, `quiz_results`, `revision_sessions`,
`revision_recommendations`, `study_plan_sessions`, `concept_maps`, `mock_exams` and
`mock_exam_attempts`, all with repository-defined shapes.

**Exact table count:** after the baseline there are **23 tables** (13 legacy + 10
created). Migration 005 adds the 24th table, `rate_limit_buckets`, and applies RLS,
revokes and `service_role`-only grants to it itself. After the full chain there are
**24 tables**: 14 user-owned tables with own-row policies, 9 backend-only tables plus
`rate_limit_buckets` with RLS and no policies. The RLS script covers the 23 tables
except `rate_limit_buckets` (which 005 locks down); no table is left uncovered.
A brand-new environment is restored from the live project before this chain runs.

`create policy if not exists` is not valid PostgreSQL and appears nowhere any more; the
older `backend/supabase_study_tracking.sql` is kept for its table DDL only (now also in
004) and its policies are superseded by `supabase_rls.sql`. It is **not** part of the
ordered production procedure: the baseline and migration 004 already create
`study_sessions` with the TEXT/UUID-compatible shape.

### Concept-map source-document status

Concept maps are returned with `document_status` (`linked`, `deleted`, `detached`
when `document_id` is null, or `missing`) and `evidence_verified`. Only a `linked`
document makes quotations verified evidence. When a document is soft-deleted, the
map stays readable, but old quotations are marked unverified in the API, the map
page and the list page, and regeneration is refused. A hard delete sets
`document_id` to null; the same unverified rules apply. There is no restore
endpoint today. If an operator sets a document's `is_deleted` back to `false`, the
unchanged document row becomes `linked` again and the stored quotations are shown
as verified again. No map or evidence is deleted automatically.

---

## 3. Deployment runbook

Execute top to bottom. Do not skip a checkpoint: each one is the rollback decision point
for the step above it. **No step below has been executed.**

| Step | Service / dashboard | Action | Checkpoint | If the checkpoint fails | Reversible? |
| --- | --- | --- | --- | --- | --- |
| **S0** | Supabase → SQL Editor | `select version();` and note it (expect 15.x or 17.x) | 15 or 17 | stop; this branch targets 15–18 | n/a (read-only) |
| **S0b** | Supabase → SQL Editor | paste and run `migrations/20261217_000_hosted_baseline.sql` | completes; notice reports the 13 hosted legacy tables verified and preserved, the real `users.id` and `documents.id` types (TEXT on the hosted project), and all 23 tables present | file rolled back by itself; if a legacy table is named as missing, restore it from the live project backup, never invent it; then re-run | yes (only newly created non-legacy tables) |
| **S1** | Supabase → SQL Editor | paste and run `migrations/20261124_004_create_wave3_tables.sql` | completes; four tables exist with key types matching `users.id`/`documents.id` | file rolled back by itself; read the error, fix, re-run | yes (additive DDL) |
| **S2** | **Render** → Environment | switch the backend's `SUPABASE_KEY` to the **service_role** key, save (service restarts) | service boots; log has no `Supabase client unavailable`; sign-in and password reset still work on the old code | put the previous value back (it is in Render's env history); do not continue to S3 | yes |
| **S3** | Supabase → SQL Editor | run `migrations/20261124_001_password_reset_hardening.sql` | completes; `password_changed_at` and `used_at` exist | rolled back by itself; nothing changed | yes, but loses reset-token data |
| **S4** | Supabase → SQL Editor | run `migrations/20261124_002_users_email_unique.sql` | completes; index is unique | it aborts and prints duplicate **counts** (never addresses) if data collides; nothing changed | index: yes; de-duplication: manual |
| **S5** | Supabase → SQL Editor | run `migrations/20261124_003_required_tables.sql` | `NOTICE: Preflight passed: 19/19 …` | it lists exactly what is missing; fix before S6 | n/a (changes nothing) |
| **S5b** | Supabase → SQL Editor | run `migrations/20261127_005_rate_limit_buckets.sql` | completes; `consume_rate_limit` answers 400 (invalid input) through PostgREST, not 404 | 404 means PostgREST has not reloaded or the file did not run; `notify pgrst, 'reload schema';` then retry | yes (drop table + functions) |
| **S5c** | Supabase → SQL Editor | run `migrations/20261212_006_study_plan_sessions.sql` | completes; `study_plan_sessions` exists, RLS is on, `anon` cannot select | the file rolls back by itself; check the error before re-running | yes (drop the table) |
| **S5d** | Supabase → SQL Editor | run `migrations/20261213_007_concept_maps.sql` | completes; `concept_maps` exists with user/document foreign keys, RLS is on, `anon`/`authenticated` cannot select | the file rolls back by itself; it names orphan rows or a missing table, fix before re-running | yes (drop the table) |
| **S5e** | Supabase → SQL Editor | run `migrations/20261214_008_revision_session_dedupe.sql` | completes; `revision_sessions_active_unique_idx` is a unique partial index | the file rolls back by itself; check that `revision_sessions` exists | yes (drop the index) |
| **S5f** | Supabase → SQL Editor | run `migrations/20261215_009_revision_topic_identity.sql` | completes; `revision_topic_identity` exists and the unique index uses it; duplicate active identities are closed | the file rolls back by itself; it names missing columns or bad types | yes (drop index + function) |
| **S5g** | Supabase → SQL Editor | run `migrations/20261216_010_mock_exams_and_flashcards.sql` | completes; `mock_exams` and `mock_exam_attempts` exist with RLS on, and `flashcard_sets` has `name` and `study_progress` | the file rolls back by itself; check the missing table/column it names | yes (drop the two mock-exam tables; flashcard changes are additive) |
| **S6** | Supabase → SQL Editor | run `supabase_rls.sql` (whole file) | the file self-verifies all 23 tables before committing; `rate_limit_buckets` was already verified by 005, so all 24 tables are covered | it aborts on an unexpected policy, missing table, service_role gap or remaining direct-client privilege and changes nothing | yes, but read section 8 first |
| **S7** | Supabase → API (PostgREST) | `notify pgrst, 'reload schema';` (SQL editor) then re-run the table probes in `deployment_preflight.sh` | probes return 200 `[]` for all 24 tables, and the `consume_rate_limit` probe answers 400 (the function exists) rather than 404 | wait ~10 s and re-run, or check the key | yes (cache reload only) |
| **S8** | Render → Environment | set `APP_ENV=production` and `STORAGE_BACKEND=supabase` (startup now refuses to run outside development with it unset or unknown); confirm `CORS_ORIGINS`, `COOKIE_SECURE=1`, `FRONTEND_URL`, and that `JWT_SECRET` is unchanged; remove `ADMIN_*` | service restarts and stays healthy | Render keeps the previous release if startup raises (JWT); fix the variable | yes |
| **S9** | Render → Deploys | deploy the updated `backend/` (previous release stays available) | `/api/auth/me` → 401; CORS preflight echoes Vercel; log has no secret or memory-store warning | redeploy the previous Render release | yes |
| **S10** | operator shell | `backend/tests/deployment_preflight.sh` (section 6) | `# PREFLIGHT PASSED` | do not deploy the frontend; read the failing check | n/a (read-only) |
| **S11** | operator shell | create the admin once with `backend/create_admin.py` (section 5) if the account does not exist | dry run says the account exists, or `--apply` creates it | exit 3 means it exists (correct); exit 4 means a DB problem | no (create-only); deleting it is deliberate |
| **S12** | **Vercel** → Deployments | deploy `frontend/` with `REACT_APP_BACKEND_URL` set (build-time) | frontend loads; console has no CORS errors | promote the previous Vercel deployment | yes |
| **S13** | browser | run the cookie/CSRF matrix (section 7) and the user flows (section 7c) | all cells pass | fix forward or roll back per section 8 | n/a (test data only) |

Steps S1–S2 are the correction in this wave: the key switch comes **before** migration 001
(S3), because 001 revokes `anon` EXECUTE on `reset_user_password`. Migration 004 (S1) only
adds tables and changes no privilege, so it is safe on either side of the switch.

**Never swap S9 and S12.** The new quiz page posts to `/api/quizzes/{id}/results`, which
404s on the old backend; a frontend-first deploy silently marks those results
`saved: false`.

### Render environment variables

Values are **not** in this repository. Confirm names and presence only.

| Variable | Required | Notes |
| --- | --- | --- |
| `APP_ENV` | yes | `production`; an unset value is treated as production (safe, but be explicit) |
| `SUPABASE_URL` | yes | project URL |
| `SUPABASE_KEY` | yes | **service_role key** (step S2). An anon key fails with `42501` after S6, and with `permission denied` on the reset RPC after S3. It also executes the rate-limit RPC from migration 005 |
| `STORAGE_BACKEND` | yes — startup fails outside development if unset or unknown | `supabase` in production (see section 10b). The bucket is re-read after creation and must exist and be private, otherwise uploads are refused (503). `local` keeps the ephemeral Render disk and loses files on redeploy |
| `SUPABASE_STORAGE_BUCKET` | no | defaults to `documents`; created private on first upload, then verified |
| `RATE_LIMIT_FAIL_OPEN` | no | leave unset. Default `0` fails closed (503) when the counter store is unreachable |
| `RATE_LIMIT_PRUNE_INTERVAL_SECONDS` | no | seconds between counter cleanups; default `21600` (6 h), minimum `60`. See section 10a |
| `TRUSTED_PROXY_CIDRS` | yes for production | comma-separated IPs/CIDRs of the proxies in front of the backend. **Empty means no forwarding header is read** and every client behind the proxy shares one identity. See section 10c |
| `TRUSTED_PROXY_HEADERS` | no | ordered headers consulted after the peer passes the check; default `cf-connecting-ip,true-client-ip,x-forwarded-for`. See section 10c |
| `CLIENT_IP_DIAGNOSTIC` | no — staging only | with `APP_ENV=staging` and `CLIENT_IP_DIAGNOSTIC_TOKEN`, registers the temporary `/api/diagnostics/client-ip` verification route. Never set in production. See section 10c |
| `CLIENT_IP_DIAGNOSTIC_TOKEN` | no — staging only | shared secret required in `X-Diagnostic-Token`; the route does not exist without both variables. Leave unset in production |
| `CORS_ORIGINS` | yes | comma-separated, no trailing spaces; must include `https://ai-study-assistant-beryl-alpha.vercel.app` |
| `COOKIE_SECURE` | yes | `1` in production (cross-site cookie; sets `SameSite=None`) |
| `COOKIE_SAMESITE` | no | derived: `none` when `COOKIE_SECURE` is on |
| `JWT_SECRET` | yes | **unchanged**; ≥32 characters; absent/short/default fails startup |
| `FRONTEND_URL` | yes | Vercel origin, used in reset emails |
| `RESEND_API_KEY`, `PASSWORD_RESET_FROM` | yes | reset email |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL` (or `OPENROUTER_API_KEY`, Ollama) | yes | summary/quiz generation |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | no | leave unset; use section 5 instead |

### Vercel environment variables

| Variable | Required | Notes |
| --- | --- | --- |
| `REACT_APP_BACKEND_URL` | yes | Render base URL **without** `/api` |

CRA inlines `REACT_APP_*` at build time: a change needs a new build. Never put secrets in
`REACT_APP_*`; they ship to the browser.

---

## 4. Duplicate registration now answers 409

`POST /api/auth/register` used to answer 400 when the pre-insert lookup found the email,
and 500 when two concurrent requests both passed that lookup and the database rejected
the second insert. Both paths now return:

```json
{"detail": "Email already registered"}   // HTTP 409
```

The pre-check still runs (cheap, no error text to parse), and the insert is wrapped so a
`23505` / `duplicate key value violates unique constraint "users_email_normalized_key"`
becomes 409 instead of an unhandled 500. Any other database error is still a 500 and is
logged by exception type only. Pinned by `backend/tests/test_register_conflict.py`.

API contract change to be aware of: clients that branch on `400` for a duplicate email
now see `409`. The frontend displays the response `detail`, so no frontend change is
needed. `backend/tests/backend_test.py` (the live-server script, not part of the unit
suite) was updated to expect 409.

---

## 5. Admin bootstrap (create once, never reset)

Create-only: there is no update path, no `--force`, no password on the command line.

```bash
# Dry run — validates configuration, prints the plan, writes nothing.
SUPABASE_URL='https://<project>.supabase.co' \
SUPABASE_KEY='<service-role-key>' \
ADMIN_EMAIL='owner@example.com' \
python backend/create_admin.py
```

```bash
# Apply — ADMIN_PASSWORD from the environment or a hidden prompt.
python backend/create_admin.py --apply --name 'Owner'
```

- Exit codes: `0` created / clean dry run, `2` invalid configuration, `3` account already
  exists (nothing changed), `4` database write failed.
- The password is never printed, logged or written to disk; only its bcrypt hash reaches
  Supabase.
- If the account already exists, this step is a no-op. Do not delete or rewrite it to
  make the step “pass”.

---

## 6. Verification after deploy — read-only and zero-row

`backend/tests/deployment_preflight.sh` performs every check that can be made without
touching user data:

| Check | Request | What it proves |
| --- | --- | --- |
| Auth required | `GET /api/auth/me`, `/api/progress/summary`, `/api/revision/overview`, `POST /api/quizzes/x/results` → 401 | the API is up and rejecting anonymous calls (not 500) |
| CORS | `OPTIONS /api/auth/login` with `Origin: <vercel>` | `CORS_ORIGINS` is right; a foreign origin is **not** echoed |
| CSRF | `POST /api/documents/upload` with `Origin: https://preflight.invalid` and a garbage `access_token` cookie → 403 | the Origin middleware is active |
| CSRF pass-through | same request with the configured Origin → 401 | an allowed origin reaches authentication instead of being blocked |
| Generic auth | unknown email login → 401; forgot-password → 200 | no enumeration, no 500 |
| Tables | `GET /rest/v1/<table>?select=<pk>&limit=0` for all 24 (`id`, or `bucket_key` for `rate_limit_buckets`) → 200 `[]` | every table exists and PostgREST’s schema cache is current — **zero rows read** |
| Key role | `POST /rest/v1/rpc/reset_user_password` with blank arguments → `false` | `SUPABASE_KEY` is service_role; blank inputs touch no row |
| anon refusal | same RPC with `ANON_KEY` → 401/403/404 | migration 001’s revoke is in place |

```bash
BACKEND_URL=https://<service>.onrender.com \
FRONTEND_ORIGIN=https://ai-study-assistant-beryl-alpha.vercel.app \
  backend/tests/deployment_preflight.sh
```

Add `SUPABASE_URL` + `SUPABASE_KEY` (your own shell only, never a file or a commit) for
the table and RPC checks, and `ANON_KEY` for the refusal check. The script never prints a
key and exits non-zero on the first summary with failures.

Dashboard-only checks (the script prints them as reminders):

- Render log: no `Supabase client unavailable or credentials not configured` (otherwise
  writes go to memory), no `Admin user created` unless intended, and no secret values.
- Render log: the service booted at all, which proves `JWT_SECRET` passed validation.
- Supabase: `select version();` matches S0.

---

## 7. Browser testing — Vercel → Render cookie and CSRF flow

This is manual because it depends on real cross-site cookie behaviour. Use **test
accounts only** and a normal window plus one private window. Both origins are HTTPS in
production, which `SameSite=None; Secure` requires.

### 7a. Cookie attributes

1. Open `https://ai-study-assistant-beryl-alpha.vercel.app` in Chrome, DevTools →
   Application → Cookies → the `onrender.com` backend host.
2. Sign in. Confirm two cookies exist:
   `access_token` (HttpOnly ✓, Secure ✓, SameSite=None, Path=/, ~15 min) and
   `refresh_token` (HttpOnly ✓, Secure ✓, SameSite=None, Path=/, ~7 days).
3. Confirm no JWT is stored in `localStorage`, `sessionStorage` or `IndexedDB`.
4. Network tab → `POST /api/auth/login`: response has
   `access-control-allow-origin: https://ai-study-assistant-beryl-alpha.vercel.app`,
   `access-control-allow-credentials: true`, and `Set-Cookie` includes `Secure` and
   `SameSite=None`.
5. Reload the page: still signed in, and `GET /api/auth/me` is 200 with the cookie sent.

### 7b. CSRF matrix

The middleware only gates **cookie-authenticated, non-safe** `/api` requests
(`GET`/`HEAD`/`OPTIONS` are exempt, `Bearer` clients are exempt, and
login/register/logout/forgot-password/reset-password are exempt because they are the
entry points).

| Case | How to reproduce | Expected |
| --- | --- | --- |
| Configured origin | any normal mutation (upload a document, start a revision session) | succeeds; request carries `Origin: <vercel>` |
| Foreign origin | DevTools → copy a mutation as cURL, change `Origin` to `https://evil.example`, keep your own `Cookie` header | **403** `{"detail":"Cross-origin request rejected"}` |
| Cross-site without Origin | same request with `Origin` removed and `Sec-Fetch-Site: cross-site` | **403** |
| Bearer client | same mutation with `Authorization: Bearer <access token>` and no cookie | allowed (not CSRF-susceptible) |
| Safe method | `GET /api/auth/me` with a foreign `Origin` | allowed (no state change) |
| No cookie | mutation with a foreign `Origin` and no cookie | passes the middleware, then 401 |

Log out and clear the test cookies afterwards; the copied cURL contains a live token.

### 7c. Functional checks (signed in)

1. Sign in, refresh — still signed in. Log out — `/api/auth/me` is 401 and cookies are gone.
2. Upload a PDF, open it — preview renders.
3. Generate a detailed summary — six headings, `Not covered in this document.` where the
   source lacks material.
4. Generate a quiz with multiple choice, true/false, short answer and fill-in-the-blank;
   duplicate/unsupported questions are dropped, not fatal.
5. Submit a quiz — score matches, explanations appear, weak topics listed below 70%.
6. Dashboard — accuracy, attempts, weakest topics; “Quizzes completed” counts
   submissions.
7. Study 5+ minutes on Tutor/Quiz/Flashcards, refresh — weekly summary, streak and daily
   goal persist.
8. Password reset end to end with a real inbox; afterwards the **old** session is rejected
   with 401 “Session expired. Please sign in again.” (the `password_changed_at` stamp).
9. Revision — weak topics and passages; start a session; answer a few questions (difficulty
   adapts); finish, refresh and reopen from completed sessions.
10. Duplicate registration — register an existing address; expect **409**, not 400/500.
11. Isolation: signed in as A, request B’s document and quiz ids → 404. A second browser
    profile signed in as B sees only B’s data. Starting another user’s revision session
    URL → 404.
12. Generate an AI study plan — reasons quote real accuracy; statistics-only fallback if
    the model is down.
13. **Safari check:** if sign-in appears to succeed but the next request is 401, Safari is
    blocking the third-party (cross-site) cookie. That is an existing property of the
    Vercel → Render architecture, not a regression from this branch; note it and see the
    limitation in section 9.

---

## 8. Failure handling and rollback

Roll back in reverse deploy order. Never undo a security step to work around a problem
you have not diagnosed.

| Symptom | Likely cause | Action | Reversible? |
| --- | --- | --- | --- |
| Render deploy fails / service will not boot | `JWT_SECRET` missing, `dev-secret-key`, or <32 chars | read the log line, fix the variable, redeploy; the previous release kept serving | yes |
| Every API call 401 after login | cookie not sent: `COOKIE_SECURE`/`SameSite`, wrong `CORS_ORIGINS`, or Safari third-party cookie blocking | check the DevTools cookie jar and preflight; fix env or use Chrome | yes |
| Every query `42501 permission denied` | `SUPABASE_KEY` is anon/authenticated | restore the service_role key (S2); do **not** disable RLS | yes |
| Password reset returns 400 for a valid link | RPC not executable by the key (001 applied before the S2 key switch), or token expired/used | switch the key, then retry with a fresh link | yes |
| Preflight says a table is missing | migration 004 not applied, or the legacy table was never restored | apply 004 / restore the table; nothing else changed | yes |
| Preflight says the RPC is missing | 001 not applied or rolled back | re-run 001 | yes |
| Preflight says `SUPABASE_KEY` cannot execute the RPC | key switched after 001, or wrong key | apply step S2 (service_role key) | yes |
| Registration returns 500 with a duplicate-key body | old backend still deployed | deploy the current `backend/` (409 handling) | yes |
| Quiz results `saved: false` | frontend deployed before the backend | roll the frontend back, deploy the backend, then the frontend | yes |
| RLS file aborts on an unexpected policy | a permissive pre-existing policy (`using (true)`) | inspect the named policies, drop only the ones you recognise, re-run | yes (nothing was changed) |

Rollback specifics:

- **Backend (Render):** redeploy the previous release/commit. The new tables are additive
  and stay; nothing reads them on old code.
- **Frontend (Vercel):** promote the previous deployment.
- **Database:** no rollback needed. Do not drop `quiz_results`, `revision_sessions`,
  `revision_recommendations` or `study_sessions` unless you accept losing that history.
  Existing progress lives in `study_sessions`/`streaks` and is untouched.
- **RLS:** leave it enabled. `alter table … disable row level security` plus re-granting
  `anon`/`authenticated` re-exposes every user’s documents, quizzes, results and sessions
  to anyone holding the public anon key. If a call fails after S6, the cause is the key or
  a missing `user_id` filter — not the policy.
- **`APP_ENV`:** leave it at `production`. Unsetting it no longer restores development
  behaviour, and setting `development` would seed `admin123` into the live database.
- **`JWT_SECRET`:** never rotate as part of a rollback; it cannot be undone by rolling the
  code back.
- **Admin accounts:** never delete the production admin as a rollback step. Verify the
  hash and `JWT_SECRET` first; reset deliberately if genuinely lost.
- **Env vars:** Render keeps the previous values in its history; note the old value before
  editing and never paste secrets into this file.

---

## 9. Security checks already done in this branch, and known limitations

Done:

- No secret, key or token was added to the repository; no production SQL, records or
  settings were touched; nothing was staged, committed, pushed or deployed.
- RLS on all 23 tables: own-row `select`/`insert`/`update`/`delete` for the 14 user-owned
  tables (`users` select-only, `quiz_results` without `update`) and no direct-client
  policies for the 9 backend-only tables (`password_reset_tokens`, the four `library_*`
  tables, `study_plan_sessions`, `concept_maps`, `mock_exams`, `mock_exam_attempts`).
  Unexpected policies abort the run before any change.
- `reset_user_password` is `SECURITY DEFINER` with a pinned `search_path`, claims a token
  atomically, rotates the password and `password_changed_at` together, invalidates sibling
  tokens, returns `false` for replay/expiry/unknown and rolls back on a missing user row.
- EXECUTE is revoked from PUBLIC/anon/authenticated and granted to `service_role` only.
- One account per normalized email, enforced by the database; duplicate registrations are
  409.
- `JWT_SECRET` fails closed; `APP_ENV` unset is production; the development admin can
  never be seeded in production and an existing admin password is never rewritten.
- CSRF/Origin validation for cookie-authenticated mutations; upload size/type limits;
  quiz results and revision sessions filtered by the authenticated `user_id` (404 for
  another user’s ids).

Known limitations:

1. **RLS is dormant for application traffic.** The backend uses a `BYPASSRLS`
   service-role key and its own HS256 JWTs, so `auth.uid()` is NULL and the policies match
   nobody. They are defence in depth for direct PostgREST clients; the real enforcement
   today is the backend’s per-query `user_id` filter plus the revoked grants.
2. **Validation was on PostgreSQL 16.2**, not on Supabase 15/17. No version-sensitive
   syntax is used, and migration 003 records the real server version at deploy time.
3. **All 23 core tables are hard preconditions for the RLS script, and the full chain
   ends with 24 tables.** A missing legacy table stops the hosted baseline (restore it;
   do not invent it), and a missing new table stops the RLS file rather than silently
   covering fewer tables. Migration 005 adds and verifies the 24th table,
   `rate_limit_buckets`.
4. **`password_reset_tokens.expires_at`** is assumed to exist with that name (it did
   before this branch); migration 001 checks it before changing anything.
5. **Cross-site cookies** depend on the browser. Safari’s third-party cookie blocking can
   make Vercel → Render sessions fail; that is pre-existing architecture, not changed here.
6. **No production verification** has been run: no browser test, no deploy, no live
   database. The SQL was exercised only against disposable local clusters.
7. **Revision topic identity is ASCII-defined.** Whitespace collapse covers ASCII
   whitespace only (space, tab, LF, CR, FF, VT), case folding covers ASCII A–Z only,
   and the key is limited to 120 characters. This is deliberate so Python and
   PostgreSQL agree on every supported input; other Unicode characters are kept
   as-is. The contract is documented in `backend/revision_topic_contract.py` and
   implemented again in migration 009.
8. **Concept-map quotation status is computed on read.** Stored maps are not
   rewritten when a document is deleted or restored; `document_status` and
   `evidence_verified` are added to every response. Existing stored maps created
   before the evidence fix are not revalidated against document text.

---

## 10. Wave 4: rate limiting and durable upload storage

### 10a. Rate limiting (login, registration, AI)

Counters live in `public.rate_limit_buckets` and are claimed by
`consume_rate_limit(...)`, so the budget is shared by every Render instance and
survives restarts. Nothing is counted client-side and no raw IP or email is
stored — keys are SHA-256 digests.

- **Prerequisite:** migration 005 (step S5b) must be applied **before** the
  backend release that calls it. If it is missing, login and registration answer
  **503** by design (fail closed). The rollback for that is to apply the
  migration, not to set `RATE_LIMIT_FAIL_OPEN=1`.
- **Defaults** (overridable per scope with `RATE_LIMIT_<SCOPE>_<DIM>_LIMIT` and
  `_WINDOW_SECONDS`): login 20/15 min per address and 8/15 min per account;
  registration 10/hour per address; AI 30/5 min and 400/day per student.
- **Tuning:** limits are deliberately generous for a shared school network. If a
  class behind one NAT is throttled, raise the `_IP_LIMIT`, not the window.
- **Cleanup:** `prune_rate_limit_buckets()` is called by one background task per
  backend process, started at boot and repeating every
  `RATE_LIMIT_PRUNE_INTERVAL_SECONDS` (default 6 hours; the first pass runs one
  interval after startup). It deletes rows whose window started more than twice
  the longest configured window ago, and never less than 24 hours ago, so a
  counter is only removed long after it can allow or deny anything. Several
  instances pruning the same rows is harmless — it is one idempotent `DELETE`
  under an age threshold — and a stable index on `window_started_at` keeps it
  cheap. A failure is logged by exception type and retried on the next tick;
  no login, registration or AI request waits on it. Operational limitation: with
  no backend running, no cleanup runs, so the table can grow while the service is
  stopped (bounded by traffic, not by time). If you prefer database-side
  scheduling, `pg_cron` on Supabase can call the same function instead; the
  bundled task remains the default because it needs no extra plan feature.
- **Verification:** `backend/tests/verify_rate_limit_sql.sh` runs the migration
  on a disposable cluster and proves atomic enforcement (exactly N of 20
  concurrent claims allowed), window reset, privilege model, pruning, that live
  windows survive pruning, and that four concurrent prunes agree.
  `deployment_preflight.sh` probes the RPC through PostgREST without writing.

### 10b. Durable upload storage

Render's disk is ephemeral: today every deploy deletes uploaded files while the
row still points at them. Production must set `STORAGE_BACKEND=supabase`;
startup refuses to run outside development when it is unset or unknown, so the
choice can never silently fall back to the instance disk.

| Property | Behaviour |
| --- | --- |
| Provider | Supabase Storage — already the database provider, so no new account, vendor or secret |
| Access control | Bucket is created **private** (`public: false`). No public URL, signed or otherwise, is ever issued |
| Bucket verification | After creating it — or after an "already exists" response — the bucket is re-read with `get_bucket` and must report private. A public bucket, an unreadable privacy flag, or a failed lookup refuses uploads (503) and leaves the process unverified, so the next upload retries instead of assuming success |
| Read path | `GET /api/documents/{id}/file` resolves the row with `user_id` from the session, re-checks the object path against `ai-study-assistant/uploads/<user id>/`, then streams the bytes |
| Write path | Server-minted path, extension allow-list, 25 MB chunked cap, server-chosen content type; a failed row insert deletes the orphaned object |
| Delete behaviour | Unchanged: documents are soft-deleted (`is_deleted`), and the object is retained for recovery. Account deletion / retention purge is still outstanding (audit item B10) |
| Backup | **Storage objects are not covered by Supabase's database backups.** Mirror the bucket periodically (e.g. `rclone`/`boto3` to R2) before real student data exists |
| Cost | Included: 1 GB (Free) / 100 GB (Pro). Beyond that ~$0.021/GB-month plus egress. 100 students × 5 × 25 MB ≈ 12.5 GB, i.e. within Pro |
| Rollback | Set `STORAGE_BACKEND=local` and redeploy. Files uploaded while remote stay in the bucket and become unreachable, so copy them back before rolling back |

No production object was migrated and no bucket setting was changed by this
branch: the switch is the environment variable, applied by the operator.

**Before switching an environment that already has files:** copy the existing
`STORAGE_DIR` tree into the bucket at the same object paths
(`ai-study-assistant/uploads/<user id>/<file>`). Rows keep their `storage_path`,
so an empty bucket turns every existing preview into a 404 even though the
rows are intact.

### 10c. Client identity behind a proxy

`_client_ip()` decides which address a rate limit is counted against. The only
address the server can verify is the transport peer — whoever opened the
connection to us. On Render that peer is the edge proxy, not the student, so the
real address has to come from a forwarding header; and a header is only worth
reading if the caller could not have written it.

| Variable | Required | Behaviour |
| --- | --- | --- |
| `TRUSTED_PROXY_CIDRS` | yes for production | comma-separated IPs/CIDRs of the proxies in front of the backend. **Empty (the default) means no forwarding header is read at all** and the transport peer is the identity. |
| `TRUSTED_PROXY_HEADERS` | no | ordered list, consulted only after the peer passes the check above. Default `cf-connecting-ip,true-client-ip,x-forwarded-for`. |
| `CLIENT_IP_DIAGNOSTIC` | no — staging only | registers the temporary verification route together with `APP_ENV=staging` and the token below. Never set in production. |
| `CLIENT_IP_DIAGNOSTIC_TOKEN` | no — staging only | secret required in `X-Diagnostic-Token`; without both variables the route is not registered at all. |

Rules the code enforces:

- A header is read **only** when the peer is inside `TRUSTED_PROXY_CIDRS`. A
  client that reaches the service directly can never choose its own identity,
  whatever it sends.
- Single-value headers (`CF-Connecting-IP`, `True-Client-IP`) are tried before
  `X-Forwarded-For`: a chain cannot be smuggled into a single value.
- An `X-Forwarded-For` chain is accepted only when **exactly one** of its
  addresses is not one of our proxies. Two or more unverified addresses means
  one was written by the caller and the chain is refused — the peer is used
  instead of a guess.
- A chain longer than 4096 characters or 32 hops is **refused**, not trimmed.
  The caller controls the left end of the header and our infrastructure appends
  to the right, so trimming either end can keep a forged value and drop the
  real one.
- Repeated header lines (`X-Forwarded-For` twice) are refused: they arrive in
  no trustworthy order. A header that is present but unreadable (empty,
  malformed, or a comma inside a single-value header) is refused rather than
  falling through to the next header in the list.
- Missing or ambiguous values fall back to the peer. IPv6 is
  canonicalised so equivalent spellings share one bucket.
- The failure direction is always **stricter, never weaker**: an unset or wrong
  configuration collapses everyone behind the proxy into one identity; it never
  hands a client a bucket of its own.

The startup log states which mode is active — `Client identity: N trusted proxy
network(s); forwarding headers consulted in order: …`, or a warning that no
trusted proxy is configured.

**Temporary staging diagnostic.** `GET /api/diagnostics/client-ip` reports the
socket peer, the raw forwarded chain, the identity the code selects and whether
the peer is trusted. It is registered only when **all three** conditions hold:
`APP_ENV=staging`, `CLIENT_IP_DIAGNOSTIC=1`, and a non-empty
`CLIENT_IP_DIAGNOSTIC_TOKEN`. The token must be sent in `X-Diagnostic-Token`
(constant-time compare); anything else answers a plain 404. The response is
`no-store`, consumes no rate-limit bucket and logs no addresses. Production has
`APP_ENV` unset (treated as production), so the route is not registered there
even if the other two variables are set by mistake. Delete the route and all
three variables once verification is recorded. **P0-1 stays open until this
measurement has been made on staging.**

**Configure it from a measurement, not from documentation.** On a staging
instance, send logins with a rotating forged `X-Forwarded-For` and watch where
the 429 lands; compare with the client address in the Render log. If the edge
prepends the real client rather than appending, leave `x-forwarded-for` out of
`TRUSTED_PROXY_HEADERS` and rely on `cf-connecting-ip` / `true-client-ip`.

**Do not run real traffic with `TRUSTED_PROXY_CIDRS` unset.** Every student would
share one identity and the 20-per-15-minute login limit would become a global
limit.
