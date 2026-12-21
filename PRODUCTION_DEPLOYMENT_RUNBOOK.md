# Production deployment runbook — ai-study-app 2

**Current production status (verified 2026-12-21):** This runbook is a historical
pre-deployment checklist and its SQL execution sequence below has ALREADY been
completed against the connected production Supabase project. Do NOT rerun the
migration sequence as a deployment step.

- Production project ref: `oooosnkaaodvppvibkde`, PostgreSQL 17.11.
- 24 public tables; RLS enabled on all 24; 52 policies.
- No effective anon/authenticated/PUBLIC table privilege violations and no
  missing service_role table grants were found.
- Password-reset and rate-limit RPCs are restricted to service_role.
- Existing legacy records were preserved (including 51 users, 27 documents,
  and 35 flashcard sets).
- The Render backend is `ai-study-assistant-backend`, currently configured for
  branch `main`, Free plan, root directory `backend`, auto-deploy enabled.
- Render has the `APP_ENV` and `STORAGE_BACKEND` variable names, but their
  values cannot be read through the connected environment listing. The
  `TRUSTED_PROXY_CIDRS` name is absent. `SUPABASE_KEY` is present, but its
  role is unverified. `ADMIN_EMAIL` and `ADMIN_PASSWORD` are present and need
  owner review.
- The 27 existing document rows have storage paths. No Supabase Storage bucket
  was present at the latest inspection; the corresponding old file objects
  have not been verified or migrated. The owner has explicitly accepted that
  old PDFs may need to be re-uploaded, so no old-object migration is required.
  The release code creates and verifies a private `documents` bucket at
  startup when `STORAGE_BACKEND=supabase`; this still needs a live post-release
  upload/download test.
- The release branch has merged the latest `origin/main` with all conflicts
  resolved. A hardcoded test credentials file has been removed from the current
  release branch head, but was present in earlier Git history. Rotate any
  live/reused credential.
- No restorable production backup or restore test has been verified.
- No production application deployment has been performed.

The numbered SQL steps in section 6 are retained as historical migration
documentation only. They are NOT pending production tasks.

- Repository branch: `freebuff/08535c64ca0720c4e7af29c4`
- Verified package: `production_supabase_migrations.zip`
- Package SHA-256: `9109cf42959c030e61e66747d8a8b84d40dbdd5ce80b1d82862be1a5ab500545`
- Migration files in the repository are byte-identical to the package (see section 1).
- PostgreSQL simulation verified on PostgreSQL 17.12. Hosted Supabase migrations
  were completed earlier and the production project was verified afterward; this
  preparation step did not change production.
- **Do not assume a backup exists.** Confirm a new, restorable backup before any further production change or restore test.

---

## 1. Repository and package check

Checked by extracting `production_supabase_migrations.zip` and comparing every
file with the working tree:

| File | Result |
| --- | --- |
| `backend/migrations/20261217_000_hosted_baseline.sql` | match |
| `backend/migrations/20261124_004_create_wave3_tables.sql` | match |
| `backend/migrations/20261124_001_password_reset_hardening.sql` | match |
| `backend/migrations/20261124_002_users_email_unique.sql` | match |
| `backend/migrations/20261124_003_required_tables.sql` | match |
| `backend/migrations/20261127_005_rate_limit_buckets.sql` | match |
| `backend/migrations/20261212_006_study_plan_sessions.sql` | match |
| `backend/migrations/20261213_007_concept_maps.sql` | match |
| `backend/migrations/20261214_008_revision_session_dedupe.sql` | match |
| `backend/migrations/20261215_009_revision_topic_identity.sql` | match |
| `backend/migrations/20261216_010_mock_exams_and_flashcards.sql` | match |
| `backend/supabase_rls.sql` | match |
| `backend/supabase_study_tracking.sql` | match (reference only, not an execution step) |

The merged `origin/main` also adds `backend/migrations/production_readiness.sql`
and `backend/supabase_knowledge_graph.sql`. These files are NOT part of the
verified production migration package, were NOT applied to production, and must
not be run without a separate schema and RLS review.

