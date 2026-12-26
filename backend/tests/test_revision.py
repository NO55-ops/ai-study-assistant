"""Personalised revision system tests.

Covers the pure helpers (document matching, passage extraction, difficulty
adaptation, grounded fallback briefs, progress series) and the revision
endpoints driven through an in-memory stand-in for Supabase with a stubbed
model, so no network or database is required.
"""
import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)


# ---------------------------------------------------------------------------
# In-memory Supabase stand-ins
# ---------------------------------------------------------------------------
def _matches(row, query):
    return all(row.get(field) == value for field, value in (query or {}).items())


class _FakeCursor:
    def __init__(self, rows):
        self.rows = list(rows)

    def sort(self, spec):
        for field, direction in reversed(list(spec)):
            self.rows.sort(key=lambda row: row.get(field) or "", reverse=direction < 0)
        return self

    def limit(self, value):
        self.rows = self.rows[:value]
        return self

    async def to_list(self, _value=None, *args, **kwargs):
        return list(self.rows)


class _FakeCollection:
    def __init__(self, name):
        self.name = name
        self.rows = []
        self.fail_inserts = False

    def find(self, query=None, projection=None):
        return _FakeCursor([row for row in self.rows if _matches(row, query)])

    async def find_one(self, query=None, projection=None, sort=None):
        rows = [row for row in self.rows if _matches(row, query)]
        return dict(rows[0]) if rows else None

    async def insert_one(self, document):
        if self.fail_inserts:
            raise RuntimeError("relation does not exist")
        if self.name == "revision_sessions" and document.get("status") == "active":
            key = (
                document.get("user_id"),
                str(document.get("document_id") or ""),
                document.get("topic_key") or str(document.get("topic") or "").strip().lower(),
            )
            for row in self.rows:
                if row.get("status") != "active":
                    continue
                existing_key = (
                    row.get("user_id"),
                    str(row.get("document_id") or ""),
                    row.get("topic_key") or str(row.get("topic") or "").strip().lower(),
                )
                if existing_key == key:
                    raise RuntimeError(
                        'duplicate key value violates unique constraint "revision_sessions_active_unique_idx"'
                    )
        stored = dict(document)
        self.rows.append(stored)
        return dict(stored)

    async def count_documents(self, query=None):
        return len([row for row in self.rows if _matches(row, query)])

    async def update_one(self, query, update):
        payload = update.get("$set", update) if isinstance(update, dict) else update
        updated = 0
        for row in self.rows:
            if _matches(row, query):
                row.update(payload)
                updated += 1
        return SimpleNamespace(matched_count=updated, modified_count=updated)

    async def delete_one(self, query):
        before = len(self.rows)
        self.rows = [row for row in self.rows if not _matches(row, query)]
        return SimpleNamespace(deleted_count=before - len(self.rows))


class _FakeDb:
    def __init__(self):
        for name in (
            "users", "documents", "quizzes", "summary", "summaries", "flashcard_sets",
            "study_sessions", "streaks", "notes", "quiz_results",
            "revision_sessions", "revision_recommendations",
        ):
            setattr(self, name, _FakeCollection(name))

    def ensure_user(self, user):
        if not any(row.get("id") == user.get("id") for row in self.users.rows):
            self.users.rows.append(dict(user))


ALGEBRA_DOCUMENT = {
    "id": "doc-1",
    "user_id": "u-1",
    "original_filename": "Algebra Notes.pdf",
    "content_type": "application/pdf",
    "is_deleted": False,
    "created_at": "2026-10-01T09:00:00+00:00",
    "extracted_text": (
        "Linear Equations\n"
        "An algebra linear equation is an equation whose variables have power one.\n"
        "In algebra, to solve 2x = 10 you divide both sides by 2, giving x = 5.\n\n"
        "Rearranging Formulas\n"
        "Algebra lets you rearrange a formula to isolate any variable.\n\n"
        "Photosynthesis\n"
        "Plants use light energy to make glucose from carbon dioxide and water."
    ),
}

BIOLOGY_DOCUMENT = {
    "id": "doc-2",
    "user_id": "u-1",
    "original_filename": "Biology Notes.pdf",
    "content_type": "application/pdf",
    "is_deleted": False,
    "created_at": "2026-10-02T09:00:00+00:00",
    "extracted_text": (
        "Photosynthesis\n"
        "Photosynthesis converts light energy into chemical energy stored as glucose.\n"
        "Chlorophyll in the chloroplast absorbs the light.\n\n"
        "Respiration\n"
        "Respiration releases energy from glucose."
    ),
}

