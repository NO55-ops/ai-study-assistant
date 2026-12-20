-- 20261127_005_rate_limit_buckets.sql
--
-- Durable rate limiting for login, registration and paid AI endpoints.
--
-- Why a table rather than a process-local counter: the API runs on Render, so
-- an in-memory limiter resets on every deploy/restart and is not shared by two
-- instances. Neither property is acceptable for credential stuffing or for
-- bounding AI spend.
--
-- The counter is claimed by a single INSERT ... ON CONFLICT DO UPDATE, so
-- concurrent requests -- from one instance or several -- cannot both read the
-- same hit count and write the same increment. Each row is its own window.
--
-- Keys are SHA-256 digests computed by the backend; raw IP addresses and email
-- addresses are never stored here.
--
-- Access: service_role only. `public`, `anon` and `authenticated` have neither
-- table privileges nor EXECUTE, so a browser holding the public anon key cannot
-- read, raise or reset a counter.
--
-- Reversible: yes. `drop table public.rate_limit_buckets` plus the two
-- functions removes the feature; no other schema object depends on them.
--
-- Safe to re-run.

begin;

create table if not exists public.rate_limit_buckets (
    bucket_key text primary key,
    window_started_at timestamptz not null default now(),
    hits integer not null default 0
);

comment on table public.rate_limit_buckets is
    'Fixed-window rate-limit counters keyed by SHA-256 digest. Backend only.';

alter table public.rate_limit_buckets enable row level security;

revoke all on table public.rate_limit_buckets from public, anon, authenticated;
grant select, insert, update, delete on table public.rate_limit_buckets to service_role;

-- Cleanup deletes by age; without this index every prune scans the whole table.
create index if not exists rate_limit_buckets_window_started_at_idx
    on public.rate_limit_buckets (window_started_at);

-- Claim one hit in a fixed window and report the decision.
-- Returns: {"allowed": bool, "hits": int, "remaining": int, "retry_after": int}
create or replace function public.consume_rate_limit(
    p_bucket_key text,
    p_limit integer,
    p_window_seconds integer
) returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_now timestamptz := clock_timestamp();
    v_hits integer;
    v_window_started_at timestamptz;
    v_retry_after integer;
begin
    if p_bucket_key is null or length(p_bucket_key) = 0 or length(p_bucket_key) > 200 then
        raise exception 'invalid rate-limit bucket key';
    end if;

    if p_limit is null or p_limit < 1 or p_window_seconds is null or p_window_seconds < 1 then
        raise exception 'invalid rate-limit configuration';
    end if;

    insert into public.rate_limit_buckets as bucket (bucket_key, window_started_at, hits)
    values (p_bucket_key, v_now, 1)
    on conflict (bucket_key) do update
        set hits = case
                when bucket.window_started_at <= v_now - make_interval(secs => p_window_seconds)
                    then 1
                else bucket.hits + 1
            end,
            window_started_at = case
                when bucket.window_started_at <= v_now - make_interval(secs => p_window_seconds)
                    then v_now
                else bucket.window_started_at
            end
    returning bucket.hits, bucket.window_started_at
    into v_hits, v_window_started_at;

    v_retry_after := greatest(
        ceil(extract(epoch from (
            (v_window_started_at + make_interval(secs => p_window_seconds)) - v_now
        ))),
        1
    )::integer;

    return jsonb_build_object(
        'allowed', v_hits <= p_limit,
        'hits', v_hits,
        'remaining', greatest(p_limit - v_hits, 0),
        'retry_after', case when v_hits <= p_limit then 0 else v_retry_after end
    );
end;
$$;

-- Housekeeping: drop windows nobody has touched for a day.
create or replace function public.prune_rate_limit_buckets(
    p_older_than_seconds integer default 86400
) returns integer
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_deleted integer;
begin
    delete from public.rate_limit_buckets
     where window_started_at
           < clock_timestamp() - make_interval(secs => greatest(coalesce(p_older_than_seconds, 86400), 60));
    get diagnostics v_deleted = row_count;
    return v_deleted;
end;
$$;

revoke all on function public.consume_rate_limit(text, integer, integer)
    from public, anon, authenticated;
revoke all on function public.prune_rate_limit_buckets(integer)
    from public, anon, authenticated;

grant execute on function public.consume_rate_limit(text, integer, integer) to service_role;
grant execute on function public.prune_rate_limit_buckets(integer) to service_role;

-- Post-check: roll back rather than leave the table or functions exposed.
do $$
declare
  v_bad text;
begin
  if to_regclass('public.rate_limit_buckets') is null then
    raise exception 'Rate-limit migration failed: rate_limit_buckets is missing.';
  end if;

  if not exists (
    select 1 from pg_class
     where oid = 'public.rate_limit_buckets'::regclass
       and relrowsecurity
  ) then
    raise exception 'Rate-limit migration failed: row level security is not enabled.';
  end if;

  if exists (select 1 from pg_roles where rolname = 'anon') then
    if has_table_privilege('anon', 'public.rate_limit_buckets', 'select')
       or has_table_privilege('anon', 'public.rate_limit_buckets', 'insert')
       or has_table_privilege('anon', 'public.rate_limit_buckets', 'update')
       or has_table_privilege('anon', 'public.rate_limit_buckets', 'delete') then
      raise exception 'Rate-limit migration failed: anon can use rate_limit_buckets.';
    end if;
    if has_function_privilege('anon', 'public.consume_rate_limit(text, integer, integer)', 'execute')
       or has_function_privilege('anon', 'public.prune_rate_limit_buckets(integer)', 'execute') then
      raise exception 'Rate-limit migration failed: anon can execute rate-limit functions.';
    end if;
  end if;

  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    if has_table_privilege('authenticated', 'public.rate_limit_buckets', 'select')
       or has_table_privilege('authenticated', 'public.rate_limit_buckets', 'insert')
       or has_table_privilege('authenticated', 'public.rate_limit_buckets', 'update')
       or has_table_privilege('authenticated', 'public.rate_limit_buckets', 'delete') then
      raise exception 'Rate-limit migration failed: authenticated can use rate_limit_buckets.';
    end if;
    if has_function_privilege('authenticated', 'public.consume_rate_limit(text, integer, integer)', 'execute')
       or has_function_privilege('authenticated', 'public.prune_rate_limit_buckets(integer)', 'execute') then
      raise exception 'Rate-limit migration failed: authenticated can execute rate-limit functions.';
    end if;
  end if;

  if exists (select 1 from pg_roles where rolname = 'service_role') then
    if not (
      has_table_privilege('service_role', 'public.rate_limit_buckets', 'select')
      and has_table_privilege('service_role', 'public.rate_limit_buckets', 'insert')
      and has_table_privilege('service_role', 'public.rate_limit_buckets', 'update')
      and has_table_privilege('service_role', 'public.rate_limit_buckets', 'delete')
    ) then
      raise exception 'Rate-limit migration failed: service_role cannot use rate_limit_buckets.';
    end if;
    if not has_function_privilege('service_role', 'public.consume_rate_limit(text, integer, integer)', 'execute')
       or not has_function_privilege('service_role', 'public.prune_rate_limit_buckets(integer)', 'execute') then
      raise exception 'Rate-limit migration failed: service_role cannot execute rate-limit functions.';
    end if;
  end if;
end
$$;

-- PostgREST caches the schema; without this the new RPC answers 404 until the
-- cache is reloaded.
notify pgrst, 'reload schema';

commit;
