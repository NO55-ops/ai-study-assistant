"""Backend tests for quiz history, mock exams, flashcard management and question bank."""
import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import question_bank

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_phase2", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

USER = {"id": "u-1", "email": "student@example.com"}
OTHER = {"id": "u-2", "email": "other@example.com"}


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
        for name in (
            "users", "documents", "quizzes", "quiz_results", "mock_exams", "mock_exam_attempts",
            "flashcard_sets", "question_sets", "question_set_questions",
        ):
            setattr(self, name, _Collection(name))


def _seed_document(db):
    db.documents.rows.append({
        "id": "doc-1", "_id": "doc-1", "user_id": USER["id"],
        "original_filename": "Biology.pdf", "is_deleted": False,
        "extracted_text": "Photosynthesis converts light energy into glucose in plants. Chlorophyll absorbs light.",
    })


@pytest.fixture
def env(monkeypatch):
    db = _Db()
    _seed_document(db)
    monkeypatch.setattr(backend_server, "db", db)
    monkeypatch.setattr(backend_server, "get_current_user", AsyncMock(return_value=dict(USER)))
    return db


def _question_payload():
    return {
        "questions": [
            {
                "type": "multiple_choice", "topic": "Photosynthesis",
                "question": "What does photosynthesis produce?",
                "options": ["Glucose", "Protein", "Rock", "Metal"],
                "correct_answer": "A",
                "explanation": "Photosynthesis converts light energy into glucose.",
            },
            {
                "type": "true_false", "topic": "Photosynthesis",
                "question": "Chlorophyll absorbs light.",
                "correct_answer": "true",
                "explanation": "The text says chlorophyll absorbs light.",
            },
            {
                "type": "fill_in_blank", "topic": "Photosynthesis",
                "question": "Photosynthesis converts light energy into ____.",
                "answer": "glucose",
                "explanation": "The text states light energy becomes glucose.",
            },
        ]
    }


def test_quiz_history_lists_attempts_and_checks_owner(env):
    quiz = {
        "id": "quiz-1", "user_id": USER["id"], "document_ids": ["doc-1"],
        "difficulty": "medium", "quiz_data": _question_payload(),
    }
    env.quizzes.rows.append(quiz)

    async def run():
        result = await backend_server.submit_quiz_result(
            "quiz-1",
            backend_server.QuizResultRequest(answers={"0": "Glucose", "1": "true", "2": "glucose"}, attempt_id="a1"),
            request=None,
        )
        history = await backend_server.list_quiz_attempts(request=None)
        fetched = await backend_server.get_quiz_attempt(result["id"], request=None)
        return result, history, fetched

    result, history, fetched = asyncio.run(run())
    assert result["correct"] == 3
    assert result["accuracy_percent"] == 100
    assert len(history["attempts"]) == 1
    assert fetched["id"] == result["id"]

    backend_server.get_current_user = AsyncMock(return_value=dict(OTHER))
    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.get_quiz_attempt(result["id"], request=None))
    assert exc_info.value.status_code == 404


def test_quiz_generation_accepts_topic_and_returns_quiz(env, monkeypatch):
    captured = {}

    async def fake_llm(*, system, prompt):
        captured["prompt"] = prompt
        return json.dumps(_question_payload())

    monkeypatch.setattr(backend_server, "llm_generate", fake_llm)

    response = asyncio.run(backend_server.generate_quiz(
        backend_server.QuizRequest(
            document_ids=["doc-1"], question_types=["multiple_choice", "true_false"],
            difficulty="medium", num_questions=3, topic="Photosynthesis",
        ),
        request=None,
    ))
    assert response["id"]
    assert "Photosynthesis" in captured["prompt"]
    assert env.quizzes.rows[0]["user_id"] == USER["id"]


