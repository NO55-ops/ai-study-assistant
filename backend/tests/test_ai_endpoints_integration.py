"""End-to-end endpoint tests for upload -> summary -> quiz -> quiz results.

The model is stubbed so the tests are deterministic and offline, but everything else
runs for real through FastAPI: cookie authentication, document storage, the summary
and quiz endpoints, the tolerant quiz sanitiser, server-side grading, saved results
and the progress dashboard.
"""
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

DOCUMENT_TEXT = (
    "Photosynthesis converts light energy into chemical energy. "
    "Plants absorb carbon dioxide and water, then produce glucose and oxygen. "
    "Chlorophyll in the chloroplasts absorbs light."
)

QUIZ_JSON = json.dumps({
    "questions": [
        {
            "type": "multiple_choice",
            "topic": "Photosynthesis",
            "question": "What do plants produce during photosynthesis?",
            "options": ["Glucose and oxygen", "Only water", "Only carbon dioxide", "Nitrogen"],
            "correct_answer": "A",
            "explanation": "The document states plants produce glucose and oxygen.",
        },
        {
            "type": "multiple_choice",
            "topic": "Photosynthesis",
            "question": "What do plants produce during photosynthesis?",
            "options": ["Glucose and oxygen", "Only water", "Only carbon dioxide", "Nitrogen"],
            "correct_answer": "A",
            "explanation": "Duplicate of the previous question.",
        },
        {
            "type": "short_answer",
            "topic": "Chlorophyll",
            "question": "What absorbs light in the chloroplasts?",
            "answer": "chlorophyll",
            "explanation": "The document names chlorophyll.",
        },
        {
            "type": "fill_in_blank",
            "topic": "Chlorophyll",
            "question": "Plants absorb carbon dioxide and ____.",
            "answer": "water",
            "explanation": "Water is listed as an input.",
        },
        {
            "type": "essay",
            "topic": "Unsupported",
            "question": "Write an essay about botany.",
            "explanation": "Unsupported question type.",
        },
    ]
})

SUMMARY_TEXT = (
    "1. Overview\nPlants make food from light.\n"
    "2. Key concepts and definitions\nPhotosynthesis: light energy into chemical energy.\n"
    "3. Key facts\nPlants absorb carbon dioxide and water.\n"
    "4. Examples from the document\nGlucose and oxygen are produced.\n"
    "5. Formulas or processes\nNot covered in this document.\n"
    "6. Revision checklist\n- Recall the inputs and outputs."
)