Changes made during this preparation step, outside the verified package's SQL
files:

- `DEPLOYMENT_CHECKLIST.md`: corrected stale table counts (24 tables) and stale
  step labels in section 2. The package was not rebuilt, so its copy of the
  checklist is older than the repository copy. Migration SQL is unchanged.
- `backend/tests/deployment_preflight.sh`: changed the table probe to use the
  real primary key per table and corrected counts to 24.
  `rate_limit_buckets` has primary key `bucket_key`, not `id`, so the old probe
  would have failed with HTTP 400 even on a correct deployment. All probes still
  use `limit=0` and read zero rows.

The release branch is pushed. Its current head includes a merge of the latest `origin/main` with all conflicts resolved and the committed test-credentials file removed from the working tree. That file remains in earlier Git history; rotate any live or reused credential.

---

## 2. Code and schema compatibility

### Backend

- `backend/server.py` uses the final table names:
  `question_sets`, `question_set_questions`, `study_sessions`,
  `study_plan_sessions`, `concept_maps`, `quiz_results`, `revision_sessions`,
  `revision_recommendations`, `mock_exams`, `mock_exam_attempts`,
  `rate_limit_buckets` (through RPC), `password_reset_tokens`, and the 13 legacy
  tables.
- Migrations define TEXT/UUID-compatible IDs so hosted TEXT `users.id` and
  `documents.id` remain valid.
- Backend expects `service_role` access. It calls `reset_user_password`,
  `consume_rate_limit`, `prune_rate_limit_buckets`, and `revision_topic_identity`
  as backend-only RPCs.
- Backend production startup requires `JWT_SECRET` (32+ characters, not the
  development default), and refuses an unset/unknown `STORAGE_BACKEND` outside
  development. `APP_ENV` unset is treated as production.
- Static repository tests passed: 24 tests in
  `test_deployment_readiness.py`, `test_database_security.py`,
  `test_hosted_compatibility_sql.py`, `test_phase2_migration_sql.py`, and
  `test_migration_preflight_sql.py` (3 skipped, plus 2 import errors in
  `test_security_config.py`/`test_storage_config.py` because FastAPI is not
  installed in this local `.venv`). No live backend was run.

### Frontend

- `frontend/src/services/api.js` defines 76 endpoint calls. All shapes match the
  82 routes in `backend/server.py`; the only parse exception is the refresh call
  written as `${API}/auth/refresh`, which matches `POST /auth/refresh`.
- The frontend calls `/quizzes/{id}/results`, question bank, revision, planner,
  concept maps, mock exams, and reset-password endpoints. These need the new
  backend and the final schema.
- `frontend/package.json` version is `0.1.0`; there is no separate schema-version
  header or API-version negotiation. Compatibility is by deploying the matched
  working tree in this branch.
- Deployed Render/Vercel versions cannot be inspected from this environment.
  Confirm the deployed frontend and backend come from this same branch/commit.
- **Deployment order:** backend first (S9), then frontend (S12). A frontend-first
  deploy sends quiz results to an endpoint that does not exist on the old backend.

---

## 3. Deployment blockers (must resolve before production)

1. **No verified backup.** No backup existence or restore test was provided.
   The Supabase account owner must create a fresh backup and confirm it is
   complete before any further production change or restore test. Database backups
   do not cover Storage objects.
2. **Database migration is complete.** Production project `oooosnkaaodvppvibkde`
   was inspected after migration: PostgreSQL 17.11, 24 tables, RLS on all 24,
   52 policies, and the privilege checks passed. Do not rerun section 6 in production.
3. **Render environment is only partially verified.** The `APP_ENV` and
   `STORAGE_BACKEND` names are present, but their values cannot be read through
   the connected environment listing. `TRUSTED_PROXY_CIDRS` is absent.
   `SUPABASE_KEY` exists, but its role cannot be confirmed without checking
   it in the Render Dashboard. `ADMIN_EMAIL` and `ADMIN_PASSWORD` are present
   and require owner review.
