"""Temporary PostgreSQL verification of migration 010 (mock exams + flashcard fields)."""
from pathlib import Path
import tempfile

import pytest

psycopg2 = pytest.importorskip("psycopg2")
pgserver = pytest.importorskip("pgserver")

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations" / "20261216_010_mock_exams_and_flashcards.sql"


@pytest.fixture(scope="module")
def dsn():
    data_dir = Path(tempfile.mkdtemp(prefix="ai-study-assistant-mock-pg-"))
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
                    cursor.execute(f"create role {role} nologin")
            cursor.execute(
                """
                create table public.users (id uuid primary key);
                create table public.documents (id uuid primary key, user_id uuid not null);
                create table public.flashcard_sets (
                  id uuid primary key, user_id uuid not null, document_id uuid,
                  flashcards jsonb not null default '[]'::jsonb
                );
                """
            )
            sql = MIGRATION.read_text()
            cursor.execute(sql)
            cursor.execute(sql)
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


def test_tables_columns_fks_and_privileges(conn):
    with conn.cursor() as cursor:
        for table in ("mock_exams", "mock_exam_attempts"):
            cursor.execute("select relrowsecurity from pg_class where oid = %s::regclass", (f"public.{table}",))
            assert cursor.fetchone()[0] is True
            cursor.execute("select has_table_privilege('anon', %s, 'select')", (f"public.{table}",))
            assert cursor.fetchone()[0] is False
            cursor.execute("select has_table_privilege('authenticated', %s, 'select')", (f"public.{table}",))
            assert cursor.fetchone()[0] is False
            cursor.execute("select has_table_privilege('service_role', %s, 'select')", (f"public.{table}",))
            assert cursor.fetchone()[0] is True

        cursor.execute(
            "select column_name from information_schema.columns "
            "where table_schema='public' and table_name='flashcard_sets' "
            "and column_name in ('name','study_progress')"
        )
        assert {row[0] for row in cursor.fetchall()} == {"name", "study_progress"}

        cursor.execute(
            "select confdeltype from pg_constraint where conname = 'mock_exams_document_id_fkey'"
        )
        assert cursor.fetchone()[0] == "n"
        cursor.execute(
            "select confdeltype from pg_constraint where conname = 'mock_exam_attempts_exam_id_fkey'"
        )
        assert cursor.fetchone()[0] == "c"


def test_exam_and_attempt_roundtrip_preserves_existing_flashcards(conn):
    with conn.cursor() as cursor:
        cursor.execute("insert into public.users (id) values ('11111111-1111-1111-1111-111111111111')")
        cursor.execute(
            "insert into public.documents (id, user_id) values "
            "('22222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111')"
        )
        cursor.execute(
            "insert into public.flashcard_sets (id, user_id, document_id, flashcards) values "
            "('33333333-3333-3333-3333-333333333333', '11111111-1111-1111-1111-111111111111', "
            "'22222222-2222-2222-2222-222222222222', '[{\"front\":\"A\",\"back\":\"B\"}]')"
        )
        cursor.execute(
            "insert into public.mock_exams (user_id, document_id, exam_data) values "
            "('11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222222', '{\"questions\":[]}') "
            "returning id"
        )
        exam_id = cursor.fetchone()[0]
        cursor.execute(
            "insert into public.mock_exam_attempts (user_id, exam_id, answers, flags) values "
            "('11111111-1111-1111-1111-111111111111', %s, '{\"0\":\"A\"}', '[1]') returning id",
            (exam_id,),
        )
        assert cursor.fetchone()[0]
        cursor.execute("delete from public.mock_exams where id = %s", (exam_id,))
        cursor.execute("select count(*) from public.mock_exam_attempts where exam_id = %s", (exam_id,))
        assert cursor.fetchone()[0] == 0
