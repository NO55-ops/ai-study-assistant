"""Durable rate limiting for login, registration and AI endpoints.

The limiter must (a) count atomically in the database so every instance shares
one budget, (b) survive a restart, (c) fail closed when the counter store is
unreachable unless an operator explicitly opts out, and (d) still throttle the
process-local fallback used by development and this suite.

The general suite runs with ``RATE_LIMIT_ENABLED=0`` (see conftest.py); these
tests switch it back on with deliberately small limits.
"""
import importlib.util
import ipaddress
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_rate_limits", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)


def make_request(path="/api/auth/login", forwarded_for=None):
    headers = []
    if forwarded_for:
        headers.append((b"x-forwarded-for", forwarded_for.encode("latin-1")))
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": headers,
        "client": ("203.0.113.10", 40000),
        "server": ("backend.test", 443),
    }
    return Request(scope)


@pytest.fixture
def limiter(monkeypatch):
    backend_server.RATE_LIMIT_MEMORY_BUCKETS.clear()
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.delenv("RATE_LIMIT_FAIL_OPEN", raising=False)
    yield
    backend_server.RATE_LIMIT_MEMORY_BUCKETS.clear()


@pytest.fixture
def client(monkeypatch):
    backend_server.MEMORY_STORE.clear()
    backend_server.RATE_LIMIT_MEMORY_BUCKETS.clear()
    monkeypatch.setattr(backend_server, "COOKIE_SECURE", False)
    return TestClient(
        backend_server.app,
        headers={"Origin": "http://testserver"},
        raise_server_exceptions=False,
    )


# ---------------------------------------------------------------------------
# Bucket keys
# ---------------------------------------------------------------------------
def test_bucket_keys_are_hashed_and_do_not_contain_the_subject():
    key = backend_server._rate_limit_bucket("login", "ip", "203.0.113.10")

    assert key.startswith("login:ip:")
    assert "203.0.113.10" not in key
    assert key == backend_server._rate_limit_bucket("login", "ip", "203.0.113.10")
    assert key != backend_server._rate_limit_bucket("login", "ip", "203.0.113.11")
    assert key != backend_server._rate_limit_bucket("login", "account", "203.0.113.10")


def test_a_spoofed_first_forwarded_hop_cannot_be_used_to_rotate_buckets(monkeypatch):
    """No trusted proxy is configured here, so no header is believed at all."""
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", ())
    request = make_request(forwarded_for="198.51.100.7, 203.0.113.9")

    # The transport peer is the identity, whatever the header claims.
    assert backend_server._client_ip(request) == "203.0.113.10"


def test_the_forwarded_chain_is_believed_only_behind_a_configured_proxy(monkeypatch):
    monkeypatch.setattr(
        backend_server,
        "TRUSTED_PROXY_NETWORKS",
        (ipaddress.ip_network("203.0.113.10/32"),),
    )
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_HEADERS", ("x-forwarded-for",))

    single = make_request(forwarded_for="198.51.100.7")
    assert backend_server._client_ip(single) == "198.51.100.7"

    # Two unverified addresses: one is caller-supplied and there is no way to
    # tell which, so the verifiable peer wins instead of a guess.
    ambiguous = make_request(forwarded_for="198.51.100.7, 198.51.100.8")
    assert backend_server._client_ip(ambiguous) == "203.0.113.10"


# ---------------------------------------------------------------------------
# Counting
# ---------------------------------------------------------------------------
def test_the_limiter_allows_up_to_the_limit_and_then_refuses(limiter):
    key = backend_server._rate_limit_bucket("login", "ip", "198.51.100.1")

    first = backend_server._consume_rate_limit(key, 2, 60)
    second = backend_server._consume_rate_limit(key, 2, 60)
    third = backend_server._consume_rate_limit(key, 2, 60)

    assert first["allowed"] is True and first["remaining"] == 1
    assert second["allowed"] is True and second["remaining"] == 0
    assert third["allowed"] is False
    assert third["retry_after"] > 0


