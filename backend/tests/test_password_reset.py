"""Password reset tests for POST /api/auth/forgot-password and /api/auth/reset-password.

The real endpoint functions and helpers from backend/server.py are exercised with a
fake Supabase client and a fake Resend HTTP client, so no network access, live
database, or email provider is required.
"""
import asyncio
import hashlib
import importlib.util
import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from starlette.background import BackgroundTasks
from starlette.requests import Request

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

REAL_SEND_EMAIL = backend_server.send_password_reset_email
RESET_LINK_BASE = "https://frontend.test/reset-password"


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
class FakeResponse:
    def __init__(self, data=None, status_code=200):
        self.data = data if data is not None else []
        self.status_code = status_code


def _parse_timestamp(value):
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


class FakeTableQuery:
    def __init__(self, client, name):
        self.client = client
        self.name = name
        self.action = "select"
        self.filters = []
        self.limit_value = None
        self.payload = None

    def select(self, *fields, **kwargs):
        self.action = "select"
        return self

    def insert(self, payload):
        self.action = "insert"
        self.payload = dict(payload)
        return self

    def update(self, payload):
        self.action = "update"
        self.payload = dict(payload)
        return self

    def delete(self):
        self.action = "delete"
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def is_(self, field, value):
        # Supabase's ``is_("column", "null")`` filter: only rows where the
        # column is NULL match. Used by the canonical ``used_at`` invalidation.
        assert value == "null"
        self.filters.append((field, None))
        return self

    def limit(self, value):
        self.limit_value = value
        return self

    def _matches(self, row):
        return all(row.get(field) == value for field, value in self.filters)

    def execute(self):
        rows = self.client.tables.setdefault(self.name, [])
        if self.action == "insert":
            token_hash = self.payload.get("token_hash")
            if token_hash and any(row.get("token_hash") == token_hash for row in rows):
                raise RuntimeError("duplicate key value violates unique constraint")
            rows.append(dict(self.payload))
            return FakeResponse(data=[dict(self.payload)])

        matched = [row for row in rows if self._matches(row)]
        if self.action == "update":
            for row in matched:
                row.update(self.payload)
            return FakeResponse(data=matched)
        if self.action == "delete":
            for row in matched:
                rows.remove(row)
            return FakeResponse(data=[])

        data = [dict(row) for row in matched]
        if self.limit_value is not None:
            data = data[: self.limit_value]
        return FakeResponse(data=data)


class FakeRpcQuery:
    def __init__(self, client, name, params):
        self.client = client
        self.name = name
        self.params = params

    def execute(self):
        return FakeResponse(data=self.client.run_rpc(self.name, self.params))


class FakeSupabase:
    """Minimal stand-in for supabase-py covering the queries the reset flow makes."""

    def __init__(self, tables=None):
        self.tables = tables if tables is not None else {"users": [], "password_reset_tokens": []}
        self.rpc_calls = []
        self.rpc_raises = False
        self.rpc_result = None
        self.rpc_result_is_explicit = False

    def table(self, name):
        return FakeTableQuery(self, name)

    def rpc(self, name, params):
        self.rpc_calls.append((name, params))
        return FakeRpcQuery(self, name, params)

    def run_rpc(self, name, params):
        assert name == "reset_user_password"
        if self.rpc_raises:
            raise RuntimeError("token is invalid")
        if self.rpc_result_is_explicit:
            return self.rpc_result

        now = datetime.now(timezone.utc)
        for row in self.tables.get("password_reset_tokens", []):
            if row.get("token_hash") != params["p_token_hash"]:
                continue
            if row.get("used_at"):
                return False
            if _parse_timestamp(row["expires_at"]) <= now:
                return False
            row["used_at"] = now.isoformat()
            for user in self.tables.get("users", []):
                if user.get("id") == row.get("user_id"):
                    user["password_hash"] = params["p_new_password_hash"]
            return True
        return False


