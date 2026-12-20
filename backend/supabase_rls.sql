-- ---------------------------------------------------------------------------
-- Row Level Security for the AI Study Assistant — 23 tables
-- (The 24th table, rate_limit_buckets, is created by migration 005, which
-- enables RLS, revokes direct-client access and grants service_role itself.)
-- ---------------------------------------------------------------------------
-- Apply AFTER the complete SQL migration chain in DEPLOYMENT_CHECKLIST.md
-- section 3 (S0b baseline, 004, 001, 002, 003, 005, 006, 007, 008, 009, 010).
-- Then run `notify pgrst, 'reload schema';` (step S7) before probing the API.
--
-- Run the whole file as ONE transaction. The Supabase SQL editor wraps a paste
-- in one transaction; with psql use:
--
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 --single-transaction \
--        -f backend/supabase_rls.sql
--
-- SAFE TO RE-RUN. Policies are dropped and recreated, so their definitions
-- cannot drift; `enable row level security` and `revoke` are idempotent; and
-- section 1 aborts before any change if a table, owner column or role is
-- missing. Section 5 verifies the final state and rolls everything back if an
-- invariant is false.
--
-- WHY POLICIES ARE NOT `create policy if not exists`:
-- that clause is not PostgreSQL (syntax error 42601 on 15–18), and there is no
-- `create or replace policy` either. Hence `drop policy if exists` followed by
-- `create policy`, generated in one loop from the manifest in section 3 so the
-- 14 user-owned tables cannot drift apart.
--
-- AUTHENTICATION MODEL IN THIS REPOSITORY (important)
-- ---------------------------------------------------
-- The backend mints its own HS256 tokens (`create_access_token`, signed with
-- JWT_SECRET) and stores them in an httpOnly cookie. It talks to Supabase with
-- a single module-level client built from SUPABASE_URL / SUPABASE_KEY. Those
-- tokens are NOT Supabase JWTs and are never forwarded to PostgREST, so for
-- every application request `auth.uid()` is NULL.
--
-- Consequences:
--   * RLS here is defence in depth for *direct* clients (the anon and
--     authenticated keys hitting PostgREST), not the primary enforcement point;
--   * the primary enforcement point is the backend's `user_id` filter on every
--     query, which must stay in place;
--   * the backend must keep using the service_role key, or any other role with
--     BYPASSRLS, otherwise enabling RLS would break every read and write;
--   * the anon and authenticated roles lose all table privileges below, so no
--     browser client can read or write these tables even with the public anon key.
--
-- TEXT/UUID COMPATIBILITY (hosted Supabase)
-- ----------------------------------------
-- The hosted project has TEXT users.id and documents.id columns, while older
-- local databases used UUID. Every policy compares the owner column and
-- auth.uid() as text (`auth.uid()::text = <owner>::text`). That works for both
-- column types, never casts stored identifiers to UUID, and avoids
-- "operator does not exist: uuid = text" on the hosted schema. RLS was already
-- enabled on 13 hosted tables with no policies because this file had never
-- been applied (empty migration history); this file adds the missing own-row
-- policies and the backend-only revokes.
--
-- TABLE CLASSIFICATION (23 tables)
-- --------------------------------
-- 14 user-owned tables get own-row policies:
--   users                     (owner column: id; SELECT only)
--   documents, summaries, quizzes, flashcard_sets, study_plans, streaks,
--   notes, question_sets, question_set_questions, study_sessions,
--   quiz_results, revision_sessions, revision_recommendations
--   (owner column: user_id)
--
-- 9 backend-only tables get RLS enabled, NO policies, and revoked privileges:
--   password_reset_tokens     (token hashes are credentials)
--   library_qualifications, library_subjects, library_topics,
--   library_resources         (shared read-only catalogue, served by the backend)
--   study_plan_sessions       (planner/calendar rows, served only by the backend)
--   concept_maps              (generated concept maps, served only by the backend)
--   mock_exams, mock_exam_attempts (mock exams and timed attempts, backend only)
--
-- Backend-only means exactly that: the backend uses the service-role key and
-- bypasses RLS; no direct PostgREST client gets a policy that would let it in.
-- ---------------------------------------------------------------------------