QUIZ_DATA = {
    "questions": [
        {
            "type": "multiple_choice",
            "topic": "Algebra",
            "question": "Which value solves 2x = 10?",
            "options": ["5", "10", "2", "20"],
            "correct_answer": "A",
            "explanation": "Divide both sides by 2.",
        },
        {
            "type": "true_false",
            "topic": "Algebra",
            "question": "x = 5 satisfies 2x = 10.",
            "correct_answer": "true",
            "explanation": "2 x 5 = 10.",
        },
        {
            "type": "short_answer",
            "topic": "Biology",
            "question": "Name the process plants use to make glucose.",
            "answer": "photosynthesis",
            "explanation": "Plants convert light energy into glucose.",
        },
        {
            "type": "true_false",
            "topic": "Biology",
            "question": "Chlorophyll absorbs light during photosynthesis.",
            "correct_answer": "true",
            "explanation": "Chlorophyll in the chloroplast absorbs the light.",
        },
    ]
}

BRIEF_JSON = json.dumps({
    "explanation": "Linear equations have variables to the power of one. Divide both sides to isolate x.",
    "key_concepts": [{"term": "Linear equation", "definition": "An equation whose variables have power one."}],
    "key_points": ["Divide both sides by the same number to keep the equation balanced."],
})


def _fake_question(index: int):
    return json.dumps({
        "type": "multiple_choice",
        "topic": "Algebra",
        "question": f"Practice question {index}: which step isolates x in 2x = 10?",
        "options": ["Divide both sides by 2", "Add 2 to both sides", "Multiply by 10", "Subtract x"],
        "correct_answer": "A",
        "explanation": "Dividing both sides by 2 gives x = 5, as shown in the notes.",
    })


class _FakeModel:
    def __init__(self):
        self.calls = []
        self.question_count = 0
        self.fail = False
        self.fail_brief = False

    async def __call__(self, system, prompt, model=None):
        # Yield so concurrent session-start requests can interleave like real I/O.
        await asyncio.sleep(0)
        self.calls.append(prompt)
        if self.fail or (self.fail_brief and "key_concepts" in prompt):
            raise RuntimeError("model offline")
        if "key_concepts" in prompt:
            return BRIEF_JSON
        if "No generic advice" in prompt:
            return json.dumps({
                "recommendations": [
                    {"topic": "Algebra", "reason": "You answered 0 of 2 Algebra questions correctly.",
                     "focus": "Re-read the linear equations passage, then try two practice questions."},
                ]
            })
        self.question_count += 1
        return _fake_question(self.question_count)


class _RevisionEnv:
    def __init__(self, db, monkeypatch, model):
        self.db = db
        self._monkeypatch = monkeypatch
        self.model = model

    def login_as(self, user):
        self.db.ensure_user(user)
        self._monkeypatch.setattr(
            backend_server, "get_current_user", AsyncMock(return_value=dict(user))
        )

    def add_documents(self, *documents):
        self.db.documents.rows.extend(dict(doc) for doc in documents)

    def seed_attempt(self, answers, quiz_id="quiz-1", created_at="2026-10-20T09:00:00+00:00"):
        graded = backend_server.grade_quiz_submission(QUIZ_DATA, answers)
        graded.update({
            "id": f"result-{quiz_id}",
            "user_id": "u-1",
            "quiz_id": quiz_id,
            "difficulty": "medium",
            "created_at": created_at,
        })
        self.db.quiz_results.rows.append(graded)
        return graded

    def overview(self, plan_id=None):
        return asyncio.run(backend_server.get_revision_overview(None, plan_id=plan_id))

    def preview_plan(self, subject_slug="biology", subject_name="Biology", topics=None):
        payload = backend_server.RevisionPlanRequest(
            subject_slug=subject_slug, subject_name=subject_name, topics=topics or []
        )
        return asyncio.run(backend_server.preview_revision_plan(payload, None))

    def create_plan(self, subject_slug="biology", subject_name="Biology", topics=None):
        payload = backend_server.RevisionPlanRequest(
            subject_slug=subject_slug, subject_name=subject_name, topics=topics or []
        )
        return asyncio.run(backend_server.create_revision_plan(payload, None))

    def scrap_plan(self, plan_id):
        return asyncio.run(backend_server.scrap_revision_plan(plan_id, None))

    def start(self, topic="Algebra", document_id="doc-1", difficulty="medium"):
        payload = backend_server.RevisionSessionRequest(
            topic=topic, document_id=document_id, difficulty=difficulty
        )
        return asyncio.run(backend_server.start_revision_session(payload, None))

    def answer(self, session_id, answer):
        payload = backend_server.RevisionAnswerRequest(answer=answer)
        return asyncio.run(backend_server.answer_revision_question(session_id, payload, None))

    def complete(self, session_id):
        return asyncio.run(backend_server.complete_revision_session(session_id, None))


@pytest.fixture
def revision_env(monkeypatch):
    db = _FakeDb()
    monkeypatch.setattr(backend_server, "db", db)
    model = _FakeModel()
    monkeypatch.setattr(backend_server, "llm_generate", model)
    env = _RevisionEnv(db, monkeypatch, model)
    env.login_as({"id": "u-1", "timezone": "UTC", "daily_study_goal": 60})
    env.add_documents(ALGEBRA_DOCUMENT, BIOLOGY_DOCUMENT)
    env.seed_attempt({"0": "10", "1": "false", "2": "respiration", "3": "false"})
    return env


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------
def test_keywords_drop_stopwords_and_duplicates():
    keywords = backend_server.revision_keywords("The Cell Membrane and the cell membrane")
    assert keywords[:2] == ["cell", "membrane"]
    assert "the" not in keywords
    assert "and" not in keywords


