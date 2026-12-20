"""Concept-map validation and endpoint tests.

The pure normaliser is tested directly. The endpoints run against an in-memory
stand-in for Supabase, with the model call mocked, so no network is required.
The SQL migration is covered by the deployment-readiness/security tests.
"""
import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import concept_maps

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_concept_maps", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

USER = {"id": "u-1", "email": "student@example.com"}
OTHER = {"id": "u-2", "email": "other@example.com"}


DOCUMENT_TEXT = (
    "Quadratic equations can be factorised. "
    "The standard form is ax^2 + bx + c = 0. "
    "For example, (x - 2)(x - 3) = 0. "
    "Factorise to find the roots. "
    "Students don’t change the signs — they check the roots. "
    "Roots. Roots. Roots."
)
OTHER_DOCUMENT_TEXT = "Photosynthesis converts light energy into glucose in plants."


def _map_payload():
    return {
        "title": "Quadratics",
        "central": "Quadratic equations",
        "sections": [
            {
                "title": "Methods",
                "summary": "Ways to solve a quadratic.",
                "nodes": [
                    {
                        "id": "q",
                        "label": "Quadratic equations",
                        "description": "Equations with an x squared term.",
                        "kind": "concept",
                        "source": "document",
                        "evidence": "ax^2 + bx + c = 0",
                    },
                    {
                        "id": "f",
                        "label": "Factorisation",
                        "description": "Splitting the expression into factors.",
                        "kind": "process",
                        "source": "document",
                        "evidence": "(x - 2)(x - 3) = 0",
                    },
                    {
                        "id": "ai",
                        "label": "Why it works",
                        "description": "An added explanation.",
                        "kind": "concept",
                        "source": "ai",
                    },
                ],
                "edges": [
                    {"from": "q", "to": "f", "relation": "can be solved by", "source": "document", "evidence": "factorise"},
                    {"from": "f", "to": "f", "relation": "requires"},
                    {"from": "q", "to": "ghost", "relation": "uses"},
                    {"from": "q", "to": "f", "relation": "related to"},
                ],
            }
        ],
    }


class _Cursor:
    def __init__(self, rows):
        self.rows = list(rows)

    def sort(self, spec):
        for field, direction in reversed(list(spec)):
            self.rows.sort(key=lambda row: row.get(field) or "", reverse=direction < 0)
        return self

    def limit(self, value):
        self.rows = self.rows[:value]
        return self

    async def to_list(self, _limit=None):
        return [dict(row) for row in self.rows]


class _Collection:
    def __init__(self, name):
        self.name = name
        self.rows = []

    def find(self, query=None, projection=None):
        return _Cursor([row for row in self.rows if _matches(row, query)])

    async def find_one(self, query=None, projection=None, sort=None):
        rows = [row for row in self.rows if _matches(row, query)]
        return dict(rows[0]) if rows else None

    async def insert_one(self, document):
        self.rows.append(dict(document))
        return dict(document)

    async def update_one(self, query, update):
        payload = update.get("$set", update) if isinstance(update, dict) else update
        changed = 0
        for row in self.rows:
            if _matches(row, query):
                row.update(payload)
                changed += 1
        return SimpleNamespace(matched_count=changed, modified_count=changed)

    async def delete_one(self, query):
        before = len(self.rows)
        self.rows = [row for row in self.rows if not _matches(row, query)]
        return SimpleNamespace(deleted_count=before - len(self.rows))


def _matches(row, query):
    return all(row.get(field) == value for field, value in (query or {}).items())


class _Db:
    def __init__(self):
        for name in ("users", "documents", "concept_maps"):
            setattr(self, name, _Collection(name))


def _seed_document(db, document_id="doc-1", user_id=USER["id"], text=DOCUMENT_TEXT):
    db.documents.rows.append({
        "id": document_id,
        "_id": document_id,
        "user_id": user_id,
        "original_filename": "maths-notes.pdf",
        "content_type": "application/pdf",
        "extracted_text": text,
        "is_deleted": False,
    })


