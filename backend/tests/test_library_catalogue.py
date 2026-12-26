import asyncio
import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_library_catalogue", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

EXPECTED_SUBJECT_TOPIC_COUNTS = {
    "english-language-0500": 5,
    "biology-0610": 7,
    "chemistry-0620": 7,
    "physics-0625": 7,
    "history-0470": 5,
    "geography-0460": 5,
    "economics-0455": 6,
    "computer-science-0478": 7,
}
EXPECTED_RESOURCE_TYPES = {
    "summary",
    "notes",
    "formulae",
    "worked_examples",
    "exam_tips",
    "common_mistakes",
    "flashcards",
    "practice_questions",
}
MATHS_SUBJECT_SLUG = "international-mathematics-0607-extended"
MATHS_TOPIC_SLUG = "quadratic-equations"


class RowsFakeDb:
    def __init__(self, extra_rows=None):
        self.rows = {
            "library_qualifications": [],
            "library_subjects": [],
            "library_topics": [],
            "library_resources": [],
        }
        if extra_rows:
            self.rows.update(extra_rows)


def _assert_topic_content(topic):
    assert isinstance(topic.get("summary"), str) and len(topic["summary"]) >= 20
    notes = topic.get("notes")
    assert isinstance(notes, list) and len(notes) >= 2
    for note in notes:
        assert note.get("heading")
        assert isinstance(note.get("content"), list) and len(note["content"]) >= 2
        assert all(isinstance(line, str) and line.strip() for line in note["content"])

    assert isinstance(topic.get("formulae"), list) and len(topic["formulae"]) >= 4

    examples = topic.get("worked_examples")
    assert isinstance(examples, list) and len(examples) >= 2
    for example in examples:
        assert example.get("question")
        assert isinstance(example.get("steps"), list) and len(example["steps"]) >= 2
        assert example.get("answer")

    assert isinstance(topic.get("exam_tips"), list) and len(topic["exam_tips"]) >= 3
    assert isinstance(topic.get("common_mistakes"), list) and len(topic["common_mistakes"]) >= 3

    flashcards = topic.get("flashcards")
    assert isinstance(flashcards, list) and len(flashcards) >= 4
    for card in flashcards:
        assert card.get("front") and card.get("back")

    questions = topic.get("practice_questions")
    assert isinstance(questions, list) and len(questions) >= 3
    for question in questions:
        assert question.get("question")
        assert isinstance(question.get("options"), list) and len(question["options"]) == 4
        assert question.get("correct_answer") in {"A", "B", "C", "D"}
        assert question.get("answer")
        assert question.get("explanation")


def _make_preservation_fake_db():
    seed = backend_server.convert_default_library_catalog_to_seed()
    maths_topic_seed = seed["qualifications"][0]["subjects"][0]["topics"][0]
    maths_resource = next(resource for resource in maths_topic_seed["resources"] if resource["resource_type"] == "notes")
    custom_payload = {"notes": [{"heading": "Custom Maths note", "content": ["Preserve this custom content."]}]}
    fake = RowsFakeDb(
        {
            "library_qualifications": [
                {"slug": "cambridge-igcse", "name": "Edited Qualification Name", "status": "published"}
            ],
            "library_subjects": [
                {
                    "slug": MATHS_SUBJECT_SLUG,
                    "qualification_slug": "cambridge-igcse",
                    "name": "Edited Maths Name",
                    "status": "published",
                }
            ],
            "library_topics": [
                {
                    "slug": MATHS_TOPIC_SLUG,
                    "subject_slug": MATHS_SUBJECT_SLUG,
                    "title": "Edited Quadratics Title",
                    "status": "published",
                }
            ],
            "library_resources": [
                {
                    "slug": maths_resource["slug"],
                    "topic_slug": MATHS_TOPIC_SLUG,
                    "resource_type": "notes",
                    "title": "Edited Maths Notes",
                    "status": "published",
                    "payload": custom_payload,
                }
            ],
            "users": [{"id": "user-1", "email": "student@example.com", "role": "user"}],
            "documents": [{"id": "doc-1", "user_id": "user-1", "title": "My document"}],
            "flashcards": [{"id": "card-1", "user_id": "user-1", "front": "Question"}],
        }
    )
    return fake, maths_resource["slug"], custom_payload


