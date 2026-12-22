-- ---------------------------------------------------------------------------
-- Wave 2 migration 002 — users.email uniqueness
-- ---------------------------------------------------------------------------
-- Registration currently does a "select then insert" check, which two
-- concurrent requests can both pass, creating two accounts for one address.
-- This migration makes the database the authority: one account per normalized
-- email, where "normalized" means lower-case with surrounding whitespace
-- removed (the backend already lower-cases on register and login).
--
-- Duplicate handling is deliberate and non-destructive:
--   * the preflight lists how many groups/rows collide and aborts;
--   * it never deletes, merges or rewrites a user row;
--   * the SQL editor's single transaction means an abort changes nothing.
--
-- APPLY ORDER: after 20261124_001_password_reset_hardening.sql, before
-- backend/supabase_rls.sql.
--
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 --single-transaction \
--        -f backend/migrations/20261124_002_users_email_unique.sql
--
-- SAFE TO RE-RUN. `create index if not exists` skips an index with the same
-- name; the post-check catches the one dangerous case — an index that exists
-- under this name but is NOT unique — and aborts.
-- ---------------------------------------------------------------------------


-- ---------------------------------------------------------------------------
-- 1. Preconditions
-- ---------------------------------------------------------------------------
do $$
begin
  if to_regclass('public.users') is null then
    raise exception 'Email uniqueness migration not applied: public.users does not exist.';
  end if;

  if not exists (
    select 1 from information_schema.columns
     where table_schema = 'public' and table_name = 'users' and column_name = 'email'
  ) then
    raise exception 'Email uniqueness migration not applied: public.users.email does not exist.';
  end if;
end
$$;


-- ---------------------------------------------------------------------------
-- 2. Duplicate preflight — abort before creating anything
-- ---------------------------------------------------------------------------
-- Counts only; it never prints addresses, because the migration may run
-- against real user data and the SQL output is often pasted into tickets.
-- To inspect the colliding rows yourself, run:
--
--   select lower(btrim(email)) as normalized_email, count(*)
--     from public.users
--    where email is not null
--    group by 1
--   having count(*) > 1
--    order by 2 desc;
do $$
declare
  v_groups integer;
  v_rows   integer;
begin
  select count(*), coalesce(sum(d.cnt), 0)
    into v_groups, v_rows
    from (
      select count(*) as cnt
        from public.users
       where email is not null
       group by lower(btrim(email))
      having count(*) > 1
    ) as d;

  if v_groups > 0 then
    raise exception
      'Email uniqueness migration aborted: % duplicate group(s) covering % user row(s). Resolve them first (nothing was changed). This migration never deletes or merges accounts.',
      v_groups, v_rows;
  end if;
end
$$;


-- ---------------------------------------------------------------------------
-- 3. The unique index
-- ---------------------------------------------------------------------------
-- A functional unique index is the only way to enforce case-insensitivity:
-- a plain UNIQUE(email) would still allow User@example.com beside
-- user@example.com. NULL is allowed more than once by PostgreSQL, which is
-- intentional — a user row without an email is not two rows for one address.
create unique index if not exists users_email_normalized_key
  on public.users (lower(btrim(email)));


-- ---------------------------------------------------------------------------
-- 4. Post-check
-- ---------------------------------------------------------------------------
do $$
declare
  v_is_unique boolean;
  v_groups    integer;
begin
  select i.indisunique
    into v_is_unique
    from pg_index i
    join pg_class c on c.oid = i.indexrelid
    join pg_namespace n on n.oid = c.relnamespace
   where n.nspname = 'public'
     and c.relname = 'users_email_normalized_key';

  if v_is_unique is null then
    raise exception 'Email uniqueness verification failed: users_email_normalized_key is missing.';
  end if;

  if v_is_unique is not true then
    raise exception
      'Email uniqueness verification failed: users_email_normalized_key exists but is not unique. Drop it deliberately and re-run; this migration will not replace an index it did not create.';
  end if;

  select count(*)
    into v_groups
    from (
      select lower(btrim(email))
        from public.users
       where email is not null
       group by 1
      having count(*) > 1
    ) as d;

  if v_groups > 0 then
    raise exception 'Email uniqueness verification failed: % duplicate group(s) remain.', v_groups;
  end if;
end
$$;
