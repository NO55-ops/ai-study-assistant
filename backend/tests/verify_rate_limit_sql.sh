#!/usr/bin/env bash
# Disposable-PostgreSQL validation of migrations/20261127_005_rate_limit_buckets.sql
#
# Proves, against a throwaway cluster and never against Supabase:
#   * the migration applies cleanly and is re-runnable;
#   * the table is RLS-protected and has no anon/authenticated privileges;
#   * the RPC is executable by service_role only;
#   * the counter enforces the limit, resets with its window, and keeps
#     separate budgets per bucket key;
#   * concurrent claims are atomic (exactly `limit` callers are allowed);
#   * pruning removes stale windows, keeps live ones, is idempotent and safe
#     when several instances prune at the same time;
#   * the cleanup index exists.
#
# Requires psql on PATH and a disposable database. It touches nothing else.
#   PGHOST=/tmp PGPORT=55432 PGUSER=postgres PGDATABASE=ratelimit_test \
#     bash backend/tests/verify_rate_limit_sql.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
MIGRATION="$SCRIPT_DIR/../migrations/20261127_005_rate_limit_buckets.sql"
DB="${PGDATABASE:-ratelimit_test}"

fail=0
pass_count=0

say() { printf '%s\n' "$*"; }
ok() { pass_count=$((pass_count + 1)); say "  ok   - $1"; }
bad() { fail=$((fail + 1)); say "  FAIL - $1"; }

psql_q() { psql -v ON_ERROR_STOP=1 -tA -q -d "$DB" -c "$1"; }

expect_eq() { # actual expected label
  if [ "$1" = "$2" ]; then ok "$3"; else bad "$3 (expected '$2', got '$1')"; fi
}

say "# Preparing roles and applying the migration"
psql -v ON_ERROR_STOP=1 -q -d "$DB" <<'SQL'
do $$
begin
    if not exists (select 1 from pg_roles where rolname = 'anon') then
        create role anon nologin;
    end if;
    if not exists (select 1 from pg_roles where rolname = 'authenticated') then
        create role authenticated nologin;
    end if;
    if not exists (select 1 from pg_roles where rolname = 'service_role') then
        create role service_role nologin bypassrls;
    end if;
end
$$;
SQL

psql -v ON_ERROR_STOP=1 -q -d "$DB" -f "$MIGRATION"
ok "migration applied"

say "# Re-running must be a no-op"
psql -v ON_ERROR_STOP=1 -q -d "$DB" -f "$MIGRATION"
ok "migration is idempotent"

say "# Schema and privilege model"
expect_eq "$(psql_q "select to_regclass('public.rate_limit_buckets') is not null")" "t" "table exists"
expect_eq "$(psql_q "select relrowsecurity from pg_class where oid = 'public.rate_limit_buckets'::regclass")" "t" "row level security is enabled"
expect_eq "$(psql_q "select has_table_privilege('anon', 'public.rate_limit_buckets', 'select')")" "f" "anon cannot read counters"
expect_eq "$(psql_q "select has_table_privilege('authenticated', 'public.rate_limit_buckets', 'insert')")" "f" "authenticated cannot write counters"
expect_eq "$(psql_q "select has_function_privilege('anon', 'public.consume_rate_limit(text,integer,integer)', 'execute')")" "f" "anon cannot execute the RPC"
expect_eq "$(psql_q "select has_function_privilege('authenticated', 'public.consume_rate_limit(text,integer,integer)', 'execute')")" "f" "authenticated cannot execute the RPC"
expect_eq "$(psql_q "select has_function_privilege('service_role', 'public.consume_rate_limit(text,integer,integer)', 'execute')")" "t" "service_role can execute the RPC"
expect_eq "$(psql_q "select has_function_privilege('service_role', 'public.prune_rate_limit_buckets(integer)', 'execute')")" "t" "service_role can prune"
expect_eq "$(psql_q "select prosecdef from pg_proc where proname = 'consume_rate_limit'")" "t" "the RPC is SECURITY DEFINER"
expect_eq "$(psql_q "select proconfig::text like '%search_path=public, pg_temp%' from pg_proc where proname = 'consume_rate_limit'")" "t" "the RPC pins search_path"

say "# Limit enforcement"
psql -q -d "$DB" -c "delete from public.rate_limit_buckets" >/dev/null
expect_eq "$(psql_q "select (public.consume_rate_limit('test:limit', 2, 60))->>'allowed'")" "true"  "1st hit allowed"
expect_eq "$(psql_q "select (public.consume_rate_limit('test:limit', 2, 60))->>'allowed'")" "true"  "2nd hit allowed"
expect_eq "$(psql_q "select (public.consume_rate_limit('test:limit', 2, 60))->>'allowed'")" "false" "3rd hit refused"
expect_eq "$(psql_q "select (public.consume_rate_limit('test:limit', 2, 60))->>'remaining'")" "0" "remaining is clamped at zero"
expect_eq "$(psql_q "select ((public.consume_rate_limit('test:retry', 5, 60))->>'retry_after')::int")" "0" "retry_after is 0 while the caller is allowed"
expect_eq "$(psql_q "select ((public.consume_rate_limit('test:limit', 2, 60))->>'retry_after')::int between 1 and 60")" "t" "retry_after is within the window when refused"

