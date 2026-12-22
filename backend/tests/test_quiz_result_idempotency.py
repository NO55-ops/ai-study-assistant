"""Idempotency tests for ``POST /api/quizzes/{id}/results``.

A quiz attempt is identified by a client-minted ``attempt_id``. Retrying the same
attempt (including after a save that stored the row but reported a failure, and
including two concurrent duplicates) must leave exactly one ``quiz_results`` row,
while a genuinely new attempt must still be stored as its own result.
"""
import asyncio
import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_idempotency", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)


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
    ]
}
ANSWERS = {"0": "5", "1": "True"}


# ---------------------------------------------------------------------------
# In-memory Supabase stand-in that enforces the quiz_results primary key
# ---------------------------------------------------------------------------
def _matches(row, query):
    return all(row.get(field) == value for field, value in (query or {}).items())


class _Collection:
    def __init__(self, name, yield_control=False):
        self.name = name
        self.rows = []
        self.fail_inserts = False
        self.store_then_fail = False
        self.yield_control = yield_control

    async def find_one(self, query=None, projection=None, sort=None):
        if self.yield_control:
            # Give a concurrent request the chance to interleave between the
            # existence check and the insert.
            await asyncio.sleep(0)
        for row in self.rows:
            if _matches(row, query):
                return dict(row)
        return None

    async def insert_one(self, document):
        if self.yield_control:
            await asyncio.sleep(0)
        if self.fail_inserts:
            raise RuntimeError("relation does not exist")
        stored = dict(document)
        if any(row.get("id") == stored.get("id") for row in self.rows):
            raise ValueError('duplicate key value violates unique constraint "quiz_results_pkey"')
        self.rows.append(stored)
        if self.store_then_fail:
            # Worst case: the row is committed but the client never sees a response.
            self.store_then_fail = False
            raise RuntimeError("connection reset by peer")
        return dict(stored)

    async def count_documents(self, query=None):
        return len([row for row in self.rows if _matches(row, query)])


class _Db:
    def __init__(self, yield_control=False):
        self.users = _Collection("users")
        self.quizzes = _Collection("quizzes")
        self.quiz_results = _Collection("quiz_results", yield_control=yield_control)


class _Env:
    def __init__(self, db, monkeypatch):
        self.db = db
        self._monkeypatch = monkeypatch
        self._monkeypatch.setattr(backend_server, "db", db)
        self._monkeypatch.setattr(
            backend_server, "get_current_user", AsyncMock(return_value={"id": "u-1", "timezone": "UTC"})
        )

    def add_quiz(self, quiz_id="quiz-1", user_id="u-1"):
        self.db.quizzes.rows.append({
            "id": quiz_id,
            "user_id": user_id,
            "document_ids": ["doc-1"],
            "difficulty": "medium",
            "quiz_data": QUIZ_DATA,
            "created_at": "2026-10-20T09:00:00+00:00",
        })

    async def submit_async(self, quiz_id="quiz-1", answers=None, attempt_id=None):
        return await backend_server.submit_quiz_result(
            quiz_id,
            backend_server.QuizResultRequest(
                answers=ANSWERS if answers is None else answers,
                attempt_id=attempt_id,
            ),
            None,
        )

    def submit(self, quiz_id="quiz-1", answers=None, attempt_id=None):
        return asyncio.run(self.submit_async(quiz_id, answers, attempt_id))


@pytest.fixture
def quiz_env(monkeypatch):
    db = _Db()
    env = _Env(db, monkeypatch)
    env.add_quiz()
    return env


# ---------------------------------------------------------------------------
# Successful saves
# ---------------------------------------------------------------------------
def test_submission_is_stored_once_with_its_attempt_id_echoed(quiz_env):
    response = quiz_env.submit(attempt_id="attempt-1")

    assert response["saved"] is True
    assert response["duplicate"] is False
    assert response["attempt_id"] == "attempt-1"
    assert response["correct"] == 2
    assert response["accuracy_percent"] == 100

    stored = quiz_env.db.quiz_results.rows
    assert len(stored) == 1
    assert stored[0]["id"] == response["id"]
    assert stored[0]["user_id"] == "u-1"
    assert stored[0]["quiz_id"] == "quiz-1"


def test_grading_still_reaches_the_student_when_saving_fails(quiz_env):
    quiz_env.db.quiz_results.fail_inserts = True

    response = quiz_env.submit(attempt_id="attempt-1")

    assert response["saved"] is False
    assert response["correct"] == 2
    assert response["accuracy_percent"] == 100
    assert quiz_env.db.quiz_results.rows == []