-- ---------------------------------------------------------------------------
-- 1. Preconditions — fail loudly, before changing anything
-- ---------------------------------------------------------------------------
do $$
declare
  required_tables text[] := array[
    'users',
    'documents',
    'summaries',
    'quizzes',
    'flashcard_sets',
    'study_plans',
    'streaks',
    'notes',
    'question_sets',
    'question_set_questions',
    'study_sessions',
    'study_plan_sessions',
    'concept_maps',
    'mock_exams',
    'mock_exam_attempts',
    'quiz_results',
    'revision_sessions',
    'revision_recommendations',
    'library_qualifications',
    'library_subjects',
    'library_topics',
    'library_resources',
    'password_reset_tokens'
  ];
  missing text;
begin
  select string_agg(name, ', ' order by name)
    into missing
    from unnest(required_tables) as name
   where to_regclass('public.' || name) is null;

  if missing is not null then
    raise exception
      'RLS not applied: missing table(s) in schema public: %. Run the hosted baseline and migrations 004 to 010 first (DEPLOYMENT_CHECKLIST.md section 3), then re-run this file. Nothing was changed.',
      missing;
  end if;

  select string_agg(t.tbl || '.' || t.col, ', ' order by t.tbl)
    into missing
    from (values
            ('users', 'id'),
            ('documents', 'user_id'),
            ('summaries', 'user_id'),
            ('quizzes', 'user_id'),
            ('flashcard_sets', 'user_id'),
            ('study_plans', 'user_id'),
            ('streaks', 'user_id'),
            ('notes', 'user_id'),
            ('question_sets', 'user_id'),
            ('question_set_questions', 'user_id'),
            ('study_sessions', 'user_id'),
            ('quiz_results', 'user_id'),
            ('revision_sessions', 'user_id'),
            ('revision_recommendations', 'user_id')
         ) as t(tbl, col)
   where not exists (
           select 1
             from information_schema.columns c
            where c.table_schema = 'public'
              and c.table_name = t.tbl
              and c.column_name = t.col
         );

  if missing is not null then
    raise exception
      'RLS not applied: missing ownership column(s): %. Every user-owned table needs its owner column before policies can be written. Nothing was changed.',
      missing;
  end if;

  if to_regprocedure('auth.uid()') is null then
    raise exception
      'RLS not applied: auth.uid() does not exist. This file targets Supabase (or a database with an auth schema providing uid()). Nothing was changed.';
  end if;

  select string_agg(required.rolname, ', ')
    into missing
    from unnest(array['anon', 'authenticated']) as required(rolname)
   where not exists (select 1 from pg_roles where rolname = required.rolname);

  if missing is not null then
    raise exception
      'RLS not applied: missing database role(s): %. Run this file against the Supabase project database. Nothing was changed.',
      missing;
  end if;
end
$$;


-- ---------------------------------------------------------------------------
-- 2. Unexpected-policy safeguards
-- ---------------------------------------------------------------------------
-- A permissive pre-existing policy such as `using (true)` would silently
-- defeat every own-row policy below, so this file refuses to run while one is
-- present instead of leaving it in place. Any policy on this list of tables
-- is unexpected unless it matches the names this file owns:
--
--   <table>_select_own_rows / _insert_own_rows / _update_own_rows /
--   _delete_own_rows
--
-- Backend-only tables may have NO policy at all: a single policy there would
-- grant direct access to data the backend serves exclusively.
--
-- If this aborts, inspect the names it lists with:
--
--   select tablename, policyname, cmd, roles, qual, with_check
--     from pg_policies
--    where schemaname = 'public'
--      and tablename = any (array['users', 'documents', 'summaries', 'quizzes',
--        'flashcard_sets', 'study_plans', 'streaks', 'notes', 'question_sets',
--        'question_set_questions', 'study_sessions', 'quiz_results',
--        'revision_sessions', 'revision_recommendations',
--        'library_qualifications', 'library_subjects', 'library_topics',
--        'library_resources', 'study_plan_sessions', 'concept_maps',
--        'password_reset_tokens'])
--    order by tablename, policyname;
--
-- Drop only the policies you recognise as obsolete (or that you created by
-- hand and want this file to replace), then re-run. This file never drops a
-- policy it does not own.
do $$
declare
  unexpected text;