def test_mock_exam_full_workflow_hides_and_reveals_answers(env, monkeypatch):
    monkeypatch.setattr(
        backend_server, "llm_generate",
        AsyncMock(return_value=json.dumps(_question_payload())),
    )

    exam = asyncio.run(backend_server.generate_mock_exam(
        backend_server.MockExamGenerateRequest(
            document_id="doc-1", difficulty="hard", duration_minutes=45,
            num_questions=3, question_types=["multiple_choice", "true_false", "fill_in_blank"],
        ),
        request=None,
    ))
    assert exam["duration_minutes"] == 45
    assert exam["question_count"] == 3
    assert exam["exam_data"]["source_label"] == "original_ai_practice"
    assert all("correct_answer" not in q and "answer" not in q and "explanation" not in q
               for q in exam["exam_data"]["questions"])

    attempt = asyncio.run(backend_server.start_mock_exam_attempt(exam["id"], request=None))
    assert attempt["status"] == "in_progress"
    assert attempt["deadline_at"]

    saved = asyncio.run(backend_server.save_mock_exam_attempt(
        attempt["id"],
        backend_server.MockExamSaveRequest(answers={"0": "Glucose"}, flags=[1]),
        request=None,
    ))
    assert saved["answered"] == 1
    assert saved["flags"] == [1]

    completed = asyncio.run(backend_server.submit_mock_exam_attempt(
        attempt["id"],
        backend_server.MockExamSubmitRequest(
            answers={"0": "Glucose", "1": "true", "2": "glucose"}, flags=[1]
        ),
        request=None,
    ))
    assert completed["status"] == "completed"
    assert completed["correct"] == 3
    assert completed["accuracy_percent"] == 100
    assert completed["questions"][0]["correct_answer"]
    assert completed["questions"][0]["explanation"]

    # Re-submitting returns the completed attempt without regrading.
    again = asyncio.run(backend_server.submit_mock_exam_attempt(
        attempt["id"], backend_server.MockExamSubmitRequest(answers={}), request=None
    ))
    assert again["correct"] == 3

    history = asyncio.run(backend_server.list_mock_exam_attempts(request=None))
    assert len(history["attempts"]) == 1
    assert "questions" not in history["attempts"][0]

    fetched = asyncio.run(backend_server.get_mock_exam(exam["id"], request=None))
    assert len(fetched["exam_data"]["questions"]) == 3
    assert fetched["attempts"][0]["status"] == "completed"

    backend_server.get_current_user = AsyncMock(return_value=dict(OTHER))
    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.get_mock_exam(exam["id"], request=None))
    assert exc_info.value.status_code == 404
    with pytest.raises(backend_server.HTTPException) as attempt_info:
        asyncio.run(backend_server.get_mock_exam_attempt(attempt["id"], request=None))
    assert attempt_info.value.status_code == 404


def test_mock_exam_deadline_blocks_late_saves_and_ignores_late_answers(env, monkeypatch):
    monkeypatch.setattr(
        backend_server, "llm_generate",
        AsyncMock(return_value=json.dumps(_question_payload())),
    )
    exam = asyncio.run(backend_server.generate_mock_exam(
        backend_server.MockExamGenerateRequest(
            document_id="doc-1", duration_minutes=30, num_questions=3,
            question_types=["multiple_choice", "true_false", "fill_in_blank"],
        ),
        request=None,
    ))
    attempt = asyncio.run(backend_server.start_mock_exam_attempt(exam["id"], request=None))
    asyncio.run(backend_server.save_mock_exam_attempt(
        attempt["id"],
        backend_server.MockExamSaveRequest(answers={"0": "Glucose"}, flags=[0]),
        request=None,
    ))
    # Move the deadline into the past, as if the timer had run out.
    stored = next(row for row in env.mock_exam_attempts.rows if row["id"] == attempt["id"])
    stored["deadline_at"] = "2000-01-01T00:00:00+00:00"

    with pytest.raises(backend_server.HTTPException) as save_info:
        asyncio.run(backend_server.save_mock_exam_attempt(
            attempt["id"],
            backend_server.MockExamSaveRequest(answers={"0": "Wrong", "1": "true"}, flags=[2]),
            request=None,
        ))
    assert save_info.value.status_code == 409

    completed = asyncio.run(backend_server.submit_mock_exam_attempt(
        attempt["id"],
        backend_server.MockExamSubmitRequest(
            answers={"0": "Glucose", "1": "true", "2": "glucose"}, flags=[2]
        ),
        request=None,
    ))
    # Only the answer saved before the deadline is graded (1 of 3).
    assert completed["status"] == "completed"
    assert completed["correct"] == 1
    assert completed["answered"] == 1
    assert completed["flags"] == [0]
    assert completed["questions"][0]["given_answer"] == "Glucose"
    assert completed["questions"][1]["given_answer"] == ""


def test_mock_exam_can_be_generated_from_topic_without_document(env, monkeypatch):
    captured = {}

    async def fake_llm(*, system, prompt):
        captured["prompt"] = prompt
        return json.dumps(_question_payload())

    monkeypatch.setattr(backend_server, "llm_generate", fake_llm)

    exam = asyncio.run(backend_server.generate_mock_exam(
        backend_server.MockExamGenerateRequest(
            subject="Physics", topic="Electricity", duration_minutes=20, num_questions=3
        ),
        request=None,
    ))
    assert exam["subject"] == "Physics"
    assert "Electricity" in captured["prompt"]
    assert "not official examination-board or past-paper" in captured["prompt"]


def test_mock_exam_requires_document_or_topic(env):
    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(backend_server.generate_mock_exam(
            backend_server.MockExamGenerateRequest(), request=None
        ))
    assert exc_info.value.status_code == 400


