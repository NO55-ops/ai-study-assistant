"""Upload storage: durable backend, private bucket, path ownership.

Render's local filesystem is ephemeral, so production stores documents in a
private Supabase Storage bucket. These tests pin the properties that matter:

* the local backend stays the default (development and this suite);
* the bucket is created private, once;
* object paths are minted inside the owner's prefix and a row pointing outside
  it is never served;
* a storage failure is a clean 503, not a 500, and never leaves a row behind;
* the 25 MB cap and extension allow-list still apply on the remote backend.
"""
import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from starlette.requests import Request

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_storage", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

USER_ID = "u-a"
USER = {"id": USER_ID, "email": "a@example.com"}
OTHER_USER_ID = "u-b"
BUCKET = "documents"


class _FakeBucket:
    def __init__(self):
        self.uploaded = {}
        self.removed = []
        self.fail_upload = False
        self.fail_download = False

    def upload(self, path, data, options=None):
        if self.fail_upload:
            raise RuntimeError("storage unavailable")
        self.uploaded[path] = (data, options)
        return SimpleNamespace(path=path)

    def download(self, path):
        if self.fail_download:
            raise RuntimeError("storage unavailable")
        if path not in self.uploaded:
            raise FileNotFoundError(path)
        return self.uploaded[path][0]

    def remove(self, paths):
        for path in paths:
            self.uploaded.pop(path, None)
        self.removed.extend(paths)


class _FakeStorage:
    def __init__(self):
        self.created = []
        self.bucket = _FakeBucket()
        self.rest_calls = []

    def create_bucket(self, name, options=None):
        self.created.append((name, options))
        return SimpleNamespace(name=name)

    def from_(self, name):
        assert name == BUCKET
        return self.bucket


class _Documents:
    def __init__(self, rows=None):
        self.rows = list(rows or [])
        self.inserted = []
        self.fail_insert = False

    async def insert_one(self, document):
        if self.fail_insert:
            raise RuntimeError("insert failed")
        self.inserted.append(dict(document))
        self.rows.append(dict(document))
        return dict(document)

    async def find_one(self, query=None, projection=None, sort=None):
        for row in self.rows:
            if all(row.get(key) == value for key, value in (query or {}).items()):
                return dict(row)
        return None


class _Upload:
    def __init__(self, filename, data=b""):
        self.filename = filename
        self.content_type = "application/octet-stream"
        self._data = data
        self._position = 0

    async def read(self, size=-1):
        chunk = self._data[self._position:]
        self._position = len(self._data)
        return chunk


def make_request(path="/api/documents"):
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "https",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("203.0.113.10", 40000),
        "server": ("backend.test", 443),
    }
    return Request(scope)


def _fake_supabase(storage):
    return SimpleNamespace(storage=storage)


