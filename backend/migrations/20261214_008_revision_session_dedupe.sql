-- 20261214_008_revision_session_dedupe.sql
--
-- One active revision session per user, document and topic.
--
-- Refresh, back/forward navigation and extra tabs used to create a new active
-- session each time. The backend now reuses an active session, and this partial
-- unique index makes that rule hold in the database even when two requests
-- arrive at the same time.
--
-- TEXT/UUID compatibility:
--   * Hosted public.users.id and public.documents.id are TEXT.
--   * document_id is compared through document_id::text in the duplicate
--     partition and in the index expression, so the same migration works for
--     TEXT and UUID document ids without casting stored values to UUID.
--
-- Existing duplicates: the most recently updated active session for each
-- (user, document, topic) is kept; older duplicates are marked completed so
-- their answers and score are preserved but they are no longer active.
--
-- Idempotent and additive. It adds no table, changes no RLS policy and removes
-- no row. Safe to re-run.
--
-- Reversible: drop index public.revision_sessions_active_unique_idx.
--
-- Apply after migration 007, before supabase_rls.sql; the final PostgREST
-- reload runs after RLS (see DEPLOYMENT_CHECKLIST.md).
-- This file does not apply itself.

begin;

do $dedupe$
declare
  v_missing_columns text;
  v_bad_types text;
begin
  if to_regclass('public.revision_sessions') is null then
    raise exception 'Revision-session dedupe migration aborted: public.revision_sessions is missing. Apply migration 20261124_004_create_wave3_tables.sql or 20261217_000_hosted_baseline.sql first.';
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
    raise exception 'Revision-session dedupe migration aborted: public.revision_sessions is missing required column(s): %. Nothing was changed.',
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
    raise exception 'Revision-session dedupe migration aborted: incompatible revision_sessions column type(s): %. Nothing was changed.',
      v_bad_types;
  end if;

  if exists (
    select 1 from information_schema.columns c
     where c.table_schema = 'public' and c.table_name = 'revision_sessions'
       and c.column_name in ('id', 'user_id', 'document_id')
       and c.udt_name not in ('text', 'uuid')
  ) then
    raise exception 'Revision-session dedupe migration aborted: revision_sessions key columns must be text or uuid. Nothing was changed.';
  end if;

  if to_regclass('public.users') is not null and exists (
    select 1
      from information_schema.columns c
      join information_schema.columns u
        on u.table_schema = 'public' and u.table_name = 'users' and u.column_name = 'id'
     where c.table_schema = 'public' and c.table_name = 'revision_sessions' and c.column_name = 'user_id'
       and c.udt_name <> u.udt_name
  ) then
    raise exception 'Revision-session dedupe migration aborted: revision_sessions.user_id type does not match users.id. Nothing was changed.';
  end if;

  if to_regclass('public.documents') is not null and exists (
    select 1
      from information_schema.columns c
      join information_schema.columns d
        on d.table_schema = 'public' and d.table_name = 'documents' and d.column_name = 'id'
     where c.table_schema = 'public' and c.table_name = 'revision_sessions' and c.column_name = 'document_id'
       and c.udt_name <> d.udt_name
  ) then
    raise exception 'Revision-session dedupe migration aborted: revision_sessions.document_id type does not match documents.id. Nothing was changed.';
  end if;
end
$dedupe$;

-- Close older duplicate active sessions. Rows without a topic_key fall back to
-- the normalised topic, matching the backend's topic_key rule. document_id is
-- compared as text so both TEXT and UUID columns use one expression.
with ranked as (
  select
    id,
    row_number() over (
      partition by
        user_id,
        coalesce(document_id::text, ''),
        coalesce(topic_key, lower(btrim(topic)))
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

create unique index if not exists revision_sessions_active_unique_idx
  on public.revision_sessions (
    user_id,
    coalesce(document_id::text, ''),
    coalesce(topic_key, lower(btrim(topic)))
  )
  where status = 'active';

-- Post-check: roll back rather than leave an index with the wrong shape.
do $$
declare
  index_shape text;
begin
  select indexdef into index_shape
    from pg_indexes
   where schemaname = 'public'
     and tablename = 'revision_sessions'
     and indexname = 'revision_sessions_active_unique_idx';

  if index_shape is null then
    raise exception 'Revision-session dedupe migration failed: index is missing.';
  end if;

  if index_shape not like 'CREATE UNIQUE INDEX%' then
    raise exception 'Revision-session dedupe migration failed: index is not unique.';
  end if;

  if index_shape not like '%WHERE (status = ''active''::text)%' then
    raise exception 'Revision-session dedupe migration failed: index is not limited to active sessions.';
  end if;
end
$$;

notify pgrst, 'reload schema';

commit;
