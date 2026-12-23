"""Storage configuration must never fail open.

Two defects are covered here:

* an unknown ``STORAGE_BACKEND`` used to degrade silently to the instance
  filesystem, so a redeploy deleted the uploads while the rows still pointed at
  them (production must now refuse to start, development may keep ``local``);
* ``ensure_storage_bucket`` treated *every* exception as "the bucket already
  exists" and marked itself ready without checking that the bucket was private.
"""
from types import SimpleNamespace

import pytest

import server as backend_server


# ---------------------------------------------------------------------------
# STORAGE_BACKEND selection (defect 2)
# ---------------------------------------------------------------------------
def _select(monkeypatch, raw: str) -> None:
    """Reproduce the import-time selection for a given raw env value."""
    valid = raw in backend_server.STORAGE_BACKEND_CHOICES
    monkeypatch.setattr(backend_server, "STORAGE_BACKEND_RAW", raw)
    monkeypatch.setattr(backend_server, "STORAGE_BACKEND_INVALID", bool(raw) and not valid)
    monkeypatch.setattr(
        backend_server, "STORAGE_BACKEND", raw if valid else "local"
    )


@pytest.mark.parametrize("raw", ["s3", "Storage", "local_fs", "suapbase"])
def test_an_unknown_backend_refuses_to_start_outside_development(monkeypatch, raw):
    monkeypatch.setenv("APP_ENV", "production")
    _select(monkeypatch, raw)

    with pytest.raises(RuntimeError, match="STORAGE_BACKEND must be set to one of"):
        backend_server.validate_storage_config()


