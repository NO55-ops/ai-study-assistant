-- 20261215_009_revision_topic_identity.sql
--
-- Canonical revision-topic identity for active-session uniqueness.
--
-- Migration 008 grouped topics with lower(btrim(topic)), which does not match
-- the backend contract: ASCII whitespace runs are collapsed, leading/trailing
-- spaces are trimmed, ASCII letters are lowercased, and the result is limited
-- to 120 characters. This forward-only migration adds the shared SQL function,
-- normalises legacy rows, and replaces the 008 index with the canonical
-- expression.
--
-- TEXT/UUID compatibility:
--   * Hosted public.users.id and public.documents.id are TEXT.
--   * revision_sessions.user_id and document_id mirror those real types, and
--     document_id is compared as text in the index and duplicate partition.
--     No stored value is cast to UUID.
--
-- Contract (must match backend/revision_topic_contract.py):
--   1. Use topic_key when non-empty; otherwise use topic; otherwise ''.
--   2. Collapse each run of space, tab, LF, CR, FF, VT to one ASCII space.
--   3. Trim leading/trailing ASCII spaces.
--   4. Lowercase ASCII A-Z only (no locale-dependent lower()).
--   5. Keep the first 120 characters (Unicode code points).
--   Empty, whitespace-only and NULL topics become '' (never NULL), so two empty
--   identities cannot bypass the unique index.
--
-- Existing sessions are preserved. Duplicate active sessions with the same
-- canonical identity are marked completed; answers, scores and history remain.
-- Completed sessions are excluded from the unique index.
--
-- Idempotent and additive. Safe to re-run. Reversible:
--   drop index public.revision_sessions_active_unique_idx;
--   drop function public.revision_topic_identity(text, text);
--
-- Apply after migration 008, before supabase_rls.sql; the final PostgREST
-- reload runs after RLS.

begin;

-- Preflight: fail clearly before changing anything.
do $topic_identity$
declare
  v_missing_columns text;
  v_bad_types text;
begin
  if to_regclass('public.revision_sessions') is null then
    raise exception 'Topic-identity migration aborted: public.revision_sessions is missing. Apply migration 20261124_004_create_wave3_tables.sql or 20261217_000_hosted_baseline.sql first.';
  end if;

  select string_agg(required.col, ', ' order by required.col)
    into v_missing_columns
    from unnest(array[
      'id', 'user_id', 'topic', 'topic_key', 'document_id', 'status',
      'current_question', 'asked', 'score', 'ended_early', 'created_at',
      'updated_at', 'completed_at'
    ]) as required(col)
   where not exists (
     select 1
       from information_schema.columns c
      where c.table_schema = 'public'
        and c.table_name = 'revision_sessions'
        and c.column_name = required.col
   );

  if v_missing_columns is not null then
    raise exception 'Topic-identity migration aborted: public.revision_sessions is missing required column(s): %. Nothing was changed.',
      v_missing_columns;
  end if;

  select string_agg(expected.col || ' is ' || coalesce(c.udt_name, 'missing'), ', ' order by expected.col)
    into v_bad_types
    from (values
            ('topic', 'text'), ('topic_key', 'text'), ('status', 'text'),
            ('current_question', 'jsonb'), ('asked', 'jsonb'), ('score', 'jsonb'),
            ('ended_early', 'bool'), ('created_at', 'timestamptz'),
            ('updated_at', 'timestamptz'), ('completed_at', 'timestamptz')
         ) as expected(col, udt)
    left join information_schema.columns c
      on c.table_schema = 'public'
     and c.table_name = 'revision_sessions'
     and c.column_name = expected.col
   where c.udt_name is distinct from expected.udt;

  if v_bad_types is not null then
    raise exception 'Topic-identity migration aborted: incompatible revision_sessions column type(s): %. Nothing was changed.',
      v_bad_types;
  end if;

  if exists (
    select 1 from information_schema.columns c
     where c.table_schema = 'public' and c.table_name = 'revision_sessions'
       and c.column_name in ('id', 'user_id', 'document_id')
       and c.udt_name not in ('text', 'uuid')
  ) then
    raise exception 'Topic-identity migration aborted: revision_sessions key columns must be text or uuid. Nothing was changed.';
  end if;

  if to_regclass('public.users') is not null and exists (
    select 1
      from information_schema.columns c
      join information_schema.columns u
        on u.table_schema = 'public' and u.table_name = 'users' and u.column_name = 'id'
     where c.table_schema = 'public' and c.table_name = 'revision_sessions' and c.column_name = 'user_id'
       and c.udt_name <> u.udt_name
  ) then
    raise exception 'Topic-identity migration aborted: revision_sessions.user_id type does not match users.id. Nothing was changed.';
  end if;

  if to_regclass('public.documents') is not null and exists (
    select 1
      from information_schema.columns c
      join information_schema.columns d
        on d.table_schema = 'public' and d.table_name = 'documents' and d.column_name = 'id'
     where c.table_schema = 'public' and c.table_name = 'revision_sessions' and c.column_name = 'document_id'
       and c.udt_name <> d.udt_name
  ) then
    raise exception 'Topic-identity migration aborted: revision_sessions.document_id type does not match documents.id. Nothing was changed.';
  end if;
