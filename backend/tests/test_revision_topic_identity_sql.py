"""PostgreSQL tests for migration 009 and the shared topic-identity contract."""
from pathlib import Path
import sys
import tempfile

import pytest

psycopg2 = pytest.importorskip("psycopg2")
pgserver = pytest.importorskip("pgserver")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from topic_identity_vectors import TOPIC_IDENTITY_VECTORS  # noqa: E402
import revision_topic_contract  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MIGRATION_008 = ROOT / "migrations" / "20261214_008_revision_session_dedupe.sql"
MIGRATION_009 = ROOT / "migrations" / "20261215_009_revision_topic_identity.sql"

USER_ID = "11111111-1111-1111-1111-111111111111"
DOC_A = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
DOC_B = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"


@pytest.fixture(scope="module")
def dsn():
    data_dir = Path(tempfile.mkdtemp(prefix="ai-study-assistant-topic-identity-pg-"))
    try:
        server = pgserver.get_server(data_dir, cleanup_mode=None)
    except Exception as exc:  # pragma: no cover - depends on the host
        pytest.skip(f"PostgreSQL is unavailable here: {exc}")

    admin = psycopg2.connect(server.get_uri())
    admin.autocommit = True
    try:
        yield server.get_uri()
    finally:
        admin.close()
        server.cleanup()


@pytest.fixture
def conn(dsn):
    connection = psycopg2.connect(dsn)
    connection.autocommit = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("drop schema if exists public cascade")
            cursor.execute("create schema public")
            cursor.execute(
                """
                create table public.revision_sessions (
                  id uuid primary key default gen_random_uuid(),
                  user_id uuid not null,
                  topic text,
                  topic_key text,
                  document_id uuid,
                  document_title text,
                  difficulty text not null default 'medium',
                  status text not null default 'active',
                  brief jsonb not null default '{}'::jsonb,
                  current_question jsonb,
                  asked jsonb not null default '[]'::jsonb,
                  score jsonb not null default '{"answered":0,"correct":0}'::jsonb,
                  question_count integer not null default 5,
                  last_adaptation jsonb,
                  ended_early boolean not null default false,
                  created_at timestamptz not null default now(),
                  updated_at timestamptz not null default now(),
                  completed_at timestamptz
                )
                """
            )
            for role in ("anon", "authenticated", "service_role"):
                cursor.execute("select 1 from pg_roles where rolname = %s", (role,))
                if cursor.fetchone() is None:
                    cursor.execute(f"create role {role} nologin")
        yield connection
    finally:
        connection.close()


