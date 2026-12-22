"""The staging client-IP diagnostic must be absent unless explicitly enabled.

It exists only to observe what the application sees on a staging service, so it
must never be reachable with the shipped configuration, must require the token,
must not log addresses, and must not touch rate-limit state.
"""
import ipaddress
import logging

import pytest
from fastapi import APIRouter, FastAPI
from starlette.testclient import TestClient

import server as backend_server

PROXY = ipaddress.ip_network("10.20.0.0/16")
PROXY_PEER = "10.20.0.5"
CLIENT = "203.0.113.7"
TOKEN = "test-diagnostic-token"


def build_app(monkeypatch, *, enabled=True, token=TOKEN, app_env="staging"):
    monkeypatch.setattr(backend_server, "CLIENT_IP_DIAGNOSTIC_APP_ENV", app_env)
    monkeypatch.setattr(backend_server, "CLIENT_IP_DIAGNOSTIC_ENABLED", enabled)
    monkeypatch.setattr(backend_server, "CLIENT_IP_DIAGNOSTIC_TOKEN", token)
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", (PROXY,))
    monkeypatch.setattr(
        backend_server,
        "TRUSTED_PROXY_HEADERS",
        ("cf-connecting-ip", "true-client-ip", "x-forwarded-for"),
    )
    router = APIRouter(prefix="/api")
    registered = backend_server.register_client_ip_diagnostic(router)
    app = FastAPI()
    app.include_router(router)
    return app, registered


class PeerOverride:
    """Present a chosen transport peer; Starlette 0.37 cannot inject one."""

    def __init__(self, app, peer=PROXY_PEER):
        self.app = app
        self.peer = peer

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http":
            scope = dict(scope)
            scope["client"] = (self.peer, 40000)
        await self.app(scope, receive, send)


def client_for(app):
    return TestClient(PeerOverride(app))


def get(app, headers=None):
    with client_for(app) as client:
        return client.get("/api/diagnostics/client-ip", headers=headers or {})


def test_the_shipped_configuration_never_registers_the_route(monkeypatch):
    """Neither switch is set in this test process, so the path does not exist."""
    assert backend_server.CLIENT_IP_DIAGNOSTIC_REGISTERED is False

    router = APIRouter(prefix="/api")
    assert backend_server.register_client_ip_diagnostic(router) is False

    app = FastAPI()
    app.include_router(router)
    assert get(app).status_code == 404


@pytest.mark.parametrize(
    "enabled,token",
    [(True, ""), (False, TOKEN), (False, "")],
)
def test_all_three_switches_are_required(monkeypatch, enabled, token):
    _, registered = build_app(monkeypatch, enabled=enabled, token=token)

    assert registered is False


@pytest.mark.parametrize("app_env", ["", "production", "prod", "development", "staging-eu"])
def test_the_route_requires_an_explicit_staging_declaration(monkeypatch, app_env):
    """A production process cannot expose the route even with both switches set."""
    _, registered = build_app(monkeypatch, app_env=app_env)

    assert registered is False


def test_a_declared_staging_service_registers_the_route(monkeypatch):
    app, registered = build_app(monkeypatch, app_env="staging")

    assert registered is True
    assert get(app, {"X-Diagnostic-Token": TOKEN}).status_code == 200


def test_the_token_is_required(monkeypatch):
    app, registered = build_app(monkeypatch)
    assert registered is True

    assert get(app).status_code == 404
    assert get(app, {"X-Diagnostic-Token": "wrong"}).status_code == 404
    assert get(app, {"X-Diagnostic-Token": TOKEN}).status_code == 200


def test_the_report_describes_what_the_application_saw(monkeypatch):
    app, _ = build_app(monkeypatch)

    response = get(
        app,
        {
            "X-Diagnostic-Token": TOKEN,
            "CF-Connecting-IP": CLIENT,
            "X-Forwarded-For": f"{CLIENT}, 203.0.113.8",
        },
    )

    body = response.json()
    assert body["peer"] == PROXY_PEER
    assert body["peer_trusted"] is True
    assert body["selected"] == CLIENT
    assert body["cf_connecting_ip"] == CLIENT
    assert body["forwarded_for"] == f"{CLIENT}, 203.0.113.8"
    assert body["header_counts"]["x-forwarded-for"] == 1
    assert body["trusted_network_count"] == 1
    assert body["header_order"] == ["cf-connecting-ip", "true-client-ip", "x-forwarded-for"]


def test_the_report_surfaces_repeated_header_lines(monkeypatch):
    app, _ = build_app(monkeypatch)
    with client_for(app) as client:
        response = client.get(
            "/api/diagnostics/client-ip",
            headers=[
                ("X-Diagnostic-Token", TOKEN),
                ("X-Forwarded-For", "198.51.100.7"),
                ("X-Forwarded-For", CLIENT),
            ],
        )

    body = response.json()
    assert body["header_counts"]["x-forwarded-for"] == 2
    assert body["selected"] == PROXY_PEER


def test_the_report_is_not_cacheable(monkeypatch):
    app, _ = build_app(monkeypatch)

    response = get(app, {"X-Diagnostic-Token": TOKEN})

    assert response.headers["cache-control"] == "no-store"


def test_the_report_never_touches_rate_limit_state(monkeypatch):
    app, _ = build_app(monkeypatch)

    def explode(*args, **kwargs):  # pragma: no cover - only runs on failure
        raise AssertionError("the diagnostic must not consume a rate-limit bucket")

    monkeypatch.setattr(backend_server, "_consume_rate_limit", explode)
    monkeypatch.setattr(backend_server, "_enforce_rate_limit", explode)

    assert get(app, {"X-Diagnostic-Token": TOKEN}).status_code == 200


def test_the_report_does_not_write_addresses_to_the_log(monkeypatch, caplog):
    app, _ = build_app(monkeypatch)
    caplog.set_level(logging.DEBUG)

    assert get(app, {"X-Diagnostic-Token": TOKEN, "CF-Connecting-IP": CLIENT}).status_code == 200

    assert CLIENT not in caplog.text
    assert PROXY_PEER not in caplog.text