4. **Release branch integration is merged.** The latest `origin/main` has been
   merged into the release branch with all conflicts resolved and tests rerun.
   Check PR #2 mergeability and required checks before merging.
5. **Production SQL is complete; application verification is not.** The hosted
   schema and grants were verified after migrations. Live browser, email, AI,
   upload, and end-to-end tests remain outstanding.
6. **Trusted proxy configuration is not measured.** `TRUSTED_PROXY_CIDRS` must
   be set for production rate limiting. P0-1 staging measurement is still open.
7. **Secrets/accounts for email and AI must be confirmed.** `RESEND_API_KEY`,
   `PASSWORD_RESET_FROM`, and the AI provider key/model must be valid. No real
   email, AI, upload, or browser test has run in production.
8. **New-upload storage still needs live verification.** The owner has accepted
   that old uploaded PDFs may need to be re-uploaded; no old-object migration is
   planned. The release code creates and verifies a private Supabase Storage
   bucket at startup when `STORAGE_BACKEND=supabase`. After the release is
   deployed, verify the bucket is private and run a real upload/download test
   before announcing launch readiness.

---

## 4. Pre-deployment checks (read-only)

Run in this order. Record outputs. Stop on any mismatch.

### 4a. Backup and access (owner)

- [ ] Confirm the Supabase project selected in the Dashboard is the intended
      production project and record its project ref, without exposing keys.
- [ ] Create a fresh backup or verified `pg_dump` of the production database.
      Confirm completion and size. Test that the backup can be listed/restored
      before changing anything.
- [ ] Confirm a separate copy/backup plan exists for Storage objects.
- [ ] Confirm the owner has SQL Editor access, and the Render and Vercel
      workspaces have enough permission to change env vars and roll back.

### 4b. Baseline SQL checks (Supabase SQL Editor, read-only)

```sql
select version() as postgres_version,
       current_database() as database_name,
       current_user as executing_role;
-- Expected: PostgreSQL 17.x (hosted record says 17). Stop if unsupported.

select count(*) as public_tables
  from pg_tables where schemaname = 'public';
-- Expected before S0b: 13.

select tablename, rowsecurity
  from pg_tables
 where schemaname = 'public'
 order by tablename;
-- Expected: 13 legacy tables, rowsecurity = true on all.

select table_name, column_name, data_type
  from information_schema.columns
 where table_schema = 'public'
   and ((table_name = 'users' and column_name = 'id')
     or (table_name = 'documents' and column_name = 'id'))
 order by table_name;
-- Expected: data_type = text for both.

select count(*) as existing_policies
  from pg_policies where schemaname = 'public';
-- Expected: 0.

select tablename
  from pg_tables
 where schemaname = 'public'
   and tablename in ('users','documents','summaries','quizzes',
                     'flashcard_sets','study_plans','streaks','notes',
                     'library_qualifications','library_subjects',
                     'library_topics','library_resources',
                     'password_reset_tokens')
 order by tablename;
-- Expected: 13 rows.
```

Stop and restore or re-check if any legacy table is missing or the key types are
not TEXT. Do not invent legacy table definitions.

### 4c. Code and environment checks

- [ ] Confirm `production_supabase_migrations.zip` SHA-256 matches section 1 or
      use the repository files verified in section 1.
- [ ] Confirm Render service is the intended backend, and Vercel project is the
      intended frontend.
- [ ] Check Render env var names and presence only (section 5). Never print
      secret values.
- [ ] Confirm `JWT_SECRET` already exists and will stay unchanged. Do not rotate
      it during this deploy.
- [ ] Confirm `ADMIN_EMAIL` and `ADMIN_PASSWORD` are unset on Render. Use
      `backend/create_admin.py` once instead.

---

## 5. Render environment variables (names only, no values)

