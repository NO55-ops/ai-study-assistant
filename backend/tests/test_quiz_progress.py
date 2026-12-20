"""Quiz grading and quiz-progress tests.

Covers the pure grading helpers (answer normalisation, per-question correctness,
accuracy, weak topics), the tolerant quiz sanitiser, and the real endpoints
(``POST /api/quizzes/{id}/results``, ``GET /api/progress/quiz-performance`` and
``/api/progress/stats``) driven through an in-memory stand-in for Supabase.
"""
import asyncio
import importlib.util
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

    async def to_list(self, _value):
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


class _FakeDb:
    def __init__(self):
        for name in (
            "users", "documents", "quizzes", "flashcard_sets",
            "study_sessions", "streaks", "notes", "quiz_results",
        ):
            setattr(self, name, _FakeCollection(name))

    def ensure_user(self, user):
        if not any(row.get("id") == user.get("id") for row in self.users.rows):
            self.users.rows.append(dict(user))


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
            "options": ["True", "False"],
            "correct_answer": "A",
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
            "type": "fill_in_blank",
            "topic": "Biology",
            "question": "Plants store energy as ____.",
            "answer": "glucose|sugar",
            "explanation": "Glucose is the stored energy form.",
        },
    ]
}


class _QuizEnv:
    def __init__(self, db, monkeypatch):
        self.db = db
        self._monkeypatch = monkeypatch

    def login_as(self, user):
        self.db.ensure_user(user)
        self._monkeypatch.setattr(backend_server, "get_current_user", AsyncMock(return_value=dict(user)))

    def add_quiz(self, quiz_id="quiz-1", user_id="u-1", quiz_data=None):
        self.db.quizzes.rows.append({
            "id": quiz_id,
            "user_id": user_id,
            "document_ids": ["doc-1"],
            "difficulty": "medium",
            "quiz_data": quiz_data or QUIZ_DATA,
            "created_at": "2026-10-20T09:00:00+00:00",
        })

    def submit(self, quiz_id, answers):
        return asyncio.run(
            backend_server.submit_quiz_result(quiz_id, backend_server.QuizResultRequest(answers=answers), None)
        )

    def performance(self):
        return asyncio.run(backend_server.get_quiz_performance(None))

    def stats(self):
        return asyncio.run(backend_server.get_progress_stats(None))


@pytest.fixture
def quiz_env(monkeypatch):
    db = _FakeDb()
    monkeypatch.setattr(backend_server, "db", db)
    env = _QuizEnv(db, monkeypatch)
    env.login_as({"id": "u-1", "timezone": "UTC", "daily_study_goal": 60})
    env.add_quiz()
    return env


# ---------------------------------------------------------------------------
# Grading
# ---------------------------------------------------------------------------
def test_answer_normalisation_ignores_case_punctuation_and_spacing():
    assert backend_server.normalize_quiz_answer_text("  Photo-Synthesis.  ") == "photo-synthesis."
    assert backend_server.normalize_quiz_answer_text("MITOCHONDRIA") == backend_server.normalize_quiz_answer_text("mitochondria")


def test_choice_questions_accept_the_label_or_the_option_text():
    question = QUIZ_DATA["questions"][0]

    assert backend_server.quiz_answer_is_correct(question, "A") is True
    assert backend_server.quiz_answer_is_correct(question, "a") is True
    assert backend_server.quiz_answer_is_correct(question, "5") is True
    assert backend_server.quiz_answer_is_correct(question, "10") is False
    assert backend_server.quiz_answer_is_correct(question, "") is False


def test_true_false_questions_accept_text_and_labels():
    question = QUIZ_DATA["questions"][1]

    assert backend_server.quiz_answer_is_correct(question, "True") is True
    assert backend_server.quiz_answer_is_correct(question, "A") is True
    assert backend_server.quiz_answer_is_correct(question, "False") is False
    assert backend_server.quiz_answer_is_correct(question, "B") is False


def test_short_answers_accept_alternatives_and_embedded_phrases():
    short_question = QUIZ_DATA["questions"][2]
    fill_in_blank = QUIZ_DATA["questions"][3]

    assert backend_server.quiz_answer_is_correct(short_question, "Photosynthesis.") is True
    assert backend_server.quiz_answer_is_correct(short_question, "the process of photosynthesis") is True
    assert backend_server.quiz_answer_is_correct(short_question, "respiration") is False
    assert backend_server.quiz_answer_is_correct(fill_in_blank, "sugar") is True
    assert backend_server.quiz_answer_is_correct(fill_in_blank, "protein") is False


