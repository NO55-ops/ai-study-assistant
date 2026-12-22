#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Disposable-PostgreSQL verification for the Wave 2 database security changes.
# ---------------------------------------------------------------------------
# Creates a throwaway database on the server described by the standard libpq
# environment variables, builds a Supabase-like fixture (auth.uid(), the anon /
# authenticated / service_role roles, all 20 application tables and the default
# grants Supabase gives them), then applies every Wave 2 SQL file twice.
#
# It checks:
#   * every file parses and runs (syntax + PL/pgSQL validation);
#   * re-running is safe and produces the same final state;
#   * all 20 tables have RLS and the expected 52 policies;
#   * anon/authenticated hold no table privilege and no EXECUTE on the RPC;
#   * own-row policies actually isolate two users, and WITH CHECK blocks a
#     cross-user insert;
#   * reset_user_password consumes the token, rotates the password, stamps
#     password_changed_at, invalidates sibling tokens, rejects replay/expiry,
#     and rolls the token back when the user row is missing;
#   * duplicate emails abort migration 002 without changing anything;
#   * an unexpected/permissive policy aborts the RLS file;
#   * an index with the right name but the wrong uniqueness aborts 002.
#
# The database is dropped on exit. Never point this at production; use a
# disposable server such as a local PostgreSQL cluster.
#
#   PGHOST=/tmp PGPORT=55432 PGUSER=postgres \
#     backend/tests/verify_wave2_sql.sh
#
# Optional: PGADMIN_DB (default: postgres), PGPASSWORD.
# Requires: psql on PATH and a role allowed to CREATE DATABASE.
# ---------------------------------------------------------------------------
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
MIGRATION_001="${BACKEND_DIR}/migrations/20261124_001_password_reset_hardening.sql"
MIGRATION_002="${BACKEND_DIR}/migrations/20261124_002_users_email_unique.sql"
RLS_FILE="${BACKEND_DIR}/supabase_rls.sql"

DB="wave2_verify_$$"
ADMIN_DB="${PGADMIN_DB:-postgres}"
USER_A="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
USER_B="bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
USER_GHOST="cccccccc-cccc-cccc-cccc-cccccccccccc"

admin() { psql -X -q -v ON_ERROR_STOP=1 -d "${ADMIN_DB}" "$@"; }
db() { PGOPTIONS="${PGOPTIONS:-} -c client_min_messages=warning" psql -X -q -v ON_ERROR_STOP=1 -d "${DB}" "$@"; }
run_file() { db --single-transaction -f "$1"; }
scalar() { db -Atc "$1"; }

assert_eq() {
  local label="$1" expected="$2" actual="$3"
  if [[ "$expected" != "$actual" ]]; then
    echo "FAIL: ${label}: expected '${expected}', got '${actual}'" >&2
    exit 1
  fi
  echo "ok - ${label} = ${actual}"
}

assert_failure() {
  local label="$1" expected="$2"; shift 2
  local out
  if out=$("$@" 2>&1); then
    echo "FAIL: ${label}: expected failure but the command succeeded" >&2
    exit 1
  fi
  if [[ -n "$expected" && "$out" != *"$expected"* ]]; then
    echo "FAIL: ${label}: expected message containing '${expected}', got:" >&2
    echo "$out" >&2
    exit 1
  fi
  echo "ok - ${label} (rejected)"
}

cleanup() { admin -c "drop database if exists \"${DB}\" with (force)" >/dev/null 2>&1 || true; }
trap cleanup EXIT

echo "# disposable database ${DB} on ${PGHOST:-localhost}:${PGPORT:-5432}"
admin -c "drop database if exists \"${DB}\" with (force)" >/dev/null 2>&1 || true
admin -c "create database \"${DB}\""

# ---------------------------------------------------------------------------
# 1. Supabase-like fixture
# ---------------------------------------------------------------------------
db -f - <<'SQL'
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then
    execute 'create role anon nologin';
  end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then
    execute 'create role authenticated nologin';
  end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role') then
    execute 'create role service_role nologin bypassrls';
  else
    execute 'alter role service_role bypassrls';
  end if;
end
$$;

create schema auth;
create or replace function auth.uid() returns uuid
language sql stable
as $$
  select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
$$;

create table public.users (
  id uuid primary key default gen_random_uuid(),
  email text,
  password_hash text not null,
  role text not null default 'user',
  created_at timestamptz not null default now()
);

do $$
declare
  owned_table text;
  library_table text;