def test_next_difficulty_climbs_after_a_hit_and_drops_after_a_miss():
    assert backend_server.revision_next_difficulty("easy", True) == "medium"
    assert backend_server.revision_next_difficulty("medium", True) == "hard"
    assert backend_server.revision_next_difficulty("hard", True) == "hard"
    assert backend_server.revision_next_difficulty("hard", False) == "medium"
    assert backend_server.revision_next_difficulty("easy", False) == "easy"
    assert backend_server.revision_next_difficulty("nonsense", False) == "easy"


def test_sections_find_the_matching_passage_and_heading():
    sections = backend_server.extract_revision_sections(
        ALGEBRA_DOCUMENT["extracted_text"], ["solve", "divide"]
    )
    assert sections
    assert "divide both sides" in sections[0]["excerpt"].lower()
    assert sections[0]["heading"] == "Linear Equations"


def test_sections_are_empty_when_the_topic_is_absent():
    assert backend_server.extract_revision_sections("Cooking notes only.", ["algebra"]) == []
    assert backend_server.extract_revision_sections("", ["algebra"]) == []


def test_document_matching_prefers_the_document_that_covers_the_topic():
    assert backend_server.revision_document_score("Algebra", [], ALGEBRA_DOCUMENT) > (
        backend_server.revision_document_score("Algebra", [], BIOLOGY_DOCUMENT)
    )
    assert backend_server.revision_document_score("Photosynthesis", [], BIOLOGY_DOCUMENT) > 0


def test_extractive_brief_stays_inside_the_student_material():
    brief = backend_server.build_extractive_revision_brief(
        "Algebra", ALGEBRA_DOCUMENT["extracted_text"], "Algebra Notes.pdf"
    )
    assert brief["source"] == "document"
    assert "divide both sides" in brief["explanation"].lower()
    # Passages are re-flowed, so compare on normalised whitespace rather than raw newlines.
    flat_source = " ".join(ALGEBRA_DOCUMENT["extracted_text"].split())
    assert all(point in flat_source for point in brief["key_points"])


def test_recommendations_are_built_from_real_answers_only():
    graded = backend_server.grade_quiz_submission(QUIZ_DATA, {"0": "10", "1": "false", "2": "respiration", "3": "false"})
    graded.update({"quiz_id": "quiz-1", "created_at": "2026-10-20T09:00:00+00:00"})

    recommendations = backend_server.build_revision_recommendations(
        graded["weak_topics"], [graded], [ALGEBRA_DOCUMENT, BIOLOGY_DOCUMENT]
    )

    assert [row["topic"] for row in recommendations] == ["Algebra", "Biology"]
    algebra = recommendations[0]
    assert algebra["priority"] == "high"
    assert "0 of 2" in algebra["reason"]
    assert algebra["document"]["id"] == "doc-1"
    assert "divide both sides" in algebra["sections"][0]["excerpt"].lower()
    assert "Which value solves 2x = 10?" in algebra["missed_questions"]
    assert "1 quiz attempt" in algebra["reason"]


def test_recommendations_need_measured_topics():
    assert backend_server.build_revision_recommendations([], [], [ALGEBRA_DOCUMENT]) == []


def test_recommendations_report_when_no_document_covers_the_topic():
    graded = backend_server.grade_quiz_submission(QUIZ_DATA, {"0": "10", "1": "false"})
    graded.update({"quiz_id": "quiz-1", "created_at": "2026-10-20T09:00:00+00:00"})

    recommendations = backend_server.build_revision_recommendations(
        graded["weak_topics"], [graded], [BIOLOGY_DOCUMENT]
    )

    algebra = [row for row in recommendations if row["topic"] == "Algebra"][0]
    assert algebra["document"] is None
    assert "None of your uploaded documents" in algebra["reason"]
    assert "build on the questions you got wrong" in algebra["reason"]
    assert algebra["sections"] == []