# ---------------------------------------------------------------------------
# Repeated requests
# ---------------------------------------------------------------------------
def test_repeated_request_for_the_same_attempt_does_not_duplicate_the_row(quiz_env):
    first = quiz_env.submit(attempt_id="attempt-1")
    second = quiz_env.submit(attempt_id="attempt-1")

    assert len(quiz_env.db.quiz_results.rows) == 1
    assert second["saved"] is True
    assert second["duplicate"] is True
    assert second["id"] == first["id"]
    assert second["accuracy_percent"] == first["accuracy_percent"]
    assert second["questions"] == first["questions"]


def test_retry_after_a_save_that_stored_the_row_but_failed_is_idempotent(quiz_env):
    """The exact bug this protects against: saved server-side, reported as failed."""
    quiz_env.db.quiz_results.store_then_fail = True

    first = quiz_env.submit(attempt_id="attempt-1")
    assert first["saved"] is False
    assert len(quiz_env.db.quiz_results.rows) == 1

    retry = quiz_env.submit(attempt_id="attempt-1")
    assert retry["saved"] is True
    assert retry["duplicate"] is True
    assert retry["id"] == first["id"]
    assert len(quiz_env.db.quiz_results.rows) == 1


# ---------------------------------------------------------------------------
# Genuinely new attempts
# ---------------------------------------------------------------------------
def test_a_new_attempt_id_creates_a_new_result(quiz_env):
    first = quiz_env.submit(attempt_id="attempt-1")
    second = quiz_env.submit(attempt_id="attempt-2", answers={"0": "10", "1": "False"})

    rows = quiz_env.db.quiz_results.rows
    assert len(rows) == 2
    assert first["id"] != second["id"]
    assert second["duplicate"] is False
    assert second["accuracy_percent"] == 0


def test_the_same_attempt_id_on_another_quiz_is_a_separate_result(quiz_env):
    quiz_env.add_quiz("quiz-2")

    quiz_env.submit("quiz-1", attempt_id="attempt-1")
    quiz_env.submit("quiz-2", attempt_id="attempt-1")

    assert len(quiz_env.db.quiz_results.rows) == 2


def test_attempt_ids_are_scoped_per_user(quiz_env):
    quiz_env.submit(attempt_id="attempt-1")

    quiz_env._monkeypatch.setattr(
        backend_server, "get_current_user", AsyncMock(return_value={"id": "u-2", "timezone": "UTC"})
    )
    quiz_env.add_quiz("quiz-1", user_id="u-2")
    quiz_env.submit(attempt_id="attempt-1")

    assert len(quiz_env.db.quiz_results.rows) == 2
    assert {row["user_id"] for row in quiz_env.db.quiz_results.rows} == {"u-1", "u-2"}


def test_legacy_clients_without_an_attempt_id_still_get_each_submission_stored(quiz_env):
    quiz_env.submit()
    quiz_env.submit()

    assert len(quiz_env.db.quiz_results.rows) == 2


# ---------------------------------------------------------------------------
# Concurrency
# ---------------------------------------------------------------------------
def test_concurrent_duplicate_requests_store_exactly_one_row(monkeypatch):
    db = _Db(yield_control=True)
    env = _Env(db, monkeypatch)
    env.add_quiz()

    async def submit_twice():
        return await asyncio.gather(
            env.submit_async(attempt_id="attempt-race"),
            env.submit_async(attempt_id="attempt-race"),
        )

    first, second = asyncio.run(submit_twice())

    rows = db.quiz_results.rows
    assert len(rows) == 1
    assert {first["id"], second["id"]} == {rows[0]["id"]}
    assert first["saved"] is True
    assert second["saved"] is True
    assert sorted([bool(first.get("duplicate")), bool(second.get("duplicate"))]) == [False, True]


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------
def test_an_unreasonably_long_attempt_id_is_rejected(quiz_env):
    with pytest.raises(backend_server.HTTPException) as excinfo:
        quiz_env.submit(attempt_id="x" * (backend_server.MAX_QUIZ_ATTEMPT_ID_LENGTH + 1))

    assert excinfo.value.status_code == 400
    assert quiz_env.db.quiz_results.rows == []


def test_unknown_quiz_is_still_not_found(quiz_env):
    with pytest.raises(backend_server.HTTPException) as excinfo:
        quiz_env.submit("missing-quiz", attempt_id="attempt-1")

    assert excinfo.value.status_code == 404