say "# Separate budgets per key"
expect_eq "$(psql_q "select (public.consume_rate_limit('test:other', 2, 60))->>'allowed'")" "true" "a different key has its own budget"

say "# Window reset"
expect_eq "$(psql_q "select (public.consume_rate_limit('test:window', 1, 1))->>'allowed'")" "true"  "first hit of the window allowed"
expect_eq "$(psql_q "select (public.consume_rate_limit('test:window', 1, 1))->>'allowed'")" "false" "second hit refused"
sleep 1.2
expect_eq "$(psql_q "select (public.consume_rate_limit('test:window', 1, 1))->>'allowed'")" "true"  "the window expires"

say "# Concurrent claims are atomic (20 callers, limit 10)"
psql -q -d "$DB" -c "delete from public.rate_limit_buckets" >/dev/null
seq 1 20 | xargs -P 10 -I{} psql -q -tA -d "$DB" \
    -c "select (public.consume_rate_limit('test:race', 10, 60))->>'allowed'" \
    > /tmp/ratelimit_race.out
allowed=$(grep -c '^true$' /tmp/ratelimit_race.out || true)
refused=$(grep -c '^false$' /tmp/ratelimit_race.out || true)
expect_eq "$allowed" "10" "exactly 10 concurrent callers were allowed"
expect_eq "$refused" "10" "the other 10 were refused"
expect_eq "$(psql_q "select hits from public.rate_limit_buckets where bucket_key = 'test:race'")" "20" "the counter recorded every claim"
rm -f /tmp/ratelimit_race.out

say "# Pruning"
psql -q -d "$DB" -c "insert into public.rate_limit_buckets (bucket_key, window_started_at, hits) values ('test:stale', now() - interval '2 days', 5) on conflict (bucket_key) do update set window_started_at = excluded.window_started_at" >/dev/null
psql_q "select public.prune_rate_limit_buckets(86400)" >/dev/null
expect_eq "$(psql_q "select count(*) from public.rate_limit_buckets where bucket_key = 'test:stale'")" "0" "stale windows are pruned"
expect_eq "$(psql_q "select count(*) from public.rate_limit_buckets where bucket_key = 'test:race'")" "1" "live windows are kept"
expect_eq "$(psql_q "select count(*) from pg_indexes where tablename = 'rate_limit_buckets' and indexname = 'rate_limit_buckets_window_started_at_idx'")" "1" "the cleanup index exists"

say "# Concurrent pruning is safe (several backend instances)"
psql -q -d "$DB" -c "insert into public.rate_limit_buckets (bucket_key, window_started_at, hits) values ('test:prune-active', now(), 1) on conflict (bucket_key) do update set window_started_at = excluded.window_started_at" >/dev/null
psql -q -d "$DB" -c "insert into public.rate_limit_buckets (bucket_key, window_started_at, hits) values ('test:prune-stale', now() - interval '3 days', 1) on conflict (bucket_key) do update set window_started_at = excluded.window_started_at" >/dev/null
seq 1 4 | xargs -P 4 -I{} psql -q -tA -v ON_ERROR_STOP=1 -d "$DB" \
    -c "select public.prune_rate_limit_buckets(86400)" \
    > /tmp/ratelimit_prune.out
prune_calls=$(grep -c '^[0-9]\+$' /tmp/ratelimit_prune.out || true)
expect_eq "$prune_calls" "4" "four concurrent prunes all returned a count"
expect_eq "$(psql_q "select count(*) from public.rate_limit_buckets where bucket_key = 'test:prune-stale'")" "0" "the stale counter was removed"
expect_eq "$(psql_q "select count(*) from public.rate_limit_buckets where bucket_key = 'test:prune-active'")" "1" "the active counter survived concurrent pruning"
rm -f /tmp/ratelimit_prune.out

say "# Invalid input is rejected, not silently counted"
if psql_q "select public.consume_rate_limit('', 5, 60)" >/dev/null 2>&1; then
  bad "an empty bucket key was accepted"
else
  ok "an empty bucket key is rejected"
fi
if psql_q "select public.consume_rate_limit('test:bad', 0, 60)" >/dev/null 2>&1; then
  bad "a zero limit was accepted"
else
  ok "a zero limit is rejected"
fi

say ""
if [ "$fail" -eq 0 ]; then
  say "# ALL RATE-LIMIT SQL CHECKS PASSED ($pass_count checks)"
  exit 0
fi
say "# $fail CHECK(S) FAILED ($pass_count passed)"
exit 1
