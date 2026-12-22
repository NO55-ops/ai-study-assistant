"""Upload validation regression tests.

Covers the size cap, extension allow-list, server-chosen content type, filename
sanitisation and the download disposition that keeps non-PDF uploads from being
rendered on the API origin.
"""
import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from starlette.requests import Request

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_upload_limits", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

USER = {"id": "u-a", "email": "a@example.com"}
LIMIT = 16


class _Upload:
    def __init__(self, filename, data=b"", content_type="application/octet-stream"):
        self.filename = filename
        self.content_type = content_type
        self._data = data
        self._position = 0

    async def read(self, size=-1):
        if size is None or size < 0:
            chunk = self._data[self._position:]
            self._position = len(self._data)
            return chunk
        chunk = self._data[self._position:self._position + size]
        self._position += len(chunk)
        return chunk


class _Documents:
    def __init__(self):
        self.rows = []
        self.inserted = []

    async def insert_one(self, document):
        self.inserted.append(dict(document))
        self.rows.append(dict(document))
        return dict(document)

    async def find_one(self, query=None, projection=None, sort=None):
        for row in self.rows:
            if all(row.get(key) == value for key, value in (query or {}).items()):
                return dict(row)
        return None


def make_request(path="/api/documents/upload"):
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("203.0.113.10", 40000),
        "server": ("backend.test", 443),
    }
    return Request(scope)


@pytest.fixture
def env(monkeypatch):
    documents = _Documents()
    monkeypatch.setattr(backend_server, "db", SimpleNamespace(documents=documents))
    monkeypatch.setattr(
        backend_server, "get_current_user", AsyncMock(return_value=dict(USER))
    )
    monkeypatch.setattr(backend_server, "MAX_UPLOAD_BYTES", LIMIT)
    stored = []
    monkeypatch.setattr(
        backend_server,
        "put_object",
        lambda path, data, content_type: stored.append((path, data, content_type))
        or {"path": path, "size": len(data), "content_type": content_type},
    )
    monkeypatch.setattr(backend_server, "extract_text_from_file", lambda data, ctype: "text")
    return SimpleNamespace(documents=documents, stored=stored)


def upload(filename, data, content_type="application/octet-stream"):
    return asyncio.run(
        backend_server.upload_document(
            make_request(), _Upload(filename, data, content_type)
        )
    )


def test_an_upload_at_the_limit_is_accepted(env):
    doc = upload("notes.txt", b"a" * LIMIT)

    assert doc["size"] == LIMIT
    assert doc["content_type"] == "text/plain"
    assert len(env.documents.inserted) == 1
    assert len(env.stored) == 1


def test_an_oversized_upload_is_rejected_before_it_is_stored(env):
    with pytest.raises(backend_server.HTTPException) as exc_info:
        upload("notes.txt", b"a" * (LIMIT + 1))

    assert exc_info.value.status_code == 413
    assert env.documents.inserted == []
    assert env.stored == []


def test_a_disallowed_extension_is_rejected(env):
    with pytest.raises(backend_server.HTTPException) as exc_info:
        upload("payload.html", b"<script>alert(1)</script>")

    assert exc_info.value.status_code == 415
    assert env.documents.inserted == []


def test_the_server_chooses_the_content_type(env):
    doc = upload("notes.txt", b"hello", content_type="text/html")

    assert doc["content_type"] == "text/plain"
    assert env.stored[0][2] == "text/plain"


def test_the_stored_filename_is_sanitized(env):
    doc = upload('../evil"\r\nname.txt', b"hello")

    stored_name = doc["original_filename"]
    assert stored_name.endswith("name.txt")
    assert "/" not in stored_name
    assert "\\" not in stored_name
    assert '"' not in stored_name
    assert "\r" not in stored_name and "\n" not in stored_name
    assert env.stored[0][0].endswith(".txt")


def test_non_pdf_downloads_are_attachments(env, monkeypatch):
    env.documents.rows.append(
        {
            "id": "doc-1",
            "user_id": USER["id"],
            # Real rows always store objects under the owner's prefix; the
            # download path refuses anything else.
            "storage_path": f"ai-study-assistant/uploads/{USER['id']}/doc-1.txt",
            "content_type": "text/plain",
            "original_filename": "notes.txt",
            "is_deleted": False,
        }
    )
    monkeypatch.setattr(backend_server, "get_object", lambda path: (b"hello", "text/plain"))
    response = asyncio.run(
        backend_server.get_document_file("doc-1", make_request("/api/documents/doc-1/file"))
    )

    assert response.headers["content-disposition"].startswith("attachment;")


def test_pdf_downloads_keep_inline_preview(env, monkeypatch):
    env.documents.rows.append(
        {
            "id": "doc-1",
            "user_id": USER["id"],
            "storage_path": f"ai-study-assistant/uploads/{USER['id']}/doc-1.pdf",
            "content_type": "application/pdf",
            "original_filename": "notes.pdf",
            "is_deleted": False,
        }
    )
    monkeypatch.setattr(backend_server, "get_object", lambda path: (b"%PDF", "application/pdf"))
    response = asyncio.run(
        backend_server.get_document_file("doc-1", make_request("/api/documents/doc-1/file"))
    )

    assert response.headers["content-disposition"].startswith("inline;")