@pytest.fixture
def app_client(monkeypatch, tmp_path):
    backend_server.MEMORY_STORE.clear()
    monkeypatch.setattr(backend_server, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(backend_server, "COOKIE_SECURE", False)
    # The TestClient is same-origin; browsers send Origin on cookie-authenticated
    # mutations, so the fixture does too instead of relying on a csrf bypass.
    return TestClient(backend_server.app, headers={"Origin": "http://testserver"})


def register(client, email):
    response = client.post(
        "/api/auth/register",
        json={"name": "Test Student", "email": email, "password": "pw123456"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def upload_notes(client):
    response = client.post(
        "/api/documents/upload",
        files={"file": ("photosynthesis.txt", DOCUMENT_TEXT.encode("utf-8"), "text/plain")},
    )
    assert response.status_code == 200, response.text
    return response.json()


def stub_model(monkeypatch):
    prompts = []

    async def fake_llm_generate(system: str, prompt: str, model=None):
        prompts.append(prompt)
        if "quiz questions" in prompt:
            return QUIZ_JSON
        return SUMMARY_TEXT

    monkeypatch.setattr(backend_server, "llm_generate", fake_llm_generate)
    return prompts


def test_upload_summary_quiz_and_results_flow(app_client, monkeypatch):
    register(app_client, "flow@example.com")
    document = upload_notes(app_client)
    prompts = stub_model(monkeypatch)

    summary_response = app_client.post(
        "/api/ai/summary",
        json={"document_id": document["id"], "summary_type": "detailed"},
    )
    assert summary_response.status_code == 200, summary_response.text
    summary = summary_response.json()
    assert "Overview" in summary["content"]
    assert summary["summary_type"] == "detailed"

    summary_prompt = prompts[-1]
    assert "Source text" in summary_prompt
    assert "glucose" in summary_prompt
    assert "Not covered in this document" in summary_prompt

    quiz_response = app_client.post(
        "/api/ai/quiz",
        json={
            "document_ids": [document["id"]],
            "question_types": ["multiple_choice", "short_answer", "fill_in_blank", "essay"],
            "difficulty": "hard",
            "num_questions": 6,
        },
    )
    assert quiz_response.status_code == 200, quiz_response.text
    quiz = quiz_response.json()
    questions = quiz["quiz_data"]["questions"]

    # The duplicate, the unsupported type and the missing topic fallback are handled here.
    assert len(questions) == 3
    assert [question["type"] for question in questions] == ["multiple_choice", "short_answer", "fill_in_blank"]
    assert [question["topic"] for question in questions] == ["Photosynthesis", "Chlorophyll", "Chlorophyll"]
    assert all(question.get("explanation") for question in questions)

    quiz_prompt = prompts[-1]
    assert "glucose" in quiz_prompt
    assert "no duplicates" in quiz_prompt.lower()
    assert '"topic"' in quiz_prompt

    answers = {"0": "Glucose and oxygen", "1": "Chlorophyll", "2": "water"}
    result_response = app_client.post(f"/api/quizzes/{quiz['id']}/results", json={"answers": answers})
    assert result_response.status_code == 200, result_response.text
    result = result_response.json()

    assert result["saved"] is True
    assert result["total_questions"] == 3
    assert result["correct"] == 3
    assert result["accuracy_percent"] == 100
    assert all(row["is_correct"] for row in result["questions"])

    performance = app_client.get("/api/progress/quiz-performance").json()
    assert performance["attempts"] == 1
    assert performance["accuracy_percent"] == 100
    assert performance["weak_topics"] == []

    stats = app_client.get("/api/progress/stats").json()
    assert stats["quizzes_taken"] == 1
    assert stats["quizzes_generated"] == 1
    assert stats["quiz_accuracy_percent"] == 100
    assert stats["documents_uploaded"] == 1

    summary_again = app_client.post(
        "/api/ai/summary",
        json={"document_id": document["id"], "summary_type": "detailed"},
    )
    assert summary_again.json()["content"] == summary["content"]


def test_progress_persists_across_logout_and_login(app_client, monkeypatch):
    register(app_client, "persist@example.com")
    document = upload_notes(app_client)
    stub_model(monkeypatch)

    quiz = app_client.post(
        "/api/ai/quiz",
        json={"document_ids": [document["id"]], "question_types": ["multiple_choice"], "difficulty": "medium", "num_questions": 5},
    ).json()
    app_client.post(f"/api/quizzes/{quiz['id']}/results", json={"answers": {"0": "B"}})

    # A session earlier today, so the streak assertion is timezone-safe and not date-dependent.
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    logged_activity = app_client.post(
        "/api/progress/log-activity",
        json={
            "started_at": today_start.isoformat().replace("+00:00", "Z"),
            "ended_at": (today_start + timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
            "duration_minutes": 30,
            "session_type": "study",
        },
    )
    assert logged_activity.status_code == 200, logged_activity.text

    app_client.post("/api/auth/logout")
    assert app_client.get("/api/progress/stats").status_code == 401

    login = app_client.post("/api/auth/login", json={"email": "persist@example.com", "password": "pw123456"})
    assert login.status_code == 200, login.text

    stats = app_client.get("/api/progress/stats").json()
    assert stats["quizzes_taken"] == 1
    assert stats["total_study_minutes"] == 30
    assert stats["current_streak"] == 1
    assert stats["weekly_summary"]["total_days"] == 7


def test_quiz_results_and_documents_are_isolated_between_users(app_client, monkeypatch):
    register(app_client, "owner@example.com")
    document = upload_notes(app_client)
    stub_model(monkeypatch)
    quiz = app_client.post(
        "/api/ai/quiz",
        json={"document_ids": [document["id"]], "question_types": ["multiple_choice"], "difficulty": "medium", "num_questions": 5},
    ).json()

    other_client = TestClient(backend_server.app, headers={"Origin": "http://testserver"})
    register(other_client, "intruder@example.com")

    assert other_client.get(f"/api/documents/{document['id']}").status_code == 404
    assert other_client.post(f"/api/quizzes/{quiz['id']}/results", json={"answers": {"0": "A"}}).status_code == 404
    assert other_client.get("/api/progress/quiz-performance").json()["attempts"] == 0


def test_forgot_password_response_is_identical_for_known_and_unknown_accounts(app_client, monkeypatch):
    register(app_client, "known@example.com")
    monkeypatch.setattr(backend_server, "RESEND_API_KEY", "")

    known = app_client.post("/api/auth/forgot-password", json={"email": "known@example.com"})
    unknown = app_client.post("/api/auth/forgot-password", json={"email": "missing@example.com"})

    assert known.status_code == 200
    assert unknown.status_code == 200
    assert known.json() == unknown.json()
    assert "known@example.com" not in json.dumps(known.json())