def install_fake_httpx(monkeypatch, status_code=200):
    captured = {}

    class FakeClientResponse:
        def __init__(self, code):
            self.status_code = code

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            captured["kwargs"] = kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def post(self, url, **kwargs):
            captured["url"] = url
            captured["json"] = kwargs.get("json")
            captured["headers"] = kwargs.get("headers")
            return FakeClientResponse(status_code)

    monkeypatch.setattr(backend_server.httpx, "AsyncClient", FakeAsyncClient)
    return captured


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def clear_rate_limit_buckets():
    backend_server.PASSWORD_RESET_RATE_BUCKETS.clear()
    yield
    backend_server.PASSWORD_RESET_RATE_BUCKETS.clear()


@pytest.fixture
def fake_db(monkeypatch):
    client = FakeSupabase()
    monkeypatch.setattr(backend_server, "supabase", client)
    return client


@pytest.fixture
def email_config(monkeypatch):
    monkeypatch.setattr(backend_server, "RESEND_API_KEY", "test-resend-key")
    monkeypatch.setattr(backend_server, "PASSWORD_RESET_FROM", "AI Study Assistant <no-reply@example.com>")
    monkeypatch.setattr(backend_server, "FRONTEND_URL", "https://frontend.test")


@pytest.fixture
def sent_emails(monkeypatch):
    calls = []

    async def fake_send(recipient_email, reset_link):
        calls.append({"to": recipient_email, "link": reset_link})
        return True

    monkeypatch.setattr(backend_server, "send_password_reset_email", fake_send)
    return calls


def add_user(db, email, password="original-password"):
    user = {
        "id": str(uuid.uuid4()),
        "email": email.lower(),
        "name": "Test Student",
        "password_hash": backend_server.hash_password(password),
    }
    db.tables["users"].append(user)
    return user


def user_password_hash(db, email):
    for user in db.tables["users"]:
        if user["email"] == email.lower():
            return user["password_hash"]
    raise AssertionError(f"user {email} not found")


def make_request(ip="203.0.113.10"):
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": "/api/auth/forgot-password",
        "raw_path": b"/api/auth/forgot-password",
        "query_string": b"",
        "headers": [],
        "client": (ip, 40000),
        "server": ("backend.test", 443),
    }
    return Request(scope)


def call_forgot_password(email, ip="203.0.113.10"):
    tasks = BackgroundTasks()
    body = asyncio.run(
        backend_server.forgot_password(
            backend_server.ForgotPasswordRequest(email=email),
            make_request(ip=ip),
            tasks,
        )
    )
    asyncio.run(tasks())
    return body


def call_reset_password(token, new_password):
    try:
        return asyncio.run(
            backend_server.reset_password(
                backend_server.ResetPasswordRequest(token=token, new_password=new_password)
            )
        )
    except backend_server.HTTPException as exc:
        return exc


def extract_token(link):
    parsed = urlparse(link)
    return parse_qs(parsed.query)["token"][0]


def stored_tokens(db):
    return db.tables.get("password_reset_tokens", [])


def seed_token(db, user, token, expires_in_minutes=30, used=False):
    row = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "token_hash": hashlib.sha256(token.encode("utf-8")).hexdigest(),
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=expires_in_minutes)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "used_at": datetime.now(timezone.utc).isoformat() if used else None,
    }
    db.tables["password_reset_tokens"].append(row)
    return row


# ---------------------------------------------------------------------------
# Wiring / regression checks
# ---------------------------------------------------------------------------
def test_password_reset_routes_are_registered():
    routes = {
        (route.path, method)
        for route in backend_server.app.routes
        for method in getattr(route, "methods", set())
    }
    assert ("/api/auth/forgot-password", "POST") in routes
    assert ("/api/auth/reset-password", "POST") in routes


def test_existing_auth_routes_and_jwt_flow_unchanged():
    routes = {
        (route.path, method)
        for route in backend_server.app.routes
        for method in getattr(route, "methods", set())
    }
    for path, method in [
        ("/api/auth/register", "POST"),
        ("/api/auth/login", "POST"),
        ("/api/auth/logout", "POST"),
        ("/api/auth/me", "GET"),
        ("/api/auth/onboarding", "POST"),
    ]:
        assert (path, method) in routes

    token = backend_server.create_access_token("user-1", "student@example.com")
    payload = backend_server.jwt.decode(
        token,
        backend_server.get_jwt_secret(),
        algorithms=[backend_server.JWT_ALGORITHM],
    )
    assert payload["sub"] == "user-1"
    assert payload["type"] == "access"
    assert backend_server.verify_password(
        "original-password", backend_server.hash_password("original-password")
    )