def test_progress_series_reports_daily_accuracy_and_study_minutes():
    result = backend_server.grade_quiz_submission(QUIZ_DATA, {"0": "A", "1": "true", "2": "photosynthesis", "3": "true"})
    result.update({"quiz_id": "quiz-1", "created_at": "2026-10-30T09:00:00+00:00"})
    sessions = [{
        "user_id": "u-1",
        "date_local": "2026-10-30",
        "started_at": "2026-10-30T09:00:00+00:00",
        "ended_at": "2026-10-30T09:25:00+00:00",
    }]

    progress = backend_server.build_revision_progress(
        [result], sessions, days=3, today=backend_server.datetime.fromisoformat("2026-10-31T12:00:00+00:00")
    )

    assert len(progress["series"]) == 3
    last_day = progress["series"][-2]
    assert last_day["date"] == "2026-10-30"
    assert last_day["accuracy_percent"] == 100
    assert last_day["questions"] == 4
    assert last_day["study_minutes"] == 25


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
def test_overview_exposes_real_weak_topics_and_plan(revision_env):
    overview = revision_env.overview()

    assert overview["has_data"] is True
    assert [row["topic"] for row in overview["weak_topics"]] == ["Algebra", "Biology"]
    assert overview["recommendations"][0]["topic"] == "Algebra"
    assert overview["recommendations"][0]["accuracy_percent"] == 0
    assert overview["quiz_performance"]["attempts"] == 1
    assert overview["documents_available"] == 2
    assert len(overview["progress"]["series"]) == 14
    assert overview["active_sessions"] == []


def test_overview_is_empty_for_a_new_user(revision_env):
    revision_env.login_as({"id": "u-2", "timezone": "UTC"})

    overview = revision_env.overview()

    assert overview["has_data"] is False
    assert overview["recommendations"] == []
    assert overview["weak_topics"] == []
    assert overview["progress"]["accuracy_trend"]["label"] == "not enough data"


def test_start_session_grounds_the_brief_and_hides_the_answer_key(revision_env):
    session = revision_env.start()

    assert session["status"] == "active"
    assert session["topic"] == "Algebra"
    assert session["document"] == {"id": "doc-1", "title": "Algebra Notes.pdf"}
    assert session["brief"]["source"] == "ai"
    assert session["brief"]["key_concepts"][0]["term"] == "Linear equation"
    assert session["current_question"]["difficulty"] == "medium"
    assert session["current_question"]["question"].startswith("Practice question")
    for secret in ("correct_answer", "answer", "explanation"):
        assert secret not in session["current_question"]
    assert session["asked"] == []

    stored = revision_env.db.revision_sessions.rows
    assert len(stored) == 1
    assert stored[0]["user_id"] == "u-1"
    assert stored[0]["current_question"]["correct_answer"] == "A"
    assert "Algebra Notes.pdf" in revision_env.model.calls[0]


def test_brief_falls_back_to_the_document_when_the_model_is_down(revision_env):
    revision_env.model.fail_brief = True

    session = revision_env.start()

    # The session still starts with grounded material instead of a fake explanation.
    assert session["brief"]["source"] == "document"
    assert "divide both sides" in session["brief"]["explanation"].lower()


def test_session_without_a_matching_document_uses_the_missed_questions(revision_env):
    revision_env.db.documents.rows = []

    session = revision_env.start(document_id=None)

    assert session["document"] is None
    assert session["current_question"]["question"].startswith("Practice question")
    assert session["brief"]["source"] == "document"
    # The prompt is grounded in the questions the student actually got wrong.
    question_prompt = revision_env.model.calls[-1]
    assert "Which value solves 2x = 10?" in question_prompt
    assert "Questions the student answered incorrectly" in question_prompt


def test_session_without_material_or_history_is_rejected(revision_env):
    revision_env.db.documents.rows = []
    revision_env.db.quiz_results.rows = []

    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.start(document_id=None)
    assert excinfo.value.status_code == 400
    assert "no readable source material" in excinfo.value.detail


def test_session_start_reports_a_model_outage(revision_env):
    revision_env.model.fail = True

    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.start()
    assert excinfo.value.status_code == 503
    assert revision_env.db.revision_sessions.rows == []


def test_correct_answer_raises_difficulty_and_returns_feedback(revision_env):
    session = revision_env.start()

    response = revision_env.answer(session["id"], "A")

    assert response["is_correct"] is True
    assert response["correct_answer"] == "Divide both sides by 2"
    assert "dividing both sides" in response["explanation"].lower()
    assert response["difficulty"] == "hard"
    assert response["last_adaptation"]["direction"] == "raised"
    assert response["completed"] is False
    assert response["next_question"]["difficulty"] == "hard"
    assert response["next_question"]["id"] != session["current_question"]["id"]
    assert response["session"]["score"] == {"answered": 1, "correct": 1}

    stored = revision_env.db.revision_sessions.rows[0]
    assert len(stored["asked"]) == 1
    assert stored["asked"][0]["is_correct"] is True


def test_wrong_answer_lowers_difficulty_and_explains_the_answer(revision_env):
    session = revision_env.start(difficulty="hard")

    response = revision_env.answer(session["id"], "B")

    assert response["is_correct"] is False
    assert response["difficulty"] == "medium"
    assert response["last_adaptation"]["direction"] == "lowered"
    assert response["correct_answer"] == "Divide both sides by 2"
    assert response["explanation"]


