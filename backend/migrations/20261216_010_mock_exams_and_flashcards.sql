-- 20261216_010_mock_exams_and_flashcards.sql
--
-- Mock-exam storage and flashcard management fields.
--
-- Mock exams are a separate product feature from quizzes. An exam definition
-- lives in public.mock_exams and each timed attempt lives in
-- public.mock_exam_attempts. Both are backend-only: RLS is enabled, no policy
-- is created, and only service_role gets table privileges.
--
-- Flashcard sets gain:
--   * name            - a student-chosen title, separate from the document name
--   * study_progress  - per-card study state kept as JSON
--
-- TEXT/UUID compatibility:
--   * Hosted public.users.id and public.documents.id are TEXT.
--   * New mock tables mirror the real users/documents key types. On a fresh
--     hosted database user_id/document_id are TEXT; on an older UUID database
--     they stay UUID. Existing mock tables are never altered or rewritten.
--   * New primary keys and mock_exam_attempts.exam_id use TEXT unless an
--     existing mock_exams table already uses another supported key type.
--
-- Idempotent and additive. Existing rows and sets are preserved.
-- Reversible: drop the two mock tables and the two flashcard columns (losing
-- mock-exam history and flashcard study progress).
-- Apply after migration 009, before supabase_rls.sql; the final PostgREST
-- reload runs after RLS.

begin;

do $mock_exams$
declare
  v_user_type text;
  v_doc_type text;
  v_exam_type text;
  v_existing_user_type text;
  v_existing_doc_type text;
  v_existing_exam_type text;
  v_existing_attempt_exam_type text;
  v_exam_default text;