| Variable | Required value / check |
| --- | --- |
| `APP_ENV` | `production` |
| `SUPABASE_URL` | Project URL for the confirmed production project |
| `SUPABASE_KEY` | **service_role key**, server-side only. Do not expose it in chat, logs, frontend, or Git. Verify by role or by the preflight RPC probe. |
| `STORAGE_BACKEND` | `supabase` (startup fails outside development if unset/unknown) |
| `SUPABASE_STORAGE_BUCKET` | Optional; default `documents`. Must be private. |
| `JWT_SECRET` | Keep existing; 32+ chars, not the development default |
| `CORS_ORIGINS` | Comma-separated Vercel origin(s), no trailing spaces; include the production frontend origin |
| `COOKIE_SECURE` | `1` |
| `FRONTEND_URL` | Production Vercel origin |
| `RESEND_API_KEY` | Valid reset-email key |
| `PASSWORD_RESET_FROM` | Verified sender address |
| AI provider vars | Valid `OPENAI_API_KEY`/base URL/model or configured provider |
| `TRUSTED_PROXY_CIDRS` | Render/proxy CIDRs. Required for correct per-client rate limits. |
| `TRUSTED_PROXY_HEADERS` | Optional; default order is `cf-connecting-ip,true-client-ip,x-forwarded-for` |
| `RATE_LIMIT_FAIL_OPEN` | Leave unset (`0`, fail closed) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Leave unset; use one-off admin bootstrap |
| `CLIENT_IP_DIAGNOSTIC`, `CLIENT_IP_DIAGNOSTIC_TOKEN` | Leave unset in production |

Vercel: `REACT_APP_BACKEND_URL` = Render base URL without `/api`. This is
build-time; changing it requires a new build.

---

## 6. Exact SQL execution order

Each file is a single transaction. A failed precondition/post-check rolls the
whole file back. Files are idempotent and can be re-run. Run one file at a time
and run the gate query before the next step.

**Critical order:** S2 (switch Render `SUPABASE_KEY` to service_role) must happen
before S3. Migration 001 revokes anon EXECUTE on `reset_user_password`; the old
anon key would break password reset and later RLS queries.

| Step | Action | Expected result |
| --- | --- | --- |
| S0 | Run read-only section 4b queries and `select version();` | PostgreSQL 17.x; 13 tables; RLS on 13; 0 policies; TEXT IDs |
| S0b | Run `backend/migrations/20261217_000_hosted_baseline.sql` | Notice: `Hosted baseline passed: 13 hosted legacy tables verified and preserved; 10 missing application tables created if absent (23 total = 13 legacy + 10 created). users.id type = text, documents.id type = text.` |
| S1 | Run `backend/migrations/20261124_004_create_wave3_tables.sql` | `Success. No rows returned`; four tables and `users.daily_study_goal` exist; 23 tables total |
| S2 | **Render**, not SQL: replace `SUPABASE_KEY` with the service_role key and save. Wait for restart. | Service boots; sign-in and password reset still work; log has no `Supabase client unavailable` |
| S3 | Run `backend/migrations/20261124_001_password_reset_hardening.sql` | `Success. No rows returned`; RPC is SECURITY DEFINER with pinned search_path; anon/authenticated cannot execute it; service_role can |
| S4 | Run `backend/migrations/20261124_002_users_email_unique.sql` | `Success. No rows returned`; unique index `users_email_normalized_key` exists; no duplicate normalized emails |
| S5 | Run `backend/migrations/20261124_003_required_tables.sql` | Notice: `Preflight passed: 19/19 tables present, required columns present, users_email_normalized_key unique, no duplicate emails, reset RPC executable by service_role only. PostgreSQL 17...` |
| S5b | Run `backend/migrations/20261127_005_rate_limit_buckets.sql` | `Success. No rows returned`; `rate_limit_buckets` created (24 tables total); RLS on and service_role-only |
| S5c | Run `backend/migrations/20261212_006_study_plan_sessions.sql` | `Success. No rows returned`; RLS on; service_role can read; anon denied |
| S5d | Run `backend/migrations/20261213_007_concept_maps.sql` | `Success. No rows returned`; FKs and RLS verified; service_role can use it; anon/authenticated denied |
| S5e | Run `backend/migrations/20261214_008_revision_session_dedupe.sql` | `Success. No rows returned`; unique partial index exists |
| S5f | Run `backend/migrations/20261215_009_revision_topic_identity.sql` | `Success. No rows returned`; `revision_topic_identity` exists; unique index uses it |
| S5g | Run `backend/migrations/20261216_010_mock_exams_and_flashcards.sql` | `Success. No rows returned`; `mock_exams` and `mock_exam_attempts` exist; `flashcard_sets` has `name` and `study_progress`; RLS on |
| S6 | Run `backend/supabase_rls.sql` (whole file) | `Success. No rows returned`; all 23 core tables verified plus `rate_limit_buckets` from 005 = 24; 52 policies; zero direct-client grants |
| S7 | Run `notify pgrst, 'reload schema';`, wait about 10 seconds, then run PostgREST probes and `deployment_preflight.sh` | 24 table probes return HTTP 200 `[]`; blank reset RPC returns `false`; blank `consume_rate_limit` returns 400; anon RPC probes return 401/403/404 |
| S8 | Set/confirm Render env vars from section 5, then restart | Service boots and stays healthy |
| S9 | Deploy updated backend to Render | `/api/auth/me` returns 401; CORS preflight echoes Vercel origin; no secret or memory-store warning in logs |
| S10 | Run `backend/tests/deployment_preflight.sh` | `# PREFLIGHT PASSED` |
| S11 | Run `backend/create_admin.py` once if needed (dry run first, then `--apply`) | Exit 0 created, or exit 3 already exists; never reset the password to force success |
| S12 | Deploy updated frontend to Vercel with `REACT_APP_BACKEND_URL` | Frontend loads without CORS errors |
| S13 | Run browser/CSRF/functional checks in `DEPLOYMENT_CHECKLIST.md` section 7 | All checks pass using test data only |

