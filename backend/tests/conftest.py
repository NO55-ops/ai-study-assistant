"""Shared test environment for the backend suite.

Production security checks (JWT secret validation) are exercised explicitly by
``test_security_config.py``. Every other test runs in the documented
``test`` environment with a throwaway signing secret, so the suite neither
depends on the production fail-closed path nor silently relies on the public
development default. Individual tests may override ``APP_ENV`` / ``JWT_SECRET``
with ``monkeypatch`` when they are testing those branches.
"""
import pytest

TEST_JWT_SECRET = "test-only-jwt-secret-0123456789abcdef"


@pytest.fixture(autouse=True)
def isolated_test_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("JWT_SECRET", TEST_JWT_SECRET)
    # This suite is not a load test: hundreds of logins and registrations arrive
    # from 127.0.0.1 within seconds, so production rate limits would make the
    # results depend on test order. The limiter has its own tests
    # (test_rate_limits.py) that switch it back on with deliberately small
    # limits, and production defaults are never disabled.
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "0")