def _seed_map(db, map_id="map-1", user_id=USER["id"], document_id="doc-1"):
    normalized = concept_maps.normalize_concept_map(_map_payload(), source_text=DOCUMENT_TEXT)
    db.concept_maps.rows.append({
        "id": map_id,
        "user_id": user_id,
        "document_id": document_id,
        "title": normalized["title"],
        "topic": None,
        "version": 1,
        "status": "ready",
        "map_data": {**normalized, "document_title": "maths-notes.pdf"},
        "created_at": "2029-12-01T10:00:00Z",
        "updated_at": "2029-12-01T10:00:00Z",
    })
    return db.concept_maps.rows[-1]


@pytest.fixture
def env(monkeypatch):
    db = _Db()
    _seed_document(db)
    monkeypatch.setattr(backend_server, "db", db)
    monkeypatch.setattr(backend_server, "get_current_user", AsyncMock(return_value=dict(USER)))
    return db


# ---------------------------------------------------------------------------
# Pure normalisation
# ---------------------------------------------------------------------------
def test_normalisation_drops_self_loops_dangling_and_generic_edges():
    normalized = concept_maps.normalize_concept_map(_map_payload())
    section = normalized["sections"][0]

    assert [node["label"] for node in section["nodes"]] == [
        "Quadratic equations", "Factorisation", "Why it works",
    ]
    assert len(section["edges"]) == 1
    assert section["edges"][0]["relation"] == "can be solved by"


def test_document_source_needs_evidence_or_it_becomes_ai():
    payload = _map_payload()
    payload["sections"][0]["nodes"][0]["evidence"] = ""
    payload["sections"][0]["nodes"][0]["source"] = "document"

    node = concept_maps.normalize_concept_map(payload)["sections"][0]["nodes"][0]

    assert node["source"] == "ai"


def test_duplicate_labels_and_ids_are_merged_or_made_unique():
    payload = _map_payload()
    nodes = payload["sections"][0]["nodes"]
    nodes.append({"id": "q", "label": "Duplicate copy", "source": "ai"})
    nodes.append({"label": "Quadratic equations", "source": "ai"})

    section = concept_maps.normalize_concept_map(payload)["sections"][0]
    ids = [node["id"] for node in section["nodes"]]

    assert len(ids) == len(set(ids))
    assert len(section["nodes"]) == 4  # the duplicate label was dropped


def test_a_section_without_nodes_is_dropped_with_a_warning():
    payload = _map_payload()
    payload["sections"].append({"title": "Empty", "nodes": []})

    normalized = concept_maps.normalize_concept_map(payload, title_hint="Fallback")

    assert len(normalized["sections"]) == 1
    assert any("Dropped 1 section" in warning for warning in normalized["warnings"])


def test_empty_map_is_rejected():
    with pytest.raises(ValueError):
        concept_maps.normalize_concept_map({"sections": []})


def test_replace_section_keeps_other_sections_untouched():
    payload = _map_payload()
    payload["sections"].append({
        "title": "Roots",
        "nodes": [{"id": "d", "label": "Discriminant", "source": "document", "evidence": "b^2 - 4ac"}],
        "edges": [],
    })
    original = concept_maps.normalize_concept_map(payload)
    untouched = dict(original["sections"][1])

    updated = concept_maps.replace_section(original, original["sections"][0]["key"], {
        "title": "Methods",
        "nodes": [{"id": "n", "label": "New node", "source": "ai"}],
        "edges": [],
    })

    assert updated["sections"][0]["key"] == original["sections"][0]["key"]
    assert updated["sections"][0]["nodes"][0]["label"] == "New node"
    assert updated["sections"][1] == untouched


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
def test_generation_stores_a_validated_map(env, monkeypatch):
    monkeypatch.setattr(
        backend_server, "llm_generate_json", AsyncMock(return_value=_map_payload())
    )

    async def run():
        return await backend_server.generate_concept_map(
            backend_server.ConceptMapRequest(document_id="doc-1", topic="quadratics"),
            request=None,
        )

    response = asyncio.run(run())

    assert response["title"] == "Quadratics"
    assert "user_id" not in response
    assert response["stats"]["nodes"] == 3
    assert response["stats"]["document_nodes"] == 2
    assert env.concept_maps.rows[0]["user_id"] == USER["id"]
    assert env.concept_maps.rows[0]["map_data"]["document_title"] == "maths-notes.pdf"