---

## 7. Verification queries after each migration

Run this **after every SQL step** (S0b through S6). The key invariant: all current
tables have RLS enabled, `service_role` has all four table privileges, and
`anon`/`authenticated` have no effective table privileges on any table created
by this chain. Before S6, legacy tables keep old grants but RLS with zero
policies returns zero rows.

```sql
-- A. Table count and RLS coverage
select count(*) as tables,
       count(*) filter (where c.relrowsecurity) as rls_enabled
  from pg_class c
  join pg_namespace n on n.oid = c.relnamespace
 where n.nspname = 'public' and c.relkind = 'r';
-- Expected: S0/S0b/S1/S3/S4/S5 = 23/23; S5b onward = 24/24.

-- B. Direct-client effective privileges (must be 0 rows)
select t.tablename, r.role_name, p.priv
  from pg_tables t
  cross join (values ('anon'), ('authenticated')) as r(role_name)
  cross join (values ('select'), ('insert'), ('update'), ('delete')) as p(priv)
 where t.schemaname = 'public'
   and has_table_privilege(r.role_name, format('public.%I', t.tablename), p.priv);

-- C. service_role missing privileges (must be 0 rows)
select t.tablename, p.priv
  from pg_tables t
  cross join (values ('select'), ('insert'), ('update'), ('delete')) as p(priv)
 where t.schemaname = 'public'
   and not has_table_privilege('service_role', format('public.%I', t.tablename), p.priv);

-- D. Function privileges (must be 0 violations)
select *
  from (
    select f.name,
           has_function_privilege('anon', f.sig, 'execute') as anon_exec,
           has_function_privilege('authenticated', f.sig, 'execute') as auth_exec,
           has_function_privilege('service_role', f.sig, 'execute') as service_exec
      from (values
        ('reset_user_password', 'public.reset_user_password(text, text)'),
        ('consume_rate_limit', 'public.consume_rate_limit(text, integer, integer)'),
        ('prune_rate_limit_buckets', 'public.prune_rate_limit_buckets(integer)'),
        ('revision_topic_identity', 'public.revision_topic_identity(text, text)')
      ) as f(name, sig)
     where to_regprocedure(f.sig) is not null
  ) checks
 where anon_exec or auth_exec or not service_exec;
```

Step-specific expected results:

- **After S0b:** 23 tables, RLS 23/23; 10 new tables have zero anon/auth
  privileges; service_role has all four privileges on all 23; queries B/C/D
  return no violation rows for existing functions.