def test_unknown_email_address_is_rejected_by_request_model():
    with pytest.raises(Exception):
        backend_server.ForgotPasswordRequest(email="not-an-email")


# ---------------------------------------------------------------------------
# forgot-password
# ---------------------------------------------------------------------------
def test_forgot_password_stores_only_token_hash_and_emails_single_use_link(
    fake_db, sent_emails, email_config
):
    user = add_user(fake_db, "student@example.com")

    body = call_forgot_password("Student@Example.com")

    assert body == {"message": backend_server.PASSWORD_RESET_GENERIC_MESSAGE}
    assert len(sent_emails) == 1
    assert sent_emails[0]["to"] == "student@example.com"

    link = sent_emails[0]["link"]
    assert link.startswith(f"{RESET_LINK_BASE}?token=")
    raw_token = extract_token(link)

    rows = stored_tokens(fake_db)
    assert len(rows) == 1
    assert rows[0]["user_id"] == user["id"]
    assert rows[0]["token_hash"] == hashlib.sha256(raw_token.encode()).hexdigest()
    assert rows[0]["token_hash"] != raw_token
    # The raw token is never persisted anywhere in the table.
    assert raw_token not in str(rows)

    expires_at = _parse_timestamp(rows[0]["expires_at"])
    remaining = expires_at - datetime.now(timezone.utc)
    assert timedelta(minutes=29) < remaining <= timedelta(minutes=30)


def test_forgot_password_returns_generic_response_for_unknown_email(fake_db, sent_emails, email_config):
    add_user(fake_db, "student@example.com")

    known = call_forgot_password("student@example.com")
    unknown = call_forgot_password("nobody@example.com")

    assert unknown == known == {"message": backend_server.PASSWORD_RESET_GENERIC_MESSAGE}
    assert len(sent_emails) == 1  # only the real account received an email
    assert len(stored_tokens(fake_db)) == 1


def test_forgot_password_throttles_repeated_requests_for_same_email(fake_db, sent_emails, email_config):
    add_user(fake_db, "student@example.com")

    first = call_forgot_password("student@example.com")
    second = call_forgot_password("student@example.com")

    assert second == first
    assert len(sent_emails) == 1
    assert len(stored_tokens(fake_db)) == 1


def test_forgot_password_limits_requests_per_client_address(fake_db, sent_emails, email_config, monkeypatch):
    monkeypatch.setattr(backend_server, "PASSWORD_RESET_IP_MAX_PER_WINDOW", 1)

    call_forgot_password("first@example.com")
    with pytest.raises(backend_server.HTTPException) as exc_info:
        call_forgot_password("second@example.com")

    assert exc_info.value.status_code == 429
    # A different client address is unaffected.
    assert call_forgot_password("third@example.com", ip="198.51.100.7")


def test_forgot_password_invalidates_older_tokens(fake_db, sent_emails, email_config):
    user = add_user(fake_db, "student@example.com")

    call_forgot_password("student@example.com")
    old_token = extract_token(sent_emails[0]["link"])

    backend_server.PASSWORD_RESET_RATE_BUCKETS.clear()  # simulate a later request
    call_forgot_password("student@example.com")
    new_token = extract_token(sent_emails[1]["link"])

    rows = stored_tokens(fake_db)
    assert len(rows) == 2
    old_row = next(row for row in rows if row["token_hash"] == hashlib.sha256(old_token.encode()).hexdigest())
    new_row = next(row for row in rows if row["token_hash"] == hashlib.sha256(new_token.encode()).hexdigest())
    assert old_row["used_at"] is not None
    assert new_row.get("used_at") is None

    # Only the newest link can still be redeemed.
    expired_old = call_reset_password(old_token, "brand-new-password")
    assert isinstance(expired_old, backend_server.HTTPException)
    assert expired_old.status_code == 400

    success = call_reset_password(new_token, "brand-new-password")
    assert success["message"].startswith("Your password has been reset")
    assert backend_server.verify_password("brand-new-password", user_password_hash(fake_db, "student@example.com"))


