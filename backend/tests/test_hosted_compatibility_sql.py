"""PostgreSQL tests for the hosted TEXT-identifier migration path.

Simulates the hosted starting point:
  * 13 public tables, including legacy TEXT users.id and documents.id;
  * RLS already enabled on those 13 tables with no policies;
  * flashcard_sets without the Phase 2 columns;
  * mock_exams / mock_exam_attempts absent;
  * no migration history.

The full migration chain must preserve existing rows and identifiers, create
the missing tables with matching TEXT key columns, apply ownership policies
that compare text safely, and block duplicate active revision sessions.
"""
from pathlib import Path
import re
import tempfile

import pytest

psycopg2 = pytest.importorskip("psycopg2")
pgserver = pytest.importorskip("pgserver")

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "migrations"
RLS_FILE = ROOT / "supabase_rls.sql"
BASELINE = MIGRATIONS / "20261217_000_hosted_baseline.sql"
MIGRATION_004 = MIGRATIONS / "20261124_004_create_wave3_tables.sql"
MIGRATION_001 = MIGRATIONS / "20261124_001_password_reset_hardening.sql"
MIGRATION_002 = MIGRATIONS / "20261124_002_users_email_unique.sql"
PREFLIGHT_003 = MIGRATIONS / "20261124_003_required_tables.sql"
MIGRATION_005 = MIGRATIONS / "20261127_005_rate_limit_buckets.sql"
MIGRATION_006 = MIGRATIONS / "20261212_006_study_plan_sessions.sql"
MIGRATION_007 = MIGRATIONS / "20261213_007_concept_maps.sql"
MIGRATION_008 = MIGRATIONS / "20261214_008_revision_session_dedupe.sql"
MIGRATION_009 = MIGRATIONS / "20261215_009_revision_topic_identity.sql"
MIGRATION_010 = MIGRATIONS / "20261216_010_mock_exams_and_flashcards.sql"

ORDERED_MIGRATIONS = [
    BASELINE,
    MIGRATION_004,
    MIGRATION_001,
    MIGRATION_002,
    PREFLIGHT_003,
    MIGRATION_005,
    MIGRATION_006,
    MIGRATION_007,
    MIGRATION_008,
    MIGRATION_009,
    MIGRATION_010,
]

USER_ID = "legacy-user-1"
DOC_ID = "legacy-doc-1"
UID_TEXT = "11111111-1111-1111-1111-111111111111"

ALL_TABLES = (
    "users", "documents", "summaries", "quizzes", "flashcard_sets",
    "study_plans", "streaks", "notes", "question_sets",
    "question_set_questions", "study_sessions", "quiz_results",
    "revision_sessions", "revision_recommendations",
    "library_qualifications", "library_subjects", "library_topics",
    "library_resources", "password_reset_tokens", "study_plan_sessions",
    "concept_maps", "mock_exams", "mock_exam_attempts", "rate_limit_buckets",
)

BACKEND_ONLY_TABLES = (
    "library_qualifications", "library_subjects", "library_topics",
    "library_resources", "password_reset_tokens", "study_plan_sessions",
    "concept_maps", "mock_exams", "mock_exam_attempts",
)

SERVICE_FUNCTIONS = (
    "public.reset_user_password(text, text)",
    "public.consume_rate_limit(text, integer, integer)",
    "public.prune_rate_limit_buckets(integer)",
    "public.revision_topic_identity(text, text)",
)