def test_grade_quiz_submission_reports_accuracy_topics_and_unanswered():
    graded = backend_server.grade_quiz_submission(
        QUIZ_DATA,
        {"0": "5", "1": "False", "3": "glucose"},
    )

    assert graded["total_questions"] == 4
    assert graded["answered"] == 3
    assert graded["correct"] == 2
    assert graded["incorrect"] == 2
    assert graded["accuracy_percent"] == 50
    assert graded["questions"][1]["is_correct"] is False
    assert graded["questions"][1]["correct_answer"] == "True"
    assert graded["questions"][2]["given_answer"] == ""
    assert {row["topic"] for row in graded["by_topic"]} == {"Algebra", "Biology"}
    assert [row["topic"] for row in graded["weak_topics"]] == ["Algebra", "Biology"]


def test_grade_quiz_submission_handles_missing_or_unusable_payloads():
    empty = backend_server.grade_quiz_submission({}, {})
    assert empty["total_questions"] == 0
    assert empty["accuracy_percent"] == 0

    list_answers = backend_server.grade_quiz_submission(QUIZ_DATA, ["5", "A", "photosynthesis", "glucose"])
    assert list_answers["correct"] == 4
    assert list_answers["accuracy_percent"] == 100


# ---------------------------------------------------------------------------
# Tolerant generation sanitiser
# ---------------------------------------------------------------------------
def test_quiz_sanitiser_drops_invalid_duplicate_and_ambiguous_questions():
    payload = {
        "questions": [
            QUIZ_DATA["questions"][0],
            dict(QUIZ_DATA["questions"][0]),  # exact duplicate
            {  # correct answer not among the options
                "type": "multiple_choice",
                "question": "Broken question?",
                "options": ["one", "two", "three", "four"],
                "correct_answer": "E",
                "explanation": "nope",
            },
            {  # duplicate option text makes the answer ambiguous
                "type": "multiple_choice",
                "question": "Ambiguous question?",
                "options": ["same", "same", "other", "extra"],
                "correct_answer": "A",
                "explanation": "ambiguous",
            },
            {  # unsupported type
                "type": "essay",
                "question": "Write an essay.",
                "explanation": "unsupported",
            },
            QUIZ_DATA["questions"][2],
        ]
    }

    cleaned = backend_server.sanitize_quiz_payload(payload)

    assert [q["question"] for q in cleaned["questions"]] == [
        QUIZ_DATA["questions"][0]["question"],
        QUIZ_DATA["questions"][2]["question"],
    ]


def test_quiz_sanitiser_keeps_fill_in_blank_topics_and_respects_the_cap():
    payload = {
        "questions": [
            dict(QUIZ_DATA["questions"][3], question=f"Blank {index}?")
            for index in range(12)
        ]
    }

    cleaned = backend_server.sanitize_quiz_payload(payload, max_questions=8)

    assert len(cleaned["questions"]) == 8
    assert cleaned["questions"][0]["type"] == "fill_in_blank"
    assert cleaned["questions"][0]["topic"] == "Biology"


def test_quiz_sanitiser_rejects_a_quiz_with_nothing_usable():
    with pytest.raises(ValueError):
        backend_server.sanitize_quiz_payload({"questions": [{"type": "essay", "question": "x", "explanation": "y"}]})

    with pytest.raises(ValueError):
        backend_server.sanitize_quiz_payload({"questions": []})


# ---------------------------------------------------------------------------
# Performance aggregation
# ---------------------------------------------------------------------------
def test_performance_summary_aggregates_attempts_and_orders_weak_topics():
    first = backend_server.grade_quiz_submission(QUIZ_DATA, {"0": "5", "1": "True", "2": "photosynthesis", "3": "glucose"})
    first.update({"quiz_id": "quiz-1", "created_at": "2026-10-20T09:00:00+00:00", "difficulty": "medium"})
    second = backend_server.grade_quiz_submission(QUIZ_DATA, {"0": "10", "1": "False", "2": "respiration", "3": "protein"})
    second.update({"quiz_id": "quiz-2", "created_at": "2026-10-22T09:00:00+00:00", "difficulty": "hard"})

    summary = backend_server.build_quiz_performance_summary([second, first])

    assert summary["attempts"] == 2
    assert summary["total_questions"] == 8
    assert summary["correct_answers"] == 4
    assert summary["accuracy_percent"] == 50
    assert summary["last_attempt_at"] == "2026-10-22T09:00:00+00:00"
    assert [row["quiz_id"] for row in summary["recent_attempts"]] == ["quiz-2", "quiz-1"]
    assert summary["recent_attempts"][0]["difficulty"] == "hard"
    assert [row["topic"] for row in summary["weak_topics"]] == ["Algebra", "Biology"]
    assert {row["topic"]: row["accuracy_percent"] for row in summary["by_topic"]} == {"Algebra": 50, "Biology": 50}
    assert summary["by_topic"][0]["questions"] == 4