begin
  select string_agg(p.tablename || '.' || p.policyname, ', ' order by p.tablename, p.policyname)
    into unexpected
    from pg_policies p
   where p.schemaname = 'public'
     and p.tablename = any (array[
       'users', 'documents', 'summaries', 'quizzes', 'flashcard_sets',
       'study_plans', 'streaks', 'notes', 'question_sets',
       'question_set_questions', 'study_sessions', 'quiz_results',
       'revision_sessions', 'revision_recommendations',
       'library_qualifications', 'library_subjects', 'library_topics',
       'library_resources', 'study_plan_sessions', 'concept_maps',
       'mock_exams', 'mock_exam_attempts', 'password_reset_tokens'
     ])
     and (
       -- backend-only tables: any policy is unexpected
       p.tablename in (
         'library_qualifications', 'library_subjects', 'library_topics',
         'library_resources', 'study_plan_sessions', 'concept_maps',
         'mock_exams', 'mock_exam_attempts', 'password_reset_tokens'
       )
       -- user-owned tables: only the names this file creates are expected
       or p.policyname !~ ('^' || p.tablename || '_(select|insert|update|delete)_own_rows$')
     );

  if unexpected is not null then
    raise exception
      'RLS not applied: unexpected pre-existing policy/policies: %. Inspect them (see the query above), drop any permissive or obsolete policy you recognise, then re-run. Nothing was changed.',
      unexpected;
  end if;
end
$$;


-- ---------------------------------------------------------------------------
-- 3. User-owned policies (own-row only)
-- ---------------------------------------------------------------------------
-- Manifest columns: table, owner column, allow insert, allow update, allow delete.
--
-- * users: SELECT only. There is deliberately no insert/update/delete policy:
--   a `for update using (auth.uid()::text = id::text)` policy would let a signed-in user
--   rewrite `role` (privilege escalation) or `password_hash`. Registration,
--   profile edits, role changes and deletion stay backend-only, where columns
--   are validated.
-- * quiz_results: no UPDATE. A completed attempt is immutable history; the
--   dashboard's accuracy figures are derived from these rows.
-- * everything else: standard own-row CRUD.
--
-- `auth.uid() is not null` is redundant in practice (NULL = x is never true)
-- but makes the intent explicit and keeps the policies safe if a future
-- function returns something other than NULL for anonymous requests.
do $$
declare
  spec record;
  policy_name text;
begin
  for spec in
    select *
      from (values
              ('users',                     'id',      false, false, false),
              ('documents',                 'user_id', true,  true,  true),
              ('summaries',                 'user_id', true,  true,  true),
              ('quizzes',                   'user_id', true,  true,  true),
              ('flashcard_sets',            'user_id', true,  true,  true),
              ('study_plans',               'user_id', true,  true,  true),
              ('streaks',                   'user_id', true,  true,  true),
              ('notes',                     'user_id', true,  true,  true),
              ('question_sets',             'user_id', true,  true,  true),
              ('question_set_questions',    'user_id', true,  true,  true),
              ('study_sessions',            'user_id', true,  true,  true),
              ('quiz_results',              'user_id', true,  false, true),
              ('revision_sessions',         'user_id', true,  true,  true),
              ('revision_recommendations',  'user_id', true,  true,  true)
           ) as t(tbl, owner_column, allow_insert, allow_update, allow_delete)
  loop
    execute format('alter table public.%I enable row level security', spec.tbl);
    execute format('revoke all on table public.%I from public, anon, authenticated', spec.tbl);

    policy_name := spec.tbl || '_select_own_rows';
    execute format('drop policy if exists %I on public.%I', policy_name, spec.tbl);
    execute format(
      'create policy %I on public.%I for select using (auth.uid() is not null and auth.uid()::text = %I::text)',
      policy_name, spec.tbl, spec.owner_column
    );

    if spec.allow_insert then
      policy_name := spec.tbl || '_insert_own_rows';
      execute format('drop policy if exists %I on public.%I', policy_name, spec.tbl);
      execute format(
        'create policy %I on public.%I for insert with check (auth.uid() is not null and auth.uid()::text = %I::text)',
        policy_name, spec.tbl, spec.owner_column
      );
    end if;

    if spec.allow_update then
      policy_name := spec.tbl || '_update_own_rows';
      execute format('drop policy if exists %I on public.%I', policy_name, spec.tbl);
      execute format(
        'create policy %I on public.%I for update using (auth.uid() is not null and auth.uid()::text = %I::text) with check (auth.uid() is not null and auth.uid()::text = %I::text)',
        policy_name, spec.tbl, spec.owner_column, spec.owner_column
      );
    end if;

    if spec.allow_delete then
      policy_name := spec.tbl || '_delete_own_rows';
      execute format('drop policy if exists %I on public.%I', policy_name, spec.tbl);
      execute format(
        'create policy %I on public.%I for delete using (auth.uid() is not null and auth.uid()::text = %I::text)',
        policy_name, spec.tbl, spec.owner_column
      );
    end if;
  end loop;