def test_flashcard_management_rename_edit_progress_and_delete(env, monkeypatch):
    monkeypatch.setattr(
        backend_server, "llm_generate",
        AsyncMock(return_value=json.dumps({"flashcards": [
            {"front": "Photosynthesis", "back": "Makes glucose"},
            {"front": "Chlorophyll", "back": "Green pigment"},
        ]})),
    )

    created = asyncio.run(backend_server.generate_flashcards(
        backend_server.FlashcardRequest(document_id="doc-1", name="Biology basics"),
        request=None,
    ))
    assert created["name"] == "Biology basics"
    assert len(created["flashcards"]) == 2

    renamed = asyncio.run(backend_server.update_flashcard_set(
        created["id"],
        backend_server.FlashcardUpdateRequest(
            name="Unit 1 cards",
            flashcards=[backend_server.FlashcardCardRequest(front="New front", back="New back")],
        ),
        request=None,
    ))
    assert renamed["name"] == "Unit 1 cards"
    assert len(renamed["flashcards"]) == 1

    stored = asyncio.run(backend_server.update_flashcard_progress(
        created["id"],
        backend_server.FlashcardProgressRequest(card_index=0, result="difficult"),
        request=None,
    ))
    assert stored["study_progress"]["0"]["status"] == "difficult"
    assert stored["study_progress"]["0"]["reviews"] == 1

    backend_server.get_current_user = AsyncMock(return_value=dict(OTHER))
    with pytest.raises(backend_server.HTTPException) as info:
        asyncio.run(backend_server.update_flashcard_set(
            created["id"], backend_server.FlashcardUpdateRequest(name="Hijack"), request=None
        ))
    assert info.value.status_code == 404
    backend_server.get_current_user = AsyncMock(return_value=dict(USER))
    deleted = asyncio.run(backend_server.delete_flashcard_set(created["id"], request=None))
    assert deleted["deleted"] is True
    assert env.flashcard_sets.rows == []


def test_question_bank_has_multiple_subjects_and_filters(env):
    subjects = question_bank.list_subjects()
    names = {row["subject"] for row in subjects}
    assert {"Mathematics", "Physics", "Chemistry", "Biology", "English", "History", "Computer Science"} <= names
    assert all(row["question_count"] > 0 for row in subjects)

    physics = question_bank.search_questions(subject="Physics")
    assert physics and all(q["subject"] == "Physics" for q in physics)
    easy = question_bank.search_questions(difficulty="easy")
    assert easy and all(q["difficulty"] == "easy" for q in easy)
    matches = question_bank.search_questions(q="photosynthesis")
    assert any(q["id"] == "bio-cell-2" for q in matches)
    assert all(q["source"] == "original_ai_practice" for q in physics)

    practice = question_bank.practice_set(subject="Mathematics", count=2)
    assert len(practice) == 2

    graded = question_bank.grade_practice({
        "math-quad-1": "A",
        "math-quad-2": "25",
        "math-quad-3": "true",
    })
    assert graded["total_questions"] == 3
    assert graded["correct"] == 2
    assert graded["accuracy_percent"] == 67
    rows = {row["question_id"]: row for row in graded["questions"]}
    assert rows["math-quad-3"]["is_correct"] is False
    assert rows["math-quad-3"]["explanation"]


def test_refresh_session_restores_access_and_rejects_bad_token(env):
    env.users.rows.append({
        "id": USER["id"], "email": USER["email"], "name": "Student", "password_hash": "hidden",
    })
    refresh_token = backend_server.create_refresh_token(USER["id"])
    request = SimpleNamespace(cookies={"refresh_token": refresh_token})
    response = backend_server.Response()

    user = asyncio.run(backend_server.refresh_session(request, response))
    assert user["id"] == USER["id"]
    assert "password_hash" not in user
    cookie_headers = response.headers.getlist("set-cookie")
    assert any(header.startswith("access_token=") for header in cookie_headers)
    assert any(header.startswith("refresh_token=") for header in cookie_headers)
    access_value = next(
        header.split(";", 1)[0].split("=", 1)[1]
        for header in cookie_headers
        if header.startswith("access_token=")
    )
    restored = asyncio.run(backend_server.get_current_user(
        SimpleNamespace(cookies={"access_token": access_value})
    ))
    assert restored["id"] == USER["id"]

    with pytest.raises(backend_server.HTTPException) as missing:
        asyncio.run(backend_server.refresh_session(SimpleNamespace(cookies={}), backend_server.Response()))
    assert missing.value.status_code == 401
    with pytest.raises(backend_server.HTTPException) as bad:
        asyncio.run(backend_server.refresh_session(
            SimpleNamespace(cookies={"refresh_token": "not-a-jwt"}), backend_server.Response()
        ))
    assert bad.value.status_code == 401


def test_question_bank_endpoints_require_auth_and_grade(env):
    async def run():
        subjects = await backend_server.get_question_bank_subjects(request=None)
        questions = await backend_server.get_question_bank_questions(
            request=None, subject="Biology", difficulty="easy"
        )
        practice = await backend_server.get_question_bank_practice_set(
            request=None, subject="Biology", count=2
        )
        graded = await backend_server.grade_question_bank(
            backend_server.QuestionBankGradeRequest(answers={"bio-cell-1": "Mitochondrion"}),
            request=None,
        )
        return subjects, questions, practice, graded

    subjects, questions, practice, graded = asyncio.run(run())
    assert len(subjects["subjects"]) >= 7
    assert questions["questions"]
    assert practice["questions"]
    assert graded["correct"] == 1
