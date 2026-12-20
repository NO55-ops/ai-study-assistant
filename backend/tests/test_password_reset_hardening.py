"""Password-reset and session-invalidation regression tests.

Covers the canonical ``used_at`` marker, token replay, and the rule that a token
minted before a password change stops authenticating afterwards.
"""
import asyncio
import hashlib
import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
import jwt as pyjwt
from starlette.requests import Request

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_reset_hardening", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

USER_ID = "u-1"


# ---------------------------------------------------------------------------
# Minimal fake Supabase client that understands the canonical ``is_`` filter
# ---------------------------------------------------------------------------
class _Response:
    def __init__(self, data=None):
        self.data = data or []


class _Query:
    def __init__(self, rows):
        self.rows = rows
        self.action = "select"
        self.payload = None
        self.filters = []
        self.null_fields = []

    def update(self, payload):
        self.action = "update"
        self.payload = dict(payload)
        return self

    def select(self, *args, **kwargs):
        self.action = "select"
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def is_(self, field, value):
        assert value == "null"
        self.null_fields.append(field)
        return self

    def execute(self):
        matched = [
            row
            for row in self.rows
            if all(row.get(field) == value for field, value in self.filters)
            and all(row.get(field) is None for field in self.null_fields)
        ]
        if self.action == "update":
            for row in matched:
                row.update(self.payload)
        return _Response(data=[dict(row) for row in matched])


class _Table:
    def __init__(self, rows):
        self.rows = rows

    def update(self, payload):
        return _Query(self.rows).update(payload)

    def select(self, *args, **kwargs):
        return _Query(self.rows).select(*args, **kwargs)


class _Client:
    def __init__(self, rows):
        self.rows = rows
        self.is_supported = True

    def table(self, name):
        return _Table(self.rows)


def _iso(minutes_ago=0):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


# ---------------------------------------------------------------------------
# Canonical used_at
# ---------------------------------------------------------------------------
def test_invalidation_marks_only_unused_tokens_with_used_at(monkeypatch):
    unused = {"id": "t1", "user_id": USER_ID, "used_at": None}
    original_used_at = _iso(5)
    already_used = {"id": "t2", "user_id": USER_ID, "used_at": original_used_at}
    other_user = {"id": "t3", "user_id": "u-2", "used_at": None}
    rows = [unused, already_used, other_user]
    monkeypatch.setattr(backend_server, "supabase", _Client(rows))

    backend_server._invalidate_user_reset_tokens(USER_ID)

    assert unused["used_at"] is not None
    assert already_used["used_at"] == original_used_at
    assert other_user["used_at"] is None


def test_invalidation_skips_rows_that_already_have_used_at(monkeypatch):
    used_at = _iso(5)
    used = {"id": "t1", "user_id": USER_ID, "used_at": used_at}
    monkeypatch.setattr(backend_server, "supabase", _Client([used]))

    backend_server._invalidate_user_reset_tokens(USER_ID)

    assert used["used_at"] == used_at


def test_a_redeemed_token_is_marked_used_and_cannot_be_replayed(monkeypatch):
    raw_token = "raw-token-0123456789"
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    rows = [
        {
            "id": "t1",
            "user_id": USER_ID,
            "token_hash": token_hash,
            "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat(),
            "used_at": None,
        }
    ]
    monkeypatch.setattr(
        backend_server,
        "supabase",
        SimpleNamespace(
            table=lambda name: _Table(rows),
            rpc=lambda name, params: SimpleNamespace(execute=lambda: _Response(data=True)),
        ),
    )
    monkeypatch.setattr(backend_server, "hash_password", lambda password: "new-hash")
    monkeypatch.setattr(
        backend_server,
        "_find_reset_token_record",
        lambda value: rows[0] if rows[0].get("token_hash") == value else None,
    )

    result = asyncio.run(
        backend_server.reset_password(
            backend_server.ResetPasswordRequest(token=raw_token, new_password="new-password")
        )
    )

    assert result["message"].startswith("Your password has been reset")
    assert rows[0]["used_at"] is not None

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(
            backend_server.reset_password(
                backend_server.ResetPasswordRequest(token=raw_token, new_password="another-password")
            )
        )

    assert exc_info.value.status_code == 400