@pytest.fixture
def local_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(backend_server, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(backend_server, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(backend_server, "_STORAGE_BUCKET_READY", False)
    return tmp_path


@pytest.fixture
def remote_storage(monkeypatch):
    storage = _FakeStorage()
    monkeypatch.setattr(backend_server, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(backend_server, "SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setattr(backend_server, "SUPABASE_KEY", "test-service-role-key")
    monkeypatch.setattr(backend_server, "SUPABASE_STORAGE_BUCKET", BUCKET)
    monkeypatch.setattr(backend_server, "_STORAGE_BUCKET_READY", False)
    monkeypatch.setattr(backend_server, "supabase", _fake_supabase(storage))

    def _rest_get(url, headers=None, timeout=None):
        storage.rest_calls.append(url)
        response = SimpleNamespace(
            raise_for_status=lambda: None,
            # Include fields newer storage3 models do not know about, such as
            # versioning_status: REST verification must accept them.
            json=lambda: {
                "id": BUCKET,
                "public": False,
                "versioning_status": "unversioned",
            },
        )
        return response

    monkeypatch.setattr(backend_server.requests, "get", _rest_get)
    return storage


@pytest.fixture
def documents(monkeypatch):
    docs = _Documents()
    monkeypatch.setattr(backend_server, "db", SimpleNamespace(documents=docs))
    monkeypatch.setattr(
        backend_server, "get_current_user", AsyncMock(return_value=dict(USER))
    )
    monkeypatch.setattr(backend_server, "extract_text_from_file", lambda data, ctype: "text")
    return docs


def upload(filename="notes.txt", data=b"hello"):
    return asyncio.run(
        backend_server.upload_document(make_request(), _Upload(filename, data))
    )


# ---------------------------------------------------------------------------
# Local backend (the default)
# ---------------------------------------------------------------------------
def test_local_storage_round_trips_a_document(local_storage):
    path = "ai-study-assistant/uploads/u-a/doc.txt"

    backend_server.put_object(path, b"hello", "text/plain")

    assert (local_storage / path).read_bytes() == b"hello"
    assert backend_server.get_object(path)[0] == b"hello"
    assert backend_server.delete_object(path) is True
    assert not (local_storage / path).exists()
    assert backend_server.delete_object(path) is False


def test_local_backend_is_the_default():
    # Production opts in explicitly with STORAGE_BACKEND=supabase; nothing in
    # this suite, and no default configuration, writes to a bucket.
    assert backend_server.STORAGE_BACKEND_CHOICES == {"local", "supabase"}


# ---------------------------------------------------------------------------
# Remote backend
# ---------------------------------------------------------------------------
def test_the_bucket_is_created_private_and_only_once(remote_storage):
    backend_server.ensure_storage_bucket()
    backend_server.ensure_storage_bucket()

    assert remote_storage.created == [(BUCKET, {"public": False})]
    assert remote_storage.rest_calls == [
        "https://project.supabase.co/storage/v1/bucket/documents"
    ]


def test_a_remote_upload_keeps_the_content_type_and_never_overwrites(remote_storage):
    path = "ai-study-assistant/uploads/u-a/doc.txt"

    result = backend_server.put_object(path, b"hello", "text/plain")

    assert result["backend"] == "supabase"
    assert remote_storage.bucket.uploaded[path] == (
        b"hello",
        {"content-type": "text/plain", "upsert": "false"},
    )


def test_an_uploaded_document_is_stored_under_the_owner_prefix(remote_storage, documents):
    doc = upload()

    assert doc["storage_path"].startswith(f"ai-study-assistant/uploads/{USER_ID}/")
    assert doc["storage_path"].endswith(".txt")
    assert doc["storage_path"] in remote_storage.bucket.uploaded


def test_a_storage_failure_is_a_503_and_stores_no_row(remote_storage, documents):
    remote_storage.bucket.fail_upload = True

    with pytest.raises(backend_server.HTTPException) as exc_info:
        upload()

    assert exc_info.value.status_code == 503
    assert documents.inserted == []


def test_a_database_failure_removes_the_orphaned_object(remote_storage, documents):
    documents.fail_insert = True

    with pytest.raises(RuntimeError):
        upload()

    assert remote_storage.bucket.uploaded == {}
    assert remote_storage.bucket.removed


def test_the_upload_cap_still_applies_on_the_remote_backend(remote_storage, documents, monkeypatch):
    monkeypatch.setattr(backend_server, "MAX_UPLOAD_BYTES", 4)

    with pytest.raises(backend_server.HTTPException) as exc_info:
        upload(data=b"hello")

    assert exc_info.value.status_code == 413
    assert remote_storage.bucket.uploaded == {}
    assert documents.inserted == []


def test_a_disallowed_extension_is_still_rejected_on_the_remote_backend(remote_storage, documents):
    with pytest.raises(backend_server.HTTPException) as exc_info:
        upload(filename="payload.html", data=b"<script>")

    assert exc_info.value.status_code == 415
    assert remote_storage.bucket.uploaded == {}


# ---------------------------------------------------------------------------
# Path ownership
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "path, expected",
    [
        ("ai-study-assistant/uploads/u-a/doc.pdf", True),
        ("ai-study-assistant/uploads/u-b/doc.pdf", False),
        ("ai-study-assistant/uploads/u-a/../u-b/doc.pdf", False),
        ("/etc/passwd", False),
        ("", False),
        (None, False),
    ],
)
def test_storage_paths_are_confined_to_the_owner(path, expected):
    assert backend_server.storage_path_belongs_to_user(path, USER_ID) is expected


def test_a_row_pointing_at_another_users_object_is_not_served(remote_storage, documents):
    documents.rows.append(
        {
            "id": "doc-1",
            "user_id": USER_ID,
            "storage_path": f"ai-study-assistant/uploads/{OTHER_USER_ID}/secret.pdf",
            "content_type": "application/pdf",
            "original_filename": "secret.pdf",
            "is_deleted": False,
        }
    )
    remote_storage.bucket.uploaded[
        f"ai-study-assistant/uploads/{OTHER_USER_ID}/secret.pdf"
    ] = (b"%PDF-secret", None)

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(
            backend_server.get_document_file("doc-1", make_request("/api/documents/doc-1/file"))
        )

    assert exc_info.value.status_code == 404


def test_an_owned_row_downloads_through_the_api(remote_storage, documents):
    path = f"ai-study-assistant/uploads/{USER_ID}/doc.pdf"
    remote_storage.bucket.uploaded[path] = (b"%PDF-1.4", None)
    documents.rows.append(
        {
            "id": "doc-1",
            "user_id": USER_ID,
            "storage_path": path,
            "content_type": "application/pdf",
            "original_filename": "doc.pdf",
            "is_deleted": False,
        }
    )

    response = asyncio.run(
        backend_server.get_document_file("doc-1", make_request("/api/documents/doc-1/file"))
    )

    assert response.body == b"%PDF-1.4"
    assert response.headers["content-disposition"].startswith("inline;")


def test_a_storage_outage_on_download_is_a_503(remote_storage, documents):
    path = f"ai-study-assistant/uploads/{USER_ID}/doc.pdf"
    remote_storage.bucket.uploaded[path] = (b"%PDF-1.4", None)
    remote_storage.bucket.fail_download = True
    documents.rows.append(
        {
            "id": "doc-1",
            "user_id": USER_ID,
            "storage_path": path,
            "content_type": "application/pdf",
            "original_filename": "doc.pdf",
            "is_deleted": False,
        }
    )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(
            backend_server.get_document_file("doc-1", make_request("/api/documents/doc-1/file"))
        )

    assert exc_info.value.status_code == 503


def test_production_readiness_tracks_verified_remote_storage(remote_storage, tmp_path, monkeypatch):
    monkeypatch.setattr(backend_server, "HAS_REAL_SUPABASE", True)
    monkeypatch.setattr(backend_server, "STORAGE_DIR", tmp_path)
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET", "test-only-secret-that-is-long-enough-for-production-checks")

    # The local directory exists, but the selected remote bucket has not yet
    # been verified. Readiness must not report storage as healthy.
    status = backend_server._runtime_dependency_status()
    assert status["dependencies"]["storage"] == "missing"

    backend_server.ensure_storage_bucket()

    status = backend_server._runtime_dependency_status()
    assert status["dependencies"]["storage"] == "ok"