end
$$;


-- ---------------------------------------------------------------------------
-- 4. Backend-only tables + privileges for every table
-- ---------------------------------------------------------------------------
-- RLS with policies is only a filter for roles that hold table privileges.
-- Supabase's defaults grant ALL on public tables to anon and authenticated, so
-- enabling RLS alone would still leave the public anon key able to attempt
-- reads. Revoking closes the surface: direct PostgREST access fails with 42501.
--
-- These nine tables get no policy deliberately. `password_reset_tokens` holds
-- credential material; the four library_* tables are a shared catalogue that
-- only the backend serves, after filtering by status; `study_plan_sessions` is
-- read and written only through the authenticated planner API; `concept_maps`
-- is read and written only through the authenticated concept-map API.
do $$
declare
  tbl text;
begin
  foreach tbl in array array[
    'library_qualifications',
    'library_subjects',
    'library_topics',
    'library_resources',
    'study_plan_sessions',
    'concept_maps',
    'mock_exams',
    'mock_exam_attempts',
    'password_reset_tokens'
  ]
  loop
    execute format('alter table public.%I enable row level security', tbl);
    execute format('revoke all on table public.%I from public, anon, authenticated', tbl);
  end loop;
end
$$;

-- Do not add `force row level security`: the backend's service_role (and the
-- postgres table owner) has BYPASSRLS, which is what keeps application queries
-- working. FORCE would not change that, and would only matter if the backend
-- were switched to a role without BYPASSRLS — switch the key first.
--
-- NOTE: sequences and future tables are not covered by `revoke ... on table`.
-- Supabase grants the same privileges for newly created tables via default
-- privileges; if you add a table, add it to sections 1, 2 and 3/4 as well.
-- backend/tests/test_database_security.py fails if the backend's table list and
-- this file drift apart.


-- ---------------------------------------------------------------------------
-- 5. Verify — roll back the whole file if the final state is wrong
-- ---------------------------------------------------------------------------
-- (a) every one of the 23 tables has RLS enabled;
-- (b) every user-owned table has exactly the policies its manifest row allows;
-- (c) no backend-only table has a policy;
-- (d) neither anon nor authenticated holds a table privilege, directly or via PUBLIC.
do $$
declare
  required_tables text[] := array[
    'users', 'documents', 'summaries', 'quizzes', 'flashcard_sets',
    'study_plans', 'streaks', 'notes', 'question_sets',
    'question_set_questions', 'study_sessions', 'study_plan_sessions',
    'concept_maps', 'mock_exams', 'mock_exam_attempts',
    'quiz_results', 'revision_sessions', 'revision_recommendations',
    'library_qualifications', 'library_subjects', 'library_topics',
    'library_resources', 'password_reset_tokens'
  ];
  spec record;
  tbl text;
  backend_only text[] := array[
    'library_qualifications', 'library_subjects', 'library_topics',
    'library_resources', 'study_plan_sessions', 'concept_maps',
    'mock_exams', 'mock_exam_attempts', 'password_reset_tokens'
  ];
  bad text;
  actual_count integer;
  expected_count integer;