def test_forgot_password_survives_database_errors(fake_db, sent_emails, email_config, monkeypatch):
    add_user(fake_db, "student@example.com")

    def exploding_find(email):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(backend_server, "_find_user_by_email", exploding_find)

    body = call_forgot_password("student@example.com")

    assert body == {"message": backend_server.PASSWORD_RESET_GENERIC_MESSAGE}
    assert sent_emails == []


# ---------------------------------------------------------------------------
# reset-password
# ---------------------------------------------------------------------------
def test_reset_password_with_valid_token_updates_hash_and_consumes_token(fake_db, sent_emails, email_config):
    user = add_user(fake_db, "student@example.com")
    original_hash = user["password_hash"]
    call_forgot_password("student@example.com")
    token = extract_token(sent_emails[0]["link"])

    response = call_reset_password(token, "updated-password")

    assert response == {
        "message": "Your password has been reset. You can now log in with your new password."
    }
    new_hash = user_password_hash(fake_db, "student@example.com")
    assert new_hash != original_hash
    assert backend_server.verify_password("updated-password", new_hash)
    assert not backend_server.verify_password("original-password", new_hash)
    assert stored_tokens(fake_db)[0]["used_at"] is not None
    assert fake_db.rpc_calls[0][0] == "reset_user_password"
    assert fake_db.rpc_calls[0][1]["p_new_password_hash"] == new_hash
    # The raw token is hashed by the server before reaching the RPC.
    assert fake_db.rpc_calls[0][1]["p_token_hash"] != token


def test_reset_password_rejects_reused_token(fake_db, sent_emails, email_config):
    add_user(fake_db, "student@example.com")
    call_forgot_password("student@example.com")
    token = extract_token(sent_emails[0]["link"])

    assert "message" in call_reset_password(token, "first-new-password")
    hash_after_first = user_password_hash(fake_db, "student@example.com")

    reused = call_reset_password(token, "second-new-password")

    assert isinstance(reused, backend_server.HTTPException)
    assert reused.status_code == 400
    assert reused.detail == backend_server.PASSWORD_RESET_INVALID_LINK_MESSAGE
    assert user_password_hash(fake_db, "student@example.com") == hash_after_first


def test_reset_password_rejects_token_marked_used_in_database(fake_db, email_config):
    user = add_user(fake_db, "student@example.com")
    seed_token(fake_db, user, "unused-token-value-that-is-marked-used", used=True)

    response = call_reset_password("unused-token-value-that-is-marked-used", "another-new-password")

    assert isinstance(response, backend_server.HTTPException)
    assert response.status_code == 400
    assert backend_server.verify_password("original-password", user_password_hash(fake_db, "student@example.com"))


def test_reset_password_rejects_expired_token(fake_db, email_config):
    user = add_user(fake_db, "student@example.com")
    seed_token(fake_db, user, "expired-token-value", expires_in_minutes=-1)

    response = call_reset_password("expired-token-value", "another-new-password")

    assert isinstance(response, backend_server.HTTPException)
    assert response.status_code == 400
    assert response.detail == backend_server.PASSWORD_RESET_INVALID_LINK_MESSAGE
    assert backend_server.verify_password("original-password", user_password_hash(fake_db, "student@example.com"))


def test_reset_password_rejects_unknown_or_malformed_token(fake_db, email_config):
    add_user(fake_db, "student@example.com")

    unknown = call_reset_password("a" * 43, "another-new-password")
    malformed = call_reset_password("too-short", "another-new-password")

    assert isinstance(unknown, backend_server.HTTPException) and unknown.status_code == 400
    assert isinstance(malformed, backend_server.HTTPException) and malformed.status_code == 400
    assert backend_server.verify_password("original-password", user_password_hash(fake_db, "student@example.com"))