begin
  foreach owned_table in array array[
    'documents', 'summaries', 'quizzes', 'flashcard_sets', 'study_plans',
    'streaks', 'notes', 'question_sets', 'question_set_questions',
    'study_sessions', 'quiz_results', 'revision_sessions',
    'revision_recommendations'
  ]
  loop
    execute format(
      'create table public.%I (id uuid primary key default gen_random_uuid(), user_id uuid not null)',
      owned_table
    );
  end loop;

  foreach library_table in array array[
    'library_qualifications', 'library_subjects', 'library_topics', 'library_resources'
  ]
  loop
    execute format(
      'create table public.%I (id uuid primary key default gen_random_uuid(), slug text, status text not null default %L)',
      library_table, 'published'
    );
  end loop;
end
$$;

create table public.study_plan_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null
);

create table public.concept_maps (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null
);

create table public.mock_exams (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null
);

create table public.mock_exam_attempts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  exam_id uuid not null
);

-- `used_at` and `created_at` are deliberately absent: migration 001 adds them,
-- which exercises the additive path.
create table public.password_reset_tokens (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  token_hash text not null,
  expires_at timestamptz not null
);

-- Supabase's default grants: every public table is readable and writable by
-- anon/authenticated until the RLS file's revoke runs.
grant usage on schema public to anon, authenticated;
grant all on all tables in schema public to anon, authenticated;
SQL

# ---------------------------------------------------------------------------
# 2. Pre-migration checks and migration 001
# ---------------------------------------------------------------------------
echo "# migration 001 (password reset)"
run_file "$MIGRATION_001"
run_file "$MIGRATION_001"

assert_eq "used_at column added" "1" \
  "$(scalar "select count(*) from information_schema.columns where table_schema='public' and table_name='password_reset_tokens' and column_name='used_at'")"
assert_eq "password_changed_at column added" "1" \
  "$(scalar "select count(*) from information_schema.columns where table_schema='public' and table_name='users' and column_name='password_changed_at'")"
assert_eq "RPC is SECURITY DEFINER" "true" \
  "$(scalar "select prosecdef::text from pg_proc where oid = to_regprocedure('public.reset_user_password(text, text)')")"
assert_eq "RPC pins search_path" "true" \
  "$(scalar "select (proconfig is not null and array_to_string(proconfig, ',') like '%search_path%')::text from pg_proc where oid = to_regprocedure('public.reset_user_password(text, text)')")"

# ---------------------------------------------------------------------------
# 3. Migration 002 duplicate preflight
# ---------------------------------------------------------------------------
echo "# migration 002 (email uniqueness)"
db -c "
  insert into public.users (id, email, password_hash) values
    ('${USER_A}', 'duplicate@example.com', 'hash-a'),
    ('${USER_B}', '  Duplicate@Example.com ', 'hash-b');
"

assert_failure "duplicate email groups abort 002" "duplicate group" run_file "$MIGRATION_002"
assert_eq "aborted 002 created no index" "0" \
  "$(scalar "select count(*) from pg_indexes where schemaname='public' and indexname='users_email_normalized_key'")"

db -c "delete from public.users where email ilike '%duplicate@example.com%' or email ilike '  duplicate@example.com '"
run_file "$MIGRATION_002"
run_file "$MIGRATION_002"

assert_eq "unique email index exists" "true" \
  "$(scalar "select i.indisunique::text from pg_index i join pg_class c on c.oid=i.indexrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relname='users_email_normalized_key'")"

db -c "insert into public.users (id, email, password_hash) values ('${USER_A}', 'user@example.com', 'hash-a')"
assert_failure "case-insensitive duplicate email rejected" "duplicate key" \
  db -c "insert into public.users (email, password_hash) values ('USER@Example.COM', 'hash-x')"

# ---------------------------------------------------------------------------
# 4. RLS file
# ---------------------------------------------------------------------------
echo "# RLS across 23 tables"
run_file "$RLS_FILE"
run_file "$RLS_FILE"

TABLES_SQL="array['users','documents','summaries','quizzes','flashcard_sets','study_plans','streaks','notes','question_sets','question_set_questions','study_sessions','study_plan_sessions','concept_maps','mock_exams','mock_exam_attempts','quiz_results','revision_sessions','revision_recommendations','library_qualifications','library_subjects','library_topics','library_resources','password_reset_tokens']"

assert_eq "tables with RLS enabled" "23" \
  "$(scalar "select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relkind='r' and c.relname = any(${TABLES_SQL}) and c.relrowsecurity")"
assert_eq "total own-row policies" "52" \
  "$(scalar "select count(*) from pg_policies where schemaname='public'")"