# ---------------------------------------------------------------------------
# Session invalidation after a password change
# ---------------------------------------------------------------------------
class _Users:
    def __init__(self, row):
        self.row = row

    async def find_one(self, query=None, projection=None, sort=None):
        normalized = {"id" if key == "_id" else key: value for key, value in (query or {}).items()}
        if self.row and all(self.row.get(key) == value for key, value in normalized.items()):
            return dict(self.row)
        return None


def _request_with_token(token):
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "https",
        "path": "/api/auth/me",
        "raw_path": b"/api/auth/me",
        "query_string": b"",
        "headers": [(b"cookie", f"access_token={token}".encode("latin-1"))],
        "client": ("203.0.113.10", 40000),
        "server": ("backend.test", 443),
    }
    return Request(scope)


def _user(password_changed_at):
    return {
        "id": USER_ID,
        "email": "student@example.com",
        "password_hash": "stored-hash",
        "password_changed_at": password_changed_at,
    }


def test_a_token_minted_before_the_password_change_is_rejected(monkeypatch):
    old_change = datetime.now(timezone.utc) - timedelta(hours=2)
    user = _user(old_change.isoformat())
    monkeypatch.setattr(backend_server, "db", SimpleNamespace(users=_Users(user)))
    token = backend_server.create_access_token(USER_ID, user["email"], old_change - timedelta(minutes=1))

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.get_current_user(_request_with_token(token)))

    assert exc_info.value.status_code == 401
    assert "sign in again" in exc_info.value.detail


def test_a_legacy_token_without_the_claim_is_rejected_after_a_password_change(monkeypatch):
    changed_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    user = _user(changed_at.isoformat())
    monkeypatch.setattr(backend_server, "db", SimpleNamespace(users=_Users(user)))
    payload = {
        "sub": USER_ID,
        "email": user["email"],
        "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
    }
    token = pyjwt.encode(payload, backend_server.get_jwt_secret(), algorithm=backend_server.JWT_ALGORITHM)

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.get_current_user(_request_with_token(token)))

    assert exc_info.value.status_code == 401


def test_a_token_minted_after_the_password_change_is_accepted(monkeypatch):
    changed_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    user = _user(changed_at.isoformat())
    monkeypatch.setattr(backend_server, "db", SimpleNamespace(users=_Users(user)))
    token = backend_server.create_access_token(USER_ID, user["email"], changed_at)

    current = asyncio.run(backend_server.get_current_user(_request_with_token(token)))

    assert current["id"] == USER_ID
    assert "password_hash" not in current


def test_users_without_a_password_change_keep_working(monkeypatch):
    user = _user(None)
    monkeypatch.setattr(backend_server, "db", SimpleNamespace(users=_Users(user)))
    token = backend_server.create_access_token(USER_ID, user["email"])

    current = asyncio.run(backend_server.get_current_user(_request_with_token(token)))

    assert current["id"] == USER_ID


def test_a_login_token_carries_the_password_change_claim(monkeypatch):
    changed_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    token = backend_server.create_access_token(USER_ID, "student@example.com", changed_at)

    payload = pyjwt.decode(
        token, backend_server.get_jwt_secret(), algorithms=[backend_server.JWT_ALGORITHM]
    )

    assert payload["pwd"] == backend_server._password_stamp(changed_at)


def test_a_token_without_a_password_change_has_no_claim(monkeypatch):
    token = backend_server.create_access_token(USER_ID, "student@example.com")

    payload = pyjwt.decode(
        token, backend_server.get_jwt_secret(), algorithms=[backend_server.JWT_ALGORITHM]
    )

    assert "pwd" not in payload
