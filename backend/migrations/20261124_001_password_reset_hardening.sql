-- ---------------------------------------------------------------------------
-- Wave 2 migration 001 — password reset hardening
-- ---------------------------------------------------------------------------
-- Adds the two columns the Wave 1 backend already reads, and versions the
-- `reset_user_password` RPC that was previously only documented in chat:
--
--   * public.password_reset_tokens.used_at          (single-use marker)
--   * public.users.password_changed_at              (session invalidation stamp)
--   * public.reset_user_password(text, text)        (atomic redeem)
--
-- The RPC is SECURITY DEFINER so the backend's service-role key can redeem a
-- reset without granting the caller any direct table privileges. It pins
-- `search_path` so a caller cannot shadow the tables it touches, consumes the
-- token and rotates the password in one transaction, and returns false (rather
-- than raising) for unknown, expired or already-used tokens. Only a missing
-- user row raises, which rolls the whole call back and leaves the token unused.
--
-- Concurrency: the first UPDATE is the lock. Two simultaneous redemptions of
-- the same token serialize on that row; the loser re-evaluates
-- `used_at is null` after the lock is released, matches nothing and returns
-- false. The password therefore cannot be reset twice from one link.
--
-- APPLY ORDER
--   1. this file
--   2. backend/migrations/20261124_002_users_email_unique.sql
--   3. backend/supabase_rls.sql
--
-- Run it as ONE transaction so a failed precondition or post-check leaves the
-- database unchanged. The Supabase SQL editor already wraps a paste in one
-- transaction; with psql use:
--
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 --single-transaction \
--        -f backend/migrations/20261124_001_password_reset_hardening.sql
--
-- SAFE TO RE-RUN. Every statement is idempotent: `add column if not exists`,
-- `create index if not exists`, `create or replace function`, and grant/revoke
-- statements, which are naturally idempotent.
-- ---------------------------------------------------------------------------


-- ---------------------------------------------------------------------------
-- 1. Preconditions — abort before changing anything
-- ---------------------------------------------------------------------------
do $$
declare
  missing text;
begin
  if to_regclass('public.users') is null
     or to_regclass('public.password_reset_tokens') is null then
    raise exception
      'Password reset migration not applied: public.users and public.password_reset_tokens must both exist.';
  end if;

  select string_agg(t.tbl || '.' || t.col, ', ' order by t.tbl, t.col)
    into missing
    from (values
            ('users', 'id'),
            ('users', 'password_hash'),
            ('password_reset_tokens', 'token_hash'),
            ('password_reset_tokens', 'user_id'),
            ('password_reset_tokens', 'expires_at')
         ) as t(tbl, col)
   where not exists (
           select 1
             from information_schema.columns c
            where c.table_schema = 'public'
              and c.table_name = t.tbl
              and c.column_name = t.col
         );

  if missing is not null then
    raise exception
      'Password reset migration not applied: missing required column(s): %. Create or restore them first; nothing was changed.',
      missing;
  end if;

  -- The RPC compares the token owner with users.id. If the two columns have
  -- different types the function body fails at call time, so fail here instead.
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
      'Password reset migration not applied: password_reset_tokens.user_id and users.id have different types; align them first.';
  end if;
end
$$;


-- ---------------------------------------------------------------------------
-- 2. Additive columns and indexes
-- ---------------------------------------------------------------------------
-- `used_at` is the canonical single-use marker (Wave 1 honours it first).
-- `password_changed_at` is copied into every access token as the `pwd` claim,
-- so bumping it invalidates tokens minted before the reset.
alter table public.users
  add column if not exists password_changed_at timestamptz;

alter table public.password_reset_tokens
  add column if not exists used_at timestamptz;

alter table public.password_reset_tokens
  add column if not exists created_at timestamptz not null default now();

-- Token lookup and "unused tokens for this user" are the two hot paths.
create index if not exists idx_password_reset_tokens_token_hash
  on public.password_reset_tokens (token_hash);

create index if not exists idx_password_reset_tokens_user_unused
  on public.password_reset_tokens (user_id)
  where used_at is null;


