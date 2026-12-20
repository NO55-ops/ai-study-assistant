"""Cross-user isolation regression tests.

These pin the ownership invariant the remediation restored: every read, write,
update and delete of user-owned data must carry the authenticated ``user_id`` in
the query, so a forged or guessed object id cannot reach another tenant's row.
"""
import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from starlette.requests import Request

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_tenant_isolation", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

USER_A = {"id": "u-a", "email": "a@example.com"}
USER_B = {"id": "u-b", "email": "b@example.com"}


def _normalized(query):
    return {"id" if key == "_id" else key: value for key, value in (query or {}).items()}


def _matches(row, query):
    return all(row.get(key) == value for key, value in _normalized(query).items())


class _Query:
    def __init__(self, collection, query):
        self.collection = collection
        self.query = query or {}

    def sort(self, *args):
        return self

    def limit(self, value):
        return self

    async def to_list(self, fallback_limit=None):
        return [dict(row) for row in self.collection.rows if _matches(row, self.query)]


class _Collection:
    def __init__(self, rows=None):
        self.rows = [dict(row) for row in (rows or [])]
        self.calls = []

    def find(self, query=None, projection=None):
        self.calls.append(("find", _normalized(query)))
        return _Query(self, query)

    async def find_one(self, query=None, projection=None, sort=None):
        self.calls.append(("find_one", _normalized(query)))
        for row in self.rows:
            if _matches(row, query):
                return dict(row)
        return None

    async def insert_one(self, document):
        self.calls.append(("insert_one", dict(document)))
        self.rows.append(dict(document))
        return dict(document)

    async def update_one(self, query, update):
        self.calls.append(("update_one", _normalized(query)))
        payload = update.get("$set", update) if isinstance(update, dict) else update
        changed = 0
        for row in self.rows:
            if _matches(row, query):
                row.update(payload)
                changed += 1
        return SimpleNamespace(matched_count=changed, modified_count=changed)

    async def delete_one(self, query):
        self.calls.append(("delete_one", _normalized(query)))
        matched = [row for row in self.rows if _matches(row, query)]
        for row in matched:
            self.rows.remove(row)
        return SimpleNamespace(deleted_count=len(matched), matched_count=len(matched))


class _Db:
    def __init__(self):
        self.documents = _Collection()
        self.summaries = _Collection()
        self.revision_sessions = _Collection()
        self.revision_recommendations = _Collection()


def make_request(path="/api/documents/doc-b"):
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


@pytest.fixture
def db(monkeypatch):
    fake = _Db()
    monkeypatch.setattr(backend_server, "db", fake)
    monkeypatch.setattr(
        backend_server, "get_current_user", AsyncMock(return_value=dict(USER_A))
    )
    return fake


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------
def test_a_foreign_document_is_not_readable(db):
    db.documents.rows.append(
        {"id": "doc-b", "user_id": USER_B["id"], "original_filename": "b.txt", "is_deleted": False}
    )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.get_document("doc-b", make_request()))

    assert exc_info.value.status_code == 404
    assert db.documents.calls[0][1]["user_id"] == USER_A["id"]


def test_a_foreign_document_cannot_be_deleted(db):
    db.documents.rows.append(
        {"id": "doc-b", "user_id": USER_B["id"], "original_filename": "b.txt", "is_deleted": False}
    )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.delete_document("doc-b", make_request()))

    assert exc_info.value.status_code == 404
    assert db.documents.rows[0]["is_deleted"] is False


def test_a_foreign_document_file_is_not_downloadable(db):
    db.documents.rows.append(
        {
            "id": "doc-b",
            "user_id": USER_B["id"],
            "storage_path": "b.txt",
            "is_deleted": False,
        }
    )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.get_document_file("doc-b", make_request()))

    assert exc_info.value.status_code == 404


