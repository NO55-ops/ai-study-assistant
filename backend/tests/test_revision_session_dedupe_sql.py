"""Real-PostgreSQL verification of migration 008 (revision session dedupe).

Creates a disposable PostgreSQL cluster, builds the revision_sessions table
shape from migration 004, inserts duplicate active sessions, then applies the
migration twice. The database itself must then reject a second active session
for the same (user, document, topic) while still allowing completed sessions and
different contexts.
"""
from pathlib import Path

import pytest

psycopg2 = pytest.importorskip("psycopg2")
pgserver = pytest.importorskip("pgserver")

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations" / "20261214_008_revision_session_dedupe.sql"

USER_ID = "11111111-1111-1111-1111-111111111111"
DOC_A = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
DOC_B = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"


@pytest.fixture(scope="module")
def dsn():
    import tempfile

    data_dir = Path(tempfile.mkdtemp(prefix="ai-study-assistant-revision-dedupe-pg-"))
    try:
        server = pgserver.get_server(data_dir, cleanup_mode=None)
    except Exception as exc:  # pragma: no cover - depends on the host
        pytest.skip(f"PostgreSQL is unavailable here: {exc}")

    admin = psycopg2.connect(server.get_uri())
    admin.autocommit = True
    try:
        with admin.cursor() as cursor:
            cursor.execute(
                """
                create table public.revision_sessions (
                  id uuid primary key default gen_random_uuid(),
                  user_id uuid not null,
                  topic text not null,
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
                );
                insert into public.revision_sessions
                  (id, user_id, topic, topic_key, document_id, status, created_at, updated_at)
                values
                  ('22222222-2222-2222-2222-222222222221', %s, 'Algebra', 'algebra', %s,
                   'active', '2026-01-01T10:00:00Z', '2026-01-01T10:00:00Z'),
                  ('22222222-2222-2222-2222-222222222222', %s, 'Algebra', 'algebra', %s,
                   'active', '2026-02-01T10:00:00Z', '2026-02-01T10:00:00Z'),
                  ('22222222-2222-2222-2222-222222222223', %s, 'Biology', 'biology', %s,
                   'active', '2026-01-01T10:00:00Z', '2026-01-01T10:00:00Z');
                """,
                (USER_ID, DOC_A, USER_ID, DOC_A, USER_ID, DOC_A),
            )
            sql = MIGRATION.read_text()
            cursor.execute(sql)
            cursor.execute(sql)  # idempotent: a second run must also succeed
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


def test_migration_keeps_newest_active_and_completes_older_duplicates(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            "select id, status from public.revision_sessions where topic_key = 'algebra' order by created_at"
        )
        rows = cursor.fetchall()
        assert rows[0][1] == "completed"
        assert rows[1][1] == "active"
        assert str(rows[1][0]) == "22222222-2222-2222-2222-222222222222"
        # A different topic was not touched.
        cursor.execute(
            "select status from public.revision_sessions where topic_key = 'biology'"
        )
        assert cursor.fetchone()[0] == "active"


def test_index_is_unique_and_limited_to_active_sessions(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            "select indexdef from pg_indexes where schemaname = 'public' "
            "and tablename = 'revision_sessions' "
            "and indexname = 'revision_sessions_active_unique_idx'"
        )
        indexdef = cursor.fetchone()[0]
        assert indexdef.startswith("CREATE UNIQUE INDEX")
        assert "WHERE (status = 'active'::text)" in indexdef


def test_second_active_session_for_same_context_is_rejected(conn):
    with conn.cursor() as cursor:
        with pytest.raises(psycopg2.errors.UniqueViolation):
            cursor.execute(
                "insert into public.revision_sessions (user_id, topic, topic_key, document_id, status) "
                "values (%s, 'Algebra', 'algebra', %s, 'active')",
                (USER_ID, DOC_A),
            )


def test_completed_sessions_and_different_contexts_are_allowed(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            "insert into public.revision_sessions (user_id, topic, topic_key, document_id, status) "
            "values (%s, 'Algebra', 'algebra', %s, 'completed')",
            (USER_ID, DOC_A),
        )
        cursor.execute(
            "insert into public.revision_sessions (user_id, topic, topic_key, document_id, status) "
            "values (%s, 'Algebra', 'algebra', %s, 'active')",
            (USER_ID, DOC_B),
        )
        cursor.execute(
            "insert into public.revision_sessions (user_id, topic, topic_key, document_id, status) "
            "values (%s, 'Geometry', 'geometry', %s, 'active')",
            (USER_ID, DOC_A),
        )
        # A session with no document is its own context.
        cursor.execute(
            "insert into public.revision_sessions (user_id, topic, topic_key, document_id, status) "
            "values (%s, 'Algebra', 'algebra', null, 'active')",
            (USER_ID,),
        )
        with pytest.raises(psycopg2.errors.UniqueViolation):
            cursor.execute(
                "insert into public.revision_sessions (user_id, topic, topic_key, document_id, status) "
                "values (%s, 'Algebra', 'algebra', null, 'active')",
                (USER_ID,),
            )


def test_topic_key_null_falls_back_to_normalised_topic(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            "insert into public.revision_sessions (user_id, topic, topic_key, document_id, status) "
            "values (%s, '  Probability ', null, %s, 'active')",
            (USER_ID, DOC_A),
        )
        with pytest.raises(psycopg2.errors.UniqueViolation):
            cursor.execute(
                "insert into public.revision_sessions (user_id, topic, topic_key, document_id, status) "
                "values (%s, 'probability', null, %s, 'active')",
                (USER_ID, DOC_A),
            )
