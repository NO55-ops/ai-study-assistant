"""Fresh PostgreSQL 17 simulation of the exact 13-table hosted starting point.

Runs every production SQL file in documented order, then asserts the final
state: 24 tables, RLS on all, policies, service_role privileges, no direct
client access, and preserved legacy rows.
"""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import psycopg2

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "backend" / "migrations"
RLS = ROOT / "backend" / "supabase_rls.sql"
PG_BIN = Path("/tmp/pg17/root/usr/lib/postgresql/17/bin")
PG_LIBS = "/tmp/pg17/root/usr/lib/x86_64-linux-gnu:/tmp/pg17/root/usr/lib/postgresql/17/lib"
PORT = 55439

ORDER = [
    "20261217_000_hosted_baseline.sql",
    "20261124_004_create_wave3_tables.sql",
    "20261124_001_password_reset_hardening.sql",
    "20261124_002_users_email_unique.sql",
    "20261124_003_required_tables.sql",
    "20261127_005_rate_limit_buckets.sql",
    "20261212_006_study_plan_sessions.sql",
    "20261213_007_concept_maps.sql",
    "20261214_008_revision_session_dedupe.sql",
    "20261215_009_revision_topic_identity.sql",
    "20261216_010_mock_exams_and_flashcards.sql",
]

LEGACY_13 = [
    "users", "documents", "summaries", "quizzes", "flashcard_sets",
    "study_plans", "streaks", "notes", "library_qualifications",
    "library_subjects", "library_topics", "library_resources",
    "password_reset_tokens",
]

BASELINE_CREATED = [
    "question_sets", "question_set_questions", "study_sessions",
    "quiz_results", "revision_sessions", "revision_recommendations",
    "study_plan_sessions", "concept_maps", "mock_exams",
    "mock_exam_attempts",
]

USER_OWNED = {
    "users": 1, "documents": 4, "summaries": 4, "quizzes": 4,
    "flashcard_sets": 4, "study_plans": 4, "streaks": 4, "notes": 4,
    "question_sets": 4, "question_set_questions": 4, "study_sessions": 4,
    "quiz_results": 3, "revision_sessions": 4, "revision_recommendations": 4,
}

BACKEND_ONLY = [
    "library_qualifications", "library_subjects", "library_topics",
    "library_resources", "password_reset_tokens", "study_plan_sessions",
    "concept_maps", "mock_exams", "mock_exam_attempts", "rate_limit_buckets",
]

STARTING_SQL = """
create table public.users (
  id text primary key,
  email text,
  password_hash text not null,
  name text,
  role text not null default 'user',
  onboarded boolean not null default false,
  created_at timestamptz not null default now()
);
create table public.documents (
  id text primary key,
  user_id text not null,
  original_filename text,
  storage_path text,
  content_type text,
  size bigint,
  extracted_text text,
  is_deleted boolean not null default false,
  created_at timestamptz not null default now()
);
create table public.summaries (
  id text primary key,
  user_id text not null,
  document_id text,
  summary_type text,
  content text,
  created_at timestamptz not null default now(),
  legacy_note text default 'kept'
);
create table public.quizzes (
  id text primary key,
  user_id text not null,
  document_ids jsonb not null default '[]'::jsonb,
  quiz_data jsonb not null default '{}'::jsonb,
  difficulty text not null default 'medium',
  created_at timestamptz not null default now()
);
create table public.flashcard_sets (
  id text primary key,
  user_id text not null,
  document_id text,
  document_name text,
  flashcards jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create table public.study_plans (
  id text primary key,
  user_id text not null,
  plan_data jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create table public.streaks (id text primary key, user_id text not null);
create table public.notes (id text primary key, user_id text not null);
create table public.library_qualifications (
  id text primary key, slug text, status text not null default 'published'
);
create table public.library_subjects (
  id text primary key, slug text, status text not null default 'published'
);
create table public.library_topics (
  id text primary key, slug text, status text not null default 'published'
);
create table public.library_resources (
  id text primary key, slug text, status text not null default 'published',
  payload jsonb not null default '{}'::jsonb
);
create table public.password_reset_tokens (
  id text primary key,
  user_id text not null,
  token_hash text not null,
  expires_at timestamptz not null,
  used_at timestamptz,
  created_at timestamptz not null default now()
);
"""


def run(cmd, **kw):
    env = dict(**kw.pop("env", {}))
    env.update({"LD_LIBRARY_PATH": PG_LIBS, "PGPORT": str(PORT)})
    return subprocess.run(cmd, check=True, env=env, text=True, **kw)


