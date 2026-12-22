-- 20261213_007_concept_maps.sql
--
-- Concept maps generated from a student's own document.
--
-- One row is one map. The validated node/edge graph is stored as JSON because a
-- map is read as a whole and never queried node by node; ownership, listing and
-- versioning need real columns, so those are separate fields.
--
-- Ownership: every row carries user_id. The backend filters by the
-- authenticated user on every read and write; RLS is enabled with no policy, and
-- only service_role has table privileges.
--
-- TEXT/UUID compatibility:
--   * The hosted public.users.id and public.documents.id columns are TEXT.
--   * concept_maps.user_id and concept_maps.document_id mirror the real types
--     of the referenced columns, so same-type foreign keys work on both hosted
--     TEXT and older UUID databases. Existing identifiers are never changed.
--   * If concept_maps already exists with a mismatched key type, the migration
--     aborts before changing anything.
--
-- Idempotent and additive. Safe to re-run. Nothing existing is dropped,
-- renamed or rewritten. Existing tables from an earlier version receive the
-- foreign keys through the guarded ALTER block below.
--
-- Reversible: drop table public.concept_maps.
--
-- Apply after migration 006, before supabase_rls.sql; the final PostgREST
-- reload runs after RLS (see DEPLOYMENT_CHECKLIST.md).
-- This file does not apply itself.

begin;

do $concept_maps$
declare
  v_user_type text;
  v_doc_type text;
  v_missing_columns text;
  v_bad_types text;
  v_existing_id_type text;
  v_existing_user_type text;
  v_existing_doc_type text;
begin
  if to_regclass('public.users') is null then
    raise exception 'Concept-map migration aborted: public.users is missing.';
  end if;
  if to_regclass('public.documents') is null then
    raise exception 'Concept-map migration aborted: public.documents is missing.';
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
    raise exception 'Concept-map migration aborted: public.users.id must be text or uuid (found %). Nothing was changed.', coalesce(v_user_type, 'missing');
  end if;
  if v_doc_type is null or v_doc_type not in ('text', 'uuid') then
    raise exception 'Concept-map migration aborted: public.documents.id must be text or uuid (found %). Nothing was changed.', coalesce(v_doc_type, 'missing');
  end if;

  if to_regclass('public.concept_maps') is not null then
    select string_agg(required.col, ', ' order by required.col)
      into v_missing_columns
      from unnest(array[
        'id', 'user_id', 'document_id', 'title', 'topic', 'version',
        'status', 'map_data', 'created_at', 'updated_at'
      ]) as required(col)
     where not exists (
       select 1
         from information_schema.columns c
        where c.table_schema = 'public'
          and c.table_name = 'concept_maps'
          and c.column_name = required.col
     );

    if v_missing_columns is not null then
      raise exception 'Concept-map migration aborted: existing public.concept_maps is missing required column(s): %. Align the table first; nothing was changed.',
        v_missing_columns;
    end if;

    select string_agg(expected.col || ' is ' || coalesce(c.udt_name, 'missing'), ', ' order by expected.col)
      into v_bad_types
      from (values
              ('title', 'text'), ('topic', 'text'), ('version', 'int4'),
              ('status', 'text'), ('map_data', 'jsonb'),
              ('created_at', 'timestamptz'), ('updated_at', 'timestamptz')
           ) as expected(col, udt)
      left join information_schema.columns c
        on c.table_schema = 'public'
       and c.table_name = 'concept_maps'
       and c.column_name = expected.col
     where c.udt_name is distinct from expected.udt;

    if v_bad_types is not null then
      raise exception 'Concept-map migration aborted: incompatible concept_maps column type(s): %. Align the table first; nothing was changed.',
        v_bad_types;
    end if;

    -- map_data and user_id must be non-null; document_id must stay nullable
    -- (ON DELETE SET NULL).
    if exists (
      select 1 from information_schema.columns
       where table_schema = 'public' and table_name = 'concept_maps'
         and column_name in ('id', 'user_id', 'map_data', 'version', 'status')
         and is_nullable = 'YES'
    ) then
      raise exception 'Concept-map migration aborted: a required non-null concept_maps column is nullable. Align the table first; nothing was changed.';
    end if;
    if exists (
      select 1 from information_schema.columns
       where table_schema = 'public' and table_name = 'concept_maps'
         and column_name = 'document_id' and is_nullable = 'NO'
    ) then
      raise exception 'Concept-map migration aborted: concept_maps.document_id must allow NULL (ON DELETE SET NULL). Align the table first; nothing was changed.';
    end if;

    select format_type(a.atttypid, a.atttypmod)
      into v_existing_id_type
      from pg_attribute a
     where a.attrelid = 'public.concept_maps'::regclass
       and a.attname = 'id'
       and not a.attisdropped;

    select format_type(a.atttypid, a.atttypmod)
      into v_existing_user_type
      from pg_attribute a
     where a.attrelid = 'public.concept_maps'::regclass
       and a.attname = 'user_id'
       and not a.attisdropped;
    select format_type(a.atttypid, a.atttypmod)
      into v_existing_doc_type
      from pg_attribute a
     where a.attrelid = 'public.concept_maps'::regclass
       and a.attname = 'document_id'
       and not a.attisdropped;

    if v_existing_id_type not in ('text', 'uuid') then
      raise exception 'Concept-map migration aborted: existing concept_maps.id must be text or uuid (found %). Nothing was changed.', coalesce(v_existing_id_type, 'missing');
    end if;
    if v_existing_user_type is distinct from v_user_type then
      raise exception 'Concept-map migration aborted: existing concept_maps.user_id is % but public.users.id is %. Align them first; nothing was changed.', coalesce(v_existing_user_type, 'missing'), v_user_type;
    end if;
    if v_existing_doc_type is distinct from v_doc_type then
      raise exception 'Concept-map migration aborted: existing concept_maps.document_id is % but public.documents.id is %. Align them first; nothing was changed.', coalesce(v_existing_doc_type, 'missing'), v_doc_type;
    end if;

    if (select count(*) from information_schema.columns c
         where c.table_schema = 'public' and c.table_name = 'concept_maps'
           and c.column_name in ('id', 'user_id', 'document_id')
           and c.udt_name not in ('text', 'uuid')) > 0 then
      raise exception 'Concept-map migration aborted: existing concept_maps key columns have unsupported types. Nothing was changed.';
    end if;
  end if;

  execute format($ddl$
    create table if not exists public.concept_maps (
      id text primary key default gen_random_uuid()::text,
      user_id %1$s not null
        constraint concept_maps_user_id_fkey references public.users(id) on delete cascade,
      document_id %2$s
        constraint concept_maps_document_id_fkey references public.documents(id) on delete set null,
      title text not null default 'Concept map',
      topic text,
      version integer not null default 1 check (version > 0),
      status text not null default 'ready'
        check (status in ('draft', 'ready')),
      map_data jsonb not null,
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now(),
      constraint concept_maps_map_data_object check (jsonb_typeof(map_data) = 'object')
    );
  $ddl$, v_user_type, v_doc_type);
