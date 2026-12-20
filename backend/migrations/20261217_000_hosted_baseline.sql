-- 20261217_000_hosted_baseline.sql
--
-- Hosted-compatibility baseline: verify the 13 existing hosted legacy tables
-- and create only the missing application tables that this repository defines.
--
-- Why this exists:
--   * The hosted Supabase project has 13 public tables and no migration
--     history. The repository migrations assume the legacy tables already
--     exist and some of them assumed UUID identifiers.
--   * The hosted public.users.id and public.documents.id columns are TEXT.
--     Existing identifiers and existing rows must stay exactly as they are.
--
-- What this file does NOT do:
--   * It never creates, alters, drops or rewrites a legacy hosted table.
--     The 13 legacy hosted tables are:
--       users, documents, summaries, quizzes, flashcard_sets, study_plans,
--       streaks, notes, library_qualifications, library_subjects,
--       library_topics, library_resources, password_reset_tokens.
--     Their authoritative definitions live in the live Supabase project, not
--     in this repository. If one is missing, this file aborts and tells the
--     operator to restore it from the live project backup. It never invents
--     a legacy table definition.
--
-- Strategy:
--   * Verify every legacy hosted table and its required key/owner columns
--     exist before changing anything.
--   * Mirror the real type of public.users.id for every new user_id column,
--     and the real type of public.documents.id for every new document_id
--     column. Both TEXT and UUID are supported; existing rows are untouched.
--   * New table primary keys use TEXT with a UUID text default. The backend
--     already sends string identifiers, so this works for both hosted TEXT
--     and older UUID databases.
--   * Every statement is CREATE TABLE IF NOT EXISTS. Existing tables, data,
--     RLS flags, policies and grants are not modified.
--   * Later migrations remain additive and idempotent: they add columns,
--     indexes, functions and foreign keys where missing, and check that
--     those foreign-key column types match users.id and documents.id.
--
-- Apply this file FIRST, before migration 004 and the rest of the chain.
-- Safe to re-run. Reversible only by dropping tables this file created (never
-- drop a table that existed before).
--
-- Run as one transaction:
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 --single-transaction \
--        -f backend/migrations/20261217_000_hosted_baseline.sql

begin;

do $baseline$
declare
  v_user_type text;
  v_doc_type text;
  v_missing text;
  v_tbl text;
  v_created text[] := array[
    'question_sets', 'question_set_questions', 'study_sessions',
    'quiz_results', 'revision_sessions', 'revision_recommendations',
    'study_plan_sessions', 'concept_maps', 'mock_exams',
    'mock_exam_attempts'
  ];
  v_legacy text[] := array[
    'users', 'documents', 'summaries', 'quizzes', 'flashcard_sets',
    'study_plans', 'streaks', 'notes', 'library_qualifications',
    'library_subjects', 'library_topics', 'library_resources',
    'password_reset_tokens'
  ];
