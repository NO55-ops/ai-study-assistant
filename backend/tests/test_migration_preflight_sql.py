"""PostgreSQL preflight-shape tests for migrations 007 and 008."""
from pathlib import Path
import tempfile

import pytest

psycopg2 = pytest.importorskip("psycopg2")
pgserver = pytest.importorskip("pgserver")

ROOT = Path(__file__).resolve().parents[1]
MIGRATION_007 = ROOT / "migrations" / "20261213_007_concept_maps.sql"
MIGRATION_008 = ROOT / "migrations" / "20261214_008_revision_session_dedupe.sql"


@pytest.fixture(scope="module")
def dsn():
    data_dir = Path(tempfile.mkdtemp(prefix="ai-study-assistant-preflight-pg-"))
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
        yield connection
    finally:
        connection.close()


def test_007_accepts_text_identifiers_and_mirrors_their_types(conn):
    with conn.cursor() as cursor:
        cursor.execute("create table public.users (id text primary key)")
        cursor.execute("create table public.documents (id text primary key, user_id text not null)")
        cursor.execute("insert into public.users (id) values ('legacy-user-1')")
        cursor.execute(
            "insert into public.documents (id, user_id) values ('legacy-doc-1', 'legacy-user-1')"
        )
        for role in ("anon", "authenticated", "service_role"):
            cursor.execute("select 1 from pg_roles where rolname = %s", (role,))
            if cursor.fetchone() is None:
                cursor.execute(f"create role {role} nologin")
        cursor.execute(MIGRATION_007.read_text())
        cursor.execute(
            "select column_name, udt_name from information_schema.columns "
            "where table_schema='public' and table_name='concept_maps' "
            "and column_name in ('user_id','document_id')"
        )
        assert dict(cursor.fetchall()) == {"user_id": "text", "document_id": "text"}
        cursor.execute(
            "insert into public.concept_maps (id, user_id, document_id, map_data) "
            "values ('legacy-map-1', 'legacy-user-1', 'legacy-doc-1', '{}')"
        )
        cursor.execute("delete from public.documents where id = 'legacy-doc-1'")
        cursor.execute("select document_id from public.concept_maps where id = 'legacy-map-1'")
        assert cursor.fetchone() == (None,)


def test_007_rejects_existing_table_with_mismatched_id_type(conn):
    with conn.cursor() as cursor:
        cursor.execute("create table public.users (id text primary key)")
        cursor.execute("create table public.documents (id text primary key, user_id text)")
        cursor.execute(
            """
            create table public.concept_maps (
              id uuid primary key,
              user_id uuid not null,
              document_id uuid,
              title text not null default 'Concept map',
              topic text,
              version integer not null default 1,
              status text not null default 'ready',
              map_data jsonb not null default '{}'::jsonb,
              created_at timestamptz not null default now(),
              updated_at timestamptz not null default now()
            )
            """
        )
        with pytest.raises(psycopg2.errors.RaiseException) as exc_info:
            cursor.execute(MIGRATION_007.read_text())
        message = str(exc_info.value)
        assert "user_id" in message
        assert "users.id is text" in message


def test_007_rejects_existing_table_missing_columns(conn):
    with conn.cursor() as cursor:
        cursor.execute("create table public.users (id uuid primary key)")
        cursor.execute("create table public.documents (id uuid primary key, user_id uuid)")
        cursor.execute(
            """
            create table public.concept_maps (
              id uuid primary key,
              user_id uuid not null,
              document_id uuid,
              title text not null,
              map_data jsonb not null
            )
            """
        )
        with pytest.raises(psycopg2.errors.RaiseException) as exc_info:
            cursor.execute(MIGRATION_007.read_text())
        message = str(exc_info.value)
        assert "missing required column" in message
        assert "status" in message


def test_008_reports_missing_revision_sessions_columns(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            """
            create table public.revision_sessions (
              id uuid primary key,
              user_id uuid not null,
              topic text not null,
              status text not null default 'active'
            )
            """
        )
        with pytest.raises(psycopg2.errors.RaiseException) as exc_info:
            cursor.execute(MIGRATION_008.read_text())
        message = str(exc_info.value)
        assert "missing required column" in message
        assert "topic_key" in message
        assert "document_id" in message