end
$concept_maps$;

comment on table public.concept_maps is
  'Generated concept maps, one validated graph per row. Backend only.';
comment on column public.concept_maps.map_data is
  'Validated sections with nodes, typed edges and verified document evidence.';
comment on column public.concept_maps.document_id is
  'Source document; set to null when that document is deleted.';

-- Existing rows must be consistent before foreign keys are attached. Abort with
-- a clear message instead of failing on an opaque constraint error.
do $orphans$
declare
  v_orphan_users integer;
  v_orphan_documents integer;
begin
  if to_regclass('public.concept_maps') is null then
    return;
  end if;

  execute 'select count(*) from public.concept_maps m
            where not exists (select 1 from public.users u where u.id::text = m.user_id::text)'
    into v_orphan_users;
  if v_orphan_users > 0 then
    raise exception 'Concept-map migration aborted: % row(s) reference a missing user. Resolve them first.',
      v_orphan_users;
  end if;

  execute 'select count(*) from public.concept_maps m
            where m.document_id is not null
              and not exists (select 1 from public.documents d where d.id::text = m.document_id::text)'
    into v_orphan_documents;
  if v_orphan_documents > 0 then
    raise exception 'Concept-map migration aborted: % row(s) reference a missing document. Resolve them first.',
      v_orphan_documents;
  end if;
end
$orphans$;

-- Attach the keys to a table created without them (for example by the hosted
-- baseline or by an earlier version of this migration).
do $attach$
begin
  if not exists (
    select 1 from pg_constraint
     where conname = 'concept_maps_user_id_fkey'
       and conrelid = 'public.concept_maps'::regclass
  ) then
    alter table public.concept_maps
      add constraint concept_maps_user_id_fkey
      foreign key (user_id) references public.users(id) on delete cascade;
  end if;

  if not exists (
    select 1 from pg_constraint
     where conname = 'concept_maps_document_id_fkey'
       and conrelid = 'public.concept_maps'::regclass
  ) then
    alter table public.concept_maps
      add constraint concept_maps_document_id_fkey
      foreign key (document_id) references public.documents(id) on delete set null;
  end if;