begin
  if to_regclass('public.users') is null then
    raise exception 'Mock-exam migration aborted: public.users is missing.';
  end if;
  if to_regclass('public.documents') is null then
    raise exception 'Mock-exam migration aborted: public.documents is missing.';
  end if;
  if to_regclass('public.flashcard_sets') is null then
    raise exception 'Mock-exam migration aborted: public.flashcard_sets is missing.';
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
    raise exception 'Mock-exam migration aborted: public.users.id must be text or uuid (found %). Nothing was changed.', coalesce(v_user_type, 'missing');
  end if;
  if v_doc_type is null or v_doc_type not in ('text', 'uuid') then
    raise exception 'Mock-exam migration aborted: public.documents.id must be text or uuid (found %). Nothing was changed.', coalesce(v_doc_type, 'missing');
  end if;

  v_exam_type := 'text';
  if to_regclass('public.mock_exams') is not null then
    select format_type(a.atttypid, a.atttypmod)
      into v_existing_exam_type
      from pg_attribute a
     where a.attrelid = 'public.mock_exams'::regclass
       and a.attname = 'id'
       and not a.attisdropped;
    select format_type(a.atttypid, a.atttypmod)
      into v_existing_user_type
      from pg_attribute a
     where a.attrelid = 'public.mock_exams'::regclass
       and a.attname = 'user_id'
       and not a.attisdropped;
    select format_type(a.atttypid, a.atttypmod)
      into v_existing_doc_type
      from pg_attribute a
     where a.attrelid = 'public.mock_exams'::regclass
       and a.attname = 'document_id'
       and not a.attisdropped;

    if v_existing_exam_type is null or v_existing_exam_type not in ('text', 'uuid') then
      raise exception 'Mock-exam migration aborted: existing mock_exams.id must be text or uuid. Nothing was changed.';
    end if;
    if v_existing_user_type is distinct from v_user_type then
      raise exception 'Mock-exam migration aborted: existing mock_exams.user_id is % but users.id is %. Align them first; nothing was changed.', coalesce(v_existing_user_type, 'missing'), v_user_type;
    end if;
    if v_existing_doc_type is distinct from v_doc_type then
      raise exception 'Mock-exam migration aborted: existing mock_exams.document_id is % but documents.id is %. Align them first; nothing was changed.', coalesce(v_existing_doc_type, 'missing'), v_doc_type;
    end if;
    v_exam_type := v_existing_exam_type;
  end if;

  v_exam_default := case when v_exam_type = 'uuid' then 'gen_random_uuid()' else 'gen_random_uuid()::text' end;

  if to_regclass('public.mock_exam_attempts') is not null then
    select format_type(a.atttypid, a.atttypmod)
      into v_existing_user_type
      from pg_attribute a
     where a.attrelid = 'public.mock_exam_attempts'::regclass
       and a.attname = 'user_id'
       and not a.attisdropped;
    select format_type(a.atttypid, a.atttypmod)
      into v_existing_attempt_exam_type
      from pg_attribute a
     where a.attrelid = 'public.mock_exam_attempts'::regclass
       and a.attname = 'exam_id'
       and not a.attisdropped;

    if v_existing_user_type is distinct from v_user_type then
      raise exception 'Mock-exam migration aborted: existing mock_exam_attempts.user_id is % but users.id is %. Align them first; nothing was changed.', coalesce(v_existing_user_type, 'missing'), v_user_type;
    end if;
    if v_existing_attempt_exam_type is distinct from v_exam_type then
      raise exception 'Mock-exam migration aborted: existing mock_exam_attempts.exam_id is % but mock_exams.id is %. Align them first; nothing was changed.', coalesce(v_existing_attempt_exam_type, 'missing'), v_exam_type;
    end if;
  end if;

  execute format($ddl$
    create table if not exists public.mock_exams (
      id %3$s primary key default %4$s,
      user_id %1$s not null
        constraint mock_exams_user_id_fkey references public.users(id) on delete cascade,
      document_id %2$s
        constraint mock_exams_document_id_fkey references public.documents(id) on delete set null,
      title text not null default 'Mock exam',
      subject text,
      topic text,
      difficulty text not null default 'medium'
        check (difficulty in ('easy', 'medium', 'hard', 'exam_level')),
      duration_minutes integer not null default 30
        check (duration_minutes between 5 and 240),
      question_count integer not null default 10
        check (question_count between 1 and 60),
      exam_data jsonb not null,
      status text not null default 'ready'
        check (status in ('draft', 'ready')),
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now(),
      constraint mock_exams_exam_data_object check (jsonb_typeof(exam_data) = 'object')
    );
  $ddl$, v_user_type, v_doc_type, v_exam_type, v_exam_default);

  execute format($ddl$
    create table if not exists public.mock_exam_attempts (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null
        constraint mock_exam_attempts_user_id_fkey references public.users(id) on delete cascade,
      exam_id %3$s not null
        constraint mock_exam_attempts_exam_id_fkey references public.mock_exams(id) on delete cascade,
      exam_title text not null default 'Mock exam',
      status text not null default 'in_progress'
        check (status in ('in_progress', 'completed')),
      duration_minutes integer not null default 30
        check (duration_minutes between 5 and 240),
      started_at timestamptz not null default now(),
      deadline_at timestamptz,
      completed_at timestamptz,
      answers jsonb not null default '{}'::jsonb,
      flags jsonb not null default '[]'::jsonb,
      total_questions integer not null default 0,
      answered integer not null default 0,
      correct integer not null default 0,
      incorrect integer not null default 0,
      accuracy_percent integer not null default 0
        check (accuracy_percent between 0 and 100),
      questions jsonb not null default '[]'::jsonb,
      by_topic jsonb not null default '[]'::jsonb,
      weak_topics jsonb not null default '[]'::jsonb,
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now()
    );
  $ddl$, v_user_type, v_doc_type, v_exam_type);

  -- Attach foreign keys when the tables were created by the hosted baseline
  -- (which creates tables only and leaves constraints to the feature
  -- migrations). Existing keys are left untouched.
  if not exists (
    select 1 from pg_constraint
     where conname = 'mock_exams_user_id_fkey'
       and conrelid = 'public.mock_exams'::regclass
  ) then
    alter table public.mock_exams
      add constraint mock_exams_user_id_fkey
      foreign key (user_id) references public.users(id) on delete cascade;
  end if;
  if not exists (
    select 1 from pg_constraint
     where conname = 'mock_exams_document_id_fkey'
       and conrelid = 'public.mock_exams'::regclass
  ) then
    alter table public.mock_exams
      add constraint mock_exams_document_id_fkey
      foreign key (document_id) references public.documents(id) on delete set null;
  end if;
  if not exists (
    select 1 from pg_constraint
     where conname = 'mock_exam_attempts_user_id_fkey'
       and conrelid = 'public.mock_exam_attempts'::regclass
  ) then
    alter table public.mock_exam_attempts
      add constraint mock_exam_attempts_user_id_fkey
      foreign key (user_id) references public.users(id) on delete cascade;
  end if;
  if not exists (
    select 1 from pg_constraint
     where conname = 'mock_exam_attempts_exam_id_fkey'
       and conrelid = 'public.mock_exam_attempts'::regclass
  ) then
    alter table public.mock_exam_attempts
      add constraint mock_exam_attempts_exam_id_fkey
      foreign key (exam_id) references public.mock_exams(id) on delete cascade;
  end if;