# ---------------------------------------------------------------------------
# Summaries cache (the query that previously filtered only by document_id)
# ---------------------------------------------------------------------------
def test_summary_cache_lookup_is_scoped_to_the_owner(db, monkeypatch):
    db.documents.rows.append(
        {"id": "doc-1", "user_id": USER_A["id"], "extracted_text": "Plants use light.", "is_deleted": False}
    )
    db.summaries.rows.append(
        {
            "id": "summary-b",
            "user_id": USER_B["id"],
            "document_id": "doc-1",
            "summary_type": "short",
            "content": "FOREIGN SECRET",
        }
    )
    generated = AsyncMock(return_value="A fresh summary for A.")
    monkeypatch.setattr(backend_server, "llm_generate", generated)

    result = asyncio.run(
        backend_server.generate_summary(
            backend_server.SummaryRequest(document_id="doc-1", summary_type="short"),
            make_request("/api/ai/summary"),
        )
    )

    assert result["content"] == "A fresh summary for A."
    assert result["user_id"] == USER_A["id"]
    assert generated.await_count == 1
    lookup = db.summaries.calls[0]
    assert lookup[0] == "find_one"
    assert lookup[1] == {
        "document_id": "doc-1",
        "summary_type": "short",
        "user_id": USER_A["id"],
    }


def test_a_cached_summary_owned_by_the_caller_is_reused(db, monkeypatch):
    db.documents.rows.append(
        {"id": "doc-1", "user_id": USER_A["id"], "extracted_text": "Plants use light.", "is_deleted": False}
    )
    db.summaries.rows.append(
        {
            "id": "summary-a",
            "user_id": USER_A["id"],
            "document_id": "doc-1",
            "summary_type": "short",
            "content": "Cached for A.",
        }
    )
    generated = AsyncMock(return_value="should not be generated")
    monkeypatch.setattr(backend_server, "llm_generate", generated)

    result = asyncio.run(
        backend_server.generate_summary(
            backend_server.SummaryRequest(document_id="doc-1", summary_type="short"),
            make_request("/api/ai/summary"),
        )
    )

    assert result["content"] == "Cached for A."
    assert generated.await_count == 0


# ---------------------------------------------------------------------------
# Revision sessions and recommendation cache
# ---------------------------------------------------------------------------
def test_a_foreign_revision_session_is_not_readable(db):
    db.revision_sessions.rows.append(
        {"id": "session-b", "user_id": USER_B["id"], "status": "active"}
    )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.get_revision_session("session-b", make_request()))

    assert exc_info.value.status_code == 404


def test_stale_recommendations_are_deleted_with_the_owner_filter(db, monkeypatch):
    context = {
        "recommendations": [
            {
                "topic": "Algebra",
                "accuracy_percent": 40,
                "questions_answered": 5,
                "reason": "You missed most Algebra questions.",
                "document": {"title": "Maths notes"},
                "sections": [{"excerpt": "Solve for x."}],
                "missed_questions": ["2x = 4"],
            }
        ],
        "performance": {"weak_topics": []},
        "documents": [],
        "sessions": [],
    }
    monkeypatch.setattr(
        backend_server, "_build_revision_context", AsyncMock(return_value=context)
    )
    monkeypatch.setattr(
        backend_server,
        "llm_generate",
        AsyncMock(
            return_value='{"recommendations": [{"topic": "Algebra", "reason": "Focus on x.", "focus": "Practice."}]}'
        ),
    )
    db.revision_recommendations.rows.extend(
        [
            {"id": "old-a", "user_id": USER_A["id"], "recommendations": []},
            {"id": "old-b", "user_id": USER_B["id"], "recommendations": []},
        ]
    )

    asyncio.run(
        backend_server.generate_revision_recommendations(
            make_request("/api/revision/recommendations/generate")
        )
    )

    deletes = [call for call in db.revision_recommendations.calls if call[0] == "delete_one"]
    assert deletes, "the stale cache entries should be deleted"
    assert all(query.get("user_id") == USER_A["id"] for _, query in deletes)
    remaining = {row["id"] for row in db.revision_recommendations.rows}
    assert "old-b" in remaining
    assert "old-a" not in remaining