def test_default_catalog_preserves_maths_and_adds_all_igcse_subjects():
    qualifications = backend_server.DEFAULT_LIBRARY_CATALOG["qualifications"]
    assert len(qualifications) == 1
    subjects = qualifications[0]["subjects"]
    assert len(subjects) == 9

    maths = subjects[0]
    assert maths["slug"] == MATHS_SUBJECT_SLUG
    assert len(maths["topics"]) == 1
    maths_topic = maths["topics"][0]
    assert maths_topic["slug"] == MATHS_TOPIC_SLUG
    assert maths_topic["summary"].startswith("Solve quadratic equations")
    assert maths_topic["syllabus_note"]
    assert any("Discriminant" in item for item in maths_topic["formulae"])
    assert len(maths_topic["worked_examples"]) >= 3
    assert maths_topic["practice_questions"][0]["correct_answer"] == "C"
    assert "Factorise or use the formula" in maths_topic["resources"][0]["content"]

    new_subjects = subjects[1:]
    assert [subject["slug"] for subject in new_subjects] == list(EXPECTED_SUBJECT_TOPIC_COUNTS)
    all_topic_slugs = {MATHS_TOPIC_SLUG}
    total_new_topics = 0
    for subject in new_subjects:
        assert subject["status"] == "published"
        assert subject["code"]
        assert subject["description"]
        expected_count = EXPECTED_SUBJECT_TOPIC_COUNTS[subject["slug"]]
        assert len(subject["topics"]) == expected_count
        for topic in subject["topics"]:
            total_new_topics += 1
            assert topic["status"] == "published"
            assert topic["title"]
            assert topic["syllabus_note"]
            assert topic["slug"] not in all_topic_slugs
            all_topic_slugs.add(topic["slug"])
            _assert_topic_content(topic)
    assert total_new_topics == 49


def test_default_catalog_seed_has_all_resource_types_for_every_topic():
    seed = backend_server.convert_default_library_catalog_to_seed()
    qualification = seed["qualifications"][0]
    assert len(qualification["subjects"]) == 9
    topic_count = 0
    for subject in qualification["subjects"]:
        for topic in subject["topics"]:
            topic_count += 1
            resource_types = [resource["resource_type"] for resource in topic["resources"]]
            assert set(resource_types) == EXPECTED_RESOURCE_TYPES
            assert len(resource_types) == len(set(resource_types)) == 8
            for resource in topic["resources"]:
                assert resource["slug"]
                assert resource["title"]
                assert isinstance(resource["payload"], dict) and resource["payload"]
                assert resource["status"] == "published"
    assert topic_count == 50

    biology = next(subject for subject in qualification["subjects"] if subject["slug"] == "biology-0610")
    cell_topic = next(topic for topic in biology["topics"] if topic["slug"] == "cell-structure-organisation")
    summary_resource = next(resource for resource in cell_topic["resources"] if resource["resource_type"] == "summary")
    assert isinstance(summary_resource["payload"]["content"], str)
    assert len(summary_resource["payload"]["content"]) >= 20
    assert summary_resource["payload"]["syllabus_note"]

    flashcards_resource = next(
        resource for resource in cell_topic["resources"] if resource["resource_type"] == "flashcards"
    )
    assert len(flashcards_resource["payload"]["flashcards"]) >= 4