end
$mock_exams$;

create index if not exists mock_exams_user_created_idx
  on public.mock_exams (user_id, created_at desc);

create index if not exists mock_exam_attempts_user_created_idx
  on public.mock_exam_attempts (user_id, created_at desc);

create index if not exists mock_exam_attempts_exam_idx
  on public.mock_exam_attempts (exam_id, user_id);

alter table public.mock_exams enable row level security;
alter table public.mock_exam_attempts enable row level security;

revoke all on table public.mock_exams from public, anon, authenticated;
revoke all on table public.mock_exam_attempts from public, anon, authenticated;
grant select, insert, update, delete on table public.mock_exams to service_role;
grant select, insert, update, delete on table public.mock_exam_attempts to service_role;

alter table public.flashcard_sets
  add column if not exists name text;
alter table public.flashcard_sets
  add column if not exists study_progress jsonb not null default '{}'::jsonb;

do $postcheck$
begin
  if to_regclass('public.mock_exams') is null or to_regclass('public.mock_exam_attempts') is null then
    raise exception 'Mock-exam migration failed: mock tables are missing.';
  end if;
  if not exists (
    select 1 from information_schema.columns
     where table_schema = 'public' and table_name = 'flashcard_sets' and column_name = 'name'
  ) then
    raise exception 'Mock-exam migration failed: flashcard_sets.name is missing.';
  end if;
  if exists (
    select 1 from information_schema.columns
     where table_schema = 'public' and table_name = 'flashcard_sets' and column_name = 'name'
       and udt_name <> 'text'
  ) then
    raise exception 'Mock-exam migration failed: flashcard_sets.name must be text.';
  end if;
  if not exists (
    select 1 from information_schema.columns
     where table_schema = 'public' and table_name = 'flashcard_sets' and column_name = 'study_progress'
  ) then
    raise exception 'Mock-exam migration failed: flashcard_sets.study_progress is missing.';
  end if;
  if exists (
    select 1 from information_schema.columns
     where table_schema = 'public' and table_name = 'flashcard_sets' and column_name = 'study_progress'
       and (udt_name <> 'jsonb' or is_nullable <> 'NO')
  ) then
    raise exception 'Mock-exam migration failed: flashcard_sets.study_progress must be non-null jsonb.';
  end if;
  if not exists (
    select 1 from information_schema.columns
     where table_schema = 'public' and table_name = 'flashcard_sets' and column_name = 'study_progress'
       and coalesce(column_default, '') like '%{}%'
  ) then
    raise exception 'Mock-exam migration failed: flashcard_sets.study_progress default must be an empty JSON object.';
  end if;
  if has_table_privilege('anon', 'public.mock_exams', 'select')
     or has_table_privilege('authenticated', 'public.mock_exams', 'select')
     or has_table_privilege('anon', 'public.mock_exam_attempts', 'select')
     or has_table_privilege('authenticated', 'public.mock_exam_attempts', 'select') then
    raise exception 'Mock-exam migration failed: direct-client access remains.';
  end if;
  if not has_table_privilege('service_role', 'public.mock_exams', 'select')
     or not has_table_privilege('service_role', 'public.mock_exam_attempts', 'select') then
    raise exception 'Mock-exam migration failed: service_role cannot read mock tables.';
  end if;
end
$postcheck$;

notify pgrst, 'reload schema';

commit;
