-- ---------------------------------------------------------------------------
-- Wave 3 migration 003 — read-only deployment preflight
-- ---------------------------------------------------------------------------
-- Answers one question before anything is deployed or locked down: does this
-- database have the 19 tables, the columns and the index the backend needs at
-- this point (13 hosted legacy tables + 6 tables created by the hosted
-- baseline: question_sets, question_set_questions, study_sessions,
-- quiz_results, revision_sessions, revision_recommendations)? Migrations 005
-- to 010 add the remaining 5 tables (rate_limit_buckets, study_plan_sessions,
-- concept_maps, mock_exams, mock_exam_attempts) for 24 tables in total.
--
-- THIS FILE WRITES NOTHING. It contains no INSERT, UPDATE, DELETE, DDL or
-- GRANT, and it reads no user rows: only catalogs (pg_class, pg_index,
-- pg_roles, information_schema) and one aggregate over `users.email` that
-- returns counts. It is therefore safe to run first, from the Supabase SQL
-- editor, even before the backend has been switched to the service-role key.
--
-- It fails loudly and atomically when something is missing, listing exactly
-- what, and changes nothing either way. Run it again after applying migrations
-- 004, 001 and 002; it is also the checkpoint after a restore.
--
-- Order (DEPLOYMENT_CHECKLIST.md section 3):
--   20261217_000_hosted_baseline.sql
--   004_create_wave3_tables.sql
--   Render SUPABASE_KEY -> service_role
--   001_password_reset_hardening.sql
--   002_users_email_unique.sql
--   003_required_tables.sql          <-- this file
--   005..010
--   supabase_rls.sql
--   notify pgrst, 'reload schema';
--
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 --single-transaction \
--        -f backend/migrations/20261124_003_required_tables.sql
-- ---------------------------------------------------------------------------

do $$
declare
  -- The 19 tables that must exist at S5 (after the baseline, 004, 001 and 002).
  -- The other 15 entries shared with backend/supabase_rls.sql (rate_limit_buckets
  -- aside) are created later by 005 to 010 and are checked there and by the RLS
  -- script. Keep this list in sync with the preflight documentation.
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
  missing_columns text;
  v_version integer := current_setting('server_version_num')::integer;
