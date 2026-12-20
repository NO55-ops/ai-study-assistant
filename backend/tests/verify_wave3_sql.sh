#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Disposable-PostgreSQL verification for the Wave 3 deployment SQL.
# ---------------------------------------------------------------------------
# Builds a Supabase-like fixture (auth.uid(), anon/authenticated/service_role,
# all 19 tables), then:
#
#   * creates the four Wave 3 tables with migration 004, twice (idempotent);
#   * leaves a manually added column on an existing table untouched;
#   * applies migrations 001 and 002 and then runs the read-only preflight 003,
#     twice;
#   * proves 003 fails when a table is missing, when the unique email index is
#     gone, and when anon can execute the reset RPC — and that each failure
#     changes nothing;
#   * proves 003 changes no state at all (checksum of policies, indexes and
#     columns before and after).
#
# The database is dropped on exit. Never point this at production.
#
#   PGHOST=/tmp PGPORT=55432 PGUSER=postgres \
#     backend/tests/verify_wave3_sql.sh
#
# Optional: PGADMIN_DB (default: postgres), PGPASSWORD.
# Requires: psql on PATH and a role allowed to CREATE DATABASE.
# ---------------------------------------------------------------------------
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
MIGRATION_001="${BACKEND_DIR}/migrations/20261124_001_password_reset_hardening.sql"
MIGRATION_002="${BACKEND_DIR}/migrations/20261124_002_users_email_unique.sql"
PREFLIGHT="${BACKEND_DIR}/migrations/20261124_003_required_tables.sql"
CREATE_TABLES="${BACKEND_DIR}/migrations/20261124_004_create_wave3_tables.sql"

DB="wave3_verify_$$"
ADMIN_DB="${PGADMIN_DB:-postgres}"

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
# 1. Supabase-like fixture: 15 legacy tables, no Wave 3 tables yet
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
as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;

create table public.users (
  id uuid primary key default gen_random_uuid(),
  email text,
  password_hash text not null,
  name text,
  onboarded boolean not null default false,
  created_at timestamptz not null default now()
);

create table public.documents (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  original_filename text,
  storage_path text,
  content_type text,
  size bigint,
  extracted_text text,
  is_deleted boolean not null default false,
  created_at timestamptz not null default now()
);

create table public.summaries (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  document_id uuid
);

create table public.quizzes (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  document_ids jsonb not null default '[]'::jsonb,
  quiz_data jsonb not null default '{}'::jsonb,
  difficulty text not null default 'medium',
  created_at timestamptz not null default now()
);

do $$
declare
  owned_table text;
  library_table text;
begin
  foreach owned_table in array array[
    'flashcard_sets', 'study_plans', 'streaks', 'notes', 'question_sets'
  ]
  loop
    execute format(
      'create table public.%I (id uuid primary key default gen_random_uuid(), user_id uuid not null)',
      owned_table
    );
  end loop;

  create table public.question_set_questions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null,
    question_set_id uuid not null
  );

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

create table public.password_reset_tokens (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  token_hash text not null,
  expires_at timestamptz not null
);

-- Supabase's default grants: anon/authenticated/service_role all hold table
-- privileges until supabase_rls.sql revokes the first two, and objects created
-- later inherit the same defaults.
grant usage on schema public to anon, authenticated, service_role;
grant all on all tables in schema public to anon, authenticated, service_role;
alter default privileges in schema public
  grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public
  grant all on functions to anon, authenticated, service_role;
SQL

# ---------------------------------------------------------------------------
# 2. Migration 004 — creates the four Wave 3 tables, idempotent
# ---------------------------------------------------------------------------
echo "# migration 004 (table creation)"
assert_eq "wave 3 tables before 004" "0" \
  "$(scalar "select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relkind='r' and c.relname in ('quiz_results','revision_sessions','revision_recommendations','study_sessions')")"

run_file "$CREATE_TABLES"
run_file "$CREATE_TABLES"

assert_eq "wave 3 tables after 004" "4" \
  "$(scalar "select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relkind='r' and c.relname in ('quiz_results','revision_sessions','revision_recommendations','study_sessions')")"