assert_eq "users policies (select only)" "1" \
  "$(scalar "select count(*) from pg_policies where schemaname='public' and tablename='users'")"
assert_eq "quiz_results policies (no update)" "3" \
  "$(scalar "select count(*) from pg_policies where schemaname='public' and tablename='quiz_results'")"
assert_eq "documents policies" "4" \
  "$(scalar "select count(*) from pg_policies where schemaname='public' and tablename='documents'")"
assert_eq "backend-only tables have no policies" "0" \
  "$(scalar "select count(*) from pg_policies where schemaname='public' and tablename in ('password_reset_tokens','library_qualifications','library_subjects','library_topics','library_resources','study_plan_sessions','concept_maps','mock_exams','mock_exam_attempts')")"
assert_eq "own-row predicate uses auth.uid()" "true" \
  "$(scalar "select (qual like '%auth.uid()%' and qual not like '%true%')::text from pg_policies where schemaname='public' and tablename='documents' and policyname='documents_select_own_rows'")"

assert_eq "no anon/authenticated table privileges" "0" \
  "$(scalar "select count(*) from information_schema.role_table_grants where table_schema='public' and grantee in ('anon','authenticated') and table_name = any(${TABLES_SQL})")"
assert_eq "anon cannot select documents" "false" \
  "$(scalar "select has_table_privilege('anon','public.documents','select')::text")"
assert_eq "authenticated cannot select users" "false" \
  "$(scalar "select has_table_privilege('authenticated','public.users','select')::text")"
assert_eq "anon cannot execute reset RPC" "false" \
  "$(scalar "select has_function_privilege('anon', to_regprocedure('public.reset_user_password(text, text)'), 'execute')::text")"
assert_eq "authenticated cannot execute reset RPC" "false" \
  "$(scalar "select has_function_privilege('authenticated', to_regprocedure('public.reset_user_password(text, text)'), 'execute')::text")"
assert_eq "service_role can execute reset RPC" "true" \
  "$(scalar "select has_function_privilege('service_role', to_regprocedure('public.reset_user_password(text, text)'), 'execute')::text")"

# ---------------------------------------------------------------------------
# 5. Policy behaviour (temporary grant, removed again below)
# ---------------------------------------------------------------------------
echo "# own-row policy behaviour"
db -c "insert into public.documents (id, user_id) values (gen_random_uuid(), '${USER_A}'), (gen_random_uuid(), '${USER_B}')"
db -c "grant select, insert on public.documents to authenticated"
db -c "grant select on public.users to authenticated"

assert_eq "user A sees only A's documents" "1" \
  "$(db -Atc "set role authenticated; set request.jwt.claim.sub = '${USER_A}'; select count(*) from public.documents")"
assert_eq "user B sees only B's documents" "1" \
  "$(db -Atc "set role authenticated; set request.jwt.claim.sub = '${USER_B}'; select count(*) from public.documents")"
assert_eq "user A sees only A's user row" "1" \
  "$(db -Atc "set role authenticated; set request.jwt.claim.sub = '${USER_A}'; select count(*) from public.users")"
assert_eq "anonymous claim sees no documents" "0" \
  "$(db -Atc "set role authenticated; select count(*) from public.documents")"

assert_failure "cross-user insert blocked by WITH CHECK" "row-level security" \
  db -c "set role authenticated; set request.jwt.claim.sub = '${USER_A}'; insert into public.documents (user_id) values ('${USER_B}')"

db -c "revoke select, insert on public.documents from authenticated"
db -c "revoke select on public.users from authenticated"
assert_eq "temporary grants removed" "0" \
  "$(scalar "select count(*) from information_schema.role_table_grants where table_schema='public' and grantee in ('anon','authenticated') and table_name = any(${TABLES_SQL})")"

# ---------------------------------------------------------------------------
# 6. reset_user_password behaviour
# ---------------------------------------------------------------------------
echo "# reset_user_password behaviour"
db -c "
  insert into public.users (id, email, password_hash) values ('${USER_B}', 'user-b@example.com', 'old-b');
  insert into public.password_reset_tokens (user_id, token_hash, expires_at) values
    ('${USER_A}', 'hash-valid',   now() + interval '30 minutes'),
    ('${USER_A}', 'hash-sibling', now() + interval '30 minutes'),
    ('${USER_B}', 'hash-expired', now() - interval '1 minute'),
    ('${USER_GHOST}', 'hash-ghost', now() + interval '30 minutes');
"

