"""Real-PostgreSQL verification of the concept-map migration.

Applied twice to prove it is safe to re-run, then the database itself is asked
to enforce JSON shape and status constraints.
"""
from pathlib import Path

import pytest

psycopg2 = pytest.importorskip("psycopg2")
pgserver = pytest.importorskip("pgserver")

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations" / "20261213_007_concept_maps.sql"


@pytest.fixture(scope="module")
def dsn():
    import tempfile

    data_dir = Path(tempfile.mkdtemp(prefix="ai-study-assistant-maps-pg-"))
    try:
        server = pgserver.get_server(data_dir, cleanup_mode=None)
    except Exception as exc:  # pragma: no cover - depends on the host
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
                create table public.documents (
                  id uuid primary key,
                  user_id uuid not null
                );
                insert into public.users (id) values
                  ('22222222-2222-2222-2222-222222222222');
                insert into public.documents (id, user_id) values
                  ('33333333-3333-3333-3333-333333333333', '22222222-2222-2222-2222-222222222222');
                """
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


def _insert(cursor, **overrides):
    values = {
        "id": "11111111-1111-1111-1111-111111111111",
        "user_id": "22222222-2222-2222-2222-222222222222",
        "document_id": "33333333-3333-3333-3333-333333333333",
        "title": "Quadratics",
        "map_data": '{"title": "Quadratics", "sections": []}',
        "status": "ready",
    }
    values.update(overrides)
    cursor.execute(
        """
        insert into public.concept_maps
          (id, user_id, document_id, title, map_data, status)
        values
          (%(id)s, %(user_id)s, %(document_id)s, %(title)s, %(map_data)s, %(status)s)
        """,
        values,
    )
    return values


def test_table_and_indexes_exist(conn):
    with conn.cursor() as cursor:
        cursor.execute("select to_regclass('public.concept_maps')")
        assert cursor.fetchone()[0] is not None

        cursor.execute("select indexname from pg_indexes where tablename = 'concept_maps'")
        names = {row[0] for row in cursor.fetchall()}
        assert "concept_maps_user_created_idx" in names
        assert "concept_maps_user_document_idx" in names


def test_rls_is_on_and_only_service_role_has_table_privileges(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            "select relrowsecurity from pg_class where oid = 'public.concept_maps'::regclass"
        )
        assert cursor.fetchone()[0] is True

        cursor.execute("select has_table_privilege('anon', 'public.concept_maps', 'select')")
        assert cursor.fetchone()[0] is False
        cursor.execute("select has_table_privilege('authenticated', 'public.concept_maps', 'insert')")
        assert cursor.fetchone()[0] is False
        cursor.execute("select has_table_privilege('service_role', 'public.concept_maps', 'select')")
        assert cursor.fetchone()[0] is True


def test_map_data_must_be_a_json_object(conn):
    with conn.cursor() as cursor:
        with pytest.raises(psycopg2.errors.CheckViolation):
            _insert(cursor, map_data='["not", "an", "object"]')

        _insert(cursor)


def test_status_is_limited(conn):
    with conn.cursor() as cursor:
        with pytest.raises(psycopg2.errors.CheckViolation):
            _insert(
                cursor,
                id="44444444-4444-4444-4444-444444444444",
                status="published",
            )


def test_foreign_keys_have_the_expected_delete_rules(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            "select confdeltype from pg_constraint where conname = 'concept_maps_user_id_fkey'"
        )
        assert cursor.fetchone()[0] == "c"  # ON DELETE CASCADE
        cursor.execute(
            "select confdeltype from pg_constraint where conname = 'concept_maps_document_id_fkey'"
        )
        assert cursor.fetchone()[0] == "n"  # ON DELETE SET NULL


def test_orphan_user_or_document_is_rejected(conn):
    with conn.cursor() as cursor:
        with pytest.raises(psycopg2.errors.ForeignKeyViolation):
            _insert(
                cursor,
                id="55555555-5555-5555-5555-555555555555",
                user_id="99999999-9999-9999-9999-999999999999",
            )
        with pytest.raises(psycopg2.errors.ForeignKeyViolation):
            _insert(
                cursor,
                id="66666666-6666-6666-6666-666666666666",
                document_id="99999999-9999-9999-9999-999999999999",
            )


def test_deleting_a_user_removes_maps_and_deleting_a_document_keeps_the_map(conn):
    user_id = "77777777-7777-7777-7777-777777777777"
    document_id = "88888888-8888-8888-8888-888888888888"
    with conn.cursor() as cursor:
        cursor.execute("insert into public.users (id) values (%s)", (user_id,))
        cursor.execute(
            "insert into public.documents (id, user_id) values (%s, %s)",
            (document_id, user_id),
        )
        _insert(
            cursor,
            id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
            user_id=user_id,
            document_id=document_id,
        )
        cursor.execute("delete from public.documents where id = %s", (document_id,))
        cursor.execute(
            "select document_id from public.concept_maps where id = %s",
            ("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",),
        )
        assert cursor.fetchone() == (None,)

        cursor.execute(
            "insert into public.documents (id, user_id) values (%s, %s)",
            (document_id, user_id),
        )
        cursor.execute(
            "update public.concept_maps set document_id = %s where id = %s",
            (document_id, "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
        )
        cursor.execute("delete from public.users where id = %s", (user_id,))
        cursor.execute(
            "select count(*) from public.concept_maps where id = %s",
            ("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",),
        )
        assert cursor.fetchone()[0] == 0