def test_generation_rejects_another_users_document(env, monkeypatch):
    env.documents.rows[0]["user_id"] = OTHER["id"]
    monkeypatch.setattr(backend_server, "llm_generate_json", AsyncMock(return_value=_map_payload()))

    async def run():
        return await backend_server.generate_concept_map(
            backend_server.ConceptMapRequest(document_id="doc-1"), request=None
        )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(run())
    assert exc_info.value.status_code == 404


def test_generation_rejects_a_document_without_text(env):
    env.documents.rows[0]["extracted_text"] = ""

    async def run():
        return await backend_server.generate_concept_map(
            backend_server.ConceptMapRequest(document_id="doc-1"), request=None
        )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(run())
    assert exc_info.value.status_code == 400


def test_list_returns_summaries_without_the_graph(env):
    _seed_map(env)

    response = asyncio.run(backend_server.list_concept_maps(request=None))

    assert len(response["concept_maps"]) == 1
    assert "map_data" not in response["concept_maps"][0]
    assert response["concept_maps"][0]["stats"]["nodes"] == 3


def test_reading_or_deleting_another_users_map_is_a_404(env):
    _seed_map(env, user_id=OTHER["id"])

    with pytest.raises(backend_server.HTTPException) as get_info:
        asyncio.run(backend_server.get_concept_map("map-1", request=None))
    with pytest.raises(backend_server.HTTPException) as delete_info:
        asyncio.run(backend_server.delete_concept_map("map-1", request=None))

    assert get_info.value.status_code == 404
    assert delete_info.value.status_code == 404
    assert len(env.concept_maps.rows) == 1


def test_regenerate_replaces_one_section_and_bumps_the_version(env, monkeypatch):
    stored = _seed_map(env)
    first_key = stored["map_data"]["sections"][0]["key"]
    original_section = stored["map_data"]["sections"][0]
    monkeypatch.setattr(
        backend_server,
        "llm_generate_json",
        AsyncMock(return_value={
            "title": original_section["title"],
            "nodes": [{"id": "n1", "label": "Completing the square", "source": "document", "evidence": "complete the square"}],
            "edges": [],
        }),
    )

    async def run():
        return await backend_server.regenerate_concept_map_section(
            "map-1", first_key, request=None
        )

    response = asyncio.run(run())

    assert response["section"]["nodes"][0]["label"] == "Completing the square"
    assert response["map"]["version"] == 2
    assert response["map"]["stats"]["nodes"] == 1


def test_regenerate_unknown_section_is_a_404(env):
    _seed_map(env)

    async def run():
        return await backend_server.regenerate_concept_map_section(
            "map-1", "no-such-section", request=None
        )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(run())
    assert exc_info.value.status_code == 404


# ---------------------------------------------------------------------------
# Evidence verification against the real document text
# ---------------------------------------------------------------------------
def _single_node(source, evidence, source_text=DOCUMENT_TEXT):
    payload = {
        "sections": [{
            "title": "S",
            "nodes": [{
                "id": "n1", "label": "Node", "source": source, "evidence": evidence,
            }],
            "edges": [],
        }]
    }
    return concept_maps.normalize_concept_map(payload, source_text=source_text)["sections"][0]["nodes"][0]


def test_exact_quotation_is_verified_document_evidence():
    node = _single_node("document", "ax^2 + bx + c = 0")
    assert node["source"] == "document"
    assert node["evidence"] == "ax^2 + bx + c = 0"


def test_whitespace_differences_are_normalised():
    node = _single_node("document", "  ax^2  + bx +\n  c = 0  ")
    assert node["source"] == "document"


def test_typographic_and_spacing_punctuation_differences_match():
    node = _single_node("document", "students don't change the signs - they check the roots")
    assert node["source"] == "document"


def test_fabricated_quotation_is_downgraded_and_cleared():
    node = _single_node("document", "The quadratic formula proves that gravity is a force.")
    assert node["source"] == "ai"
    assert node["evidence"] == ""