db -f - <<'SQL'
do $$
declare
  v_result boolean;
begin
  v_result := public.reset_user_password('hash-valid', 'new-password-hash');
  if v_result is not true then
    raise exception 'valid token was rejected';
  end if;

  if (select password_hash from public.users where id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa') <> 'new-password-hash' then
    raise exception 'password was not rotated';
  end if;

  if (select password_changed_at from public.users where id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa') is null then
    raise exception 'password_changed_at was not stamped';
  end if;

  if (select used_at from public.password_reset_tokens where token_hash = 'hash-valid') is null then
    raise exception 'redeemed token was not marked used';
  end if;

  if (select used_at from public.password_reset_tokens where token_hash = 'hash-sibling') is null then
    raise exception 'sibling token was not invalidated';
  end if;

  if (select used_at from public.password_reset_tokens where token_hash = 'hash-expired') is not null then
    raise exception 'expired token belonging to another user was touched';
  end if;

  if (select password_hash from public.users where id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb') <> 'old-b' then
    raise exception 'another user''s password was changed';
  end if;

  if public.reset_user_password('hash-valid', 'second-hash') is not false then
    raise exception 'replayed token was accepted';
  end if;

  if public.reset_user_password('hash-expired', 'second-hash') is not false then
    raise exception 'expired token was accepted';
  end if;

  if public.reset_user_password('', 'second-hash') is not false then
    raise exception 'blank token was accepted';
  end if;

  if public.reset_user_password('unknown-hash', 'second-hash') is not false then
    raise exception 'unknown token was accepted';
  end if;
end
$$;

do $$
begin
  begin
    perform public.reset_user_password('hash-ghost', 'second-hash');
    raise exception 'token for a missing user was accepted';
  exception
    when sqlstate 'P0002' then
      null;
  end;

  if (select used_at from public.password_reset_tokens where token_hash = 'hash-ghost') is not null then
    raise exception 'token stayed consumed after the missing-user rollback';
  end if;
end
$$;
SQL

assert_eq "reset RPC succeeds as service_role" "t" \
  "$(db -Atc "insert into public.password_reset_tokens (user_id, token_hash, expires_at) values ('${USER_B}', 'hash-service', now() + interval '30 minutes'); set role service_role; select public.reset_user_password('hash-service', 'service-hash')")"
assert_eq "service_role reset rotated the password" "service-hash" \
  "$(scalar "select password_hash from public.users where id='${USER_B}'")"

# ---------------------------------------------------------------------------
# 7. Safeguards
# ---------------------------------------------------------------------------
echo "# safeguards"
db -c "create policy documents_allow_all on public.documents for select using (true)"
assert_failure "unexpected permissive policy aborts RLS" "unexpected pre-existing policy" run_file "$RLS_FILE"
assert_eq "aborted RLS run left policies untouched" "53" \
  "$(scalar "select count(*) from pg_policies where schemaname='public'")"
db -c "drop policy documents_allow_all on public.documents"

db -c "create policy password_reset_tokens_direct on public.password_reset_tokens for select using (true)"
assert_failure "policy on a backend-only table aborts RLS" "unexpected pre-existing policy" run_file "$RLS_FILE"
db -c "drop policy password_reset_tokens_direct on public.password_reset_tokens"

db -c "drop index public.users_email_normalized_key"
db -c "create index users_email_normalized_key on public.users (email)"
assert_failure "non-unique index with the reserved name aborts 002" "not unique" run_file "$MIGRATION_002"
db -c "drop index public.users_email_normalized_key"

# ---------------------------------------------------------------------------
# 8. Final idempotent run and state check
# ---------------------------------------------------------------------------
echo "# final re-run"
run_file "$MIGRATION_001"
run_file "$MIGRATION_002"
run_file "$RLS_FILE"

assert_eq "final: 20 tables with RLS" "20" \
  "$(scalar "select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relkind='r' and c.relname = any(${TABLES_SQL}) and c.relrowsecurity")"
assert_eq "final: 52 policies" "52" \
  "$(scalar "select count(*) from pg_policies where schemaname='public'")"
assert_eq "final: unique email index" "true" \
  "$(scalar "select i.indisunique::text from pg_index i join pg_class c on c.oid=i.indexrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relname='users_email_normalized_key'")"
assert_eq "final: no direct-client privileges" "0" \
  "$(scalar "select count(*) from information_schema.role_table_grants where table_schema='public' and grantee in ('anon','authenticated') and table_name = any(${TABLES_SQL})")"

echo "# ALL CHECKS PASSED"