def test_reset_password_validates_password_length(fake_db, sent_emails, email_config):
    add_user(fake_db, "student@example.com")
    call_forgot_password("student@example.com")
    token = extract_token(sent_emails[0]["link"])

    too_short = call_reset_password(token, "short12")
    too_long = call_reset_password(token, "a" * 73)
    empty = call_reset_password(token, "")

    for response in (too_short, too_long, empty):
        assert isinstance(response, backend_server.HTTPException)
        assert response.status_code == 400
    assert too_short.detail == "Password must be at least 8 characters long."
    assert too_long.detail == "Password must be no more than 72 characters long."
    assert backend_server.verify_password("original-password", user_password_hash(fake_db, "student@example.com"))
    assert stored_tokens(fake_db)[0].get("used_at") is None

    eight_chars = call_reset_password(token, "abcdefgh")
    assert "message" in eight_chars


def test_reset_password_accepts_maximum_length_password(fake_db, sent_emails, email_config):
    add_user(fake_db, "student@example.com")
    call_forgot_password("student@example.com")
    token = extract_token(sent_emails[0]["link"])

    password = "a" * 72
    response = call_reset_password(token, password)

    assert "message" in response
    assert backend_server.verify_password(password, user_password_hash(fake_db, "student@example.com"))


def test_reset_password_handles_rpc_rejection(fake_db, sent_emails, email_config):
    add_user(fake_db, "student@example.com")
    call_forgot_password("student@example.com")
    token = extract_token(sent_emails[0]["link"])
    fake_db.rpc_raises = True

    response = call_reset_password(token, "another-new-password")

    assert isinstance(response, backend_server.HTTPException)
    assert response.status_code == 400
    assert backend_server.verify_password("original-password", user_password_hash(fake_db, "student@example.com"))


def test_reset_password_handles_false_rpc_verdict(fake_db, sent_emails, email_config):
    add_user(fake_db, "student@example.com")
    call_forgot_password("student@example.com")
    token = extract_token(sent_emails[0]["link"])
    fake_db.rpc_result = False
    fake_db.rpc_result_is_explicit = True

    response = call_reset_password(token, "another-new-password")

    assert isinstance(response, backend_server.HTTPException)
    assert response.status_code == 400


def test_reset_password_handles_boolean_rpc_verdict(fake_db, sent_emails, email_config):
    user = add_user(fake_db, "student@example.com")
    call_forgot_password("student@example.com")
    token = extract_token(sent_emails[0]["link"])
    fake_db.rpc_result = True
    fake_db.rpc_result_is_explicit = True

    response = call_reset_password(token, "another-new-password")

    assert "message" in response
    assert backend_server.verify_password("original-password", user_password_hash(fake_db, "student@example.com"))


def test_reset_password_treats_unknown_rpc_payload_as_consumed_only_when_token_is_gone(
    fake_db, sent_emails, email_config, monkeypatch
):
    user = add_user(fake_db, "student@example.com")
    fake_db.rpc_result = {}  # ambiguous: the payload carries no verdict
    fake_db.rpc_result_is_explicit = True

    # Token row still unused and unexpired -> the reset is reported as failed.
    seed_token(fake_db, user, "ambiguous-unused-token")
    pending = call_reset_password("ambiguous-unused-token", "another-new-password")
    assert isinstance(pending, backend_server.HTTPException)
    assert pending.status_code == 400

    # Token consumed by the RPC (its row is gone) -> the reset is reported as done.
    backend_server.PASSWORD_RESET_RATE_BUCKETS.clear()
    call_forgot_password("student@example.com")
    token = extract_token(sent_emails[0]["link"])
    record = stored_tokens(fake_db)[-1]
    lookups = {"count": 0}

    def fake_lookup(token_hash):
        lookups["count"] += 1
        return record if lookups["count"] == 1 else None

    monkeypatch.setattr(backend_server, "_find_reset_token_record", fake_lookup)

    completed = call_reset_password(token, "another-new-password")
    assert completed["message"].startswith("Your password has been reset")


