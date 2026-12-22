"""Regression tests for the production JWT secret fail-closed behaviour.

The previous implementation fell back to the public string ``dev-secret-key``
whenever ``JWT_SECRET`` was missing, so a production deployment would happily
sign (and accept) tokens that anyone could forge for any user id.
"""
import asyncio
import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_security_config", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

VALID_SECRET = "a-production-jwt-secret-with-enough-length"


@pytest.fixture
def no_admin_seed(monkeypatch):
    """Keep startup tests away from admin seeding and the credential file.

    Storage is configured explicitly because startup now also validates
    ``STORAGE_BACKEND`` outside development (see test_storage_config.py); these
    tests are about the JWT secret.
    """
    monkeypatch.setattr(backend_server, "seed_admin", AsyncMock())
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setattr(backend_server, "STORAGE_BACKEND_RAW", "local")
    monkeypatch.setattr(backend_server, "STORAGE_BACKEND_INVALID", False)
    monkeypatch.setattr(backend_server, "STORAGE_BACKEND", "local")
    return monkeypatch


def _run_startup():
    asyncio.run(backend_server.startup())


def test_production_startup_rejects_a_missing_jwt_secret(no_admin_seed):
    no_admin_seed.setenv("APP_ENV", "production")
    no_admin_seed.delenv("JWT_SECRET", raising=False)

    with pytest.raises(RuntimeError, match="JWT_SECRET is not configured"):
        _run_startup()


def test_production_startup_rejects_the_development_default(no_admin_seed):
    no_admin_seed.setenv("APP_ENV", "production")
    no_admin_seed.setenv("JWT_SECRET", "dev-secret-key")

    with pytest.raises(RuntimeError, match="development default"):
        _run_startup()


def test_production_startup_rejects_a_weak_jwt_secret(no_admin_seed):
    no_admin_seed.setenv("APP_ENV", "production")
    no_admin_seed.setenv("JWT_SECRET", "too-short")

    with pytest.raises(RuntimeError, match="at least 32 characters"):
        _run_startup()


def test_production_startup_accepts_a_strong_jwt_secret(no_admin_seed):
    no_admin_seed.setenv("APP_ENV", "production")
    no_admin_seed.setenv("JWT_SECRET", VALID_SECRET)

    _run_startup()

    backend_server.seed_admin.assert_awaited_once()


def test_unset_app_env_is_treated_as_production(no_admin_seed):
    no_admin_seed.delenv("APP_ENV", raising=False)
    no_admin_seed.delenv("JWT_SECRET", raising=False)

    with pytest.raises(RuntimeError, match="JWT_SECRET is not configured"):
        backend_server.validate_security_config()


@pytest.mark.parametrize("app_env", ["development", "test", "local"])
def test_development_environments_keep_the_convenience_default(no_admin_seed, app_env):
    no_admin_seed.setenv("APP_ENV", app_env)
    no_admin_seed.delenv("JWT_SECRET", raising=False)

    backend_server.validate_security_config()
    assert backend_server.get_jwt_secret() == "dev-secret-key"


def test_get_jwt_secret_refuses_the_default_outside_development(no_admin_seed):
    no_admin_seed.setenv("APP_ENV", "production")
    no_admin_seed.setenv("JWT_SECRET", "dev-secret-key")

    with pytest.raises(RuntimeError, match="development default"):
        backend_server.get_jwt_secret()


def test_token_signed_with_the_development_default_is_rejected_in_production(
    no_admin_seed, monkeypatch
):
    import jwt as pyjwt

    no_admin_seed.setenv("APP_ENV", "production")
    no_admin_seed.setenv("JWT_SECRET", VALID_SECRET)

    forged = pyjwt.encode(
        {
            "sub": "victim",
            "email": "victim@example.com",
            "type": "access",
            "exp": 9999999999,
        },
        "dev-secret-key",
        algorithm="HS256",
    )

    with pytest.raises(pyjwt.InvalidSignatureError):
        pyjwt.decode(forged, backend_server.get_jwt_secret(), algorithms=["HS256"])