def test_altered_quotation_is_rejected():
    node = _single_node("document", "ax^2 + bx + c = 1")
    assert node["source"] == "ai"
    assert node["evidence"] == ""


def test_partial_quotation_matches_only_when_it_is_in_the_text():
    inside = _single_node("document", "ax^2 + bx")
    assert inside["source"] == "document"

    outside = _single_node("document", "ax^2 + bx + d")
    assert outside["source"] == "ai"
    assert outside["evidence"] == ""


def test_repeated_text_still_verifies_for_every_node():
    payload = {
        "sections": [{
            "title": "S",
            "nodes": [
                {"id": "a", "label": "One", "source": "document", "evidence": "Roots."},
                {"id": "b", "label": "Two", "source": "document", "evidence": "Roots."},
            ],
            "edges": [],
        }]
    }
    nodes = concept_maps.normalize_concept_map(payload, source_text=DOCUMENT_TEXT)["sections"][0]["nodes"]
    assert [node["source"] for node in nodes] == ["document", "document"]


def test_missing_or_empty_source_text_never_produces_document_evidence():
    payload = _map_payload()
    for source_text in (None, "", "   "):
        nodes = concept_maps.normalize_concept_map(payload, source_text=source_text)["sections"][0]["nodes"]
        assert all(node["source"] == "ai" for node in nodes)
        assert all(node["evidence"] == "" for node in nodes)


def test_quote_from_another_document_is_not_document_evidence():
    node = _single_node("document", "Photosynthesis converts light energy into glucose", source_text=DOCUMENT_TEXT)
    assert node["source"] == "ai"
    assert node["evidence"] == ""


def test_model_cannot_self_certify_with_a_quote_looking_string():
    node = _single_node("document", "I am definitely in the document")
    assert node["source"] == "ai"
    assert node["evidence"] == ""


def test_short_or_punctuation_only_quote_is_rejected():
    assert _single_node("document", "a")["source"] == "ai"
    assert _single_node("document", "...")["source"] == "ai"


def test_edge_evidence_is_verified_too():
    payload = _map_payload()
    edges = payload["sections"][0]["edges"]
    edges.append({"from": "q", "to": "f", "relation": "uses", "source": "document", "evidence": "not in document"})
    edges.append({"from": "f", "to": "q", "relation": "is checked by", "source": "document", "evidence": "Factorise to find the roots."})
    normalized_edges = concept_maps.normalize_concept_map(payload, source_text=DOCUMENT_TEXT)["sections"][0]["edges"]
    by_relation = {edge["relation"]: edge for edge in normalized_edges}
    assert by_relation["can be solved by"]["source"] == "document"
    assert by_relation["uses"]["source"] == "ai"
    assert by_relation["uses"]["evidence"] == ""
    assert by_relation["is checked by"]["source"] == "document"


def test_generation_only_stores_verified_document_evidence(env, monkeypatch):
    payload = {
        "title": "Quadratics",
        "sections": [{
            "title": "S",
            "nodes": [
                {"id": "a", "label": "Standard form", "source": "document", "evidence": "ax^2 + bx + c = 0"},
                {"id": "b", "label": "Made up", "source": "document", "evidence": "This sentence is not in the notes."},
            ],
            "edges": [],
        }],
    }
    monkeypatch.setattr(backend_server, "llm_generate_json", AsyncMock(return_value=payload))

    async def run():
        return await backend_server.generate_concept_map(
            backend_server.ConceptMapRequest(document_id="doc-1"), request=None
        )

    response = asyncio.run(run())
    assert response["stats"]["document_nodes"] == 1
    assert response["stats"]["ai_nodes"] == 1
    stored_nodes = env.concept_maps.rows[0]["map_data"]["sections"][0]["nodes"]
    assert stored_nodes[0]["source"] == "document"
    assert stored_nodes[1]["source"] == "ai"
    assert stored_nodes[1]["evidence"] == ""