-- ---------------------------------------------------------------------------
-- 3. The RPC
-- ---------------------------------------------------------------------------
-- Return value:
--   true  -> token redeemed, password replaced, every other open token for the
--            user invalidated, password_changed_at bumped
--   false -> token unknown, expired, blank, or already used (no change)
--
-- Blank inputs return false without touching a row. Length is not validated
-- beyond non-empty because the backend already sends a SHA-256 hex digest and
-- an existing 64-char bcrypt hash; a stricter rule here would only make future
-- hashing changes brittle.
create or replace function public.reset_user_password(
    p_token_hash text,
    p_new_password_hash text
)
returns boolean
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_user_id public.password_reset_tokens.user_id%type;
  v_now     timestamptz := clock_timestamp();
  v_updated integer;
begin
  if p_token_hash is null or btrim(p_token_hash) = '' then
    return false;
  end if;
  if p_new_password_hash is null or btrim(p_new_password_hash) = '' then
    return false;
  end if;

  -- Consume the token atomically. The WHERE clause is the validity check:
  -- only an unused, unexpired token can be claimed, and RETURNING tells us
  -- whether this transaction was the one that claimed it.
  update public.password_reset_tokens
     set used_at = v_now
   where token_hash = p_token_hash
     and used_at is null
     and expires_at > v_now
  returning user_id into v_user_id;

  if v_user_id is null then
    return false;
  end if;

  update public.users
     set password_hash = p_new_password_hash,
         password_changed_at = v_now
   where id = v_user_id;

  get diagnostics v_updated = row_count;
  if v_updated <> 1 then
    -- Roll back the token consumption instead of leaving a live link burned
    -- for an account that cannot be updated.
    raise exception 'reset_user_password: user row for the token was not found'
      using errcode = 'P0002';
  end if;

  -- A reset invalidates every other outstanding link for the same account.
  update public.password_reset_tokens
     set used_at = v_now
   where user_id = v_user_id
     and used_at is null;

  return true;
end;
$$;


-- ---------------------------------------------------------------------------
-- 4. Execute privileges
-- ---------------------------------------------------------------------------
-- Supabase grants EXECUTE on new functions to PUBLIC by default, which would
-- expose /rest/v1/rpc/reset_user_password to anyone holding the public anon
-- key. Revoke that, then grant only the backend's role.
revoke all on function public.reset_user_password(text, text) from public;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    execute 'revoke all on function public.reset_user_password(text, text) from anon';
  end if;

  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    execute 'revoke all on function public.reset_user_password(text, text) from authenticated';
  end if;

  if exists (select 1 from pg_roles where rolname = 'service_role') then
    execute 'grant execute on function public.reset_user_password(text, text) to service_role';
  end if;
end
$$;


-- ---------------------------------------------------------------------------
-- 5. Post-check — the transaction rolls back if any invariant is false
-- ---------------------------------------------------------------------------
do $$
declare
  v_oid oid := to_regprocedure('public.reset_user_password(text, text)');
begin
  if v_oid is null then
    raise exception 'Password reset migration verification failed: the RPC is missing.';
  end if;

  if not (select p.prosecdef from pg_proc p where p.oid = v_oid) then
    raise exception 'Password reset migration verification failed: the RPC is not SECURITY DEFINER.';
  end if;

  if not exists (
    select 1
      from pg_proc p
      cross join lateral unnest(p.proconfig) as cfg
     where p.oid = v_oid
       and cfg like 'search_path=%'
  ) then
    raise exception 'Password reset migration verification failed: the RPC does not pin search_path.';
  end if;

  if exists (select 1 from pg_roles where rolname = 'anon') then
    if has_function_privilege('anon', v_oid, 'execute') then
      raise exception 'Password reset migration verification failed: anon can execute the RPC.';
    end if;
  end if;

  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    if has_function_privilege('authenticated', v_oid, 'execute') then
      raise exception 'Password reset migration verification failed: authenticated can execute the RPC.';
    end if;
  end if;

  if exists (select 1 from pg_roles where rolname = 'service_role') then
    if not has_function_privilege('service_role', v_oid, 'execute') then
      raise exception 'Password reset migration verification failed: service_role cannot execute the RPC.';
    end if;
  end if;

  if not exists (
    select 1 from information_schema.columns
     where table_schema = 'public' and table_name = 'users'
       and column_name = 'password_changed_at'
  ) then
    raise exception 'Password reset migration verification failed: users.password_changed_at is missing.';
  end if;

  if not exists (
    select 1 from information_schema.columns
     where table_schema = 'public' and table_name = 'password_reset_tokens'
       and column_name = 'used_at'
  ) then
    raise exception 'Password reset migration verification failed: password_reset_tokens.used_at is missing.';
  end if;
end
$$;