def test_session_completes_after_the_planned_questions(revision_env):
    session = revision_env.start()
    current = session

    responses = []
    for _ in range(backend_server.REVISION_SESSION_QUESTIONS):
        response = revision_env.answer(current["id"], "A")
        responses.append(response)
        current = response["session"]

    assert all(row["completed"] is False for row in responses[:-1])
    final = responses[-1]
    assert final["completed"] is True
    assert final["next_question"] is None
    assert final["session"]["status"] == "completed"
    assert final["session"]["accuracy_percent"] == 100
    assert final["session"]["completed_at"]

    stored = revision_env.db.revision_sessions.rows[0]
    assert stored["status"] == "completed"
    assert stored["score"] == {"answered": 5, "correct": 5}

    overview = revision_env.overview()
    assert len(overview["completed_sessions"]) == 1
    assert overview["active_sessions"] == []


def test_ending_early_when_the_model_cannot_ask_another_question(revision_env):
    session = revision_env.start()
    revision_env.model.fail = True

    response = revision_env.answer(session["id"], "A")

    assert response["completed"] is True
    assert response["ended_early"] is True
    assert response["session"]["status"] == "completed"
    assert response["session"]["score"] == {"answered": 1, "correct": 1}


def test_sessions_and_answers_are_scoped_to_the_signed_in_user(revision_env):
    session = revision_env.start()

    revision_env.login_as({"id": "u-2", "timezone": "UTC"})

    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.answer(session["id"], "A")
    assert excinfo.value.status_code == 404

    with pytest.raises(backend_server.HTTPException) as excinfo:
        asyncio.run(backend_server.get_revision_session(session["id"], None))
    assert excinfo.value.status_code == 404

    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.start(document_id="doc-1")
    assert excinfo.value.status_code == 404


def test_answering_validates_the_request(revision_env):
    session = revision_env.start()

    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.answer(session["id"], "   ")
    assert excinfo.value.status_code == 400

    revision_env.complete(session["id"])
    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.answer(session["id"], "A")
    assert excinfo.value.status_code == 409


def test_completing_a_session_keeps_its_score(revision_env):
    session = revision_env.start()
    revision_env.answer(session["id"], "A")

    completed = revision_env.complete(session["id"])

    assert completed["status"] == "completed"
    assert completed["score"] == {"answered": 1, "correct": 1}
    assert completed["current_question"] is None
    assert completed["completed_at"]


def test_session_creation_reports_a_missing_table(revision_env):
    revision_env.db.revision_sessions.fail_inserts = True

    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.start()
    assert excinfo.value.status_code == 503


def test_ai_study_plan_replaces_reasons_and_is_cached(revision_env):
    response = asyncio.run(backend_server.generate_revision_recommendations(None))

    assert response["generated_by_ai"] is True
    assert response["ai_error"] is None
    top = response["recommendations"][0]
    assert top["topic"] == "Algebra"
    assert top["reason"] == "You answered 0 of 2 Algebra questions correctly."
    assert top["focus"].startswith("Re-read the linear equations passage")
    # Statistics computed from real answers are never replaced by the model.
    assert top["accuracy_percent"] == 0
    assert top["questions_answered"] == 2

    assert len(revision_env.db.revision_recommendations.rows) == 1
    cached = asyncio.run(backend_server.get_revision_recommendations(None))
    assert cached["generated_by_ai"] is True
    assert cached["recommendations"][0]["reason"] == "You answered 0 of 2 Algebra questions correctly."


def test_ai_study_plan_degrades_to_statistics_when_the_model_fails(revision_env):
    revision_env.model.fail = True

    response = asyncio.run(backend_server.generate_revision_recommendations(None))

    assert response["generated_by_ai"] is False
    assert response["ai_error"]
    assert "0 of 2" in response["recommendations"][0]["reason"]
    assert revision_env.db.revision_recommendations.rows == []


def test_ai_plan_without_quiz_history_says_so(revision_env):
    revision_env.login_as({"id": "u-3", "timezone": "UTC"})

    response = asyncio.run(backend_server.generate_revision_recommendations(None))

    assert response["recommendations"] == []
    assert response["generated_by_ai"] is False
    assert "Finish a quiz" in response["message"]


def test_revision_routes_are_registered():
    paths = {route.path for route in backend_server.app.routes}
    assert "/api/revision/overview" in paths
    assert "/api/revision/recommendations" in paths
    assert "/api/revision/recommendations/generate" in paths
    assert "/api/revision/sessions" in paths
    assert "/api/revision/sessions/{session_id}" in paths
    assert "/api/revision/sessions/{session_id}/answer" in paths
    assert "/api/revision/sessions/{session_id}/complete" in paths
    assert "/api/revision/plans/preview" in paths
    assert "/api/revision/plans" in paths
    assert "/api/revision/plans/{plan_id}/scrap" in paths
    assert "/api/documents/{doc_id}/summaries" in paths


# ---------------------------------------------------------------------------
# Session reuse and duplicate prevention (refresh, back/forward, tabs)
# ---------------------------------------------------------------------------
def test_repeated_start_reuses_the_active_session_and_skips_the_model(revision_env):
    first = revision_env.start()
    calls_after_first = len(revision_env.model.calls)

    second = revision_env.start()

    assert second["id"] == first["id"]
    assert len(revision_env.db.revision_sessions.rows) == 1
    assert len(revision_env.model.calls) == calls_after_first