def test_interpret_reset_rpc_result_variants():
    interpret = backend_server._interpret_reset_rpc_result

    assert interpret(True) is True
    assert interpret(False) is False
    assert interpret(None) is None
    assert interpret("") is None
    assert interpret("ok") is True
    assert interpret([]) is False
    assert interpret([{"success": True}]) is True
    assert interpret([{"success": False}]) is False
    assert interpret({"user_id": "user-1"}) is True
    assert interpret({}) is None


def test_reset_password_reports_unavailable_database_rpc(fake_db, sent_emails, email_config, monkeypatch):
    backend_server.PASSWORD_RESET_RATE_BUCKETS.clear()
    add_user(fake_db, "student@example.com")
    call_forgot_password("student@example.com")
    token = extract_token(sent_emails[0]["link"])

    monkeypatch.delattr(FakeSupabase, "rpc")

    response = call_reset_password(token, "another-new-password")

    assert isinstance(response, backend_server.HTTPException)
    assert response.status_code == 503
    assert response.detail == backend_server.PASSWORD_RESET_UNAVAILABLE_MESSAGE


# ---------------------------------------------------------------------------
# Email provider
# ---------------------------------------------------------------------------
def test_send_password_reset_email_posts_to_resend(monkeypatch, email_config):
    captured = install_fake_httpx(monkeypatch, status_code=200)

    result = asyncio.run(
        REAL_SEND_EMAIL("student@example.com", "https://frontend.test/reset-password?token=abc123")
    )

    assert result is True
    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["headers"]["Authorization"] == "Bearer test-resend-key"
    assert captured["json"]["from"] == backend_server.PASSWORD_RESET_FROM
    assert captured["json"]["to"] == ["student@example.com"]
    assert "https://frontend.test/reset-password?token=abc123" in captured["json"]["text"]
    assert "https://frontend.test/reset-password?token=abc123" in captured["json"]["html"]


def test_send_password_reset_email_handles_provider_errors(monkeypatch, email_config, caplog):
    install_fake_httpx(monkeypatch, status_code=500)

    with caplog.at_level(logging.DEBUG):
        result = asyncio.run(
            REAL_SEND_EMAIL("student@example.com", "https://frontend.test/reset-password?token=live-token")
        )

    assert result is False
    assert "live-token" not in caplog.text
    assert "test-resend-key" not in caplog.text


def test_send_password_reset_email_requires_configuration(monkeypatch):
    monkeypatch.setattr(backend_server, "RESEND_API_KEY", "")
    monkeypatch.setattr(backend_server, "PASSWORD_RESET_FROM", "")

    def exploding_client(*args, **kwargs):
        raise AssertionError("the email provider must not be called without configuration")

    monkeypatch.setattr(backend_server.httpx, "AsyncClient", exploding_client)

    assert asyncio.run(REAL_SEND_EMAIL("student@example.com", RESET_LINK_BASE)) is False


def test_send_password_reset_email_handles_network_failures(monkeypatch, email_config):
    class FailingAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def post(self, url, **kwargs):
            raise backend_server.httpx.ConnectError("connection refused")

    monkeypatch.setattr(backend_server.httpx, "AsyncClient", FailingAsyncClient)

    assert asyncio.run(REAL_SEND_EMAIL("student@example.com", RESET_LINK_BASE)) is False


def test_forgot_password_ignores_email_provider_failure(fake_db, email_config, monkeypatch, caplog):
    add_user(fake_db, "student@example.com")
    install_fake_httpx(monkeypatch, status_code=422)

    with caplog.at_level(logging.DEBUG):
        body = call_forgot_password("student@example.com")

    assert body == {"message": backend_server.PASSWORD_RESET_GENERIC_MESSAGE}
    assert "token=" not in caplog.text
    rows = stored_tokens(fake_db)
    assert len(rows) == 1


def test_reset_password_never_logs_token_or_password(fake_db, email_config, caplog):
    user = add_user(fake_db, "student@example.com")
    seed_token(fake_db, user, "expired-secret-token", expires_in_minutes=-1)

    with caplog.at_level(logging.DEBUG):
        response = call_reset_password("expired-secret-token", "super-secret-password")

    assert isinstance(response, backend_server.HTTPException)
    assert "expired-secret-token" not in caplog.text
    assert "super-secret-password" not in caplog.text