def test_default_catalog_import_is_additive_and_preserves_existing_rows():
    fake_db, existing_maths_resource_slug, custom_payload = _make_preservation_fake_db()
    original_users = [dict(row) for row in fake_db.rows["users"]]
    original_documents = [dict(row) for row in fake_db.rows["documents"]]
    original_flashcards = [dict(row) for row in fake_db.rows["flashcards"]]

    report = backend_server.import_default_library_catalog(db=fake_db)
    assert report["status"] == "ok"
    assert not any(report["failed"].values())
    assert report["created"] == {
        "library_qualifications": 0,
        "library_subjects": 8,
        "library_topics": 49,
        "library_resources": 399,
    }
    assert report["skipped"] == {
        "library_qualifications": 1,
        "library_subjects": 1,
        "library_topics": 1,
        "library_resources": 1,
    }

    assert fake_db.rows["library_qualifications"][0]["name"] == "Edited Qualification Name"
    maths_subjects = [
        row for row in fake_db.rows["library_subjects"] if row["slug"] == MATHS_SUBJECT_SLUG
    ]
    assert len(maths_subjects) == 1
    assert maths_subjects[0]["name"] == "Edited Maths Name"
    maths_topics = [row for row in fake_db.rows["library_topics"] if row["slug"] == MATHS_TOPIC_SLUG]
    assert len(maths_topics) == 1
    assert maths_topics[0]["title"] == "Edited Quadratics Title"
    maths_resources = [
        row for row in fake_db.rows["library_resources"] if row["slug"] == existing_maths_resource_slug
    ]
    assert len(maths_resources) == 1
    assert maths_resources[0]["payload"] == custom_payload
    assert maths_resources[0]["title"] == "Edited Maths Notes"

    assert fake_db.rows["users"] == original_users
    assert fake_db.rows["documents"] == original_documents
    assert fake_db.rows["flashcards"] == original_flashcards
    assert len(fake_db.rows["library_subjects"]) == 9
    assert len(fake_db.rows["library_topics"]) == 50
    assert len(fake_db.rows["library_resources"]) == 400

    counts_before = {table: len(rows) for table, rows in fake_db.rows.items()}
    second_report = backend_server.import_default_library_catalog(db=fake_db)
    assert second_report["status"] == "ok"
    assert second_report["created"] == {
        "library_qualifications": 0,
        "library_subjects": 0,
        "library_topics": 0,
        "library_resources": 0,
    }
    assert second_report["skipped"] == {
        "library_qualifications": 1,
        "library_subjects": 9,
        "library_topics": 50,
        "library_resources": 400,
    }
    assert {table: len(rows) for table, rows in fake_db.rows.items()} == counts_before
    assert fake_db.rows["library_qualifications"][0]["name"] == "Edited Qualification Name"
    assert fake_db.rows["library_resources"][0]["payload"] == custom_payload


def test_default_catalog_import_uses_batched_insert_many():
    class BatchFakeDb(RowsFakeDb):
        def __init__(self):
            super().__init__()
            self.batch_sizes = []
            self.single_insert_calls = 0

        def insert_many(self, items):
            self.batch_sizes.append(len(items))
            for item in items:
                self.rows[item["_table"]].append(item)
            return items

        def insert_one(self, item):
            self.single_insert_calls += 1
            self.rows[item["_table"]].append(item)
            return item

    fake_db = BatchFakeDb()
    report = backend_server.import_default_library_catalog(db=fake_db)
    assert report["status"] == "ok"
    assert report["created"] == {
        "library_qualifications": 1,
        "library_subjects": 9,
        "library_topics": 50,
        "library_resources": 400,
    }
    assert fake_db.single_insert_calls == 0
    assert sum(fake_db.batch_sizes) == 460
    assert all(0 < size <= 100 for size in fake_db.batch_sizes)
    assert fake_db.batch_sizes == [1, 9, 50, 100, 100, 100, 100]