begin
  -- -------------------------------------------------------------------------
  -- 0. Server version
  -- -------------------------------------------------------------------------
  -- The SQL in this branch is written for PostgreSQL 15-18. Supabase runs 15
  -- or 17 (17 is the current default for new projects). Anything older cannot
  -- run the RLS/migration files reliably, so refuse rather than half-apply.
  if v_version < 150000 then
    raise exception
      'Preflight failed: PostgreSQL % detected; these migrations require 15 or newer.',
      current_setting('server_version');
  end if;

  -- -------------------------------------------------------------------------
  -- 1. All 19 tables exist
  -- -------------------------------------------------------------------------
  select string_agg(name, ', ' order by name)
    into missing
    from unnest(required_tables) as name
   where to_regclass('public.' || name) is null;

  if missing is not null then
    raise exception
      'Preflight failed: % of 19 required tables are missing from schema public: %. Nothing was changed. Apply backend/migrations/20261217_000_hosted_baseline.sql and backend/migrations/20261124_004_create_wave3_tables.sql for the new tables; the legacy tables must be restored from the live project schema (Supabase Dashboard -> Database -> Backups, or pg_dump --schema-only).',
      (select count(*) from unnest(required_tables) as name where to_regclass('public.' || name) is null),
      missing;
  end if;

  -- -------------------------------------------------------------------------
  -- 2. The columns the backend actually writes or reads
  -- -------------------------------------------------------------------------
  -- Only high-confidence columns are listed: one missing entry here is a
  -- guaranteed runtime failure, not a style preference. `users.daily_study_goal`
  -- and the `study_sessions` columns come from migration 004;
  -- `password_changed_at`, `used_at` and the reset token columns come from 001.
  select string_agg(t.tbl || '.' || t.col, ', ' order by t.tbl, t.col)
    into missing_columns
    from (values
            ('users', 'id'),
            ('users', 'email'),
            ('users', 'password_hash'),
            ('users', 'name'),
            ('users', 'onboarded'),
            ('users', 'created_at'),
            ('users', 'password_changed_at'),
            ('users', 'daily_study_goal'),
            ('documents', 'id'),
            ('documents', 'user_id'),
            ('documents', 'original_filename'),
            ('documents', 'storage_path'),
            ('documents', 'content_type'),
            ('documents', 'size'),
            ('documents', 'extracted_text'),
            ('documents', 'is_deleted'),
            ('documents', 'created_at'),
            ('summaries', 'id'),
            ('summaries', 'user_id'),
            ('summaries', 'document_id'),
            ('quizzes', 'id'),
            ('quizzes', 'user_id'),
            ('quizzes', 'document_ids'),
            ('quizzes', 'quiz_data'),
            ('quizzes', 'difficulty'),
            ('quizzes', 'created_at'),
            ('flashcard_sets', 'id'),
            ('flashcard_sets', 'user_id'),
            ('study_plans', 'id'),
            ('study_plans', 'user_id'),
            ('streaks', 'id'),
            ('streaks', 'user_id'),
            ('notes', 'id'),
            ('notes', 'user_id'),
            ('question_sets', 'id'),
            ('question_sets', 'user_id'),
            ('question_set_questions', 'id'),
            ('question_set_questions', 'user_id'),
            ('question_set_questions', 'question_set_id'),
            ('study_sessions', 'id'),
            ('study_sessions', 'user_id'),
            ('study_sessions', 'started_at'),
            ('study_sessions', 'ended_at'),
            ('study_sessions', 'duration_minutes'),
            ('study_sessions', 'date_local'),
            ('quiz_results', 'id'),
            ('quiz_results', 'user_id'),
            ('quiz_results', 'quiz_id'),
            ('quiz_results', 'document_ids'),
            ('quiz_results', 'difficulty'),
            ('quiz_results', 'total_questions'),
            ('quiz_results', 'answered'),
            ('quiz_results', 'correct'),
            ('quiz_results', 'incorrect'),
            ('quiz_results', 'accuracy_percent'),
            ('quiz_results', 'questions'),
            ('quiz_results', 'by_topic'),
            ('quiz_results', 'weak_topics'),
            ('quiz_results', 'created_at'),
            ('revision_sessions', 'id'),
            ('revision_sessions', 'user_id'),
            ('revision_sessions', 'topic'),
            ('revision_sessions', 'status'),
            ('revision_sessions', 'brief'),
            ('revision_sessions', 'current_question'),
            ('revision_sessions', 'asked'),
            ('revision_sessions', 'score'),
            ('revision_sessions', 'question_count'),
            ('revision_sessions', 'created_at'),
            ('revision_sessions', 'updated_at'),
            ('revision_recommendations', 'id'),
            ('revision_recommendations', 'user_id'),
            ('revision_recommendations', 'recommendations'),
            ('revision_recommendations', 'created_at'),
            ('library_qualifications', 'id'),
            ('library_qualifications', 'slug'),
            ('library_qualifications', 'status'),
            ('library_subjects', 'id'),
            ('library_subjects', 'slug'),
            ('library_subjects', 'status'),
            ('library_topics', 'id'),
            ('library_topics', 'slug'),
            ('library_topics', 'status'),
            ('library_resources', 'id'),
            ('library_resources', 'slug'),
            ('library_resources', 'status'),
            ('password_reset_tokens', 'id'),
            ('password_reset_tokens', 'user_id'),
            ('password_reset_tokens', 'token_hash'),
            ('password_reset_tokens', 'expires_at'),
            ('password_reset_tokens', 'used_at'),
            ('password_reset_tokens', 'created_at')
         ) as t(tbl, col)
   where not exists (
           select 1
             from information_schema.columns c
            where c.table_schema = 'public'
              and c.table_name = t.tbl
              and c.column_name = t.col
         );

  if missing_columns is not null then
    raise exception
      'Preflight failed: missing required column(s): %. Nothing was changed. Apply migrations 004 (new tables) and 001 (password reset) before deploying the backend.',
      missing_columns;
  end if;

  -- The reset token owner must have the same type as the user id, otherwise the
  -- reset RPC fails at call time rather than here.
  if exists (
    select 1
      from information_schema.columns token_col
      join information_schema.columns user_col
        on user_col.table_schema = 'public'
       and user_col.table_name = 'users'
       and user_col.column_name = 'id'
     where token_col.table_schema = 'public'
       and token_col.table_name = 'password_reset_tokens'
       and token_col.column_name = 'user_id'
       and token_col.udt_name <> user_col.udt_name
  ) then
    raise exception
      'Preflight failed: password_reset_tokens.user_id and users.id have different types. Nothing was changed.';
  end if;

  -- -------------------------------------------------------------------------
  -- 3. The case-insensitive unique email index (migration 002)
  -- -------------------------------------------------------------------------
  if not exists (
    select 1
      from pg_index i
      join pg_class c on c.oid = i.indexrelid
      join pg_namespace n on n.oid = c.relnamespace
     where n.nspname = 'public'
       and c.relname = 'users_email_normalized_key'
       and i.indisunique
  ) then
    raise exception
      'Preflight failed: users_email_normalized_key is missing or not unique. Nothing was changed. Apply backend/migrations/20261124_002_users_email_unique.sql.';
  end if;

  -- -------------------------------------------------------------------------
  -- 4. Duplicate normalized emails (counts only, never addresses)
  -- -------------------------------------------------------------------------
  -- The unique index already makes this impossible; this is a belt-and-braces
  -- check that a restore did not leave the index dropped while data collides.
  declare
    v_duplicate_groups integer;
  begin
    select count(*)
      into v_duplicate_groups
      from (
        select lower(btrim(email))
          from public.users
         where email is not null
         group by 1
        having count(*) > 1
      ) as d;

    if v_duplicate_groups > 0 then
      raise exception
        'Preflight failed: % duplicate normalized email group(s) exist although the unique index is present. Nothing was changed; inspect them before deploying.',
        v_duplicate_groups;
    end if;
  end;

  -- -------------------------------------------------------------------------
  -- 5. Supabase roles and the reset RPC privileges (migration 001)
  -- -------------------------------------------------------------------------
  if not exists (select 1 from pg_roles where rolname = 'service_role') then
    raise exception
      'Preflight failed: the service_role database role does not exist. This file targets the Supabase project database. Nothing was changed.';
  end if;

  if not exists (select 1 from pg_roles where rolname = 'anon') then
    raise exception
      'Preflight failed: the anon database role does not exist. This file targets the Supabase project database. Nothing was changed.';
  end if;

  if to_regprocedure('public.reset_user_password(text, text)') is null then
    raise exception
      'Preflight failed: public.reset_user_password(text, text) is missing. Nothing was changed. Apply backend/migrations/20261124_001_password_reset_hardening.sql.';
  end if;

  if has_function_privilege('anon', 'public.reset_user_password(text, text)', 'execute') then
    raise exception
      'Preflight failed: anon can still execute reset_user_password. Nothing was changed. Apply migration 001.';
  end if;

  if not has_function_privilege('service_role', 'public.reset_user_password(text, text)', 'execute') then
    raise exception
      'Preflight failed: service_role cannot execute reset_user_password, so password reset would fail after deploy. Nothing was changed. Apply migration 001.';
  end if;

  -- service_role must be able to use every table; it is the backend's key.
  select string_agg(name, ', ' order by name)
    into missing
    from unnest(required_tables) as name
   where not has_table_privilege('service_role', 'public.' || name, 'select')
      or not has_table_privilege('service_role', 'public.' || name, 'insert')
      or not has_table_privilege('service_role', 'public.' || name, 'update')
      or not has_table_privilege('service_role', 'public.' || name, 'delete');

  if missing is not null then
    raise exception
      'Preflight failed: service_role lacks table privileges on: %. Nothing was changed. Restore the default Supabase grants before deploying.',
      missing;
  end if;

  raise notice
    'Preflight passed: 19/19 tables present, required columns present, users_email_normalized_key unique, no duplicate emails, reset RPC executable by service_role only. PostgreSQL %.',
    current_setting('server_version');
end
$$;