def main():
    data_dir = Path(tempfile.mkdtemp(prefix="pg17-seq-"))
    log = data_dir / "server.log"
    run([str(PG_BIN / "initdb"), "-D", str(data_dir / "data"), "-U", "postgres",
         "--auth=trust", "--no-locale", "-E", "UTF8"],
        stdout=subprocess.DEVNULL)
    server = subprocess.Popen(
        [str(PG_BIN / "postgres"), "-D", str(data_dir / "data"), "-p", str(PORT),
         "-k", str(data_dir), "-h", "127.0.0.1"],
        stdout=open(log, "w"), stderr=subprocess.STDOUT,
        env={"LD_LIBRARY_PATH": PG_LIBS, "PATH": "/usr/bin:/bin"},
    )
    try:
        for _ in range(50):
            try:
                psycopg2.connect(host="127.0.0.1", port=PORT, user="postgres", dbname="postgres").close()
                break
            except Exception:
                time.sleep(0.2)
        else:
            raise RuntimeError("server did not start")

        conn = psycopg2.connect(host="127.0.0.1", port=PORT, user="postgres", dbname="postgres")
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("select version()")
        print("SERVER:", cur.fetchone()[0])

        cur.execute("""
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
            end $$;
        """)
        cur.execute("create schema auth")
        cur.execute("""
            create function auth.uid() returns uuid language sql stable as $$
              select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
            $$;
        """)
        cur.execute(STARTING_SQL)
        cur.execute("""
            do $$
            declare t text;
            begin
              foreach t in array array[
                'users','documents','summaries','quizzes','flashcard_sets',
                'study_plans','streaks','notes','library_qualifications',
                'library_subjects','library_topics','library_resources',
                'password_reset_tokens'
              ] loop
                execute format('alter table public.%I enable row level security', t);
              end loop;
            end $$;
        """)
        cur.execute("""
            grant usage on schema public to anon, authenticated, service_role;
            grant all on all tables in schema public to anon, authenticated, service_role;
            alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
            alter default privileges in schema public grant all on functions to anon, authenticated, service_role;
        """)
        cur.execute("""
            insert into public.users (id, email, password_hash, name)
            values ('legacy-user-1', 'legacy@example.com', 'legacy-hash', 'Legacy Student');
            insert into public.documents (id, user_id, original_filename)
            values ('legacy-doc-1', 'legacy-user-1', 'legacy.pdf');
            insert into public.flashcard_sets (id, user_id, document_id, flashcards)
            values ('legacy-set-1', 'legacy-user-1', 'legacy-doc-1', '[{"front":"A","back":"B"}]'::jsonb);
            insert into public.summaries (id, user_id, document_id, summary_type, content)
            values ('legacy-summary-1', 'legacy-user-1', 'legacy-doc-1', 'short', 'Legacy summary');
        """)

        def audit(step):
            cur.execute("select tablename from pg_tables where schemaname='public' order by 1")
            tables = [r[0] for r in cur.fetchall()]
            new_tables = [t for t in tables if t not in LEGACY_13]
            for table in tables:
                cur.execute("select relrowsecurity from pg_class where oid = format('public.%%I', %s)::regclass", (table,))
                assert cur.fetchone()[0] is True, f"{step}: RLS off on {table}"
                for priv in ("select", "insert", "update", "delete"):
                    cur.execute("select has_table_privilege('service_role', format('public.%%I', %s), %s)", (table, priv))
                    assert cur.fetchone()[0] is True, f"{step}: service_role lacks {priv} on {table}"
            for table in new_tables:
                for role in ("anon", "authenticated"):
                    for priv in ("select", "insert", "update", "delete"):
                        cur.execute("select has_table_privilege(%s, format('public.%%I', %s), %s)", (role, table, priv))
                        assert cur.fetchone()[0] is False, f"{step}: {role} has {priv} on {table}"
            # Effective access check: a direct client sees zero rows or is refused.
            for table in tables:
                for role in ("anon", "authenticated"):
                    cur.execute(f"set role {role}")
                    try:
                        cur.execute(f"select count(*) from public.{table}")
                        rows = cur.fetchone()[0]
                    except psycopg2.errors.InsufficientPrivilege:
                        rows = "denied"
                    finally:
                        cur.execute("reset role")
                    assert rows in (0, "denied"), f"{step}: {role} sees {rows} row(s) in {table}"
            # Functions present at this point stay backend-only.
            for fn in (
                "public.reset_user_password(text, text)",
                "public.consume_rate_limit(text, integer, integer)",
                "public.prune_rate_limit_buckets(integer)",
                "public.revision_topic_identity(text, text)",
            ):
                cur.execute("select to_regprocedure(%s)", (fn,))
                if cur.fetchone()[0] is None:
                    continue
                for role in ("anon", "authenticated"):
                    cur.execute("select has_function_privilege(%s, %s, 'execute')", (role, fn))
                    assert cur.fetchone()[0] is False, f"{step}: {role} can execute {fn}"
                cur.execute("select has_function_privilege('service_role', %s, 'execute')", (fn,))
                assert cur.fetchone()[0] is True, f"{step}: service_role cannot execute {fn}"
            print(f"  AUDIT {step}: {len(tables)} tables; RLS on {len(tables)}/{len(tables)}; "
                  f"new tables={len(new_tables)} with no anon/auth privileges; "
                  f"direct-client row access blocked; service_role OK")
            return tables

        cur.execute("select count(*) from pg_tables where schemaname = 'public'")
        assert cur.fetchone()[0] == 13
        print("STARTING STATE: 13 tables, RLS on, 0 policies")
        audit("S0 starting state")

        for name in ORDER:
            path = MIGRATIONS / name
            sql = path.read_text()
            cur.execute(sql)
            cur.execute("select count(*) from pg_tables where schemaname = 'public'")
            count = cur.fetchone()[0]
            print(f"OK {name} -> {count} tables")
            tables = audit(name)
            if name == "20261217_000_hosted_baseline.sql":
                assert len(tables) == 23, tables
                assert set(tables) == set(LEGACY_13) | set(BASELINE_CREATED)
                print("  baseline: 13 legacy + 10 created = 23 tables")

        cur.execute(RLS.read_text())
        cur.execute("notify pgrst, 'reload schema';")
        print("OK supabase_rls.sql + notify pgrst, 'reload schema';")
        audit("S6 supabase_rls.sql")

        # Idempotent re-run of the full chain in order.
        for name in ORDER:
            cur.execute((MIGRATIONS / name).read_text())
        cur.execute(RLS.read_text())
        cur.execute("notify pgrst, 'reload schema';")
        print("OK idempotent re-run of full chain + RLS + reload")
        audit("idempotent re-run after S6")

        cur.execute("select tablename from pg_tables where schemaname='public' order by 1")
        tables = [r[0] for r in cur.fetchall()]
        assert len(tables) == 24, tables
        assert set(tables) == set(LEGACY_13) | set(BASELINE_CREATED) | {"rate_limit_buckets"}
        print("FINAL: 24 tables = 13 legacy + 10 baseline + rate_limit_buckets")

        for table in tables:
            cur.execute("select relrowsecurity from pg_class where oid = format('public.%%I', %s)::regclass", (table,))
            assert cur.fetchone()[0] is True, f"RLS off: {table}"
            for role in ("anon", "authenticated"):
                for priv in ("select", "insert", "update", "delete"):
                    cur.execute("select has_table_privilege(%s, format('public.%%I', %s), %s)", (role, table, priv))
                    assert cur.fetchone()[0] is False, (role, table, priv)
            for priv in ("select", "insert", "update", "delete"):
                cur.execute("select has_table_privilege('service_role', format('public.%%I', %s), %s)", (table, priv))
                assert cur.fetchone()[0] is True, (table, priv)
            cur.execute("select count(*) from pg_policies where schemaname='public' and tablename=%s", (table,))
            policies = cur.fetchone()[0]
            if table in BACKEND_ONLY:
                assert policies == 0, (table, policies)
            else:
                assert policies == USER_OWNED[table], (table, policies, USER_OWNED[table])

        cur.execute("select count(*) from pg_policies where schemaname='public'")
        assert cur.fetchone()[0] == 52
        cur.execute("select count(*) from information_schema.role_table_grants where table_schema='public' and grantee in ('anon','authenticated')")
        assert cur.fetchone()[0] == 0

        for fn in (
            "public.reset_user_password(text, text)",
            "public.consume_rate_limit(text, integer, integer)",
            "public.prune_rate_limit_buckets(integer)",
            "public.revision_topic_identity(text, text)",
        ):
            for role in ("anon", "authenticated"):
                cur.execute("select has_function_privilege(%s, %s, 'execute')", (role, fn))
                assert cur.fetchone()[0] is False, (role, fn)
            cur.execute("select has_function_privilege('service_role', %s, 'execute')", (fn,))
            assert cur.fetchone()[0] is True, fn

        cur.execute("select email, name from public.users where id='legacy-user-1'")
        assert cur.fetchone() == ("legacy@example.com", "Legacy Student")
        cur.execute("select content, legacy_note from public.summaries where id='legacy-summary-1'")
        assert cur.fetchone() == ("Legacy summary", "kept")
        cur.execute("select user_id, document_id from public.flashcard_sets where id='legacy-set-1'")
        assert cur.fetchone() == ("legacy-user-1", "legacy-doc-1")

        print("ASSERTIONS PASSED: RLS on all 24; 52 policies; service_role has all 4 privileges on all 24; anon/authenticated have none; 4 functions service_role-only; legacy rows preserved.")
        print("SHA256 of executed files:")
        for path in [MIGRATIONS / n for n in ORDER] + [RLS]:
            print(" ", hashlib.sha256(path.read_bytes()).hexdigest(), path.relative_to(ROOT))
        conn.close()
    finally:
        server.terminate()
        
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


if __name__ == "__main__":
    main()
