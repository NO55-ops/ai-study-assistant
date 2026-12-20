"""CSRF / Origin regression tests for cookie-authenticated requests.

The production cookie is ``SameSite=None`` for the Vercel -> Render hop, so the
backend must distinguish the real frontend from a cross-site form post by
validating Origin (or a non-cross-site Referer). Bearer clients are exempt.
"""
import asyncio
import importlib.util
from pathlib import Path

import pytest
from starlette.requests import Request

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_csrf", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

ALLOWED_ORIGIN = "https://app.example"
COOKIE = "access_token=token-value"


def make_request(method="POST", path="/api/notes", headers=None):
    raw_headers = []
    for name, value in (headers or {}).items():
        raw_headers.append((name.lower().encode("latin-1"), value.encode("latin-1")))
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": method,
        "scheme": "https",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": raw_headers,
        "client": ("203.0.113.10", 40000),
        "server": ("backend.test", 443),
    }
    return Request(scope)


@pytest.fixture(autouse=True)
def allowed_origin(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", f"{ALLOWED_ORIGIN},http://localhost:3000")


def rejection(**kwargs):
    return backend_server._csrf_rejection_reason(make_request(**kwargs))


def test_a_cookie_request_from_the_configured_origin_is_allowed():
    assert rejection(headers={"cookie": COOKIE, "origin": ALLOWED_ORIGIN}) is None


def test_a_cookie_request_from_a_foreign_origin_is_rejected():
    reason = rejection(headers={"cookie": COOKIE, "origin": "https://evil.example"})
    assert reason and "not allowed" in reason


def test_a_same_origin_cookie_request_is_allowed_without_an_allow_list_entry():
    # The request scope is https://backend.test; a matching Origin is same-origin.
    assert rejection(headers={"cookie": COOKIE, "origin": "https://backend.test"}) is None


def test_a_cookie_request_without_any_origin_or_referer_is_rejected():
    reason = rejection(headers={"cookie": COOKIE})
    assert reason and "missing" in reason


def test_a_cookie_request_with_a_cross_site_marker_and_no_origin_is_rejected():
    reason = rejection(headers={"cookie": COOKIE, "sec-fetch-site": "cross-site"})
    assert reason and "without an Origin" in reason


def test_a_non_cross_site_request_may_use_the_referer():
    assert (
        rejection(
            headers={
                "cookie": COOKIE,
                "sec-fetch-site": "same-origin",
                "referer": f"{ALLOWED_ORIGIN}/notes",
            }
        )
        is None
    )


def test_a_foreign_referer_is_rejected():
    reason = rejection(
        headers={"cookie": COOKIE, "referer": "https://evil.example/notes"}
    )
    assert reason and "not allowed" in reason


def test_bearer_requests_are_exempt():
    assert (
        rejection(
            headers={
                "cookie": COOKIE,
                "authorization": "Bearer token-value",
                "origin": "https://evil.example",
            }
        )
        is None
    )


def test_safe_methods_are_not_affected():
    assert rejection(method="GET", headers={"cookie": COOKIE, "origin": "https://evil.example"}) is None
    assert rejection(method="HEAD", headers={"cookie": COOKIE}) is None
    assert rejection(method="OPTIONS", headers={"cookie": COOKIE}) is None


def test_pre_auth_routes_are_exempt():
    assert (
        rejection(
            path="/api/auth/login",
            headers={"cookie": COOKIE, "origin": "https://evil.example"},
        )
        is None
    )


def test_requests_without_the_auth_cookie_are_left_to_authentication():
    assert rejection(headers={"origin": "https://evil.example"}) is None


def test_non_api_paths_are_not_checked():
    assert rejection(path="/health", headers={"cookie": COOKIE}) is None


# ---------------------------------------------------------------------------
# ASGI middleware behaviour
# ---------------------------------------------------------------------------
class _Recorder:
    def __init__(self):
        self.called = False

    async def __call__(self, scope, receive, send):
        self.called = True


def _run_middleware(headers):
    request = make_request(headers=headers)
    recorder = _Recorder()
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(backend_server.OriginValidationMiddleware(recorder)(request.scope, receive, send))
    return recorder.called, sent


def test_middleware_short_circuits_a_rejected_request():
    called, sent = _run_middleware({"cookie": COOKIE, "origin": "https://evil.example"})

    assert called is False
    assert sent and sent[0]["status"] == 403


def test_middleware_passes_an_allowed_request_through():
    called, sent = _run_middleware({"cookie": COOKIE, "origin": ALLOWED_ORIGIN})

    assert called is True
    assert sent == []