def test_performance_summary_empty_state_and_minimum_questions():
    empty = backend_server.build_quiz_performance_summary([])
    assert empty["attempts"] == 0
    assert empty["accuracy_percent"] == 0
    assert empty["weak_topics"] == []
    assert empty["last_attempt_at"] is None

    single_question_attempt = {
        "total_questions": 1,
        "correct": 0,
        "by_topic": [{"topic": "Genetics", "questions": 1, "correct": 0}],
        "created_at": "2026-10-22T09:00:00+00:00",
    }
    summary = backend_server.build_quiz_performance_summary([single_question_attempt])
    assert summary["weak_topics"] == []
    assert summary["by_topic"][0]["topic"] == "Genetics"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
def test_submitted_result_is_persisted_and_feeds_progress(quiz_env):
    response = quiz_env.submit("quiz-1", {"0": "5", "1": "True", "2": "photosynthesis", "3": "glucose"})

    assert response["saved"] is True
    assert response["correct"] == 4
    assert response["accuracy_percent"] == 100

    stored = quiz_env.db.quiz_results.rows
    assert len(stored) == 1
    assert stored[0]["user_id"] == "u-1"
    assert stored[0]["quiz_id"] == "quiz-1"
    assert stored[0]["accuracy_percent"] == 100
    assert len(stored[0]["questions"]) == 4

    performance = quiz_env.performance()
    assert performance["attempts"] == 1
    assert performance["accuracy_percent"] == 100
    assert performance["weak_topics"] == []

    stats = quiz_env.stats()
    assert stats["quizzes_taken"] == 1
    assert stats["quizzes_completed"] == 1
    assert stats["quizzes_generated"] == 1
    assert stats["quiz_accuracy_percent"] == 100
    assert stats["quiz_performance"]["attempts"] == 1


def test_retakes_are_tracked_separately_from_generated_quizzes(quiz_env):
    quiz_env.add_quiz(quiz_id="quiz-2")
    quiz_env.add_quiz(quiz_id="quiz-3")

    quiz_env.submit("quiz-1", {"0": "A", "1": "A", "2": "photosynthesis", "3": "glucose"})
    quiz_env.submit("quiz-1", {"0": "B", "1": "B", "2": "", "3": ""})

    stats = quiz_env.stats()
    assert stats["quizzes_generated"] == 3
    assert stats["quizzes_taken"] == 2
    assert stats["quiz_accuracy_percent"] == 50

    performance = quiz_env.performance()
    assert performance["attempts"] == 2
    assert performance["total_questions"] == 8
    assert [row["topic"] for row in performance["weak_topics"]] == ["Algebra", "Biology"]


def test_quiz_results_are_isolated_per_user(quiz_env):
    quiz_env.submit("quiz-1", {"0": "A", "1": "A", "2": "photosynthesis", "3": "glucose"})

    quiz_env.login_as({"id": "u-2", "timezone": "UTC", "daily_study_goal": 60})
    assert quiz_env.performance()["attempts"] == 0
    assert quiz_env.stats()["quizzes_taken"] == 0

    with pytest.raises(backend_server.HTTPException) as excinfo:
        quiz_env.submit("quiz-1", {"0": "A"})
    assert excinfo.value.status_code == 404


def test_unknown_quiz_returns_not_found(quiz_env):
    with pytest.raises(backend_server.HTTPException) as excinfo:
        quiz_env.submit("does-not-exist", {"0": "A"})
    assert excinfo.value.status_code == 404


def test_grading_still_reaches_the_student_when_saving_fails(quiz_env):
    quiz_env.db.quiz_results.fail_inserts = True

    response = quiz_env.submit("quiz-1", {"0": "A", "1": "True", "2": "photosynthesis", "3": "glucose"})

    assert response["saved"] is False
    assert response["correct"] == 4
    assert response["accuracy_percent"] == 100
    assert quiz_env.performance()["attempts"] == 0


def test_quiz_performance_survives_a_cold_read(quiz_env):
    """A new request with no in-memory state must recompute from stored rows."""
    quiz_env.submit("quiz-1", {"0": "A", "1": "False", "2": "photosynthesis", "3": "glucose"})

    recomputed = backend_server.build_quiz_performance_summary(quiz_env.db.quiz_results.rows)
    assert recomputed == quiz_env.performance()
    assert recomputed["accuracy_percent"] == 75
