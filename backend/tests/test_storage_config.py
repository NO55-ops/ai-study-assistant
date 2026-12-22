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
    def __init__(self, create_error=None, bucket=None, get_error=None):
        self.create_error = create_error
        self.bucket = bucket if bucket is not None else _FakeBucket(False)
        self.get_error = get_error
        self.create_calls = 0
        self.get_calls = 0
        self.create_options = []

    def create_bucket(self, name, options=None):
        self.create_calls += 1
        self.create_options.append(options)
        if self.create_error is not None:
            raise self.create_error
        return self.bucket

    def get_bucket(self, name):
        self.get_calls += 1
        if self.get_error is not None:
            raise self.get_error
        return self.bucket


def _install(monkeypatch, fake):
    monkeypatch.setattr(backend_server, "_STORAGE_BUCKET_READY", False)
    monkeypatch.setattr(backend_server, "_storage_client", lambda: fake)
    def _get(*args, **kwargs):
        if fake.get_error is not None:
            raise fake.get_error
        data = {"id": "documents"}
        if hasattr(fake.bucket, "public"):
            data["public"] = bool(fake.bucket.public)
        response = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: data,
        )
        return response

    monkeypatch.setattr(backend_server.requests, "get", _get)
    return fake


def test_a_created_bucket_is_verified_private(monkeypatch):
    fake = _install(monkeypatch, _FakeStorage())

    assert backend_server.ensure_storage_bucket() is True

    assert fake.create_options == [{"public": False}]
    assert fake.get_calls == 0
    assert backend_server._STORAGE_BUCKET_READY is True


def test_an_already_exists_response_still_verifies_the_bucket(monkeypatch):
    fake = _install(
        monkeypatch,
        _FakeStorage(create_error=Exception("The resource already exists")),
    )

    assert backend_server.ensure_storage_bucket() is True
    assert fake.get_calls == 1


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
    assert fake.get_calls == 1


def test_an_unverifiable_bucket_fails_closed_and_is_retried(monkeypatch):
    fake = _install(
        monkeypatch,
        _FakeStorage(
            create_error=ConnectionError("network unreachable"),
            get_error=ConnectionError("network unreachable"),
        ),
    )

    with pytest.raises(backend_server.StorageConfigurationError):
        backend_server.ensure_storage_bucket()
    assert backend_server._STORAGE_BUCKET_READY is False

    # A later request retries instead of failing for the life of the process.
    with pytest.raises(backend_server.StorageConfigurationError):
        backend_server.ensure_storage_bucket()
    assert fake.create_calls == 2


def test_a_public_bucket_is_refused(monkeypatch):
    fake = _install(
        monkeypatch, _FakeStorage(bucket=_FakeBucket(public=True))
    )

    with pytest.raises(backend_server.StorageConfigurationError, match="PUBLIC"):
        backend_server.ensure_storage_bucket()
    assert backend_server._STORAGE_BUCKET_READY is False
    assert fake.get_calls == 1


def test_an_unreadable_privacy_flag_fails_closed(monkeypatch):
    _install(monkeypatch, _FakeStorage(bucket=SimpleNamespace()))

    with pytest.raises(
        backend_server.StorageConfigurationError, match="could not be read"
    ):
        backend_server.ensure_storage_bucket()
    assert backend_server._STORAGE_BUCKET_READY is False


def test_ready_state_skips_repeated_creates(monkeypatch):
    fake = _install(monkeypatch, _FakeStorage())

    backend_server.ensure_storage_bucket()
    backend_server.ensure_storage_bucket()

    assert fake.create_calls == 1
    assert fake.get_calls == 1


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