def test_refresh_after_progress_reuses_the_same_active_session(revision_env):
    first = revision_env.start()
    revision_env.answer(first["id"], "A")

    refreshed = revision_env.start()

    assert refreshed["id"] == first["id"]
    assert refreshed["score"] == {"answered": 1, "correct": 1}
    assert len(refreshed["asked"]) == 1
    assert len(revision_env.db.revision_sessions.rows) == 1


def test_simultaneous_session_starts_create_one_session(revision_env):
    payload = backend_server.RevisionSessionRequest(topic="Algebra", document_id="doc-1")

    async def run():
        return await asyncio.gather(
            backend_server.start_revision_session(payload, None),
            backend_server.start_revision_session(payload, None),
            backend_server.start_revision_session(payload, None),
        )

    sessions = asyncio.run(run())
    assert len({session["id"] for session in sessions}) == 1
    assert len(revision_env.db.revision_sessions.rows) == 1
    assert revision_env.db.revision_sessions.rows[0]["status"] == "active"


def test_completed_session_is_not_reused(revision_env):
    first = revision_env.start()
    revision_env.complete(first["id"])

    second = revision_env.start()

    assert second["id"] != first["id"]
    statuses = [row["status"] for row in revision_env.db.revision_sessions.rows]
    assert statuses == ["completed", "active"]


def test_stale_active_session_is_closed_and_replaced(revision_env):
    first = revision_env.start()
    revision_env.db.revision_sessions.rows[0]["updated_at"] = "2020-01-01T00:00:00+00:00"

    second = revision_env.start()

    assert second["id"] != first["id"]
    rows = revision_env.db.revision_sessions.rows
    assert len(rows) == 2
    assert rows[0]["status"] == "completed"
    assert rows[0]["ended_early"] is True
    assert rows[1]["status"] == "active"


def test_different_documents_and_topics_get_separate_sessions(revision_env):
    algebra_doc_1 = revision_env.start(topic="Algebra", document_id="doc-1")
    algebra_doc_2 = revision_env.start(topic="Algebra", document_id="doc-2")
    biology_doc_1 = revision_env.start(topic="Biology", document_id="doc-1")

    ids = {algebra_doc_1["id"], algebra_doc_2["id"], biology_doc_1["id"]}
    assert len(ids) == 3
    assert len(revision_env.db.revision_sessions.rows) == 3
    assert algebra_doc_1["document"]["id"] == "doc-1"
    assert algebra_doc_2["document"]["id"] == "doc-2"


def test_unique_conflict_returns_the_session_created_by_the_other_request(revision_env, monkeypatch):
    existing = revision_env.start(topic="Algebra", document_id="doc-1")
    original_lookup = backend_server._find_active_revision_session
    lookups = {"count": 0}

    async def first_lookup_misses_the_race(user_id, document_id, topic_key):
        lookups["count"] += 1
        if lookups["count"] == 1:
            return None
        return await original_lookup(user_id, document_id, topic_key)

    monkeypatch.setattr(backend_server, "_find_active_revision_session", first_lookup_misses_the_race)

    # The fake collection raises the database unique error on the second active
    # insert; the endpoint must fetch and return the winner instead of failing.
    result = revision_env.start(topic="Algebra", document_id="doc-1")

    assert result["id"] == existing["id"]
    assert len(revision_env.db.revision_sessions.rows) == 1
    assert lookups["count"] >= 2


def test_session_reuse_never_crosses_users(revision_env):
    first = revision_env.start(topic="Biology", document_id="doc-2")
    revision_env.db.documents.rows.append({
        "id": "doc-u2",
        "user_id": "u-2",
        "original_filename": "Other Biology.pdf",
        "content_type": "application/pdf",
        "is_deleted": False,
        "created_at": "2026-10-03T09:00:00+00:00",
        "extracted_text": "Photosynthesis converts light energy into glucose.",
    })
    revision_env.login_as({"id": "u-2", "timezone": "UTC", "daily_study_goal": 60})

    with pytest.raises(backend_server.HTTPException) as own_info:
        revision_env.start(topic="Biology", document_id="doc-2")
    assert own_info.value.status_code == 404

    second = revision_env.start(topic="Biology", document_id="doc-u2")
    assert second["id"] != first["id"]
    assert second["document"]["id"] == "doc-u2"
    assert len(revision_env.db.revision_sessions.rows) == 2
    owners = {row["user_id"] for row in revision_env.db.revision_sessions.rows}
    assert owners == {"u-1", "u-2"}

    with pytest.raises(backend_server.HTTPException) as read_info:
        asyncio.run(backend_server.get_revision_session(first["id"], None))
    assert read_info.value.status_code == 404