end
$attach$;

create index if not exists concept_maps_user_created_idx
  on public.concept_maps (user_id, created_at desc);

create index if not exists concept_maps_user_document_idx
  on public.concept_maps (user_id, document_id);

alter table public.concept_maps enable row level security;

revoke all on table public.concept_maps from public, anon, authenticated;
grant select, insert, update, delete on table public.concept_maps to service_role;

-- Post-check: roll back rather than leave a half-configured table.
do $$
begin
  if to_regclass('public.concept_maps') is null then
    raise exception 'Concept-map migration failed: concept_maps is missing.';
  end if;

  if not exists (
    select 1
      from pg_class
     where oid = 'public.concept_maps'::regclass
       and relrowsecurity
  ) then
    raise exception 'Concept-map migration failed: row level security is not enabled.';
  end if;

  if not exists (
    select 1 from pg_constraint
     where conname = 'concept_maps_user_id_fkey'
       and conrelid = 'public.concept_maps'::regclass
       and contype = 'f'
       and confdeltype = 'c'
  ) then
    raise exception 'Concept-map migration failed: the user foreign key is missing or has the wrong delete rule.';
  end if;

  if not exists (
    select 1 from pg_constraint
     where conname = 'concept_maps_document_id_fkey'
       and conrelid = 'public.concept_maps'::regclass
       and contype = 'f'
       and confdeltype = 'n'
  ) then
    raise exception 'Concept-map migration failed: the document foreign key is missing or has the wrong delete rule.';
  end if;

  if exists (
    select 1
      from pg_attribute a
      join pg_attribute ref on ref.attrelid = 'public.users'::regclass and ref.attname = 'id'
     where a.attrelid = 'public.concept_maps'::regclass
       and a.attname = 'user_id'
       and format_type(a.atttypid, a.atttypmod) <> format_type(ref.atttypid, ref.atttypmod)
  ) then
    raise exception 'Concept-map migration failed: concept_maps.user_id does not match users.id type.';
  end if;

  if exists (
    select 1
      from pg_attribute a
      join pg_attribute ref on ref.attrelid = 'public.documents'::regclass and ref.attname = 'id'
     where a.attrelid = 'public.concept_maps'::regclass
       and a.attname = 'document_id'
       and format_type(a.atttypid, a.atttypmod) <> format_type(ref.atttypid, ref.atttypmod)
  ) then
    raise exception 'Concept-map migration failed: concept_maps.document_id does not match documents.id type.';
  end if;

  if has_table_privilege('anon', 'public.concept_maps', 'select')
     or has_table_privilege('anon', 'public.concept_maps', 'insert')
     or has_table_privilege('anon', 'public.concept_maps', 'update')
     or has_table_privilege('anon', 'public.concept_maps', 'delete') then
    raise exception 'Concept-map migration failed: anon can still use concept maps.';
  end if;

  if has_table_privilege('authenticated', 'public.concept_maps', 'select')
     or has_table_privilege('authenticated', 'public.concept_maps', 'insert')
     or has_table_privilege('authenticated', 'public.concept_maps', 'update')
     or has_table_privilege('authenticated', 'public.concept_maps', 'delete') then
    raise exception 'Concept-map migration failed: authenticated can still use concept maps.';
  end if;

  if not (
    has_table_privilege('service_role', 'public.concept_maps', 'select')
    and has_table_privilege('service_role', 'public.concept_maps', 'insert')
    and has_table_privilege('service_role', 'public.concept_maps', 'update')
    and has_table_privilege('service_role', 'public.concept_maps', 'delete')
  ) then
    raise exception 'Concept-map migration failed: service_role cannot use concept maps.';
  end if;

  if not exists (
    select 1 from pg_indexes where schemaname = 'public' and tablename = 'concept_maps'
      and indexname = 'concept_maps_user_created_idx'
  ) or not exists (
    select 1 from pg_indexes where schemaname = 'public' and tablename = 'concept_maps'
      and indexname = 'concept_maps_user_document_idx'
  ) then
    raise exception 'Concept-map migration failed: required indexes are missing.';
  end if;
end
$$;

notify pgrst, 'reload schema';

commit;