def test_published_catalog_and_endpoints_open_new_subjects_topics_and_content(monkeypatch):
    fake_db = RowsFakeDb()
    report = backend_server.import_default_library_catalog(db=fake_db)
    assert report["status"] == "ok"

    monkeypatch.setattr(backend_server, "HAS_REAL_SUPABASE", True)
    monkeypatch.setattr(backend_server, "ALLOW_LOCAL_LIBRARY_FALLBACK", False)
    backend_server.MEMORY_STORE.clear()

    catalog = backend_server.get_published_library_catalog(db=fake_db)
    assert len(catalog["qualifications"]) == 1
    qualification = catalog["qualifications"][0]
    assert qualification["slug"] == "cambridge-igcse"
    assert len(qualification["subjects"]) == 9

    subject_slugs = {subject["slug"] for subject in qualification["subjects"]}
    assert subject_slugs == {MATHS_SUBJECT_SLUG, *EXPECTED_SUBJECT_TOPIC_COUNTS.keys()}
    all_topic_slugs = [topic["slug"] for subject in qualification["subjects"] for topic in subject["topics"]]
    assert len(all_topic_slugs) == 50
    assert len(set(all_topic_slugs)) == 50

    biology = next(subject for subject in qualification["subjects"] if subject["slug"] == "biology-0610")
    assert len(biology["topics"]) == 7
    cell_topic = next(topic for topic in biology["topics"] if topic["slug"] == "cell-structure-organisation")
    _assert_topic_content(cell_topic)
    assert {resource["resource_type"] for resource in cell_topic["resources"]} == EXPECTED_RESOURCE_TYPES

    monkeypatch.setattr(
        backend_server,
        "get_current_user",
        AsyncMock(return_value={"id": "student-1", "role": "user"}),
    )
    monkeypatch.setattr(backend_server, "_get_published_library_catalog", lambda: catalog)

    async def read_library_pages():
        qualifications = await backend_server.list_library_qualifications(request=None)
        subject = await backend_server.get_library_subject("cambridge-igcse", "biology-0610", request=None)
        topic = await backend_server.get_library_topic(
            "cambridge-igcse", "biology-0610", "cell-structure-organisation", request=None
        )
        maths_topic = await backend_server.get_library_topic(
            "cambridge-igcse", MATHS_SUBJECT_SLUG, MATHS_TOPIC_SLUG, request=None
        )
        return qualifications, subject, topic, maths_topic

    qualifications, subject, topic, maths_topic = asyncio.run(read_library_pages())
    assert len(qualifications[0]["subjects"]) == 9
    assert subject["slug"] == "biology-0610"
    assert len(subject["topics"]) == 7
    assert topic["qualification"]["slug"] == "cambridge-igcse"
    assert topic["subject"]["slug"] == "biology-0610"
    assert topic["topic"]["slug"] == "cell-structure-organisation"
    _assert_topic_content(topic["topic"])
    assert len(topic["topic"]["flashcards"]) >= 4
    assert len(topic["topic"]["practice_questions"]) >= 3
    assert maths_topic["topic"]["summary"].startswith("Factorise or use the formula")
    assert len(maths_topic["topic"]["notes"]) >= 2

    async def read_missing_topic():
        await backend_server.get_library_topic("cambridge-igcse", "biology-0610", "missing-topic", request=None)

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(read_missing_topic())
    assert exc_info.value.status_code == 404


def test_startup_sync_adds_missing_rows_safely(monkeypatch):
    monkeypatch.setattr(backend_server, "HAS_REAL_SUPABASE", False)
    skipped = asyncio.run(backend_server.sync_default_library_catalog_at_startup())
    assert skipped["status"] == "skipped"

    fake_db, existing_maths_resource_slug, custom_payload = _make_preservation_fake_db()
    monkeypatch.setattr(backend_server, "HAS_REAL_SUPABASE", True)
    monkeypatch.setattr(backend_server, "db", fake_db)
    report = asyncio.run(backend_server.sync_default_library_catalog_at_startup())
    assert report["status"] == "ok"
    assert report["created"]["library_subjects"] == 8
    assert report["created"]["library_topics"] == 49
    assert report["created"]["library_resources"] == 399
    assert any(row["slug"] == "biology-0610" for row in fake_db.rows["library_subjects"])
    assert fake_db.rows["library_qualifications"][0]["name"] == "Edited Qualification Name"
    maths_resource = next(
        row for row in fake_db.rows["library_resources"] if row["slug"] == existing_maths_resource_slug
    )
    assert maths_resource["payload"] == custom_payload

    def fail_import(*args, **kwargs):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(backend_server, "import_default_library_catalog", fail_import)
    failed = asyncio.run(backend_server.sync_default_library_catalog_at_startup())
    assert failed["status"] == "error"