# ---------------------------------------------------------------------------
# Existing content for the revision workspace
# ---------------------------------------------------------------------------
def test_document_summaries_load_existing_content_for_the_owner_only(revision_env):
    revision_env.db.summaries.rows.extend([
        {
            "id": "sum-1", "user_id": "u-1", "document_id": "doc-1",
            "summary_type": "detailed", "content": "Saved detailed summary",
            "created_at": "2026-10-01T09:00:00+00:00",
        },
        {
            "id": "sum-2", "user_id": "u-1", "document_id": "doc-1",
            "summary_type": "short", "content": "Saved short summary",
            "created_at": "2026-10-02T09:00:00+00:00",
        },
        {
            "id": "sum-3", "user_id": "u-1", "document_id": "doc-2",
            "summary_type": "detailed", "content": "Other document",
            "created_at": "2026-10-03T09:00:00+00:00",
        },
        {
            "id": "sum-4", "user_id": "u-2", "document_id": "doc-1",
            "summary_type": "detailed", "content": "Another user",
            "created_at": "2026-10-04T09:00:00+00:00",
        },
    ])

    response = asyncio.run(backend_server.list_document_summaries("doc-1", None))

    assert [item["id"] for item in response["summaries"]] == ["sum-2", "sum-1"]
    assert all("user_id" not in item for item in response["summaries"])

    revision_env.login_as({"id": "u-2", "timezone": "UTC"})
    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.list_document_summaries("doc-1", None))
    assert exc_info.value.status_code == 404


def test_flashcard_list_loads_existing_sets_for_one_owned_document(revision_env):
    revision_env.db.flashcard_sets.rows.extend([
        {"id": "set-1", "user_id": "u-1", "document_id": "doc-1", "flashcards": [{"front": "a"}]},
        {"id": "set-2", "user_id": "u-1", "document_id": "doc-2", "flashcards": [{"front": "b"}]},
        {"id": "set-3", "user_id": "u-2", "document_id": "doc-1", "flashcards": [{"front": "c"}]},
    ])

    filtered = asyncio.run(backend_server.list_flashcards(None, document_id="doc-1"))
    assert [item["id"] for item in filtered] == ["set-1"]

    everything = asyncio.run(backend_server.list_flashcards(None))
    assert {item["id"] for item in everything} == {"set-1", "set-2"}

    revision_env.login_as({"id": "u-2", "timezone": "UTC"})
    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.list_flashcards(None, document_id="doc-1"))
    assert exc_info.value.status_code == 404


def test_topic_variants_with_the_same_canonical_identity_reuse_one_active_session(revision_env):
    first = revision_env.start(topic="Linear Algebra", document_id="doc-1")

    for variant in (
        "linear algebra",
        " Linear Algebra ",
        "Linear  Algebra",
        "\tLinear\nAlgebra\r\n",
        "Linear\fAlgebra",
        "Linear\vAlgebra",
    ):
        again = revision_env.start(topic=variant, document_id="doc-1")
        assert again["id"] == first["id"], variant

    rows = revision_env.db.revision_sessions.rows
    assert len(rows) == 1
    assert rows[0]["topic_key"] == "linear algebra"


def test_topic_contract_is_ascii_defined_and_truncates_to_120(env=None):
    assert backend_server.revision_topic_key("ÜBER") == "Über"
    assert backend_server.revision_topic_key("über") == "über"
    assert backend_server.revision_topic_key("A" * 130) == "a" * 120
    assert backend_server.revision_topic_key("  \t\n  ") == ""


# ---------------------------------------------------------------------------
# Subject/topic plans: create, switch, adapt and scrap
BIOLOGY_TOPICS = [
    {"slug": "biology", "title": "Biology"},
    {"slug": "photosynthesis", "title": "Photosynthesis"},
]


def test_plan_preview_adapts_recommendations_to_selected_topics(revision_env):
    preview = revision_env.preview_plan(
        subject_slug="biology", subject_name="Biology", topics=BIOLOGY_TOPICS
    )

    assert preview["subject_slug"] == "biology"
    assert preview["subject_name"] == "Biology"
    assert [row["topic"] for row in preview["recommendations"]] == ["Biology", "Photosynthesis"]
    measured = preview["recommendations"][0]
    assert measured["planned"] is False
    assert measured["accuracy_percent"] == 0
    assert measured["questions_answered"] == 2
    planned = preview["recommendations"][1]
    assert planned["planned"] is True
    assert planned["accuracy_percent"] is None
    assert planned["subject_name"] == "Biology"
    assert planned["document"]["id"] == "doc-2"
    assert all(row["topic"] != "Algebra" for row in preview["recommendations"])