def test_an_unknown_backend_is_not_echoed_in_the_error(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    _select(monkeypatch, "secret-looking-value")

    with pytest.raises(RuntimeError) as excinfo:
        backend_server.validate_storage_config()

    assert "secret-looking-value" not in str(excinfo.value)


def test_an_unset_backend_refuses_to_start_outside_development(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    _select(monkeypatch, "")

    with pytest.raises(RuntimeError, match="STORAGE_BACKEND must be set to one of"):
        backend_server.validate_storage_config()


def test_production_accepts_supabase(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    _select(monkeypatch, "supabase")

    backend_server.validate_storage_config()


def test_an_explicit_local_backend_is_allowed_but_warned(monkeypatch, caplog):
    monkeypatch.setenv("APP_ENV", "production")
    _select(monkeypatch, "local")

    with caplog.at_level("WARNING"):
        backend_server.validate_storage_config()

    assert "lost when the service is redeployed" in caplog.text


@pytest.mark.parametrize("raw", ["", "local", "s3"])
@pytest.mark.parametrize("app_env", ["development", "test", "local"])
def test_development_keeps_local_storage_available(monkeypatch, raw, app_env):
    monkeypatch.setenv("APP_ENV", app_env)
    _select(monkeypatch, raw)

    backend_server.validate_storage_config()


# ---------------------------------------------------------------------------
# Bucket creation and verification (defect 1)
# ---------------------------------------------------------------------------
class _FakeBucket:
    def __init__(self, public):
        self.public = public


class _FakeStorage:
    """Storage SDK fake. Only ``create_bucket`` is part of the SDK path now."""

    def __init__(self, create_error=None, bucket=None):
        self.create_error = create_error
        self.bucket = bucket if bucket is not None else _FakeBucket(False)
        self.create_calls = 0
        self.create_options = []

    def create_bucket(self, name, options=None):
        self.create_calls += 1
        self.create_options.append(options)
        if self.create_error is not None:
            raise self.create_error
        return self.bucket


class _FakeResponse:
    def __init__(self, payload, status_error=None):
        self._payload = payload
        self._status_error = status_error

    def raise_for_status(self):
        if self._status_error is not None:
            raise self._status_error

    def json(self):
        return self._payload


def _install(
    monkeypatch,
    fake,
    *,
    rest_error=None,
    rest_status_error=None,
    rest_payload=None,
):
    """Install a fake SDK client and a fake Storage REST verification endpoint."""
    monkeypatch.setattr(backend_server, "_STORAGE_BUCKET_READY", False)
    monkeypatch.setattr(backend_server, "_storage_client", lambda: fake)
    monkeypatch.setattr(backend_server, "SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setattr(backend_server, "SUPABASE_KEY", "test-service-role-key")
    monkeypatch.setattr(backend_server, "SUPABASE_STORAGE_BUCKET", "documents")
    fake.rest_calls = []

    if rest_payload is None:
        payload = {"id": "documents", "versioning_status": "unversioned"}
        public = getattr(fake.bucket, "public", None)
        if isinstance(public, bool):
            payload["public"] = public
        rest_payload = payload

    def _rest_get(url, headers=None, timeout=None):
        fake.rest_calls.append({"url": url, "headers": headers, "timeout": timeout})
        if rest_error is not None:
            raise rest_error
        return _FakeResponse(rest_payload, status_error=rest_status_error)

    monkeypatch.setattr(backend_server.requests, "get", _rest_get)
    return fake


def _assert_verified_rest_call(fake):
    assert len(fake.rest_calls) == 1
    call = fake.rest_calls[0]
    assert call["url"] == "https://project.supabase.co/storage/v1/bucket/documents"
    assert call["headers"] == {
        "apikey": "test-service-role-key",
        "Authorization": "Bearer test-service-role-key",
    }
    assert call["timeout"] == 15


def test_a_created_bucket_is_verified_private(monkeypatch):
    fake = _install(monkeypatch, _FakeStorage())

    assert backend_server.ensure_storage_bucket() is True

    assert fake.create_options == [{"public": False}]
    _assert_verified_rest_call(fake)
    assert backend_server._STORAGE_BUCKET_READY is True


def test_an_already_exists_response_still_verifies_the_bucket(monkeypatch):
    fake = _install(
        monkeypatch,
        _FakeStorage(create_error=Exception("The resource already exists")),
    )

    assert backend_server.ensure_storage_bucket() is True
    _assert_verified_rest_call(fake)


@pytest.mark.parametrize(
    "exc",
    [
        SimpleNamespace(status=409),
        SimpleNamespace(statusCode=409),
        Exception("The resource already exists"),
        Exception("duplicate key value violates unique constraint"),
    ],
)
def test_genuine_already_exists_errors_are_recognised(exc):
    assert backend_server._storage_error_is_already_exists(exc) is True


@pytest.mark.parametrize(
    "exc",
    [
        Exception("permission denied for table buckets"),
        PermissionError("403 forbidden"),
        ConnectionError("network unreachable"),
        Exception("bucket conflict"),
        Exception("invalid JWT"),
    ],
)
def test_other_creation_errors_are_not_treated_as_already_exists(exc):
    assert backend_server._storage_error_is_already_exists(exc) is False


def test_a_permission_error_still_uses_a_verified_private_bucket(monkeypatch):
    fake = _install(
        monkeypatch,
        _FakeStorage(create_error=PermissionError("403 forbidden")),
    )

    assert backend_server.ensure_storage_bucket() is True
    _assert_verified_rest_call(fake)


def test_an_unverifiable_bucket_fails_closed_and_is_retried(monkeypatch):
    fake = _install(
        monkeypatch,
        _FakeStorage(create_error=ConnectionError("network unreachable")),
        rest_error=ConnectionError("network unreachable"),
    )

    with pytest.raises(backend_server.StorageConfigurationError):
        backend_server.ensure_storage_bucket()
    assert backend_server._STORAGE_BUCKET_READY is False

    # A later request retries instead of failing for the life of the process.
    with pytest.raises(backend_server.StorageConfigurationError):
        backend_server.ensure_storage_bucket()
    assert fake.create_calls == 2
    assert len(fake.rest_calls) == 2


def test_a_network_error_on_verification_fails_closed(monkeypatch):
    fake = _install(
        monkeypatch,
        _FakeStorage(),
        rest_error=ConnectionError("network unreachable"),
    )

    with pytest.raises(
        backend_server.StorageConfigurationError, match="could not be verified"
    ):
        backend_server.ensure_storage_bucket()
    assert backend_server._STORAGE_BUCKET_READY is False
    _assert_verified_rest_call(fake)


def test_a_permission_error_on_verification_fails_closed(monkeypatch):
    fake = _install(
        monkeypatch,
        _FakeStorage(),
        rest_status_error=PermissionError("403 Client Error: Forbidden"),
    )

    with pytest.raises(
        backend_server.StorageConfigurationError, match="could not be verified"
    ):
        backend_server.ensure_storage_bucket()
    assert backend_server._STORAGE_BUCKET_READY is False
    _assert_verified_rest_call(fake)


def test_a_malformed_verification_response_fails_closed(monkeypatch):
    fake = _install(monkeypatch, _FakeStorage(), rest_payload=["not", "a", "dict"])

    with pytest.raises(
        backend_server.StorageConfigurationError, match="could not be verified"
    ):
        backend_server.ensure_storage_bucket()
    assert backend_server._STORAGE_BUCKET_READY is False
    _assert_verified_rest_call(fake)


def test_a_public_bucket_is_refused(monkeypatch):
    fake = _install(
        monkeypatch, _FakeStorage(bucket=_FakeBucket(public=True))
    )

    with pytest.raises(backend_server.StorageConfigurationError, match="PUBLIC"):
        backend_server.ensure_storage_bucket()
    assert backend_server._STORAGE_BUCKET_READY is False
    _assert_verified_rest_call(fake)


def test_an_unreadable_privacy_flag_fails_closed(monkeypatch):
    fake = _install(monkeypatch, _FakeStorage(bucket=SimpleNamespace()))

    with pytest.raises(
        backend_server.StorageConfigurationError, match="could not be read"
    ):
        backend_server.ensure_storage_bucket()
    assert backend_server._STORAGE_BUCKET_READY is False
    _assert_verified_rest_call(fake)


@pytest.mark.parametrize(
    "bucket, expected",
    [
        ({"public": False}, True),
        ({"public": True}, False),
        ({"public": "false"}, None),
        ({}, None),
        (None, None),
    ],
)
def test_bucket_privacy_is_read_only_from_a_boolean_flag(bucket, expected):
    assert backend_server._storage_bucket_privacy(bucket) is expected


def test_ready_state_skips_repeated_creates(monkeypatch):
    fake = _install(monkeypatch, _FakeStorage())

    backend_server.ensure_storage_bucket()
    backend_server.ensure_storage_bucket()

    assert fake.create_calls == 1
    _assert_verified_rest_call(fake)


def test_a_missing_storage_client_fails_closed(monkeypatch):
    monkeypatch.setattr(backend_server, "_STORAGE_BUCKET_READY", False)
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace())

    with pytest.raises(backend_server.StorageConfigurationError):
        backend_server._storage_client()


def test_production_startup_refuses_unverified_remote_storage(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setattr(backend_server, "STORAGE_BACKEND", "supabase")

    def unavailable():
        raise backend_server.StorageConfigurationError("bucket could not be verified")

    monkeypatch.setattr(backend_server, "ensure_storage_bucket", unavailable)

    with pytest.raises(RuntimeError, match="must be reachable and verified private"):
        backend_server.verify_storage_backend_at_startup()


def test_nonproduction_can_start_degraded_when_remote_storage_is_unavailable(monkeypatch):
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setattr(backend_server, "STORAGE_BACKEND", "supabase")

    def unavailable():
        raise backend_server.StorageConfigurationError("bucket could not be verified")

    monkeypatch.setattr(backend_server, "ensure_storage_bucket", unavailable)

    assert backend_server.verify_storage_backend_at_startup() is False
