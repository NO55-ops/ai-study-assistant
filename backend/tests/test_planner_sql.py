"""Real-PostgreSQL verification of the planner migration.

The migration is applied twice to prove it is safe to re-run, then the database
itself is asked to enforce the ownership, dedupe and time constraints.
"""
from pathlib import Path

import pytest

psycopg2 = pytest.importorskip("psycopg2")
pgserver = pytest.importorskip("pgserver")

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations" / "20261212_006_study_plan_sessions.sql"


@pytest.fixture(scope="module")
def dsn():
    import tempfile

    data_dir = Path(tempfile.mkdtemp(prefix="ai-study-assistant-planner-pg-"))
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
        "plan_id": "33333333-3333-3333-3333-333333333333",
        "dedupe_key": "plan:p:w1:dmonday:t0",
        "subject": "Mathematics",
        "topic": "Quadratics",
        "start_at": "2030-01-07T16:00:00Z",
        "end_at": "2030-01-07T16:40:00Z",
        "duration_minutes": 40,
        "status": "planned",
    }
    values.update(overrides)
    cursor.execute(
        """
        insert into public.study_plan_sessions
          (id, user_id, plan_id, dedupe_key, subject, topic, start_at, end_at,
           duration_minutes, status)
        values
          (%(id)s, %(user_id)s, %(plan_id)s, %(dedupe_key)s, %(subject)s, %(topic)s,
           %(start_at)s, %(end_at)s, %(duration_minutes)s, %(status)s)
        """,
        values,
    )
    return values


def test_table_and_indexes_exist(conn):
    with conn.cursor() as cursor:
        cursor.execute("select to_regclass('public.study_plan_sessions')")
        assert cursor.fetchone()[0] is not None

        cursor.execute(
            "select indexname from pg_indexes where tablename = 'study_plan_sessions'"
        )
        names = {row[0] for row in cursor.fetchall()}
        assert "study_plan_sessions_user_start_idx" in names
        assert "study_plan_sessions_user_plan_idx" in names
        assert "study_plan_sessions_user_status_idx" in names


def test_rls_is_on_and_only_service_role_has_table_privileges(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            "select relrowsecurity from pg_class where oid = 'public.study_plan_sessions'::regclass"
        )
        assert cursor.fetchone()[0] is True

        cursor.execute(
            "select has_table_privilege('anon', 'public.study_plan_sessions', 'select')"
        )
        assert cursor.fetchone()[0] is False
        cursor.execute(
            "select has_table_privilege('authenticated', 'public.study_plan_sessions', 'insert')"
        )
        assert cursor.fetchone()[0] is False
        cursor.execute(
            "select has_table_privilege('service_role', 'public.study_plan_sessions', 'select')"
        )
        assert cursor.fetchone()[0] is True


def test_duplicate_approval_key_is_rejected(conn):
    with conn.cursor() as cursor:
        _insert(cursor)
        with pytest.raises(psycopg2.errors.UniqueViolation):
            _insert(cursor, id="44444444-4444-4444-4444-444444444444")

        # A different user may use the same key.
        _insert(
            cursor,
            id="55555555-5555-5555-5555-555555555555",
            user_id="66666666-6666-6666-6666-666666666666",
        )


def test_time_order_is_enforced(conn):
    with conn.cursor() as cursor:
        with pytest.raises(psycopg2.errors.CheckViolation):
            _insert(
                cursor,
                id="77777777-7777-7777-7777-777777777777",
                dedupe_key="plan:p:w1:dtuesday:t0",
                start_at="2030-01-07T16:00:00Z",
                end_at="2030-01-07T15:00:00Z",
            )


def test_status_and_duration_are_constrained(conn):
    with conn.cursor() as cursor:
        with pytest.raises(psycopg2.errors.CheckViolation):
            _insert(
                cursor,
                id="88888888-8888-8888-8888-888888888888",
                dedupe_key="plan:p:w1:dwednesday:t0",
                status="not-a-status",
            )

        with pytest.raises(psycopg2.errors.CheckViolation):
            _insert(
                cursor,
                id="99999999-9999-9999-9999-999999999999",
                dedupe_key="plan:p:w1:dthursday:t0",
                duration_minutes=2,
            )