def test_the_window_expires(limiter, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(backend_server.time, "monotonic", lambda: clock[0])
    key = backend_server._rate_limit_bucket("ai", "user", "u-a")

    assert backend_server._consume_rate_limit(key, 1, 30)["allowed"] is True
    assert backend_server._consume_rate_limit(key, 1, 30)["allowed"] is False

    clock[0] += 31
    assert backend_server._consume_rate_limit(key, 1, 30)["allowed"] is True


def test_each_subject_gets_its_own_budget(limiter, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AI_USER_LIMIT", "1")
    monkeypatch.setenv("RATE_LIMIT_AI_USER_WINDOW_SECONDS", "300")
    request = make_request()

    backend_server._enforce_ai_rate_limit(request, {"id": "u-a"})
    with pytest.raises(backend_server.HTTPException) as exc_info:
        backend_server._enforce_ai_rate_limit(request, {"id": "u-a"})
    assert exc_info.value.status_code == 429

    # Another student is unaffected.
    backend_server._enforce_ai_rate_limit(request, {"id": "u-b"})


def test_a_429_carries_a_retry_after_header(limiter, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AI_DAILY_LIMIT", "1")
    monkeypatch.setenv("RATE_LIMIT_AI_DAILY_WINDOW_SECONDS", "3600")

    backend_server._enforce_ai_rate_limit(make_request(), {"id": "u-a"})
    with pytest.raises(backend_server.HTTPException) as exc_info:
        backend_server._enforce_ai_rate_limit(make_request(), {"id": "u-a"})

    assert exc_info.value.status_code == 429
    assert int(exc_info.value.headers["Retry-After"]) > 0


def test_limits_can_be_disabled_for_a_suite_that_is_not_a_load_test(limiter, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "0")
    key = backend_server._rate_limit_bucket("login", "ip", "198.51.100.5")

    for _ in range(50):
        assert backend_server._consume_rate_limit(key, 1, 60)["allowed"] is True


# ---------------------------------------------------------------------------
# The database-backed path
# ---------------------------------------------------------------------------
class _RpcResult:
    def __init__(self, data):
        self.data = data


class _Rpc:
    def __init__(self, data=None, error=None):
        self.data = data
        self.error = error
        self.calls = []

    def __call__(self, name, params):
        self.calls.append((name, params))
        if self.error:
            raise self.error
        return SimpleNamespace(execute=lambda: _RpcResult(self.data))


def _supabase_with_rpc(rpc):
    return SimpleNamespace(rpc=rpc)


def test_the_database_decision_is_honoured(limiter, monkeypatch):
    rpc = _Rpc(data={"allowed": False, "hits": 9, "remaining": 0, "retry_after": 42})
    monkeypatch.setattr(backend_server, "supabase", _supabase_with_rpc(rpc))

    verdict = backend_server._consume_rate_limit("login:ip:abc", 8, 900)

    assert verdict == {
        "allowed": False,
        "remaining": 0,
        "retry_after": 42,
        "backend": "postgres",
    }
    name, params = rpc.calls[0]
    assert name == "consume_rate_limit"
    assert params == {
        "p_bucket_key": "login:ip:abc",
        "p_limit": 8,
        "p_window_seconds": 900,
    }


def test_a_list_payload_from_postgrest_is_accepted(limiter, monkeypatch):
    rpc = _Rpc(data=[{"allowed": True, "hits": 1, "remaining": 7, "retry_after": 0}])
    monkeypatch.setattr(backend_server, "supabase", _supabase_with_rpc(rpc))

    assert backend_server._consume_rate_limit("k", 8, 900)["allowed"] is True


def test_an_unreachable_limiter_fails_closed(limiter, monkeypatch):
    monkeypatch.setattr(
        backend_server, "supabase", _supabase_with_rpc(_Rpc(error=RuntimeError("down")))
    )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        backend_server._consume_rate_limit("login:ip:abc", 8, 900)

    assert exc_info.value.status_code == 503
    assert exc_info.value.headers["Retry-After"]


def test_fail_open_is_available_only_by_explicit_configuration(limiter, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_FAIL_OPEN", "1")
    monkeypatch.setattr(
        backend_server, "supabase", _supabase_with_rpc(_Rpc(error=RuntimeError("down")))
    )

    verdict = backend_server._consume_rate_limit("login:ip:abc", 8, 900)

    assert verdict["allowed"] is True
    assert verdict["backend"] == "unavailable"


# ---------------------------------------------------------------------------
# Endpoint wiring
# ---------------------------------------------------------------------------
def test_login_is_throttled_by_source_address(client, limiter, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_LOGIN_IP_LIMIT", "2")
    monkeypatch.setenv("RATE_LIMIT_LOGIN_IP_WINDOW_SECONDS", "900")

    first = client.post("/api/auth/login", json={"email": "a@example.com", "password": "12345678"})
    second = client.post("/api/auth/login", json={"email": "b@example.com", "password": "12345678"})
    third = client.post("/api/auth/login", json={"email": "c@example.com", "password": "12345678"})

    assert first.status_code == 401
    assert second.status_code == 401
    assert third.status_code == 429, third.text
    assert int(third.headers["Retry-After"]) > 0


def test_registration_is_throttled_by_source_address(client, limiter, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_REGISTER_IP_LIMIT", "1")
    monkeypatch.setenv("RATE_LIMIT_REGISTER_IP_WINDOW_SECONDS", "3600")

    first = client.post(
        "/api/auth/register",
        json={"name": "A", "email": "a@example.com", "password": "12345678"},
    )
    second = client.post(
        "/api/auth/register",
        json={"name": "B", "email": "b@example.com", "password": "12345678"},
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 429, second.text


def test_a_throttled_registration_creates_no_account(client, limiter, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_REGISTER_IP_LIMIT", "1")
    monkeypatch.setenv("RATE_LIMIT_REGISTER_IP_WINDOW_SECONDS", "3600")

    client.post("/api/auth/register", json={"name": "A", "email": "a@example.com", "password": "12345678"})
    client.post("/api/auth/register", json={"name": "B", "email": "b@example.com", "password": "12345678"})

    emails = [row["email"] for row in backend_server.MEMORY_STORE.get("users", [])]
    assert emails == ["a@example.com"]


def test_ai_endpoints_share_one_per_student_budget(client, limiter, monkeypatch):
    """The five AI routes and the three AI-backed revision routes all spend."""
    monkeypatch.setenv("RATE_LIMIT_AI_USER_LIMIT", "1")
    monkeypatch.setenv("RATE_LIMIT_AI_USER_WINDOW_SECONDS", "300")

    user = {"id": "u-ai", "email": "ai@example.com", "onboarded": True}
    backend_server.MEMORY_STORE.setdefault("users", []).append({**user, "password_hash": ""})

    token = backend_server.create_access_token(user["id"], user["email"])
    headers = {"Cookie": f"access_token={token}", "Origin": "http://testserver"}

    first = client.post("/api/ai/summary", json={"document_id": "d1"}, headers=headers)
    second = client.post("/api/ai/quiz", json={"document_ids": ["d1"], "question_types": ["multiple_choice"]}, headers=headers)

    # The first request gets past the limiter (and fails later for its own
    # reasons); the second is refused before any work is done.
    assert first.status_code != 429, first.text
    assert second.status_code == 429, second.text