def test_regeneration_verifies_against_the_linked_document_only(env, monkeypatch):
    stored = _seed_map(env)
    first_key = stored["map_data"]["sections"][0]["key"]
    monkeypatch.setattr(
        backend_server,
        "llm_generate_json",
        AsyncMock(return_value={
            "title": "Methods",
            "nodes": [
                {"id": "n1", "label": "Form", "source": "document", "evidence": "Factorise to find the roots."},
                {"id": "n2", "label": "Plants", "source": "document", "evidence": "Photosynthesis converts light energy into glucose"},
            ],
            "edges": [],
        }),
    )

    async def run():
        return await backend_server.regenerate_concept_map_section("map-1", first_key, request=None)

    response = asyncio.run(run())
    nodes = response["section"]["nodes"]
    assert nodes[0]["source"] == "document"
    assert nodes[1]["source"] == "ai"
    assert nodes[1]["evidence"] == ""


def test_regeneration_rejects_another_users_document_and_deleted_document(env, monkeypatch):
    stored = _seed_map(env)
    first_key = stored["map_data"]["sections"][0]["key"]
    monkeypatch.setattr(
        backend_server,
        "llm_generate_json",
        AsyncMock(return_value={
            "title": "Methods",
            "nodes": [{"id": "n", "label": "New", "source": "ai"}],
            "edges": [],
        }),
    )

    env.documents.rows[0]["user_id"] = OTHER["id"]
    with pytest.raises(backend_server.HTTPException) as other_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-1", first_key, request=None))
    assert other_info.value.status_code == 404

    env.documents.rows[0]["user_id"] = USER["id"]
    env.documents.rows[0]["is_deleted"] = True
    with pytest.raises(backend_server.HTTPException) as deleted_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-1", first_key, request=None))
    assert deleted_info.value.status_code == 404
    assert env.concept_maps.rows[0]["version"] == 1


def test_regeneration_handles_empty_source_and_missing_document_id(env, monkeypatch):
    stored = _seed_map(env)
    first_key = stored["map_data"]["sections"][0]["key"]
    monkeypatch.setattr(
        backend_server,
        "llm_generate_json",
        AsyncMock(return_value={"title": "Methods", "nodes": [{"id": "n", "label": "New", "source": "ai"}], "edges": []}),
    )

    env.documents.rows[0]["extracted_text"] = ""
    with pytest.raises(backend_server.HTTPException) as empty_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-1", first_key, request=None))
    assert empty_info.value.status_code == 400

    env.documents.rows[0]["extracted_text"] = DOCUMENT_TEXT
    env.concept_maps.rows[0]["document_id"] = None
    with pytest.raises(backend_server.HTTPException) as no_doc_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-1", first_key, request=None))
    assert no_doc_info.value.status_code == 400
    assert env.concept_maps.rows[0]["version"] == 1


# ---------------------------------------------------------------------------
# Concurrent regeneration and section stability
# ---------------------------------------------------------------------------
def _three_section_payload():
    return {
        "title": "Quadratics",
        "sections": [
            {
                "title": "Methods",
                "nodes": [
                    {"id": "q", "label": "Quadratic equations", "source": "document", "evidence": "ax^2 + bx + c = 0"},
                    {"id": "f", "label": "Factorisation", "source": "document", "evidence": "Factorise to find the roots."},
                ],
                "edges": [{"from": "q", "to": "f", "relation": "can be solved by"}],
            },
            {"title": "Roots", "nodes": [{"id": "r", "label": "Roots", "source": "document", "evidence": "Roots."}], "edges": []},
            {"title": "Form", "nodes": [{"id": "s", "label": "Standard form", "source": "document", "evidence": "The standard form is ax^2 + bx + c = 0."}], "edges": []},
        ],
    }


def _seed_three_section_map(env, map_id="map-3"):
    normalized = concept_maps.normalize_concept_map(_three_section_payload(), source_text=DOCUMENT_TEXT)
    env.concept_maps.rows.append({
        "id": map_id,
        "user_id": USER["id"],
        "document_id": "doc-1",
        "title": normalized["title"],
        "topic": None,
        "version": 1,
        "status": "ready",
        "map_data": {**normalized, "document_title": "maths-notes.pdf"},
        "created_at": "2029-12-01T10:00:00Z",
        "updated_at": "2029-12-01T10:00:00Z",
    })
    return env.concept_maps.rows[-1]


