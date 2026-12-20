-- ---------------------------------------------------------------------------
-- Wave 3 migration 004 — create the application tables this branch owns
-- ---------------------------------------------------------------------------
-- The live project already has the legacy tables (users, documents, summaries,
-- quizzes, flashcard_sets, study_plans, streaks, notes, question_sets,
-- question_set_questions, library_*). Their authoritative definitions live in
-- the Supabase project, not in this repository, so this migration does NOT
-- invent DDL for them: it would either be a silent no-op or, on a fresh
-- project, create a table with the wrong shape.
--
-- Migration 20261217_000_hosted_baseline.sql verifies the existing legacy
-- hosted tables (it never creates or alters them) and creates missing
-- repository-owned tables, using the real TEXT/UUID type of users.id and
-- documents.id. This file remains additive and idempotent: it creates the four
-- tables this branch owns if they are still missing, mirrors the real id types
-- of users/documents, and adds users.daily_study_goal.
--
-- TEXT/UUID compatibility:
--   * Hosted public.users.id and public.documents.id are TEXT.
--   * New tables mirror those column types exactly. No existing identifier is
--     changed or cast. Backend-generated UUID strings are valid values in
--     both TEXT and UUID columns.
--   * New table primary keys use TEXT with a UUID text default, which accepts
--     every identifier the backend already sends. quiz_id is TEXT because it
--     is a history snapshot, not a foreign key.
--
-- No policy is created here: RLS and every policy are owned by
-- `backend/supabase_rls.sql`, which runs afterwards and refuses to run if a
-- policy it does not own is present.
--
-- SAFE TO RE-RUN AND SAFE ON A LIVE DATABASE. Every statement is
-- `create table/index if not exists` or `add column if not exists`; nothing is
-- dropped, renamed, rewritten or deleted, and an existing table with extra
-- columns is left exactly as it is.
-- ---------------------------------------------------------------------------

begin;

do $wave3$
declare
  v_user_type text;
  v_doc_type text;