def _insert(cursor, session_id, *, topic_key=None, topic=None, document_id=DOC_A,
            status="active", created_at="2026-01-01T10:00:00Z",
            updated_at="2026-01-01T10:00:00Z", asked=None, score=None):
    cursor.execute(
        """
        insert into public.revision_sessions
          (id, user_id, topic, topic_key, document_id, status, created_at,
           updated_at, asked, score)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            session_id, USER_ID, topic, topic_key, document_id, status,
            created_at, updated_at,
            asked or '[]', score or '{"answered":0,"correct":0}',
        ),
    )


def test_sql_function_matches_python_contract_for_shared_vectors(conn):
    with conn.cursor() as cursor:
        cursor.execute(MIGRATION_009.read_text())
        for key, topic, expected in TOPIC_IDENTITY_VECTORS:
            assert revision_topic_contract.topic_identity(key, topic) == expected
            cursor.execute(
                "select public.revision_topic_identity(%s, %s)", (key, topic)
            )
            assert cursor.fetchone()[0] == expected, (key, topic)


def test_migration_closes_legacy_duplicates_preserves_history_and_blocks_new_duplicates(conn):
    with conn.cursor() as cursor:
        # Same canonical identity under different legacy representations.
        _insert(cursor, "22222222-2222-2222-2222-222222222221", topic="Linear Algebra",
                topic_key=None, updated_at="2026-01-01T10:00:00Z",
                asked='[{"id":"q1","question":"Q1"}]',
                score='{"answered":1,"correct":1}')
        _insert(cursor, "22222222-2222-2222-2222-222222222222", topic="linear algebra",
                topic_key=None, updated_at="2026-02-01T10:00:00Z")
        _insert(cursor, "22222222-2222-2222-2222-222222222223", topic=" Linear  Algebra ",
                topic_key=None, updated_at="2026-03-01T10:00:00Z")
        _insert(cursor, "22222222-2222-2222-2222-222222222224", topic="\tLinear\nAlgebra\r\n",
                topic_key=None, updated_at="2026-04-01T10:00:00Z")
        # Empty and NULL topics share the empty identity.
        _insert(cursor, "22222222-2222-2222-2222-222222222225", topic=None,
                topic_key=None, updated_at="2026-01-01T10:00:00Z")
        _insert(cursor, "22222222-2222-2222-2222-222222222226", topic="   ",
                topic_key=None, updated_at="2026-02-01T10:00:00Z")
        # A completed duplicate is not touched.
        _insert(cursor, "22222222-2222-2222-2222-222222222227", topic="Linear Algebra",
                topic_key="linear algebra", status="completed",
                updated_at="2025-01-01T10:00:00Z")

        cursor.execute(MIGRATION_009.read_text())
        cursor.execute(MIGRATION_009.read_text())  # idempotent re-run

        cursor.execute(
            """
            select id, status, topic_key, asked, score, ended_early
              from public.revision_sessions
             where coalesce(document_id, '00000000-0000-0000-0000-000000000000'::uuid) = %s
             order by id
            """,
            (DOC_A,),
        )
        rows = {str(row[0]): row for row in cursor.fetchall()}
        # Newest "Linear Algebra" row stays active; older variants are closed.
        assert rows["22222222-2222-2222-2222-222222222224"][1] == "active"
        for sid in ("22222222-2222-2222-2222-222222222221",
                    "22222222-2222-2222-2222-222222222222",
                    "22222222-2222-2222-2222-222222222223"):
            assert rows[sid][1] == "completed"
            assert rows[sid][5] is True
            assert rows[sid][2] == "linear algebra"
        # Answers and scores are preserved on the closed row.
        assert rows["22222222-2222-2222-2222-222222222221"][3][0]["question"] == "Q1"
        assert rows["22222222-2222-2222-2222-222222222221"][4]["correct"] == 1
        # Empty/NULL identity keeps only the newest active row.
        assert rows["22222222-2222-2222-2222-222222222226"][1] == "active"
        assert rows["22222222-2222-2222-2222-222222222225"][1] == "completed"
        assert rows["22222222-2222-2222-2222-222222222226"][2] == ""
        # Completed duplicates remain completed and unchanged.
        assert rows["22222222-2222-2222-2222-222222222227"][1] == "completed"

        # Every canonical spelling now collides with the active row.
        with pytest.raises(psycopg2.errors.UniqueViolation):
            _insert(cursor, "22222222-2222-2222-2222-222222222231",
                    topic="LINEAR  algebra", topic_key=None)
        with pytest.raises(psycopg2.errors.UniqueViolation):
            _insert(cursor, "22222222-2222-2222-2222-222222222232",
                    topic="   ", topic_key=None)
        with pytest.raises(psycopg2.errors.UniqueViolation):
            _insert(cursor, "22222222-2222-2222-2222-222222222233",
                    topic="Different", topic_key=" linear\tALGEBRA ")

        # Different document, different topic and completed rows are allowed.
        _insert(cursor, "22222222-2222-2222-2222-222222222234",
                topic="Linear Algebra", topic_key="linear algebra", document_id=DOC_B)
        _insert(cursor, "22222222-2222-2222-2222-222222222235",
                topic="Geometry", topic_key="geometry")
        _insert(cursor, "22222222-2222-2222-2222-222222222236",
                topic="Linear Algebra", topic_key="linear algebra", status="completed")


def test_009_works_after_008_and_replaces_the_index(conn):
    with conn.cursor() as cursor:
        _insert(cursor, "33333333-3333-3333-3333-333333333331",
                topic="Linear Algebra", topic_key="linear algebra",
                updated_at="2026-01-01T10:00:00Z")
        cursor.execute(MIGRATION_008.read_text())
        cursor.execute(MIGRATION_009.read_text())
        cursor.execute(
            "select indexdef from pg_indexes where schemaname = 'public' "
            "and tablename = 'revision_sessions' "
            "and indexname = 'revision_sessions_active_unique_idx'"
        )
        indexdef = cursor.fetchone()[0]
        assert indexdef.startswith("CREATE UNIQUE INDEX")
        assert "revision_topic_identity" in indexdef
        assert "WHERE (status = 'active'::text)" in indexdef


def test_009_preflight_reports_missing_column(conn):
    with conn.cursor() as cursor:
        cursor.execute("alter table public.revision_sessions drop column topic_key")
        with pytest.raises(psycopg2.errors.RaiseException) as exc_info:
            cursor.execute(MIGRATION_009.read_text())
        assert "topic_key" in str(exc_info.value)