def _regenerated_payload(label="Completing the square", quote="Factorise to find the roots."):
    return {
        "title": "New section",
        "nodes": [
            {"id": "new-q", "label": label, "source": "document", "evidence": quote},
            {"id": "new-f", "label": "Factorisation", "source": "document", "evidence": "Factorise to find the roots."},
        ],
        "edges": [{"from": "new-q", "to": "new-f", "relation": "requires"}],
    }


def test_regeneration_preserves_node_ids_for_unchanged_labels():
    original = concept_maps.normalize_concept_map(_three_section_payload(), source_text=DOCUMENT_TEXT)
    section_key = original["sections"][0]["key"]
    payload = {
        "title": "Methods",
        "nodes": [
            {"id": "brand-new-q", "label": "Quadratic equations", "source": "document", "evidence": "ax^2 + bx + c = 0"},
            {"id": "brand-new-f", "label": "Factorisation", "source": "document", "evidence": "Factorise to find the roots."},
        ],
        "edges": [{"from": "brand-new-q", "to": "brand-new-f", "relation": "can be solved by"}],
    }
    updated = concept_maps.replace_section(original, section_key, payload, source_text=DOCUMENT_TEXT)
    section = updated["sections"][0]
    assert [node["id"] for node in section["nodes"]] == ["q", "f"]
    assert section["edges"][0]["from"] == "q"
    assert section["edges"][0]["to"] == "f"
    assert updated["sections"][1] == original["sections"][1]
    assert updated["sections"][2] == original["sections"][2]


def test_simultaneous_regeneration_of_the_same_section_returns_one_conflict(env, monkeypatch):
    _seed_three_section_map(env)

    async def slow_model(*args, **kwargs):
        await asyncio.sleep(0.01)
        return _regenerated_payload()

    monkeypatch.setattr(backend_server, "llm_generate_json", slow_model)

    async def run():
        return await asyncio.gather(
            backend_server.regenerate_concept_map_section("map-3", "methods", request=None),
            backend_server.regenerate_concept_map_section("map-3", "methods", request=None),
            return_exceptions=True,
        )

    results = asyncio.run(run())
    successes = [item for item in results if isinstance(item, dict)]
    conflicts = [item for item in results if isinstance(item, backend_server.HTTPException)]
    assert len(successes) == 1
    assert len(conflicts) == 1
    assert conflicts[0].status_code == 409
    assert env.concept_maps.rows[0]["version"] == 2
    assert len(env.concept_maps.rows) == 1


def test_simultaneous_regeneration_of_different_sections_conflicts_without_losing_other_sections(env, monkeypatch):
    stored = _seed_three_section_map(env)
    original_sections = [dict(section) for section in stored["map_data"]["sections"]]

    async def slow_model(*args, **kwargs):
        await asyncio.sleep(0.01)
        return _regenerated_payload()

    monkeypatch.setattr(backend_server, "llm_generate_json", slow_model)

    async def run():
        return await asyncio.gather(
            backend_server.regenerate_concept_map_section("map-3", "methods", request=None),
            backend_server.regenerate_concept_map_section("map-3", "roots", request=None),
            return_exceptions=True,
        )

    results = asyncio.run(run())
    successes = [item for item in results if isinstance(item, dict)]
    conflicts = [item for item in results if isinstance(item, backend_server.HTTPException)]
    assert len(successes) == 1
    assert len(conflicts) == 1
    assert conflicts[0].status_code == 409
    assert env.concept_maps.rows[0]["version"] == 2

    winner = successes[0]
    winner_key = winner["section"]["key"]
    stored_sections = env.concept_maps.rows[0]["map_data"]["sections"]
    for position, section in enumerate(stored_sections):
        if section["key"] == winner_key:
            continue
        assert section == original_sections[position]


