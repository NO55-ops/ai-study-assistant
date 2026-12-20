"""Registration duplicate-email handling.

Two paths can discover that an address is taken:

* the pre-insert lookup, which answers 409 for the ordinary case;
* the unique index on ``lower(btrim(email))`` (migration 002), which makes the
  database the authority when two requests race past that lookup. A unique
  violation there used to escape as an unhandled 500; it must answer 409 too.
"""
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_register_conflict", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

PAYLOAD = {"name": "Test Student", "email": "Student@Example.com", "password": "pw123456"}


@pytest.fixture
def client(monkeypatch):
    backend_server.MEMORY_STORE.clear()
    monkeypatch.setattr(backend_server, "COOKIE_SECURE", False)
    return TestClient(
        backend_server.app,
        headers={"Origin": "http://testserver"},
        raise_server_exceptions=False,
    )


class _Result:
    def __init__(self, data):
        self.data = data


class _Lookup:
    def eq(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def execute(self):
        return _Result([])


class _Insert:
    def __init__(self, error):
        self.error = error

    def execute(self):
        raise self.error


class _Table:
    def __init__(self, error):
        self.error = error

    def select(self, *_args, **_kwargs):
        return _Lookup()

    def insert(self, *_args, **_kwargs):
        return _Insert(self.error)


class _Client:
    def __init__(self, error):
        self.error = error

    def table(self, _name):
        return _Table(self.error)


def _register_with_insert_error(monkeypatch, client, error):
    # The lookup always misses, so only the insert can reject the request: this
    # is exactly the concurrent-registration race.
    monkeypatch.setattr(backend_server, "supabase", _Client(error))
    return client.post("/api/auth/register", json=PAYLOAD)


def test_an_existing_account_is_a_conflict_not_a_bad_request(client):
    first = client.post("/api/auth/register", json=PAYLOAD)
    assert first.status_code == 200, first.text

    second = client.post(
        "/api/auth/register",
        json={**PAYLOAD, "email": "STUDENT@example.com"},
    )
    assert second.status_code == 409, second.text
    assert second.json()["detail"] == "Email already registered"


@pytest.mark.parametrize(
    "message",
    [
        'duplicate key value violates unique constraint "users_email_normalized_key"',
        "unique constraint violated",
        "PostgREST error: 23505",
        "Unique Violation: users_email_normalized_key",
    ],
)
def test_a_raced_duplicate_insert_is_a_conflict(monkeypatch, client, message):
    response = _register_with_insert_error(monkeypatch, client, Exception(message))

    assert response.status_code == 409, response.text
    assert response.json()["detail"] == "Email already registered"


def test_other_insert_failures_stay_server_errors(monkeypatch, client):
    response = _register_with_insert_error(
        monkeypatch, client, Exception("connection reset by peer")
    )

    assert response.status_code == 500, response.text


def test_a_duplicate_is_not_logged_with_user_supplied_values(monkeypatch, client, caplog):
    _register_with_insert_error(
        monkeypatch,
        client,
        Exception('duplicate key value violates unique constraint "users_email_normalized_key"'),
    )

    for record in caplog.records:
        assert "student@example.com" not in record.getMessage()
        assert "pw123456" not in record.getMessage()