end
$topic_identity$;

-- Shared canonical identity function. Immutable so PostgreSQL can index it.
create or replace function public.revision_topic_identity(p_key text, p_topic text)
returns text
language sql
immutable
set search_path = pg_catalog
as $$
  select left(
    translate(
      btrim(
        regexp_replace(
          coalesce(nullif(p_key, ''), nullif(p_topic, ''), ''),
          '[' || chr(32) || chr(9) || chr(10) || chr(13) || chr(12) || chr(11) || ']+',
          ' ',
          'g'
        ),
        ' '
      ),
      'ABCDEFGHIJKLMNOPQRSTUVWXYZ',
      'abcdefghijklmnopqrstuvwxyz'
    ),
    120
  )
$$;

revoke all on function public.revision_topic_identity(text, text) from public;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    execute 'revoke all on function public.revision_topic_identity(text, text) from anon';
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    execute 'revoke all on function public.revision_topic_identity(text, text) from authenticated';
  end if;
  if exists (select 1 from pg_roles where rolname = 'service_role') then
    execute 'grant execute on function public.revision_topic_identity(text, text) to service_role';
  end if;
end
$$;

-- Normalise stored keys so old NULL/empty/whitespace-variant rows share the
-- same identity as new rows. Only topic_key is updated; history is untouched.
update public.revision_sessions
   set topic_key = public.revision_topic_identity(topic_key, topic)
 where topic_key is distinct from public.revision_topic_identity(topic_key, topic);

-- Close older duplicate active sessions using the canonical identity. The
-- newest session per (user, document, topic identity) stays active.
with ranked as (
  select
    id,
    row_number() over (
      partition by
        user_id,
        coalesce(document_id::text, ''),
        public.revision_topic_identity(topic_key, topic)
      order by updated_at desc nulls last, created_at desc nulls last, id desc
    ) as position
  from public.revision_sessions
  where status = 'active'
)
update public.revision_sessions session
   set status = 'completed',
       current_question = null,
       ended_early = true,
       completed_at = coalesce(session.completed_at, now()),
       updated_at = now()
  from ranked
 where session.id = ranked.id
   and ranked.position > 1;

-- Replace the old 008 expression with the canonical one. Dropping first makes
-- this work whether 008 was applied or not.
drop index if exists public.revision_sessions_active_unique_idx;

create unique index revision_sessions_active_unique_idx
  on public.revision_sessions (
    user_id,
    coalesce(document_id::text, ''),
    public.revision_topic_identity(topic_key, topic)
  )
  where status = 'active';

-- Post-check: roll back rather than leave an index with the wrong shape.
do $$
declare
  index_shape text;
  duplicate_groups integer;
begin
  if to_regprocedure('public.revision_topic_identity(text, text)') is null then
    raise exception 'Topic-identity migration failed: revision_topic_identity is missing.';
  end if;

  select indexdef into index_shape
    from pg_indexes
   where schemaname = 'public'
     and tablename = 'revision_sessions'
     and indexname = 'revision_sessions_active_unique_idx';

  if index_shape is null then
    raise exception 'Topic-identity migration failed: index is missing.';
  end if;

  if index_shape not like 'CREATE UNIQUE INDEX%' then
    raise exception 'Topic-identity migration failed: index is not unique.';
  end if;

  if index_shape not like '%revision_topic_identity%' then
    raise exception 'Topic-identity migration failed: index does not use the canonical topic expression.';
  end if;

  if index_shape not like '%WHERE (status = ''active''::text)%' then
    raise exception 'Topic-identity migration failed: index is not limited to active sessions.';
  end if;

  select count(*)
    into duplicate_groups
    from (
      select 1
        from public.revision_sessions
       where status = 'active'
       group by
         user_id,
         coalesce(document_id::text, ''),
         public.revision_topic_identity(topic_key, topic)
      having count(*) > 1
    ) as duplicates;

  if duplicate_groups > 0 then
    raise exception 'Topic-identity migration failed: % duplicate active identity group(s) remain.', duplicate_groups;
  end if;
end
$$;

notify pgrst, 'reload schema';

commit;