def test_stale_version_attempt_is_a_conflict_and_does_not_overwrite(env, monkeypatch):
    stored = _seed_three_section_map(env)
    original_map = stored["map_data"]

    async def model_that_sees_a_newer_version(*args, **kwargs):
        # Simulate another request committing while this one waits for the model.
        env.concept_maps.rows[0]["version"] = 2
        return _regenerated_payload()

    monkeypatch.setattr(backend_server, "llm_generate_json", model_that_sees_a_newer_version)

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-3", "methods", request=None))

    assert exc_info.value.status_code == 409
    assert env.concept_maps.rows[0]["version"] == 2
    assert env.concept_maps.rows[0]["map_data"] == original_map


def test_database_failure_keeps_the_previous_version(env, monkeypatch):
    stored = _seed_three_section_map(env)
    original_map = stored["map_data"]
    monkeypatch.setattr(backend_server, "llm_generate_json", AsyncMock(return_value=_regenerated_payload()))

    async def failing_update(*args, **kwargs):
        raise RuntimeError("connection lost during update")

    monkeypatch.setattr(env.concept_maps, "update_one", failing_update)

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-3", "methods", request=None))

    assert exc_info.value.status_code == 503
    assert env.concept_maps.rows[0]["version"] == 1
    assert env.concept_maps.rows[0]["map_data"] == original_map


def test_sequential_regenerations_advance_version_and_keep_every_other_section(env, monkeypatch):
    stored = _seed_three_section_map(env)
    original_sections = [dict(section) for section in stored["map_data"]["sections"]]
    monkeypatch.setattr(
        backend_server,
        "llm_generate_json",
        AsyncMock(return_value=_regenerated_payload(label="Completing the square")),
    )

    first = asyncio.run(backend_server.regenerate_concept_map_section("map-3", "methods", request=None))
    assert first["map"]["version"] == 2
    second_payload = _regenerated_payload(label="Roots and factors")
    monkeypatch.setattr(backend_server, "llm_generate_json", AsyncMock(return_value=second_payload))
    second = asyncio.run(backend_server.regenerate_concept_map_section("map-3", "roots", request=None))
    assert second["map"]["version"] == 3

    final_sections = env.concept_maps.rows[0]["map_data"]["sections"]
    assert final_sections[0] == first["section"]
    assert final_sections[1] == second["section"]
    assert final_sections[2] == original_sections[2]
    assert env.concept_maps.rows[0]["version"] == 3


def test_regeneration_cannot_modify_another_users_map(env, monkeypatch):
    _seed_map(env, user_id=OTHER["id"])
    monkeypatch.setattr(backend_server, "llm_generate_json", AsyncMock(return_value=_regenerated_payload()))

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-1", "methods", request=None))
    assert exc_info.value.status_code == 404
    assert env.concept_maps.rows[0]["version"] == 1


# ---------------------------------------------------------------------------
# Source-document status and unverified old quotations
# ---------------------------------------------------------------------------
def test_linked_map_keeps_verified_document_evidence(env):
    _seed_map(env)

    response = asyncio.run(backend_server.get_concept_map("map-1", request=None))

    assert response["document_status"] == "linked"
    assert response["evidence_verified"] is True
    assert response["stats"]["document_nodes"] == 2
    assert response["stats"]["unverified_quotes"] == 0
    node = response["map_data"]["sections"][0]["nodes"][0]
    assert node["source"] == "document"
    assert node["evidence"] == "ax^2 + bx + c = 0"
    assert node["evidence_verified"] is True


def test_soft_deleted_document_marks_map_unverified_without_deleting_evidence(env):
    stored = _seed_map(env)
    env.documents.rows[0]["is_deleted"] = True
    original_map_data = dict(stored["map_data"])

    response = asyncio.run(backend_server.get_concept_map("map-1", request=None))

    assert response["document_status"] == "deleted"
    assert response["evidence_verified"] is False
    assert response["stats"]["document_nodes"] == 0
    assert response["stats"]["unverified_quotes"] == 2
    node = response["map_data"]["sections"][0]["nodes"][0]
    assert node["source"] == "document"
    assert node["evidence"] == "ax^2 + bx + c = 0"
    assert node["evidence_verified"] is False
    # The response copy is annotated; the stored map is not rewritten or trimmed.
    assert "evidence_verified" not in stored["map_data"]["sections"][0]["nodes"][0]
    assert stored["map_data"] == original_map_data