begin
  select string_agg(c.relname, ', ' order by c.relname)
    into bad
    from pg_class c
    join pg_namespace n on n.oid = c.relnamespace
   where n.nspname = 'public'
     and c.relname = any (required_tables)
     and not c.relrowsecurity;

  if bad is not null then
    raise exception 'RLS verification failed: row level security is not enabled on: %', bad;
  end if;

  for spec in
    select *
      from (values
              ('users',                     false, false, false),
              ('documents',                 true,  true,  true),
              ('summaries',                 true,  true,  true),
              ('quizzes',                   true,  true,  true),
              ('flashcard_sets',            true,  true,  true),
              ('study_plans',               true,  true,  true),
              ('streaks',                   true,  true,  true),
              ('notes',                     true,  true,  true),
              ('question_sets',             true,  true,  true),
              ('question_set_questions',    true,  true,  true),
              ('study_sessions',            true,  true,  true),
              ('quiz_results',              true,  false, true),
              ('revision_sessions',         true,  true,  true),
              ('revision_recommendations',  true,  true,  true)
           ) as t(tbl, allow_insert, allow_update, allow_delete)
  loop
    expected_count := 1
      + case when spec.allow_insert then 1 else 0 end
      + case when spec.allow_update then 1 else 0 end
      + case when spec.allow_delete then 1 else 0 end;

    select count(*)
      into actual_count
      from pg_policies
     where schemaname = 'public'
       and tablename = spec.tbl;

    if actual_count <> expected_count then
      raise exception 'RLS verification failed: % has % policies, expected %', spec.tbl, actual_count, expected_count;
    end if;
  end loop;

  foreach tbl in array backend_only
  loop
    select count(*)
      into actual_count
      from pg_policies
     where schemaname = 'public'
       and tablename = tbl;

    if actual_count <> 0 then
      raise exception 'RLS verification failed: backend-only table % has % policy/policies', tbl, actual_count;
    end if;
  end loop;

  select string_agg(g.table_name || ':' || g.privilege_type || ':' || g.grantee, ', ' order by g.table_name, g.privilege_type)
    into bad
    from information_schema.role_table_grants g
   where g.table_schema = 'public'
     and g.table_name = any (required_tables)
     and g.grantee in ('anon', 'authenticated');

  if bad is not null then
    raise exception 'RLS verification failed: direct-client table privileges remain: %', bad;
  end if;

  -- has_table_privilege is effective-privilege based, so this also catches a
  -- grant made to PUBLIC that information_schema does not report as anon/authenticated.
  foreach tbl in array required_tables
  loop
    if has_table_privilege('anon', format('public.%I', tbl), 'select')
       or has_table_privilege('anon', format('public.%I', tbl), 'insert')
       or has_table_privilege('anon', format('public.%I', tbl), 'update')
       or has_table_privilege('anon', format('public.%I', tbl), 'delete')
       or has_table_privilege('authenticated', format('public.%I', tbl), 'select')
       or has_table_privilege('authenticated', format('public.%I', tbl), 'insert')
       or has_table_privilege('authenticated', format('public.%I', tbl), 'update')
       or has_table_privilege('authenticated', format('public.%I', tbl), 'delete') then
      raise exception 'RLS verification failed: direct-client table privileges remain on %', tbl;
    end if;

    if not (
      has_table_privilege('service_role', format('public.%I', tbl), 'select')
      and has_table_privilege('service_role', format('public.%I', tbl), 'insert')
      and has_table_privilege('service_role', format('public.%I', tbl), 'update')
      and has_table_privilege('service_role', format('public.%I', tbl), 'delete')
    ) then
      raise exception 'RLS verification failed: service_role lacks privileges on %', tbl;
    end if;
  end loop;

  -- Password-reset RPC must remain restricted to service_role.
  if to_regprocedure('public.reset_user_password(text, text)') is not null then
    if has_function_privilege('anon', 'public.reset_user_password(text, text)', 'execute')
       or has_function_privilege('authenticated', 'public.reset_user_password(text, text)', 'execute') then
      raise exception 'RLS verification failed: anon or authenticated can execute reset_user_password.';
    end if;
    if not has_function_privilege('service_role', 'public.reset_user_password(text, text)', 'execute') then
      raise exception 'RLS verification failed: service_role cannot execute reset_user_password.';
    end if;
  end if;

  -- Owner columns must be type-compatible with users.id.
  if exists (
    select 1
      from information_schema.columns c
      join information_schema.columns u
        on u.table_schema = 'public' and u.table_name = 'users' and u.column_name = 'id'
     where c.table_schema = 'public'
       and c.table_name in (
         'documents', 'summaries', 'quizzes', 'flashcard_sets', 'study_plans',
         'streaks', 'notes', 'question_sets', 'question_set_questions',
         'study_sessions', 'quiz_results', 'revision_sessions',
         'revision_recommendations'
       )
       and c.column_name = 'user_id'
       and c.udt_name <> u.udt_name
  ) then
    raise exception 'RLS verification failed: a user-owned user_id column does not match users.id type.';
  end if;
