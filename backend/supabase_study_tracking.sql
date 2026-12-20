-- Study session tracking schema for the AI Study Assistant.
--
-- The policy definitions here are superseded by `backend/supabase_rls.sql`,
-- which owns RLS and policies for all 23 tables. This file is kept for the
-- table DDL only. It is not part of the ordered production procedure:
-- 20261217_000_hosted_baseline.sql and migration 004 create study_sessions. Its policies use `auth.uid()::text = user_id::text` so they
-- work with both hosted TEXT user ids and older UUID columns.
--
-- `drop policy if exists` + `create policy` is used here too, so this file is
-- re-runnable on its own.

create table if not exists public.study_sessions (
  id text primary key default gen_random_uuid()::text,
  user_id text not null,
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

create index if not exists idx_study_sessions_user_started
  on public.study_sessions (user_id, started_at desc);

create index if not exists idx_study_sessions_date_local
  on public.study_sessions (user_id, date_local);

alter table public.users
  add column if not exists daily_study_goal integer not null default 60 check (daily_study_goal between 15 and 720);

alter table public.study_sessions enable row level security;

do $$
begin
  drop policy if exists study_sessions_select_own_rows on public.study_sessions;
  create policy study_sessions_select_own_rows
    on public.study_sessions
    for select
    using (auth.uid() is not null and auth.uid()::text = user_id::text);

  drop policy if exists study_sessions_insert_own_rows on public.study_sessions;
  create policy study_sessions_insert_own_rows
    on public.study_sessions
    for insert
    with check (auth.uid() is not null and auth.uid()::text = user_id::text);

  drop policy if exists study_sessions_update_own_rows on public.study_sessions;
  create policy study_sessions_update_own_rows
    on public.study_sessions
    for update
    using (auth.uid() is not null and auth.uid()::text = user_id::text)
    with check (auth.uid() is not null and auth.uid()::text = user_id::text);

  drop policy if exists study_sessions_delete_own_rows on public.study_sessions;
  create policy study_sessions_delete_own_rows
    on public.study_sessions
    for delete
    using (auth.uid() is not null and auth.uid()::text = user_id::text);
end
$$;