def test_detached_map_is_marked_unverified(env):
    _seed_map(env)
    env.concept_maps.rows[0]["document_id"] = None

    response = asyncio.run(backend_server.get_concept_map("map-1", request=None))

    assert response["document_status"] == "detached"
    assert response["evidence_verified"] is False
    assert response["map_data"]["sections"][0]["nodes"][0]["evidence_verified"] is False
    assert response["map_data"]["sections"][0]["nodes"][1]["evidence"] == "(x - 2)(x - 3) = 0"


def test_missing_document_is_marked_unverified(env):
    _seed_map(env)
    env.documents.rows.clear()

    response = asyncio.run(backend_server.get_concept_map("map-1", request=None))

    assert response["document_status"] == "missing"
    assert response["evidence_verified"] is False
    assert response["stats"]["document_nodes"] == 0
    assert response["stats"]["unverified_quotes"] == 2


def test_restored_document_returns_to_linked_and_verified(env):
    _seed_map(env)
    env.documents.rows[0]["is_deleted"] = True
    deleted = asyncio.run(backend_server.get_concept_map("map-1", request=None))
    assert deleted["document_status"] == "deleted"

    env.documents.rows[0]["is_deleted"] = False
    restored = asyncio.run(backend_server.get_concept_map("map-1", request=None))

    assert restored["document_status"] == "linked"
    assert restored["evidence_verified"] is True
    assert restored["stats"]["document_nodes"] == 2
    assert restored["map_data"]["sections"][0]["nodes"][0]["evidence_verified"] is True


def test_another_users_document_does_not_make_a_map_linked(env):
    _seed_map(env)
    env.documents.rows[0]["user_id"] = OTHER["id"]

    response = asyncio.run(backend_server.get_concept_map("map-1", request=None))

    assert response["document_status"] == "missing"
    assert response["evidence_verified"] is False


def test_list_returns_document_status_and_never_claims_deleted_evidence(env):
    _seed_map(env)
    env.documents.rows[0]["is_deleted"] = True

    response = asyncio.run(backend_server.list_concept_maps(request=None))

    item = response["concept_maps"][0]
    assert item["document_status"] == "deleted"
    assert item["evidence_verified"] is False
    assert item["stats"]["document_nodes"] == 0
    assert item["stats"]["unverified_quotes"] == 2
    assert "map_data" not in item


def test_generation_returns_linked_and_verified_map(env, monkeypatch):
    monkeypatch.setattr(backend_server, "llm_generate_json", AsyncMock(return_value=_map_payload()))

    response = asyncio.run(backend_server.generate_concept_map(
        backend_server.ConceptMapRequest(document_id="doc-1"), request=None
    ))

    assert response["document_status"] == "linked"
    assert response["evidence_verified"] is True
    assert response["map_data"]["sections"][0]["nodes"][0]["evidence_verified"] is True


def test_regeneration_is_blocked_when_source_document_is_deleted_or_missing(env, monkeypatch):
    stored = _seed_map(env)
    first_key = stored["map_data"]["sections"][0]["key"]
    monkeypatch.setattr(
        backend_server,
        "llm_generate_json",
        AsyncMock(return_value={"title": "Methods", "nodes": [{"id": "n", "label": "New", "source": "ai"}], "edges": []}),
    )

    env.documents.rows[0]["is_deleted"] = True
    with pytest.raises(backend_server.HTTPException) as deleted_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-1", first_key, request=None))
    assert deleted_info.value.status_code == 404
    assert "deleted" in deleted_info.value.detail.lower()

    env.documents.rows[0]["is_deleted"] = False
    env.documents.rows.clear()
    with pytest.raises(backend_server.HTTPException) as missing_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-1", first_key, request=None))
    assert missing_info.value.status_code == 404

    env.concept_maps.rows[0]["document_id"] = None
    with pytest.raises(backend_server.HTTPException) as detached_info:
        asyncio.run(backend_server.regenerate_concept_map_section("map-1", first_key, request=None))
    assert detached_info.value.status_code == 400
    assert env.concept_maps.rows[0]["version"] == 1