- **After S1:** same 23/23; 004 reasserts RLS and grants on its four tables.
- **After S3 (001):** `reset_user_password` appears in D and is service_role-only.
- **After S4 (002):**

```sql
select indexname, indexdef
  from pg_indexes
 where schemaname = 'public' and tablename = 'users'
   and indexname = 'users_email_normalized_key';
-- Expected: one unique index on lower(btrim(email)).

select count(*) as duplicate_groups
  from (
    select lower(btrim(email))
      from public.users
     where email is not null
     group by 1 having count(*) > 1
  ) d;
-- Expected: 0.
```

- **After S5 (003):** expected notice contains `Preflight passed: 19/19 ...`.
- **After S5b–S5g:** 24 tables, RLS 24/24; zero anon/auth privileges; zero
  service_role gaps. Functions from 005/009 are service_role-only.
- **After S6:** confirm exact final state:

```sql
select count(*) as tables,
       count(*) filter (where c.relrowsecurity) as rls_enabled
  from pg_class c
  join pg_namespace n on n.oid = c.relnamespace
 where n.nspname = 'public' and c.relkind = 'r';
-- Expected: 24 tables, 24 RLS enabled.

select count(*) as policies
  from pg_policies where schemaname = 'public';
-- Expected: 52.

select count(*) as client_grants
  from pg_class c
  join pg_namespace n on n.oid = c.relnamespace
  cross join lateral aclexplode(coalesce(c.relacl, acldefault('r', c.relowner))) a
 where n.nspname = 'public' and c.relkind = 'r'
   and (a.grantee = 0
        or a.grantee in (select oid from pg_roles
                          where rolname in ('anon', 'authenticated')));
-- Expected: 0. Grantee 0 is PUBLIC.

select count(*) as missing_service_grants
  from pg_tables t
  cross join (values ('select'), ('insert'), ('update'), ('delete')) as p(priv)
 where t.schemaname = 'public'
   and not has_table_privilege('service_role', format('public.%I', t.tablename), p.priv);
-- Expected: 0.

select count(*) as new_table_policies
  from pg_policies
 where schemaname = 'public'
   and tablename in ('rate_limit_buckets');
-- Expected: 0 (backend-only, RLS denies all direct clients).
```

Then run the S7 reload and probes:

```sql
notify pgrst, 'reload schema';
```

PostgREST probes from an operator shell, using the service_role key without
printing it:

```bash
BACKEND_URL=https://<render-service>.onrender.com \
FRONTEND_ORIGIN=https://<production-vercel-origin> \
SUPABASE_URL=https://<project-ref>.supabase.co \
SUPABASE_KEY='<service_role-key>' \
ANON_KEY='<anon-key>' \
  bash backend/tests/deployment_preflight.sh
```

Expected: 24 tables exposed with zero rows read, blank reset RPC returns `false`,
blank `consume_rate_limit` returns HTTP 400, anon RPC probes return 401/403/404,
and `# PREFLIGHT PASSED`.

Manual render log checks:

- No `Supabase client unavailable or credentials not configured`.
- No memory-store warning.
- Service booted, proving `JWT_SECRET` passed validation.
- No secret values in logs.

---

## 8. Post-deployment checks

- [ ] S7 PostgREST probes pass for all 24 tables.
- [ ] S10 `deployment_preflight.sh` prints `# PREFLIGHT PASSED`.
- [ ] Auth: `/api/auth/me`, `/api/progress/summary`, `/api/revision/overview`,
      `POST /api/quizzes/x/results` return 401 without a session.
- [ ] CORS preflight echoes only the configured frontend origin.
- [ ] CSRF: foreign Origin returns 403; configured Origin passes to auth.
- [ ] Login, logout, refresh, forgot/reset password work with a real test inbox.
- [ ] Old session is rejected after password reset (`password_changed_at`).
- [ ] Duplicate registration returns 409.
- [ ] Upload a test PDF, open preview, generate summary/quiz/flashcards, submit
      quiz, check dashboard/progress, revision, planner, concept map, mock exam.