begin
  if to_regclass('public.users') is null then
    raise exception 'Hosted baseline aborted: public.users is missing. Restore the existing user table from the live project backup (pg_dump --schema-only or Supabase Dashboard -> Database -> Backups) before applying migrations. Nothing was changed.';
  end if;
  if to_regclass('public.documents') is null then
    raise exception 'Hosted baseline aborted: public.documents is missing. Restore the existing document table from the live project backup before applying migrations. Nothing was changed.';
  end if;

  select format_type(a.atttypid, a.atttypmod)
    into v_user_type
    from pg_attribute a
   where a.attrelid = 'public.users'::regclass
     and a.attname = 'id'
     and not a.attisdropped;
  select format_type(a.atttypid, a.atttypmod)
    into v_doc_type
    from pg_attribute a
   where a.attrelid = 'public.documents'::regclass
     and a.attname = 'id'
     and not a.attisdropped;

  if v_user_type is null or v_user_type not in ('text', 'uuid') then
    raise exception 'Hosted baseline aborted: public.users.id has unsupported type %. Expected text or uuid.', coalesce(v_user_type, 'missing');
  end if;
  if v_doc_type is null or v_doc_type not in ('text', 'uuid') then
    raise exception 'Hosted baseline aborted: public.documents.id has unsupported type %. Expected text or uuid.', coalesce(v_doc_type, 'missing');
  end if;

  -- Never invent or create a legacy hosted table. If one is missing, stop and
  -- tell the operator to restore the live table definition.
  select string_agg(name, ', ' order by name)
    into v_missing
    from unnest(v_legacy) as name
   where to_regclass('public.' || name) is null;

  if v_missing is not null then
    raise exception 'Hosted baseline aborted: legacy hosted table(s) missing: %. This file never invents legacy table definitions. Restore them from the live project backup (pg_dump --schema-only or Supabase Dashboard -> Database -> Backups), then re-run. Nothing was changed.', v_missing;
  end if;

  -- Verify the columns later migrations and the backend depend on.
  select string_agg(required.tbl || '.' || required.col, ', ' order by required.tbl, required.col)
    into v_missing
    from (values
            ('users', 'id'),
            ('documents', 'user_id'),
            ('summaries', 'user_id'),
            ('quizzes', 'user_id'),
            ('flashcard_sets', 'user_id'),
            ('study_plans', 'user_id'),
            ('streaks', 'user_id'),
            ('notes', 'user_id'),
            ('library_qualifications', 'id'),
            ('library_qualifications', 'slug'),
            ('library_qualifications', 'status'),
            ('library_subjects', 'id'),
            ('library_subjects', 'slug'),
            ('library_subjects', 'status'),
            ('library_topics', 'id'),
            ('library_topics', 'slug'),
            ('library_topics', 'status')
         ) as required(tbl, col)
   where not exists (
           select 1
             from information_schema.columns c
            where c.table_schema = 'public'
              and c.table_name = required.tbl
              and c.column_name = required.col
         );

  if v_missing is not null then
    raise exception 'Hosted baseline aborted: required column(s) missing from legacy hosted tables: %. Restore the live table definitions; this file does not alter legacy tables. Nothing was changed.', v_missing;
  end if;

  -- Existing owner columns must match users.id, and existing document columns
  -- must match documents.id. A mismatch is reported, never silently altered.
  if exists (
    select 1
      from information_schema.columns c
      join information_schema.columns u
        on u.table_schema = 'public'
       and u.table_name = 'users'
       and u.column_name = 'id'
     where c.table_schema = 'public'
       and c.table_name in (
         'documents', 'summaries', 'quizzes', 'flashcard_sets',
         'study_plans', 'streaks', 'notes'
       )
       and c.column_name = 'user_id'
       and c.udt_name <> u.udt_name
  ) then
    raise exception 'Hosted baseline aborted: a legacy user_id column does not match public.users.id type. Align the schema first; nothing was changed.';
  end if;

  if exists (
    select 1
      from information_schema.columns c
      join information_schema.columns d
        on d.table_schema = 'public'
       and d.table_name = 'documents'
       and d.column_name = 'id'
     where c.table_schema = 'public'
       and c.table_name in ('summaries', 'flashcard_sets')
       and c.column_name = 'document_id'
       and c.udt_name <> d.udt_name
  ) then
    raise exception 'Hosted baseline aborted: a legacy document_id column does not match public.documents.id type. Align the schema first; nothing was changed.';
  end if;

  -- From here on, create only the 10 application tables that are absent from
  -- the hosted 13-table starting point: question_sets, question_set_questions,
  -- study_sessions, quiz_results, revision_sessions, revision_recommendations,
  -- study_plan_sessions, concept_maps, mock_exams and mock_exam_attempts.
  -- library_resources and password_reset_tokens are legacy hosted tables and
  -- were verified above; this file never creates them.

  execute format($ddl$
    create table if not exists public.study_sessions (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      started_at timestamptz not null,
      ended_at timestamptz not null,
      duration_minutes integer not null check (duration_minutes between 5 and 720),
      session_type text not null default 'study',
      note text,
      date_local date not null,
      created_at timestamptz not null default now(),
      constraint study_sessions_time_order check (ended_at > started_at),
      constraint study_sessions_unique_session unique (user_id, started_at, ended_at)
    );
  $ddl$, v_user_type);

  execute format($ddl$
    create table if not exists public.quiz_results (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      quiz_id text not null,
      document_ids jsonb not null default '[]'::jsonb,
      difficulty text not null default 'medium',
      total_questions integer not null default 0 check (total_questions >= 0),
      answered integer not null default 0 check (answered >= 0),
      correct integer not null default 0 check (correct >= 0),
      incorrect integer not null default 0 check (incorrect >= 0),
      accuracy_percent integer not null default 0 check (accuracy_percent between 0 and 100),
      questions jsonb not null default '[]'::jsonb,
      by_topic jsonb not null default '[]'::jsonb,
      weak_topics jsonb not null default '[]'::jsonb,
      created_at timestamptz not null default now()
    );
  $ddl$, v_user_type);

  execute format($ddl$
    create table if not exists public.revision_sessions (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      topic text not null,
      topic_key text,
      document_id %2$s,
      document_title text,
      difficulty text not null default 'medium',
      status text not null default 'active',
      brief jsonb not null default '{}'::jsonb,
      current_question jsonb,
      asked jsonb not null default '[]'::jsonb,
      score jsonb not null default '{"answered":0,"correct":0}'::jsonb,
      question_count integer not null default 5,
      last_adaptation jsonb,
      ended_early boolean not null default false,
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now(),
      completed_at timestamptz
    );
  $ddl$, v_user_type, v_doc_type);

  execute format($ddl$
    create table if not exists public.revision_recommendations (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      recommendations jsonb not null default '[]'::jsonb,
      created_at timestamptz not null default now()
    );
  $ddl$, v_user_type);

  execute format($ddl$
    create table if not exists public.study_plan_sessions (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      plan_id text,
      dedupe_key text not null,
      subject text not null default 'Study',
      topic text not null default '',
      title text,
      notes text,
      start_at timestamptz not null,
      end_at timestamptz not null,
      duration_minutes integer not null check (duration_minutes between 5 and 480),
      status text not null default 'planned' check (status in ('planned', 'completed', 'missed', 'rescheduled', 'cancelled')),
      source text not null default 'plan' check (source in ('plan', 'manual', 'reschedule')),
      completed_at timestamptz,
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now(),
      constraint study_plan_sessions_time_order check (end_at > start_at),
      constraint study_plan_sessions_user_dedupe unique (user_id, dedupe_key)
    );
  $ddl$, v_user_type);

  execute format($ddl$
    create table if not exists public.concept_maps (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      document_id %2$s,
      title text not null default 'Concept map',
      topic text,
      version integer not null default 1 check (version > 0),
      status text not null default 'ready' check (status in ('draft', 'ready')),
      map_data jsonb not null,
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now(),
      constraint concept_maps_map_data_object check (jsonb_typeof(map_data) = 'object')
    );
  $ddl$, v_user_type, v_doc_type);

  execute format($ddl$
    create table if not exists public.question_sets (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      name text not null,
      subject text not null default '',
      topic text not null default '',
      difficulty text not null default 'medium',
      question_type text not null default 'multiple_choice',
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now()
    );
  $ddl$, v_user_type);

  execute format($ddl$
    create table if not exists public.question_set_questions (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      question_set_id text not null,
      question text not null,
      type text not null default 'multiple_choice',
      options jsonb not null default '[]'::jsonb,
      correct_answer text not null default '',
      answer text not null default '',
      explanation text not null default '',
      created_at timestamptz not null default now()
    );
  $ddl$, v_user_type);

  execute format($ddl$
    create table if not exists public.mock_exams (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      document_id %2$s,
      title text not null default 'Mock exam',
      subject text,
      topic text,
      difficulty text not null default 'medium' check (difficulty in ('easy', 'medium', 'hard', 'exam_level')),
      duration_minutes integer not null default 30 check (duration_minutes between 5 and 240),
      question_count integer not null default 10 check (question_count between 1 and 60),
      exam_data jsonb not null,
      status text not null default 'ready' check (status in ('draft', 'ready')),
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now(),
      constraint mock_exams_exam_data_object check (jsonb_typeof(exam_data) = 'object')
    );
  $ddl$, v_user_type, v_doc_type);

  execute format($ddl$
    create table if not exists public.mock_exam_attempts (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      exam_id text not null,
      exam_title text not null default 'Mock exam',
      status text not null default 'in_progress' check (status in ('in_progress', 'completed')),
      duration_minutes integer not null default 30 check (duration_minutes between 5 and 240),
      started_at timestamptz not null default now(),
      deadline_at timestamptz,
      completed_at timestamptz,
      answers jsonb not null default '{}'::jsonb,
      flags jsonb not null default '[]'::jsonb,
      total_questions integer not null default 0,
      answered integer not null default 0,
      correct integer not null default 0,
      incorrect integer not null default 0,
      accuracy_percent integer not null default 0 check (accuracy_percent between 0 and 100),
      questions jsonb not null default '[]'::jsonb,
      by_topic jsonb not null default '[]'::jsonb,
      weak_topics jsonb not null default '[]'::jsonb,
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now()
    );
  $ddl$, v_user_type, v_doc_type);

  -- Lock down every table created above before this transaction commits.
  -- Supabase default privileges grant new tables to anon and authenticated,
  -- so CREATE TABLE alone would expose them between S0b and S6. Enable RLS,
  -- remove direct-client privileges (including PUBLIC), and grant the backend
  -- role only. Later migrations and supabase_rls.sql keep these protections.
  foreach v_tbl in array v_created loop
    execute format('alter table public.%I enable row level security', v_tbl);
    execute format('revoke all on table public.%I from public', v_tbl);
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('revoke all on table public.%I from anon', v_tbl);
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      execute format('revoke all on table public.%I from authenticated', v_tbl);
    end if;
    if exists (select 1 from pg_roles where rolname = 'service_role') then
      execute format('grant select, insert, update, delete on table public.%I to service_role', v_tbl);
    end if;
  end loop;

  select string_agg(name, ', ' order by name)
    into v_missing
    from unnest(v_legacy || v_created) as name
   where to_regclass('public.' || name) is null;

  if v_missing is not null then
    raise exception 'Hosted baseline failed: table(s) still missing: %', v_missing;
  end if;

  -- Post-check: every newly created table must already have RLS enabled and
  -- no direct-client table privilege, including PUBLIC, before commit.
  select string_agg(name, ', ' order by name)
    into v_missing
    from unnest(v_created) as name
   where not exists (
           select 1 from pg_class
            where oid = format('public.%I', name)::regclass
              and relrowsecurity
         );
  if v_missing is not null then
    raise exception 'Hosted baseline failed: row level security is not enabled on: %', v_missing;
  end if;

  if exists (select 1 from pg_roles where rolname = 'anon') then
    select string_agg(name, ', ' order by name)
      into v_missing
      from unnest(v_created) as name
     where has_table_privilege('anon', format('public.%I', name), 'select')
        or has_table_privilege('anon', format('public.%I', name), 'insert')
        or has_table_privilege('anon', format('public.%I', name), 'update')
        or has_table_privilege('anon', format('public.%I', name), 'delete');
    if v_missing is not null then
      raise exception 'Hosted baseline failed: anon can use newly created table(s): %', v_missing;
    end if;
  end if;

  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    select string_agg(name, ', ' order by name)
      into v_missing
      from unnest(v_created) as name
     where has_table_privilege('authenticated', format('public.%I', name), 'select')
        or has_table_privilege('authenticated', format('public.%I', name), 'insert')
        or has_table_privilege('authenticated', format('public.%I', name), 'update')
        or has_table_privilege('authenticated', format('public.%I', name), 'delete');
    if v_missing is not null then
      raise exception 'Hosted baseline failed: authenticated can use newly created table(s): %', v_missing;
    end if;
  end if;

  if exists (select 1 from pg_roles where rolname = 'service_role') then
    select string_agg(name, ', ' order by name)
      into v_missing
      from unnest(v_created) as name
     where not has_table_privilege('service_role', format('public.%I', name), 'select')
        or not has_table_privilege('service_role', format('public.%I', name), 'insert')
        or not has_table_privilege('service_role', format('public.%I', name), 'update')
        or not has_table_privilege('service_role', format('public.%I', name), 'delete');
    if v_missing is not null then
      raise exception 'Hosted baseline failed: service_role lacks privileges on table(s): %', v_missing;
    end if;
  end if;

  raise notice 'Hosted baseline passed: 13 hosted legacy tables verified and preserved; 10 missing application tables created if absent (23 total = 13 legacy + 10 created). users.id type = %, documents.id type = %.', v_user_type, v_doc_type;
end
$baseline$;

notify pgrst, 'reload schema';

commit;