@pytest.fixture(scope="module")
def dsn():
    data_dir = Path(tempfile.mkdtemp(prefix="ai-study-assistant-hosted-pg-"))
    try:
        server = pgserver.get_server(data_dir, cleanup_mode=None)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"PostgreSQL is unavailable here: {exc}")
    admin = psycopg2.connect(server.get_uri())
    admin.autocommit = True
    try:
        with admin.cursor() as cursor:
            for role in ("anon", "authenticated", "service_role"):
                cursor.execute("select 1 from pg_roles where rolname = %s", (role,))
                if cursor.fetchone() is None:
                    if role == "service_role":
                        cursor.execute("create role service_role nologin bypassrls")
                    else:
                        cursor.execute(f"create role {role} nologin")
            cursor.execute("create schema auth")
            cursor.execute(
                """
                create or replace function auth.uid() returns uuid
                language sql stable
                as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
                """
            )
            # Hosted starting point: 13 tables, TEXT identifiers, no Phase 2 mock tables.
            cursor.execute(
                """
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
                create table public.streaks (
                  id text primary key,
                  user_id text not null
                );
                create table public.notes (
                  id text primary key,
                  user_id text not null
                );
                create table public.library_qualifications (
                  id text primary key,
                  slug text,
                  status text not null default 'published'
                );
                create table public.library_subjects (
                  id text primary key,
                  slug text,
                  status text not null default 'published'
                );
                create table public.library_topics (
                  id text primary key,
                  slug text,
                  status text not null default 'published'
                );
                create table public.library_resources (
                  id text primary key,
                  slug text,
                  status text not null default 'published',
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
            )
            # Hosted RLS state: all 13 existing tables have RLS on and zero policies.
            cursor.execute(
                """
                do $$
                declare t text;
                begin
                  foreach t in array array[
                    'users','documents','summaries','quizzes','flashcard_sets',
                    'study_plans','streaks','notes','library_qualifications',
                    'library_subjects','library_topics','library_resources',
                    'password_reset_tokens'
                  ]
                  loop
                    execute format('alter table public.%I enable row level security', t);
                  end loop;
                end $$;
                """
            )
            # Supabase-style default grants.
            cursor.execute(
                """
                grant usage on schema public to anon, authenticated, service_role;
                grant all on all tables in schema public to anon, authenticated, service_role;
                alter default privileges in schema public
                  grant all on tables to anon, authenticated, service_role;
                alter default privileges in schema public
                  grant all on functions to anon, authenticated, service_role;
                """
            )
            # Existing hosted rows that must survive the migration chain.
            cursor.execute(
                "insert into public.users (id, email, password_hash, name) "
                "values (%s, 'legacy@example.com', 'legacy-hash', 'Legacy Student')",
                (USER_ID,),
            )
            cursor.execute(
                "insert into public.documents (id, user_id, original_filename) "
                "values (%s, %s, 'legacy.pdf')",
                (DOC_ID, USER_ID),
            )
            cursor.execute(
                "insert into public.flashcard_sets (id, user_id, document_id, flashcards) "
                "values ('legacy-set-1', %s, %s, '[{\"front\":\"A\",\"back\":\"B\"}]'::jsonb)",
                (USER_ID, DOC_ID),
            )
            cursor.execute(
                "insert into public.summaries (id, user_id, document_id, summary_type, content) "
                "values ('legacy-summary-1', %s, %s, 'short', 'Legacy summary')",
                (USER_ID, DOC_ID),
            )
        yield server.get_uri()
    finally:
        admin.close()
        server.cleanup()


@pytest.fixture
def conn(dsn):
    connection = psycopg2.connect(dsn)
    connection.autocommit = True
    try:
        yield connection
    finally:
        connection.close()


@pytest.fixture(scope="module")
def migrated_dsn(dsn):
    connection = psycopg2.connect(dsn)
    connection.autocommit = True
    try:
        with connection.cursor() as cursor:
            for path in ORDERED_MIGRATIONS:
                sql = path.read_text()
                cursor.execute(sql)
            cursor.execute(RLS_FILE.read_text())
        yield dsn
    finally:
        connection.close()


@pytest.fixture
def migrated(migrated_dsn):
    connection = psycopg2.connect(migrated_dsn)
    connection.autocommit = True
    try:
        yield connection
    finally:
        connection.close()


def test_existing_rows_and_rls_starting_state_are_preserved_after_chain(migrated):
    with migrated.cursor() as cursor:
        cursor.execute(
            "select id, email, password_hash from public.users where id = %s", (USER_ID,)
        )
        assert cursor.fetchone() == (USER_ID, "legacy@example.com", "legacy-hash")
        cursor.execute(
            "select user_id, document_id, flashcards from public.flashcard_sets where id = 'legacy-set-1'"
        )
        user_id, doc_id, cards = cursor.fetchone()
        assert (user_id, doc_id) == (USER_ID, DOC_ID)
        assert cards == [{"front": "A", "back": "B"}]
        cursor.execute(
            "select column_name from information_schema.columns "
            "where table_schema='public' and table_name='flashcard_sets' "
            "and column_name in ('name','study_progress')"
        )
        assert {row[0] for row in cursor.fetchall()} == {"name", "study_progress"}
        # Existing legacy columns and rows are preserved byte for byte.
        cursor.execute(
            "select content, legacy_note from public.summaries where id = 'legacy-summary-1'"
        )
        assert cursor.fetchone() == ("Legacy summary", "kept")


def test_all_23_tables_exist_and_new_key_columns_mirror_text_ids(migrated):
    with migrated.cursor() as cursor:
        cursor.execute(
            "select table_name from information_schema.tables where table_schema='public'"
        )
        tables = {row[0] for row in cursor.fetchall()}
        assert len(tables) >= 23
        for expected in (
            "users", "documents", "summaries", "quizzes", "flashcard_sets",
            "study_plans", "streaks", "notes", "question_sets",
            "question_set_questions", "study_sessions", "quiz_results",
            "revision_sessions", "revision_recommendations",
            "library_qualifications", "library_subjects", "library_topics",
            "library_resources", "password_reset_tokens", "study_plan_sessions",
            "concept_maps", "mock_exams", "mock_exam_attempts",
        ):
            assert expected in tables, expected

        for table, column, expected_type in (
            ("users", "id", "text"),
            ("documents", "id", "text"),
            ("concept_maps", "user_id", "text"),
            ("concept_maps", "document_id", "text"),
            ("revision_sessions", "user_id", "text"),
            ("revision_sessions", "document_id", "text"),
            ("study_sessions", "user_id", "text"),
            ("study_plan_sessions", "user_id", "text"),
            ("mock_exams", "id", "text"),
            ("mock_exams", "user_id", "text"),
            ("mock_exams", "document_id", "text"),
            ("mock_exam_attempts", "exam_id", "text"),
            ("mock_exam_attempts", "user_id", "text"),
        ):
            cursor.execute(
                "select udt_name from information_schema.columns "
                "where table_schema='public' and table_name=%s and column_name=%s",
                (table, column),
            )
            row = cursor.fetchone()
            assert row and row[0] == expected_type, (table, column, row)

        # Legacy non-UUID identifiers remain valid in the new related tables.
        cursor.execute(
            "insert into public.concept_maps (user_id, document_id, title, map_data) "
            "values (%s, %s, 'Legacy map', '{}'::jsonb) returning id",
            (USER_ID, DOC_ID),
        )
        assert cursor.fetchone()[0]
        cursor.execute(
            "insert into public.mock_exams (user_id, document_id, exam_data) "
            "values (%s, %s, '{\"questions\":[]}'::jsonb) returning id",
            (USER_ID, DOC_ID),
        )
        exam_id = cursor.fetchone()[0]
        cursor.execute(
            "insert into public.mock_exam_attempts (user_id, exam_id) values (%s, %s)",
            (USER_ID, exam_id),
        )


def test_revision_unique_index_works_with_text_document_ids(migrated):
    with migrated.cursor() as cursor:
        cursor.execute(
            "insert into public.revision_sessions "
            "(user_id, topic, topic_key, document_id, status, updated_at) "
            "values (%s, 'Algebra', 'algebra', %s, 'active', '2026-01-01T10:00:00Z')",
            (USER_ID, DOC_ID),
        )
        with pytest.raises(psycopg2.errors.UniqueViolation):
            cursor.execute(
                "insert into public.revision_sessions "
                "(user_id, topic, topic_key, document_id, status, updated_at) "
                "values (%s, '  ALGEBRA ', null, %s, 'active', '2026-02-01T10:00:00Z')",
                (USER_ID, DOC_ID),
            )
        cursor.execute(
            "insert into public.revision_sessions "
            "(user_id, topic, topic_key, document_id, status) "
            "values (%s, 'Algebra', 'algebra', null, 'active')",
            (USER_ID,),
        )
        cursor.execute(
            "select indexdef from pg_indexes where schemaname='public' "
            "and tablename='revision_sessions' and indexname='revision_sessions_active_unique_idx'"
        )
        indexdef = cursor.fetchone()[0]
        assert indexdef.startswith("CREATE UNIQUE INDEX")
        assert "::text" in indexdef
        assert "revision_topic_identity" in indexdef


def test_rls_policies_are_present_and_work_with_text_owner_columns(migrated):
    with migrated.cursor() as cursor:
        cursor.execute("select count(*) from pg_policies where schemaname='public'")
        assert cursor.fetchone()[0] == 52
        cursor.execute(
            "select count(*) from information_schema.role_table_grants "
            "where table_schema='public' and grantee in ('anon','authenticated')"
        )
        assert cursor.fetchone()[0] == 0

        # A UUID auth.uid() compares safely to a TEXT owner column.
        cursor.execute(
            "insert into public.users (id, email, password_hash) "
            "values (%s, 'uuid-text@example.com', 'hash')",
            (UID_TEXT,),
        )
        cursor.execute(
            "insert into public.documents (id, user_id, original_filename) "
            "values ('doc-uuid-text', %s, 'a.pdf')",
            (UID_TEXT,),
        )
        cursor.execute("grant select on public.documents to authenticated")
        try:
            cursor.execute("set role authenticated")
            cursor.execute("select set_config('request.jwt.claim.sub', %s, false)", (UID_TEXT,))
            cursor.execute("select count(*) from public.documents")
            assert cursor.fetchone()[0] == 1
        finally:
            cursor.execute("reset role")
            cursor.execute("revoke select on public.documents from authenticated")


def test_baseline_is_additive_and_idempotent_static():
    sql = BASELINE.read_text()
    stripped = "\n".join(line.split("--", 1)[0] for line in sql.splitlines()).lower()
    for forbidden in ("drop table", "drop column", "truncate", "delete from"):
        assert forbidden not in stripped, forbidden
    # The only ALTER TABLE statement allowed is enabling RLS on new tables.
    assert "alter table" in stripped
    for line in stripped.splitlines():
        if "alter table" in line:
            assert "enable row level security" in line, line
    assert "create table if not exists" in stripped
    assert "revoke all on table" in stripped
    assert "grant select, insert, update, delete on table" in stripped
    # Mirroring uses the real column types instead of hard-coded UUID.
    assert "format_type(a.atttypid, a.atttypmod)" in sql
    assert "udt_name <> 'uuid'" not in sql
    # Legacy hosted tables are verified, never created from invented DDL.
    for table in (
        "users", "documents", "summaries", "quizzes", "flashcard_sets",
        "study_plans", "streaks", "notes", "library_qualifications",
        "library_subjects", "library_topics", "library_resources",
        "password_reset_tokens",
    ):
        assert f"create table if not exists public.{table} (" not in stripped, table
    assert "legacy hosted table" in stripped
    assert "restore them from the live project backup" in stripped

    # Exactly the 10 tables absent from the hosted 13-table starting point.
    created = set(re.findall(
        r"create table if not exists public\.([a-z_]+) \(", stripped
    ))
    assert created == {
        "question_sets", "question_set_questions", "study_sessions",
        "quiz_results", "revision_sessions", "revision_recommendations",
        "study_plan_sessions", "concept_maps", "mock_exams",
        "mock_exam_attempts",
    }
    assert "23 total" in stripped
    assert "24 total" not in stripped


def test_baseline_can_run_twice_without_changing_existing_data(migrated):
    with migrated.cursor() as cursor:
        cursor.execute(BASELINE.read_text())
        cursor.execute(BASELINE.read_text())
        cursor.execute(
            "select email, name from public.users where id = %s", (USER_ID,)
        )
        assert cursor.fetchone() == ("legacy@example.com", "Legacy Student")
        cursor.execute(
            "select user_id, document_id from public.flashcard_sets where id = 'legacy-set-1'"
        )
        assert cursor.fetchone() == (USER_ID, DOC_ID)


def test_foreign_keys_reference_matching_hosted_key_types(migrated):
    with migrated.cursor() as cursor:
        cursor.execute(
            """
            select c.conname,
                   format_type(a.atttypid, a.atttypmod),
                   format_type(ref.atttypid, ref.atttypmod)
              from pg_constraint c
              join pg_attribute a
                on a.attrelid = c.conrelid and a.attnum = c.conkey[1]
              join pg_attribute ref
                on ref.attrelid = c.confrelid and ref.attnum = c.confkey[1]
             where c.contype = 'f'
               and c.connamespace = 'public'::regnamespace
            """
        )
        fks = cursor.fetchall()
        assert fks
        mismatches = [row for row in fks if row[1] != row[2]]
        assert not mismatches, mismatches
        names = {row[0] for row in fks}
        for expected in (
            "concept_maps_user_id_fkey", "concept_maps_document_id_fkey",
            "mock_exams_user_id_fkey", "mock_exams_document_id_fkey",
            "mock_exam_attempts_user_id_fkey",
            "mock_exam_attempts_exam_id_fkey",
        ):
            assert expected in names, expected


def test_baseline_aborts_and_does_not_create_a_missing_legacy_table(dsn):
    import urllib.parse

    parts = urllib.parse.urlsplit(dsn)
    guard_dsn = urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, "/baseline_guard", parts.query, parts.fragment)
    )
    admin = psycopg2.connect(dsn)
    admin.autocommit = True
    conn = None
    try:
        with admin.cursor() as cursor:
            cursor.execute("drop database if exists baseline_guard")
            cursor.execute("create database baseline_guard")
        conn = psycopg2.connect(guard_dsn)
        conn.autocommit = True
        with conn.cursor() as cursor:
            cursor.execute("create table public.users (id text primary key)")
            cursor.execute(
                "create table public.documents (id text primary key, user_id text not null)"
            )
            for table in (
                "quizzes", "flashcard_sets", "study_plans", "streaks", "notes",
            ):
                cursor.execute(
                    f"create table public.{table} (id text primary key, user_id text not null)"
                )
            for table in (
                "library_qualifications", "library_subjects", "library_topics"
            ):
                cursor.execute(
                    f"create table public.{table} "
                    "(id text primary key, slug text, status text not null default 'published')"
                )
        # public.summaries is intentionally absent.
        conn.autocommit = False
        try:
            with conn.cursor() as cursor:
                with pytest.raises(psycopg2.errors.RaiseException) as exc_info:
                    cursor.execute(BASELINE.read_text())
                message = str(exc_info.value)
                assert "legacy hosted table" in message.lower()
                assert "summaries" in message
                assert "restore" in message.lower()
        finally:
            conn.rollback()
        with conn.cursor() as cursor:
            cursor.execute("select to_regclass('public.summaries')")
            assert cursor.fetchone()[0] is None
            cursor.execute("select to_regclass('public.library_resources')")
            assert cursor.fetchone()[0] is None
            cursor.execute("select to_regclass('public.password_reset_tokens')")
            assert cursor.fetchone()[0] is None
        conn.rollback()
    finally:
        if conn is not None:
            conn.close()
        with admin.cursor() as cursor:
            cursor.execute("drop database if exists baseline_guard")
        admin.close()


def test_final_state_all_24_tables_have_rls_and_correct_privileges(migrated):
    baseline_created = (
        "question_sets", "question_set_questions", "study_sessions",
        "quiz_results", "revision_sessions", "revision_recommendations",
        "study_plan_sessions", "concept_maps", "mock_exams",
        "mock_exam_attempts",
    )
    with migrated.cursor() as cursor:
        cursor.execute(
            "select tablename from pg_tables where schemaname = 'public'"
        )
        assert {row[0] for row in cursor.fetchall()} == set(ALL_TABLES)
        assert len(ALL_TABLES) == 24

        for table in ALL_TABLES:
            cursor.execute(
                "select relrowsecurity from pg_class "
                "where oid = format('public.%%I', %s)::regclass",
                (table,),
            )
            assert cursor.fetchone()[0] is True, table
            for role in ("anon", "authenticated"):
                for privilege in ("select", "insert", "update", "delete"):
                    cursor.execute(
                        "select has_table_privilege(%s, format('public.%%I', %s), %s)",
                        (role, table, privilege),
                    )
                    assert cursor.fetchone()[0] is False, (role, table, privilege)
            for privilege in ("select", "insert", "update", "delete"):
                cursor.execute(
                    "select has_table_privilege('service_role', "
                    "format('public.%%I', %s), %s)",
                    (table, privilege),
                )
                assert cursor.fetchone()[0] is True, (table, privilege)

        # Every baseline-created table is in the RLS manifest or backend-only list.
        for table in baseline_created:
            cursor.execute(
                "select count(*) from pg_policies "
                "where schemaname = 'public' and tablename = %s",
                (table,),
            )
            policy_count = cursor.fetchone()[0]
            if table in BACKEND_ONLY_TABLES:
                assert policy_count == 0, table
            else:
                # quiz_results is append-only for direct clients: no UPDATE policy.
                expected_policies = 3 if table == "quiz_results" else 4
                assert policy_count == expected_policies, table


def test_direct_client_roles_have_no_table_or_function_access(migrated):
    with migrated.cursor() as cursor:
        for table in ALL_TABLES:
            for role in ("anon", "authenticated"):
                for privilege in ("select", "insert", "update", "delete"):
                    cursor.execute(
                        "select has_table_privilege(%s, %s, %s)",
                        (role, f"public.{table}", privilege),
                    )
                    assert cursor.fetchone()[0] is False, (role, table, privilege)
        for function in SERVICE_FUNCTIONS:
            for role in ("anon", "authenticated"):
                cursor.execute(
                    "select has_function_privilege(%s, %s, 'execute')",
                    (role, function),
                )
                assert cursor.fetchone()[0] is False, (role, function)

        cursor.execute("select rolbypassrls from pg_roles where rolname = 'service_role'")
        assert cursor.fetchone()[0] is True
        for table in ALL_TABLES:
            cursor.execute(
                "select has_table_privilege('service_role', %s, 'select')",
                (f"public.{table}",),
            )
            assert cursor.fetchone()[0] is True, table

        # Direct PostgREST-style reads as a client role must be refused.
        for role in ("anon", "authenticated"):
            cursor.execute(f"set role {role}")
            try:
                with pytest.raises(psycopg2.errors.InsufficientPrivilege):
                    cursor.execute("select count(*) from public.documents")
            finally:
                cursor.execute("reset role")


def test_auth_uid_is_null_without_supabase_jwt_and_policies_are_own_row_only(migrated):
    with migrated.cursor() as cursor:
        # The custom HS256 backend JWT never reaches PostgREST, so auth.uid() is NULL.
        cursor.execute("select auth.uid() is null")
        assert cursor.fetchone()[0] is True

        cursor.execute(
            "select tablename, qual, with_check from pg_policies where schemaname = 'public'"
        )
        rows = cursor.fetchall()
        assert len(rows) == 52
        for table, qual, with_check in rows:
            for predicate in (qual, with_check):
                if predicate is None:
                    continue
                assert "auth.uid()" in predicate and "::text" in predicate, (table, predicate)
                assert "true" not in predicate.lower(), (table, predicate)

        for table in BACKEND_ONLY_TABLES:
            cursor.execute(
                "select count(*) from pg_policies where schemaname='public' and tablename=%s",
                (table,),
            )
            assert cursor.fetchone()[0] == 0, table


def test_text_owner_policies_isolate_two_supabase_uuid_claims(migrated):
    user_a = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
    user_b = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
    with migrated.cursor() as cursor:
        cursor.execute(
            "insert into public.users (id, email, password_hash) values "
            "(%s, 'a@example.com', 'h'), (%s, 'b@example.com', 'h')",
            (user_a, user_b),
        )
        cursor.execute(
            "insert into public.documents (id, user_id, original_filename) values "
            "('doc-a', %s, 'a.pdf'), ('doc-b', %s, 'b.pdf')",
            (user_a, user_b),
        )
        cursor.execute("grant select, insert on public.documents to authenticated")
        try:
            for claim, expected in ((user_a, "doc-a"), (user_b, "doc-b")):
                cursor.execute("set role authenticated")
                cursor.execute(
                    "select set_config('request.jwt.claim.sub', %s, false)", (claim,)
                )
                cursor.execute("select id from public.documents order by id")
                assert cursor.fetchall() == [(expected,)]
                cursor.execute("reset role")

            cursor.execute("set role authenticated")
            cursor.execute("select set_config('request.jwt.claim.sub', '', false)")
            cursor.execute("select count(*) from public.documents")
            assert cursor.fetchone()[0] == 0
            cursor.execute("reset role")

            cursor.execute("set role authenticated")
            cursor.execute(
                "select set_config('request.jwt.claim.sub', %s, false)", (user_a,)
            )
            with pytest.raises(psycopg2.errors.InsufficientPrivilege):
                cursor.execute(
                    "insert into public.documents (id, user_id, original_filename) "
                    "values ('doc-cross', %s, 'cross.pdf')",
                    (user_b,),
                )
            cursor.execute("reset role")
        finally:
            try:
                cursor.execute("reset role")
            except Exception:
                pass
            cursor.execute("revoke select, insert on public.documents from authenticated")