end
$$;


-- ---------------------------------------------------------------------------
-- 6. Manual checks you can run afterwards
-- ---------------------------------------------------------------------------
-- (a) RLS flag per table:
--
--   select c.relname as table_name, c.relrowsecurity as rls_enabled
--     from pg_class c
--     join pg_namespace n on n.oid = c.relnamespace
--    where n.nspname = 'public'
--      and c.relname in ('users', 'documents', 'summaries', 'quizzes',
--        'flashcard_sets', 'study_plans', 'streaks', 'notes', 'question_sets',
--        'question_set_questions', 'study_sessions', 'quiz_results',
--        'revision_sessions', 'revision_recommendations',
--        'library_qualifications', 'library_subjects', 'library_topics',
--        'library_resources', 'study_plan_sessions', 'concept_maps',
--        'mock_exams', 'mock_exam_attempts', 'password_reset_tokens')
--    order by c.relname;
--
-- (b) Policy list:
--
--   select tablename, policyname, cmd, qual, with_check
--     from pg_policies
--    where schemaname = 'public'
--    order by tablename, policyname;
--
-- (c) Which role is the backend's key? Run from a shell holding the deployed
--     SUPABASE_URL / SUPABASE_KEY:
--
--   curl -s -o /dev/null -w '%{http_code}\n' \
--     "$SUPABASE_URL/rest/v1/users?select=id&limit=1" \
--     -H "apikey: $SUPABASE_KEY" -H "Authorization: Bearer $SUPABASE_KEY"
--
--   200 -> the key bypasses RLS (service_role or another BYPASSRLS role). This
--          is what this deployment needs.
--   401/403 with a 42501 "permission denied" body -> anon key; replace it
--          before deploying, do not disable RLS.
--   200 with `[]` -> anon/authenticated still holds privileges; replace the key.
--
-- (d) Direct-client access must be refused:
--
--   select has_table_privilege('anon', 'public.documents', 'select');          -- false
--   select has_table_privilege('authenticated', 'public.users', 'select');     -- false
--   select has_function_privilege('anon', 'public.reset_user_password(text, text)', 'execute');  -- false
--
--
-- ---------------------------------------------------------------------------
-- 7. Migrating to Supabase-native auth later (DO NOT run today)
-- ---------------------------------------------------------------------------
-- The backend issues its own JWTs, so nothing can present a Supabase
-- `authenticated` JWT and the policies in section 3 are dormant. If the app is
-- later moved to Supabase Auth (or to per-request clients minted with the
-- user's Supabase JWT), re-grant the privileges the policies govern, and only
-- those:
--
--   grant select, insert, update, delete on table public.documents             to authenticated;
--   grant select, insert, update, delete on table public.summaries             to authenticated;
--   grant select, insert, update, delete on table public.quizzes               to authenticated;
--   grant select, insert, update, delete on table public.flashcard_sets        to authenticated;
--   grant select, insert, update, delete on table public.study_plans           to authenticated;
--   grant select, insert, update, delete on table public.streaks               to authenticated;
--   grant select, insert, update, delete on table public.notes                 to authenticated;
--   grant select, insert, update, delete on table public.question_sets         to authenticated;
--   grant select, insert, update, delete on table public.question_set_questions to authenticated;
--   grant select, insert, update, delete on table public.study_sessions        to authenticated;
--   grant select, insert, delete         on table public.quiz_results          to authenticated;
--   grant select, insert, update, delete on table public.revision_sessions     to authenticated;
--   grant select, insert, update, delete on table public.revision_recommendations to authenticated;
--   grant select                         on table public.users                 to authenticated;
--
-- Never grant anything to `anon`. Never grant update on public.users (see the
-- privilege-escalation note in section 3). Never grant access to
-- password_reset_tokens or library_*; they stay backend-only. Supabase Auth
-- user ids must then be the same values as `users.id` / `<table>.user_id`,
-- otherwise the policies match nothing and every request returns empty.
--
-- Under that model the backend must also stop using the service-role key for
-- user requests: it should build a per-request client with the user's Supabase
-- JWT so `auth.uid()` is populated and RLS becomes the enforcement point.