begin
  if to_regclass('public.users') is null then
    raise exception 'Wave 3 migration aborted: public.users is missing. Restore the legacy table from the live project backup and run 20261217_000_hosted_baseline.sql first.';
  end if;
  if to_regclass('public.documents') is null then
    raise exception 'Wave 3 migration aborted: public.documents is missing. Restore the legacy table from the live project backup and run 20261217_000_hosted_baseline.sql first.';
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
    raise exception 'Wave 3 migration aborted: public.users.id must be text or uuid (found %).', coalesce(v_user_type, 'missing');
  end if;
  if v_doc_type is null or v_doc_type not in ('text', 'uuid') then
    raise exception 'Wave 3 migration aborted: public.documents.id must be text or uuid (found %).', coalesce(v_doc_type, 'missing');
  end if;

  -- 1. quiz_results
  -- id accepts the backend-derived UUID string; quiz_id is text so hosted
  -- TEXT quiz ids are preserved and no foreign key blocks history retention.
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
  $ddl$, v_user_type, v_doc_type);

  execute format('create index if not exists idx_quiz_results_user_created on public.quiz_results (user_id, created_at desc)');
  execute format('create index if not exists idx_quiz_results_quiz on public.quiz_results (quiz_id)');

  -- 2. revision_sessions
  -- current_question stores the answer key, so it is never returned to the
  -- browser until the question has been answered. user_id and document_id
  -- mirror the real users/documents key types.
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

  execute format('create index if not exists idx_revision_sessions_user_created on public.revision_sessions (user_id, created_at desc)');
  execute format('create index if not exists idx_revision_sessions_user_status on public.revision_sessions (user_id, status)');

  -- 3. revision_recommendations
  execute format($ddl$
    create table if not exists public.revision_recommendations (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null,
      recommendations jsonb not null default '[]'::jsonb,
      created_at timestamptz not null default now()
    );
  $ddl$, v_user_type, v_doc_type);

  execute format('create index if not exists idx_revision_recommendations_user_created on public.revision_recommendations (user_id, created_at desc)');

  -- 4. study_sessions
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
  $ddl$, v_user_type, v_doc_type);

  execute format('create index if not exists idx_study_sessions_user_started on public.study_sessions (user_id, started_at desc)');
  execute format('create index if not exists idx_study_sessions_date_local on public.study_sessions (user_id, date_local)');

  alter table public.users
    add column if not exists daily_study_goal integer not null default 60
    check (daily_study_goal between 15 and 720);

  -- Lock down the four tables immediately, in this same transaction, so they
  -- are never exposed to direct clients before the RLS script. Supabase
  -- default privileges grant new tables to anon and authenticated; remove
  -- those grants (including PUBLIC) and enable RLS at creation time.
  declare
    v_sec_table text;
  begin
    foreach v_sec_table in array array[
      'quiz_results', 'revision_sessions',
      'revision_recommendations', 'study_sessions'
    ]
    loop
      execute format('alter table public.%I enable row level security', v_sec_table);
      execute format('revoke all on table public.%I from public', v_sec_table);
      if exists (select 1 from pg_roles where rolname = 'anon') then
        execute format('revoke all on table public.%I from anon', v_sec_table);
      end if;
      if exists (select 1 from pg_roles where rolname = 'authenticated') then
        execute format('revoke all on table public.%I from authenticated', v_sec_table);
      end if;
      if exists (select 1 from pg_roles where rolname = 'service_role') then
        execute format('grant select, insert, update, delete on table public.%I to service_role', v_sec_table);
      end if;
    end loop;
  end;

  -- Post-check: roll back if a table or the new column is missing.
  declare
    v_missing text;
  begin
    select string_agg(name, ', ' order by name)
      into v_missing
      from unnest(array[
             'quiz_results', 'revision_sessions',
             'revision_recommendations', 'study_sessions'
           ]) as name
     where to_regclass('public.' || name) is null;

    if v_missing is not null then
      raise exception 'Wave 3 table creation failed: missing table(s) after the migration: %. Nothing was kept.', v_missing;
    end if;

    if not exists (
      select 1 from information_schema.columns
       where table_schema = 'public' and table_name = 'users'
         and column_name = 'daily_study_goal'
    ) then
      raise exception 'Wave 3 table creation failed: users.daily_study_goal is missing. Nothing was kept.';
    end if;

    -- Post-check security state before commit.
    select string_agg(name, ', ' order by name)
      into v_missing
      from unnest(array[
             'quiz_results', 'revision_sessions',
             'revision_recommendations', 'study_sessions'
           ]) as name
     where not exists (
             select 1 from pg_class
              where oid = format('public.%I', name)::regclass
                and relrowsecurity
           );
    if v_missing is not null then
      raise exception 'Wave 3 table creation failed: row level security is not enabled on: %. Nothing was kept.', v_missing;
    end if;

    if exists (select 1 from pg_roles where rolname = 'anon') then
      select string_agg(name, ', ' order by name)
        into v_missing
        from unnest(array[
               'quiz_results', 'revision_sessions',
               'revision_recommendations', 'study_sessions'
             ]) as name
       where has_table_privilege('anon', format('public.%I', name), 'select')
          or has_table_privilege('anon', format('public.%I', name), 'insert')
          or has_table_privilege('anon', format('public.%I', name), 'update')
          or has_table_privilege('anon', format('public.%I', name), 'delete');
      if v_missing is not null then
        raise exception 'Wave 3 table creation failed: anon can use table(s): %. Nothing was kept.', v_missing;
      end if;
    end if;

    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      select string_agg(name, ', ' order by name)
        into v_missing
        from unnest(array[
               'quiz_results', 'revision_sessions',
               'revision_recommendations', 'study_sessions'
             ]) as name
       where has_table_privilege('authenticated', format('public.%I', name), 'select')
          or has_table_privilege('authenticated', format('public.%I', name), 'insert')
          or has_table_privilege('authenticated', format('public.%I', name), 'update')
          or has_table_privilege('authenticated', format('public.%I', name), 'delete');
      if v_missing is not null then
        raise exception 'Wave 3 table creation failed: authenticated can use table(s): %. Nothing was kept.', v_missing;
      end if;
    end if;

    if exists (select 1 from pg_roles where rolname = 'service_role') then
      select string_agg(name, ', ' order by name)
        into v_missing
        from unnest(array[
               'quiz_results', 'revision_sessions',
               'revision_recommendations', 'study_sessions'
             ]) as name
       where not has_table_privilege('service_role', format('public.%I', name), 'select')
          or not has_table_privilege('service_role', format('public.%I', name), 'insert')
          or not has_table_privilege('service_role', format('public.%I', name), 'update')
          or not has_table_privilege('service_role', format('public.%I', name), 'delete');
      if v_missing is not null then
        raise exception 'Wave 3 table creation failed: service_role lacks privileges on table(s): %. Nothing was kept.', v_missing;
      end if;
    end if;
  end;
end
$wave3$;

notify pgrst, 'reload schema';

commit;