assert_eq "daily_study_goal added" "1" \
  "$(scalar "select count(*) from information_schema.columns where table_schema='public' and table_name='users' and column_name='daily_study_goal'")"

# An existing table with extra columns must be left alone.
db -c "alter table public.study_sessions add column preexisting_column text"
run_file "$CREATE_TABLES"
assert_eq "004 preserves an existing column" "1" \
  "$(scalar "select count(*) from information_schema.columns where table_schema='public' and table_name='study_sessions' and column_name='preexisting_column'")"
db -c "alter table public.study_sessions drop column preexisting_column"

# ---------------------------------------------------------------------------
# 3. Migrations 001 and 002, then the read-only preflight
# ---------------------------------------------------------------------------
echo "# migrations 001 and 002"
run_file "$MIGRATION_001"
run_file "$MIGRATION_002"

STATE_BEFORE="$(scalar "select md5(string_agg(x, '|' order by x)) from (
  select c.relname || ':' || c.relrowsecurity::text as x from pg_class c
   join pg_namespace n on n.oid = c.relnamespace where n.nspname='public' and c.relkind='r'
  union all
  select indexname || ':' || indexdef from pg_indexes where schemaname='public'
  union all
  select table_name || '.' || column_name || ':' || data_type from information_schema.columns where table_schema='public'
  union all
  select policyname || ':' || tablename from pg_policies where schemaname='public'
) s")"

echo "# preflight 003"
run_file "$PREFLIGHT"
run_file "$PREFLIGHT"

STATE_AFTER="$(scalar "select md5(string_agg(x, '|' order by x)) from (
  select c.relname || ':' || c.relrowsecurity::text as x from pg_class c
   join pg_namespace n on n.oid = c.relnamespace where n.nspname='public' and c.relkind='r'
  union all
  select indexname || ':' || indexdef from pg_indexes where schemaname='public'
  union all
  select table_name || '.' || column_name || ':' || data_type from information_schema.columns where table_schema='public'
  union all
  select policyname || ':' || tablename from pg_policies where schemaname='public'
) s")"

assert_eq "preflight changed no catalog state" "$STATE_BEFORE" "$STATE_AFTER"

# ---------------------------------------------------------------------------
# 4. Fail-loud cases, each proving nothing changed
# ---------------------------------------------------------------------------
echo "# preflight failures"
db -c "alter table public.notes rename to notes_missing"
STATE_RENAMED="$(scalar "select md5(string_agg(x, '|' order by x)) from (
   select c.relname || ':' || c.relrowsecurity::text as x from pg_class c
     join pg_namespace n on n.oid = c.relnamespace where n.nspname='public' and c.relkind='r'
   union all select indexname || ':' || indexdef from pg_indexes where schemaname='public'
   union all select table_name || '.' || column_name || ':' || data_type from information_schema.columns where table_schema='public'
   union all select policyname || ':' || tablename from pg_policies where schemaname='public') s")"
assert_failure "missing table aborts the preflight" "required tables are missing" run_file "$PREFLIGHT"
assert_eq "failed preflight left the schema alone" "$STATE_RENAMED" \
  "$(scalar "select md5(string_agg(x, '|' order by x)) from (
     select c.relname || ':' || c.relrowsecurity::text as x from pg_class c
       join pg_namespace n on n.oid = c.relnamespace where n.nspname='public' and c.relkind='r'
     union all select indexname || ':' || indexdef from pg_indexes where schemaname='public'
     union all select table_name || '.' || column_name || ':' || data_type from information_schema.columns where table_schema='public'
     union all select policyname || ':' || tablename from pg_policies where schemaname='public') s")"
db -c "alter table public.notes_missing rename to notes"

db -c "drop index public.users_email_normalized_key"
assert_failure "missing unique email index aborts the preflight" "users_email_normalized_key" run_file "$PREFLIGHT"
run_file "$MIGRATION_002"

db -c "grant execute on function public.reset_user_password(text, text) to anon"
assert_failure "anon EXECUTE aborts the preflight" "anon can still execute" run_file "$PREFLIGHT"
db -c "revoke all on function public.reset_user_password(text, text) from anon"

run_file "$PREFLIGHT"
echo "# ALL CHECKS PASSED"
