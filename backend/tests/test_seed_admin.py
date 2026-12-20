"""Regression tests for the startup admin seed.

The previous implementation skipped the default admin only when *both*
``ADMIN_EMAIL`` and ``ADMIN_PASSWORD`` were unset in production, so configuring
just one of them still created ``admin@studyai.com`` / ``admin123``. It also
rewrote an existing admin's password hash on every boot, crashed when the stored
row had no ``password_hash``, and treated an unset ``APP_ENV`` as development.

These tests pin the fail-closed behaviour in place.
"""
import asyncio
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_seed_admin", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)


# ---------------------------------------------------------------------------
# Minimal stand-in for the users collection
# ---------------------------------------------------------------------------
class _Collection:
    def __init__(self, rows=None):
        self.rows = [dict(row) for row in (rows or [])]

    async def find_one(self, query=None, projection=None, sort=None):
        for row in self.rows:
            if all(row.get(key) == value for key, value in (query or {}).items()):
                return dict(row)
        return None

    async def insert_one(self, document):
        stored = dict(document)
        if any(row.get("id") == stored.get("id") for row in self.rows):
            raise ValueError('duplicate key value violates unique constraint "users_pkey"')
        self.rows.append(stored)
        return dict(stored)

    async def update_one(self, query, update):
        payload = update.get("$set", update) if isinstance(update, dict) else update
        changed = 0
        for row in self.rows:
            if all(row.get(key) == value for key, value in (query or {}).items()):
                row.update(payload)
                changed += 1
        return type("Result", (), {"matched_count": changed, "modified_count": changed})()


class _Db:
    def __init__(self, users=None):
        self.users = _Collection(users)


@pytest.fixture
def env(monkeypatch, tmp_path):
    """Isolated db, isolated credential directory, no ambient admin env vars."""
    db = _Db()
    monkeypatch.setattr(backend_server, "db", db)
    # Keep the developer credential file out of the repository during tests.
    monkeypatch.setattr(backend_server, "ROOT_DIR", tmp_path)
    for name in ("APP_ENV", "ADMIN_EMAIL", "ADMIN_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    return db


def _seed():
    asyncio.run(backend_server.seed_admin())


def _credentials_file(tmp_path):
    return tmp_path / "memory" / "test_credentials.md"


# ---------------------------------------------------------------------------
# Production must fail closed
# ---------------------------------------------------------------------------
def test_production_without_credentials_creates_no_admin(env, monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "production")

    _seed()

    assert env.users.rows == []
    assert not _credentials_file(tmp_path).exists()


@pytest.mark.parametrize(
    "configured, missing",
    [("ADMIN_EMAIL", "ADMIN_PASSWORD"), ("ADMIN_PASSWORD", "ADMIN_EMAIL")],
)
def test_production_with_only_one_variable_creates_no_admin(env, monkeypatch, configured, missing):
    """The old ``and`` guard let either variable alone create the default login."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv(configured, "admin@example.com" if configured == "ADMIN_EMAIL" else "a-long-enough-password")

    _seed()

    assert env.users.rows == []


def test_production_rejects_a_short_admin_password(env, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_EMAIL", "owner@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "short")

    _seed()

    assert env.users.rows == []


def test_unset_or_unknown_app_env_is_treated_as_production(env, monkeypatch):
    """An unset APP_ENV used to mean development, which is how production defaulted."""
    for app_env in (None, "", "prod", "Production-EU"):
        env.users.rows = []
        if app_env is None:
            monkeypatch.delenv("APP_ENV", raising=False)
        else:
            monkeypatch.setenv("APP_ENV", app_env)

        _seed()

        assert env.users.rows == [], app_env


def test_production_creates_the_configured_admin_once(env, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_EMAIL", "owner@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "a-strong-production-password")

    _seed()

    assert len(env.users.rows) == 1
    account = env.users.rows[0]
    assert account["email"] == "owner@example.com"
    assert account["role"] == "admin"
    assert account["onboarded"] is True
    assert account["password_hash"] != "a-strong-production-password"
    assert backend_server.verify_password("a-strong-production-password", account["password_hash"])

    # A second boot must not create a duplicate or rotate the password.
    original_hash = account["password_hash"]
    _seed()
    assert len(env.users.rows) == 1
    assert env.users.rows[0]["password_hash"] == original_hash


def test_production_never_rewrites_an_existing_admin_password(env, monkeypatch):
    existing_hash = backend_server.hash_password("the-real-owner-password")
    env.users.rows.append(
        {
            "id": "admin-1",
            "email": "owner@example.com",
            "password_hash": existing_hash,
            "name": "Owner",
            "role": "admin",
            "onboarded": True,
            "created_at": "2026-01-01T00:00:00+00:00",
        }
    )
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_EMAIL", "owner@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "a-different-strong-password")

    _seed()

    assert len(env.users.rows) == 1
    assert env.users.rows[0]["password_hash"] == existing_hash
    assert backend_server.verify_password("the-real-owner-password", env.users.rows[0]["password_hash"])


def test_an_admin_row_without_a_password_hash_does_not_crash_startup(env, monkeypatch):
    env.users.rows.append({"id": "admin-1", "email": "owner@example.com", "role": "admin"})
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_EMAIL", "owner@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "a-strong-production-password")

    _seed()

    assert len(env.users.rows) == 1
    assert "password_hash" not in env.users.rows[0]


# ---------------------------------------------------------------------------
# Development keeps its convenience login
# ---------------------------------------------------------------------------
def test_development_still_seeds_the_default_admin(env, monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "development")

    _seed()

    assert len(env.users.rows) == 1
    account = env.users.rows[0]
    assert account["email"] == backend_server.DEFAULT_ADMIN_EMAIL
    assert backend_server.verify_password(backend_server.DEFAULT_ADMIN_PASSWORD, account["password_hash"])

    credentials = _credentials_file(tmp_path)
    assert credentials.exists()
    assert backend_server.DEFAULT_ADMIN_EMAIL in credentials.read_text()


def test_development_still_applies_a_changed_dev_password(env, monkeypatch):
    env.users.rows.append(
        {
            "id": "admin-1",
            "email": "admin@studyai.com",
            "password_hash": backend_server.hash_password("admin123"),
            "role": "admin",
        }
    )
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ADMIN_PASSWORD", "a-newer-dev-password")

    _seed()

    assert len(env.users.rows) == 1
    assert backend_server.verify_password("a-newer-dev-password", env.users.rows[0]["password_hash"])