- [ ] Tenant isolation: user A cannot read user B's document, quiz, revision, or
      concept-map IDs (expect 404).
- [ ] Browser cookie attributes: HttpOnly, Secure, SameSite=None, no JWT in
      local/session storage.
- [ ] Render service logs show no errors or secrets; Supabase SQL Editor shows
      no failed migration state.
- [ ] Confirm frontend and backend deployed commits match the reviewed branch.

---

## 9. Recovery instructions

### Before anything: backup-based recovery

If a destructive failure occurs, the primary recovery is the verified backup:

1. Stop backend writes (scale Render service down to zero or put it in
   maintenance).
2. The Supabase account owner restores the database backup to a recovery
   project or the production project, using the Dashboard restore flow or
   `pg_restore`/SQL restore. Confirm target project ref first.
3. Restore Storage objects from their separate backup if needed. Database
   backups do not restore Storage objects.
4. Restore Render env vars and redeploy the previous backend release; promote
   the previous Vercel deployment if needed.
5. Re-run read-only checks and `deployment_preflight.sh` before reopening.

### Migration failure recovery

Every migration is a single transaction. A raised exception rolls back that
file; do not manually drop or edit objects to hide a failed check.

- Missing legacy table named by baseline: stop. Restore the table from backup.
  Never invent it.
- Duplicate email groups: the file aborts without changing data. Resolve
  duplicates manually after owner review; then re-run.
- Missing/incompatible existing table or column: fix the reported mismatch and
  re-run. Do not weaken the check.
- Preflight failure: read the named missing table, column, index, RPC, or grant.
  Apply only the missing earlier step.
- RLS failure: leave RLS enabled. Check whether `SUPABASE_KEY` is wrong, or
  whether an unexpected permissive policy exists. Do not disable RLS to work
  around an error.

### Application rollback order

- Roll back frontend first if the problem is a frontend release: promote the
  previous Vercel deployment.
- Roll back backend by redeploying the previous Render release. Additive tables
  can stay; old code does not read them. Do not drop user data.
- Do **not** rotate `JWT_SECRET` as a rollback step; it signs out every user.
- Do **not** unset `APP_ENV` or set it to `development`.
- Do **not** disable RLS or re-grant `anon`/`authenticated` access.

---

## 10. Operations that require the Supabase account owner

The Supabase account owner (or organization owner with the right role) must do
or authorize:

- Selecting and confirming the production project `ai-study-app 2` / its project
  reference.
- Creating and verifying the pre-deployment database backup and any restore.
- Accessing the SQL Editor if restricted by project permissions.
- Retrieving the `service_role` key and anon key, and setting them in Render.
- Configuring Supabase Storage bucket/privacy if manual verification is needed.
- Restoring the database or Storage objects during recovery.
- Any billing/plan change needed for backups, storage, or database size.

Render workspace owner/admin must change `SUPABASE_KEY` and other env vars,
deploy, and roll back the backend. Vercel owner/admin must deploy and roll back
the frontend and set `REACT_APP_BACKEND_URL`. The repository owner must authorize
deploying this release branch after PR #2 is reviewed and mergeable. Email/AI provider
owners must provide/verify `RESEND_API_KEY`, `PASSWORD_RESET_FROM`, and the AI
provider credentials.

---

## 11. What remains unverified

- Production Supabase migrations and RLS were completed before this release
  branch was prepared. The production project was inspected afterward and
  verified: PostgreSQL 17.11, 24 public tables, RLS on all 24, 52 policies, and
  legacy rows preserved. No backup/restore test was done here.
- Render environment variables, including whether `SUPABASE_KEY` is service_role,
  are not visible from this environment and were not checked.
- No Render or Vercel deployment was performed, and deployed versions could not
  be compared with this branch.
- No live backend tests, browser cookie/CSRF tests, email delivery tests, AI
  calls, or Supabase Storage uploads were run.
- Local PostgreSQL 17.12 simulation passed the full migration chain and per-step
  security audit; this does not prove the hosted Supabase state.
