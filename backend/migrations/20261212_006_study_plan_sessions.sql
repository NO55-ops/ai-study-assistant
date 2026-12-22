-- 20261212_006_study_plan_sessions.sql
--
-- Planner and calendar sessions.
--
-- Before this migration a study plan existed only as one JSON blob in
-- study_plans.plan_data. A calendar needs one stable row per session so it can
-- move, complete or delete a single session without rewriting the whole plan,
-- and so two approvals cannot create duplicate calendar entries.
--
-- Ownership: every row carries user_id. The backend filters by the authenticated
-- user on every read and write; RLS is enabled with no policy, and only
-- service_role has table privileges.
--
-- TEXT/UUID compatibility:
--   user_id is TEXT here (no foreign key in this table), which accepts both
--   hosted TEXT user ids and UUID strings used by older databases. Existing
--   tables are left untouched; only a missing table is created.
--
-- Idempotent and additive. Safe to re-run. Nothing existing is dropped,
-- renamed or rewritten.
--
-- Reversible: drop table public.study_plan_sessions.
-- Apply after migration 004 and before supabase_rls.sql.

begin;

create table if not exists public.study_plan_sessions (
  id text primary key default gen_random_uuid()::text,
  user_id text not null,
  plan_id text,
  -- Stable identity of the planned task. Re-approving the same plan produces
  -- the same key, so the unique constraint below makes approval idempotent.
  dedupe_key text not null,
  subject text not null default 'Study',
  topic text not null default '',
  title text,
  notes text,
  start_at timestamptz not null,
  end_at timestamptz not null,
  duration_minutes integer not null
    check (duration_minutes between 5 and 480),
  status text not null default 'planned'
    check (status in ('planned', 'completed', 'missed', 'rescheduled', 'cancelled')),
  source text not null default 'plan'
    check (source in ('plan', 'manual', 'reschedule')),
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint study_plan_sessions_time_order check (end_at > start_at),
  constraint study_plan_sessions_user_dedupe unique (user_id, dedupe_key)
);

comment on table public.study_plan_sessions is
  'One row per planned or manually created study session. Backend only.';

comment on column public.study_plan_sessions.dedupe_key is
  'Stable plan/task identity so a repeated approval cannot duplicate a session.';

create index if not exists study_plan_sessions_user_start_idx
  on public.study_plan_sessions (user_id, start_at);

create index if not exists study_plan_sessions_user_plan_idx
  on public.study_plan_sessions (user_id, plan_id);

create index if not exists study_plan_sessions_user_status_idx
  on public.study_plan_sessions (user_id, status);

alter table public.study_plan_sessions enable row level security;

revoke all on table public.study_plan_sessions from public, anon, authenticated;
grant select, insert, update, delete on table public.study_plan_sessions to service_role;

-- Post-check: roll back rather than leave a half-configured table.
do $$
begin
  if to_regclass('public.study_plan_sessions') is null then
    raise exception 'Planner migration failed: study_plan_sessions is missing.';
  end if;

  if not exists (
    select 1
      from pg_class
     where oid = 'public.study_plan_sessions'::regclass
       and relrowsecurity
  ) then
    raise exception 'Planner migration failed: row level security is not enabled.';
  end if;

  if has_table_privilege('anon', 'public.study_plan_sessions', 'select') then
    raise exception 'Planner migration failed: anon can still read planner sessions.';
  end if;

  if not has_table_privilege('service_role', 'public.study_plan_sessions', 'select') then
    raise exception 'Planner migration failed: service_role cannot read planner sessions.';
  end if;
end
$$;

notify pgrst, 'reload schema';

commit;