def test_create_plan_saves_it_and_overview_follows_it(revision_env):
    created = revision_env.create_plan(
        subject_slug="biology", subject_name="Biology", topics=BIOLOGY_TOPICS
    )

    plan = created["plan"]
    assert plan["status"] == "active"
    assert plan["subject_slug"] == "biology"
    assert [topic["slug"] for topic in plan["topics"]] == ["biology", "photosynthesis"]
    stored = revision_env.db.revision_recommendations.rows
    assert len(stored) == 1
    assert stored[0]["recommendations"]["kind"] == "revision_plan"
    assert stored[0]["recommendations"]["status"] == "active"
    assert stored[0]["user_id"] == "u-1"
    assert set(stored[0].keys()) == {"id", "user_id", "recommendations", "created_at"}

    overview = revision_env.overview()
    assert overview["current_plan"]["id"] == plan["id"]
    assert len(overview["active_plans"]) == 1
    assert [row["topic"] for row in overview["recommendations"]] == ["Biology", "Photosynthesis"]
    assert all(row["subject_slug"] == "biology" for row in overview["recommendations"])


def test_switch_plans_and_scrap_keeps_history_and_allows_new_plan(revision_env):
    biology = revision_env.create_plan(
        subject_slug="biology", subject_name="Biology", topics=BIOLOGY_TOPICS
    )["plan"]
    maths = revision_env.create_plan(
        subject_slug="mathematics",
        subject_name="Mathematics",
        topics=[{"slug": "algebra", "title": "Algebra"}],
    )["plan"]

    latest = revision_env.overview()
    assert latest["current_plan"]["id"] == maths["id"]
    assert len(latest["active_plans"]) == 2
    assert [row["topic"] for row in latest["recommendations"]] == ["Algebra"]

    switched = revision_env.overview(plan_id=biology["id"])
    assert switched["current_plan"]["id"] == biology["id"]
    assert [row["topic"] for row in switched["recommendations"]] == ["Biology", "Photosynthesis"]

    session = revision_env.start(topic="Algebra", document_id="doc-1")
    revision_env.answer(session["id"], "A")
    session_count_before = len(revision_env.db.revision_sessions.rows)

    scrapped = revision_env.scrap_plan(biology["id"])
    assert [row["id"] for row in scrapped["active_plans"]] == [maths["id"]]
    # The plan is marked scrapped instead of deleted, and revision work stays.
    stored_plan = next(row for row in revision_env.db.revision_recommendations.rows if row.get("id") == biology["id"])
    assert stored_plan["recommendations"]["status"] == "scrapped"
    assert stored_plan["recommendations"]["scrapped_at"]
    assert len(revision_env.db.revision_sessions.rows) == session_count_before
    assert len(revision_env.db.documents.rows) == 2
    assert len(revision_env.db.quiz_results.rows) == 1

    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.overview(plan_id=biology["id"])
    assert excinfo.value.status_code == 404

    fallback = revision_env.overview()
    assert fallback["current_plan"]["id"] == maths["id"]
    assert len(fallback["active_plans"]) == 1

    fresh = revision_env.create_plan(
        subject_slug="biology", subject_name="Biology", topics=BIOLOGY_TOPICS
    )["plan"]
    after = revision_env.overview()
    assert after["current_plan"]["id"] == fresh["id"]
    assert {row["id"] for row in after["active_plans"]} == {maths["id"], fresh["id"]}


def test_scrap_and_plan_endpoints_validate_and_are_user_scoped(revision_env):
    plan = revision_env.create_plan(
        subject_slug="biology", subject_name="Biology", topics=BIOLOGY_TOPICS
    )["plan"]

    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.preview_plan(topics=[])
    assert excinfo.value.status_code == 400
    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.create_plan(topics=[])
    assert excinfo.value.status_code == 400

    revision_env.login_as({"id": "u-2", "timezone": "UTC"})
    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.scrap_plan(plan["id"])
    assert excinfo.value.status_code == 404
    assert next(row for row in revision_env.db.revision_recommendations.rows if row["id"] == plan["id"])["recommendations"]["status"] == "active"

    with pytest.raises(backend_server.HTTPException) as excinfo:
        revision_env.scrap_plan("missing-plan")
    assert excinfo.value.status_code == 404


def test_ai_plan_generation_updates_the_saved_plan(revision_env):
    plan = revision_env.create_plan(
        subject_slug="mathematics",
        subject_name="Mathematics",
        topics=[{"slug": "algebra", "title": "Algebra"}],
    )["plan"]

    response = asyncio.run(backend_server.generate_revision_recommendations(None, plan_id=plan["id"]))

    assert response["generated_by_ai"] is True
    assert response["plan"]["id"] == plan["id"]
    assert response["plan"]["generated_by_ai"] is True
    assert response["recommendations"][0]["reason"] == "You answered 0 of 2 Algebra questions correctly."
    stored = next(row for row in revision_env.db.revision_recommendations.rows if row.get("id") == plan["id"])
    assert stored["recommendations"]["generated_by_ai"] is True
    assert stored["recommendations"]["status"] == "active"
    assert stored["recommendations"]["items"][0]["focus"].startswith("Re-read the linear equations passage")
    # Plan guidance is stored on the plan, not in the old recommendation cache.
    assert all(row["recommendations"].get("kind") == "revision_plan" for row in revision_env.db.revision_recommendations.rows)
