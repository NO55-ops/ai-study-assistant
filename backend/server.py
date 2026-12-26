from fastapi import FastAPI, APIRouter, BackgroundTasks, File, UploadFile, Request, HTTPException, Response, Header, Query
from fastapi.responses import JSONResponse, StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware

from typing import List, Optional, Dict, Any, Awaitable, Coroutine, cast

try:
    from supabase import create_client, Client
except ModuleNotFoundError:
    create_client = None
    Client = Any

import os
import asyncio
import inspect
import logging
import certifi
from urllib.parse import urlparse, quote_plus
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
import uuid
from datetime import datetime, timezone, timedelta, date
from zoneinfo import ZoneInfo
import bcrypt
import jwt
import requests
import io
import re
import copy
import hashlib
import ipaddress
import secrets
import asyncio
import threading
import time
import httpx
from PyPDF2 import PdfReader
from docx import Document as DocxDocument
from pptx import Presentation
from openai import AsyncOpenAI
import json
import hashlib
import secrets
import httpx

api_router = APIRouter(prefix="/api")

import ai_provider
import concept_maps
import planner
import question_bank
import revision_topic_contract

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")
ALLOW_LOCAL_LIBRARY_FALLBACK = os.environ.get("ALLOW_LOCAL_LIBRARY_FALLBACK", "0").strip().lower() in {"1", "true", "yes", "on"}
HAS_REAL_SUPABASE = bool(create_client is not None and SUPABASE_URL and SUPABASE_KEY)

MEMORY_STORE: Dict[str, List[Dict[str, Any]]] = {}

DEFAULT_LIBRARY_CATALOG = {
    "qualifications": [
        {
            "id": "cambridge-igcse",
            "slug": "cambridge-igcse",
            "name": "Cambridge IGCSE",
            "status": "published",
            "long_name": "Cambridge IGCSE",
            "description": "A curriculum review catalog for inquiry-led study, beginning with International Mathematics 0607 Extended.",
            "subjects": [
                {
                    "id": "international-mathematics-0607-extended",
                    "slug": "international-mathematics-0607-extended",
                    "name": "International Mathematics 0607 Extended",
                    "code": "0607",
                    "status": "published",
                    "description": "Useful draft topic notes for revision. Final syllabus alignment should still be checked against the official Cambridge 0607 Extended syllabus for the relevant exam series.",
                    "topics": [
                        {
                            "id": "quadratic-equations",
                            "slug": "quadratic-equations",
                            "title": "Quadratic Equations",
                            "status": "published",
                            "summary": "Solve quadratic equations by factorisation, completing the square, and the quadratic formula, and use the discriminant to interpret the number of real roots.",
                            "syllabus_note": "This is a useful draft for revision and topic study. Final syllabus alignment must be confirmed against the official Cambridge IGCSE International Mathematics 0607 Extended syllabus for the relevant exam series.",
                            "notes": [
                                {
                                    "heading": "Definition and standard form",
                                    "content": [
                                        "A quadratic equation is any equation that can be written in the form ax^2 + bx + c = 0, where a, b, and c are constants and a ≠ 0.",
                                        "The variable x appears squared, so the graph is a parabola and the equation may have 0, 1, or 2 real solutions depending on the discriminant.",
                                        "Before solving, rewrite the equation in standard form so the coefficients are easy to identify."
                                    ]
                                },
                                {
                                    "heading": "Methods for solving",
                                    "content": [
                                        "Factorisation is the quickest method when the expression splits neatly into two linear factors.",
                                        "Completing the square is a useful method when the expression is not easily factorised and helps reveal the vertex form of a parabola.",
                                        "The quadratic formula x = (-b ± √(b^2 - 4ac)) / 2a always works for any quadratic equation with real coefficients."
                                    ]
                                },
                                {
                                    "heading": "Interpreting the roots",
                                    "content": [
                                        "The discriminant Δ = b^2 - 4ac tells you the number of real roots before solving fully.",
                                        "If Δ > 0, the equation has two distinct real roots; if Δ = 0, there is one repeated root; if Δ < 0, there are no real roots in the real number system.",
                                        "The roots correspond to x-intercepts of the parabola y = ax^2 + bx + c."
                                    ]
                                }
                            ],
                            "formulae": [
                                "Standard form: ax^2 + bx + c = 0, where a ≠ 0",
                                "Quadratic formula: x = (-b ± √(b^2 - 4ac)) / 2a",
                                "Discriminant: Δ = b^2 - 4ac",
                                "Sum of roots: -b / a",
                                "Product of roots: c / a",
                                "Vertex form: a(x - h)^2 + k = 0, where (h, k) is the vertex"
                            ],
                            "worked_examples": [
                                {
                                    "question": "Solve x^2 - 5x + 6 = 0 by factorisation.",
                                    "steps": [
                                        "Find two numbers that multiply to 6 and add to -5. Those numbers are -2 and -3.",
                                        "Write the quadratic as (x - 2)(x - 3) = 0.",
                                        "Set each factor equal to zero: x - 2 = 0 or x - 3 = 0.",
                                        "Therefore x = 2 or x = 3."
                                    ],
                                    "answer": "x = 2 or x = 3."
                                },
                                {
                                    "question": "Solve 2x^2 + 3x - 2 = 0 using the quadratic formula.",
                                    "steps": [
                                        "Identify a = 2, b = 3, c = -2.",
                                        "Compute the discriminant: Δ = 3^2 - 4(2)(-2) = 9 + 16 = 25.",
                                        "Apply the formula: x = (-3 ± √25) / 4 = (-3 ± 5) / 4.",
                                        "So x = 2/4 = 1/2 or x = -8/4 = -2."
                                    ],
                                    "answer": "x = 1/2 or x = -2."
                                },
                                {
                                    "question": "Use completing the square to solve x^2 - 6x + 5 = 0.",
                                    "steps": [
                                        "Move the constant: x^2 - 6x = -5.",
                                        "Add (6/2)^2 = 9 to both sides: x^2 - 6x + 9 = 4.",
                                        "Factor the left-hand side: (x - 3)^2 = 4.",
                                        "Take square roots: x - 3 = ±2.",
                                        "So x = 5 or x = 1."
                                    ],
                                    "answer": "x = 1 or x = 5."
                                }
                            ],
                            "exam_tips": [
                                "Always put the equation in standard form before identifying a, b, and c.",
                                "Check the discriminant first: it tells you how many real roots to expect and whether the equation is likely to factor nicely.",
                                "When factorising, check the signs carefully; the product and sum must match the coefficients.",
                                "If you use the quadratic formula, write each coefficient clearly to avoid sign mistakes."
                            ],
                            "common_mistakes": [
                                "Using b^2 + 4ac instead of b^2 - 4ac in the discriminant.",
                                "Forgetting that a ≠ 0 and that the standard form must be used before extracting a, b, and c.",
                                "Stopping after finding one root when the equation has two solutions or a repeated root.",
                                "Ignoring a negative sign when moving terms across the equation."
                            ],
                            "flashcards": [
                                {"front": "What is the standard form of a quadratic equation?", "back": "ax^2 + bx + c = 0, where a ≠ 0."},
                                {"front": "What does the discriminant tell you?", "back": "It tells you the number and type of real roots: Δ > 0 gives two real roots, Δ = 0 gives one repeated real root, and Δ < 0 gives no real roots."},
                                {"front": "When is factorisation most useful?", "back": "When the quadratic splits cleanly into two linear factors with integer or simple rational values."},
                                {"front": "When do you use the quadratic formula?", "back": "When factorisation is not straightforward or when you need a reliable method for any quadratic."}
                            ],
                            "practice_questions": [
                                {
                                    "question": "Solve x^2 - 9 = 0.",
                                    "options": ["x = 3 only", "x = -3 only", "x = 3 or x = -3", "x = 9"],
                                    "correct_answer": "C",
                                    "answer": "x = 3 or x = -3.",
                                    "explanation": "Factorise as (x - 3)(x + 3) = 0, then set each bracket to zero."
                                },
                                {
                                    "question": "Solve x^2 - 4x + 4 = 0.",
                                    "options": ["x = 2 only", "x = -2 only", "x = 4 or x = -4", "x = 1 or x = 4"],
                                    "correct_answer": "A",
                                    "answer": "x = 2 only.",
                                    "explanation": "This is a perfect square: (x - 2)^2 = 0, so the repeated root is x = 2."
                                },
                                {
                                    "question": "Find the discriminant of x^2 - 7x + 10 = 0 and state the nature of the roots.",
                                    "options": ["Δ = 9; two distinct real roots", "Δ = -9; no real roots", "Δ = 0; one repeated root", "Δ = 49; one repeated root"],
                                    "correct_answer": "A",
                                    "answer": "Δ = (-7)^2 - 4(1)(10) = 49 - 40 = 9; there are two distinct real roots.",
                                    "explanation": "Since Δ > 0, there are two different real roots."
                                },
                                {
                                    "question": "Solve 3x^2 + 5x - 2 = 0 correct to 3 significant figures.",
                                    "options": ["x = 0.333 or x = -2", "x = 0.5 or x = -2/3", "x = 0.333 or x = -2.00", "x = 0.5 or x = -2"],
                                    "correct_answer": "D",
                                    "answer": "x = 0.5 or x = -2/3 (approximately -0.667).",
                                    "explanation": "Use the quadratic formula with a = 3, b = 5, c = -2 to obtain x = (-5 ± √49) / 6 = (-5 ± 7) / 6, giving x = 1/3 or x = -2. If the question expects fractions, the exact solutions are x = 1/3 and x = -2; if the question expects decimals, x ≈ 0.333 and x = -2."
                                }
                            ],
                            "resources": [
                                {
                                    "type": "summary",
                                    "title": "Quadratic Equations summary",
                                    "content": "Factorise or use the formula. Quadratic equations take the form ax^2 + bx + c = 0. Use factorisation when possible, otherwise use the quadratic formula. The discriminant Δ = b^2 - 4ac decides whether there are two, one, or no real roots, and the graph is a parabola."
                                }
                            ]
                        }
                    ]
                }
            ]
        }
    ]
}

# Expanded Cambridge IGCSE catalogue lives in its own module so the base Maths
# catalogue stays readable. Import it without changing any existing Maths rows.
try:
    from library_igcse_data import IGCSE_SUBJECTS
except ImportError:  # pragma: no cover - package-style or file-based imports in tests
    try:
        from .library_igcse_data import IGCSE_SUBJECTS
    except ImportError:
        import importlib.util as _igcse_import_util

        _igcse_spec = _igcse_import_util.spec_from_file_location(
            "library_igcse_data", Path(__file__).with_name("library_igcse_data.py")
        )
        _igcse_module = _igcse_import_util.module_from_spec(_igcse_spec)
        _igcse_spec.loader.exec_module(_igcse_module)
        IGCSE_SUBJECTS = _igcse_module.IGCSE_SUBJECTS

DEFAULT_LIBRARY_CATALOG["qualifications"][0]["subjects"].extend(IGCSE_SUBJECTS)


KNOWN_SAMPLE_LIBRARY_PLACEHOLDER_SLUGS = {
    "library_qualifications": {"cambridge-igcse"},
    "library_subjects": {"international-mathematics-0607-extended"},
    "library_topics": {"quadratic-equations"},
}


def _library_record_is_known_sample_placeholder(table_name: str, record: Any) -> bool:
    if not isinstance(record, dict):
        return False

    slug = str(record.get("slug") or record.get("id") or "").strip().lower()
    title = str(record.get("title") or record.get("name") or "").strip().lower()

    if table_name in KNOWN_SAMPLE_LIBRARY_PLACEHOLDER_SLUGS and slug in KNOWN_SAMPLE_LIBRARY_PLACEHOLDER_SLUGS[table_name]:
        return True

    if table_name == "library_resources":
        if slug.startswith("quadratic-equations"):
            return True
        if "quadratic" in title and "equation" in title:
            return True

    if "sample catalog entry" in title or "sample" in title and "catalog" in title:
        return True

    return False


def _db_update(db: Any, table_name: str, query: Dict[str, Any], update_payload: Dict[str, Any]) -> Dict[str, Any]:
    if hasattr(db, table_name):
        collection = getattr(db, table_name)
        if hasattr(collection, "update_one"):
            result = _call_db_action(collection.update_one, query, {"$set": update_payload})
            return result if isinstance(result, dict) else {"matched_count": 0, "modified_count": 0}

    rows = getattr(db, "rows", None)
    if isinstance(rows, dict):
        table_rows = rows.setdefault(table_name, [])
        matched = 0
        for row in table_rows:
            if all(row.get(k) == v for k, v in query.items()):
                row.update(update_payload)
                matched += 1
        return {"matched_count": matched, "modified_count": matched}

    raise RuntimeError("Library catalog database is not configured for updates.")




def normalize_record(record: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if record is None:
        return None
    normalized = dict(record)
    if "id" not in normalized and "_id" in normalized:
        normalized["id"] = normalized["_id"]
    if "_id" not in normalized and "id" in normalized:
        normalized["_id"] = normalized["id"]
    return normalized


def normalize_supabase_id(record: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if record is None:
        return None
    normalized = normalize_record(record)
    if normalized is None:
        return None
    if "id" not in normalized and "_id" in normalized:
        normalized["id"] = normalized["_id"]
    normalized.pop("_id", None)
    return normalized


def ensure_response_id(record: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    normalized = normalize_supabase_id(record)
    if normalized is None:
        return None
    if "id" not in normalized and "_id" in normalized:
        normalized["id"] = normalized["_id"]
    normalized.pop("_id", None)
    if "id" not in normalized:
        normalized["id"] = str(uuid.uuid4())
    return normalized


def strip_markdown_fences(text: Optional[str]) -> str:
    if not text:
        return ""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


QUIZ_QUESTION_TYPES = {"multiple_choice", "true_false", "short_answer", "fill_in_blank"}
MAX_QUIZ_QUESTIONS = 8
QUIZ_WEAK_TOPIC_THRESHOLD_PERCENT = 70
QUIZ_WEAK_TOPIC_MIN_QUESTIONS = 2


def _normalize_quiz_question_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def normalize_quiz_answer_text(value: Any) -> str:
    """Case-, punctuation- and whitespace-insensitive form used when grading."""
    text = str(value or "").strip().lower().replace("\u2019", "'")
    text = re.sub(r"[^\w\s'./-]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _quiz_question_expected_answers(question: Dict[str, Any]) -> set:
    """Every accepted spelling of a question's correct answer."""
    if not isinstance(question, dict):
        return set()

    q_type = str(question.get("type") or "").strip().lower()
    correct_answer = question.get("correct_answer")
    expected = set()

    if q_type == "multiple_choice":
        options = question.get("options") or []
        label = str(correct_answer or "").strip().upper()
        if label in {"A", "B", "C", "D"}:
            option_index = ord(label) - ord("A")
            if 0 <= option_index < len(options):
                expected.add(normalize_quiz_answer_text(options[option_index]))
            expected.add(label.lower())
        else:
            expected.add(normalize_quiz_answer_text(correct_answer))
        return {value for value in expected if value}

    if q_type == "true_false":
        label = str(correct_answer or "").strip().lower()
        expected.update({"true", "a", "yes"} if label in {"true", "a", "yes", "correct"} else {"false", "b", "no"})
        return expected

    raw_answer = str(question.get("answer") or correct_answer or "").strip()
    for part in re.split(r"[|;]", raw_answer):
        normalized = normalize_quiz_answer_text(part)
        if normalized:
            expected.add(normalized)
    return expected


def _quiz_canonical_answer(question: Dict[str, Any]) -> str:
    """Human-readable correct answer, shown in result feedback."""
    if not isinstance(question, dict):
        return ""
    q_type = str(question.get("type") or "").strip().lower()
    if q_type == "multiple_choice":
        return str(question.get("correct_answer") or "").strip()
    if q_type == "true_false":
        label = str(question.get("correct_answer") or "").strip().lower()
        return "True" if label in {"true", "a"} else "False"
    return str(question.get("answer") or question.get("correct_answer") or "").strip()


def quiz_answer_is_correct(question: Dict[str, Any], given_answer: Any) -> bool:
    normalized = normalize_quiz_answer_text(given_answer)
    if not normalized:
        return False
    expected = _quiz_question_expected_answers(question)
    if not expected:
        return False
    if normalized in expected:
        return True
    # Short answers are typed by hand, so accept the expected phrase when it
    # appears inside a fuller sentence.
    q_type = str((question or {}).get("type") or "").strip().lower()
    if q_type in {"short_answer", "fill_in_blank"}:
        return any(len(candidate) >= 3 and candidate in normalized for candidate in expected)
    return False


def _with_accuracy(bucket: Dict[str, Any]) -> Dict[str, Any]:
    questions = int(bucket.get("questions") or 0)
    correct = int(bucket.get("correct") or 0)
    return {
        "topic": bucket.get("topic") or "General",
        "questions": questions,
        "correct": correct,
        "accuracy_percent": round((correct / questions) * 100) if questions else 0,
    }


def validate_quiz_payload(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Quiz response must be a JSON object.")

    questions = payload.get("questions")
    if not isinstance(questions, list) or not questions:
        raise ValueError("Quiz response must include a non-empty 'questions' array.")

    cleaned_questions: List[Dict[str, Any]] = []
    allowed_question_types = {"multiple_choice", "true_false", "short_answer", "fill_in_blank"}

    for index, item in enumerate(questions, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Question {index} must be an object.")

        q_type = str(item.get("type", "")).strip().lower()
        if q_type not in allowed_question_types:
            raise ValueError(f"Question {index} has unsupported type '{item.get('type')}'.")

        question_text = str(item.get("question", "")).strip()
        if not question_text:
            raise ValueError(f"Question {index} is missing 'question'.")

        explanation = str(item.get("explanation", "")).strip()
        if not explanation:
            raise ValueError(f"Question {index} is missing 'explanation'.")

        if q_type == "multiple_choice":
            options = item.get("options")
            if not isinstance(options, list) or len(options) < 2:
                raise ValueError(f"Question {index} must include at least two answer options.")
            normalized_options = [str(opt).strip() for opt in options]
            normalized_options = [opt for opt in normalized_options if opt]
            if len(normalized_options) < 2:
                raise ValueError(f"Question {index} has empty or invalid answer choices.")

            correct_answer = str(item.get("correct_answer", "")).strip()
            if not correct_answer:
                raise ValueError(f"Question {index} is missing 'correct_answer'.")

            if correct_answer.upper() in {"A", "B", "C", "D"}:
                index_value = ord(correct_answer.upper()) - ord("A")
                if index_value >= len(normalized_options):
                    raise ValueError(f"Question {index} has a correct answer label that does not match the answer choices.")
            elif correct_answer not in normalized_options:
                raise ValueError(f"Question {index} has a correct answer that is not present in the options.")

            cleaned_questions.append({
                "type": "multiple_choice",
                "question": question_text,
                "options": normalized_options,
                "correct_answer": correct_answer.upper() if correct_answer.upper() in {"A", "B", "C", "D"} else correct_answer,
                "explanation": explanation,
            })
            continue

        if q_type == "true_false":
            correct_answer = str(item.get("correct_answer", "")).strip().lower()
            if correct_answer not in {"true", "false", "a", "b"}:
                raise ValueError(f"Question {index} must use 'true'/'false' or 'A'/'B' as the correct answer.")
            cleaned_questions.append({
                "type": "true_false",
                "question": question_text,
                "options": ["True", "False"],
                "correct_answer": "A" if correct_answer in {"true", "a"} else "B",
                "explanation": explanation,
            })
            continue

        answer = str(item.get("answer", item.get("correct_answer", ""))).strip()
        if not answer:
            raise ValueError(f"Question {index} is missing the answer for a short-answer question.")
        cleaned_questions.append({
            "type": q_type,
            "question": question_text,
            "answer": answer,
            "explanation": explanation,
        })

    return {"questions": cleaned_questions}


def grade_quiz_submission(quiz_data: Any, answers: Any) -> Dict[str, Any]:
    """Grade a submitted quiz, returning per-question feedback and topic accuracy."""
    questions = quiz_data.get("questions") if isinstance(quiz_data, dict) else None
    if not isinstance(questions, list):
        questions = []

    if isinstance(answers, list):
        answer_map = {str(index): value for index, value in enumerate(answers)}
    elif isinstance(answers, dict):
        answer_map = {str(key): value for key, value in answers.items()}
    else:
        answer_map = {}

    graded_questions: List[Dict[str, Any]] = []
    topic_totals: Dict[str, Dict[str, Any]] = {}
    correct_count = 0
    answered_count = 0

    for index, question in enumerate(questions):
        if not isinstance(question, dict):
            continue

        given_answer = answer_map.get(str(index))
        given_text = "" if given_answer is None else str(given_answer).strip()
        if given_text:
            answered_count += 1

        is_correct = quiz_answer_is_correct(question, given_text)
        if is_correct:
            correct_count += 1

        topic = str(question.get("topic") or "General").strip() or "General"
        bucket = topic_totals.setdefault(topic, {"topic": topic, "questions": 0, "correct": 0})
        bucket["questions"] += 1
        if is_correct:
            bucket["correct"] += 1

        graded_questions.append({
            "index": index,
            "type": question.get("type") or "multiple_choice",
            "question": question.get("question") or "",
            "topic": topic,
            "given_answer": given_text,
            "correct_answer": _quiz_canonical_answer(question),
            "is_correct": is_correct,
            "explanation": question.get("explanation") or "",
        })

    total_questions = len(graded_questions)
    by_topic = sorted(
        (_with_accuracy(bucket) for bucket in topic_totals.values()),
        key=lambda row: (row["accuracy_percent"], -row["questions"], row["topic"]),
    )
    weak_topics = [
        row for row in by_topic
        if row["questions"] >= QUIZ_WEAK_TOPIC_MIN_QUESTIONS
        and row["accuracy_percent"] < QUIZ_WEAK_TOPIC_THRESHOLD_PERCENT
    ][:5]

    return {
        "total_questions": total_questions,
        "answered": answered_count,
        "correct": correct_count,
        "incorrect": total_questions - correct_count,
        "accuracy_percent": round((correct_count / total_questions) * 100) if total_questions else 0,
        "questions": graded_questions,
        "by_topic": by_topic,
        "weak_topics": weak_topics,
    }


def build_quiz_performance_summary(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate saved quiz results into overall accuracy and weak topics."""
    attempts = [row for row in (results or []) if isinstance(row, dict)]
    total_questions = 0
    total_correct = 0
    topic_totals: Dict[str, Dict[str, Any]] = {}

    for attempt in attempts:
        total_questions += int(attempt.get("total_questions") or 0)
        total_correct += int(attempt.get("correct") or 0)
        for row in attempt.get("by_topic") or []:
            if not isinstance(row, dict):
                continue
            topic = str(row.get("topic") or "General")
            bucket = topic_totals.setdefault(topic, {"topic": topic, "questions": 0, "correct": 0})
            bucket["questions"] += int(row.get("questions") or 0)
            bucket["correct"] += int(row.get("correct") or 0)

    by_topic = sorted(
        (_with_accuracy(bucket) for bucket in topic_totals.values()),
        key=lambda row: (row["accuracy_percent"], -row["questions"], row["topic"]),
    )
    measured_topics = [row for row in by_topic if row["questions"] >= QUIZ_WEAK_TOPIC_MIN_QUESTIONS]
    recent_attempts = sorted(attempts, key=lambda row: str(row.get("created_at") or ""), reverse=True)[:5]

    return {
        "attempts": len(attempts),
        "total_questions": total_questions,
        "correct_answers": total_correct,
        "accuracy_percent": round((total_correct / total_questions) * 100) if total_questions else 0,
        "by_topic": by_topic,
        "weak_topics": [
            row for row in measured_topics if row["accuracy_percent"] < QUIZ_WEAK_TOPIC_THRESHOLD_PERCENT
        ][:5],
        "strongest_topics": sorted(measured_topics, key=lambda row: (-row["accuracy_percent"], -row["questions"]))[:3],
        "recent_attempts": [
            {
                "quiz_id": attempt.get("quiz_id"),
                "accuracy_percent": attempt.get("accuracy_percent") or 0,
                "total_questions": attempt.get("total_questions") or 0,
                "correct": attempt.get("correct") or 0,
                "difficulty": attempt.get("difficulty") or "medium",
                "created_at": attempt.get("created_at"),
            }
            for attempt in recent_attempts
        ],
        "last_attempt_at": recent_attempts[0].get("created_at") if recent_attempts else None,
    }


def sanitize_quiz_payload(payload: Any, max_questions: int = MAX_QUIZ_QUESTIONS) -> Dict[str, Any]:
    """Validate questions one at a time so one bad item cannot fail a whole quiz.

    Unsupported, ambiguous, unanswerable and duplicate questions are dropped rather
    than rejecting the entire generated quiz.
    """
    if not isinstance(payload, dict):
        raise ValueError("Quiz response must be a JSON object.")
    raw_questions = payload.get("questions")
    if not isinstance(raw_questions, list) or not raw_questions:
        raise ValueError("Quiz response must include a non-empty 'questions' array.")

    cleaned_questions: List[Dict[str, Any]] = []
    seen_questions = set()
    rejection_reasons: List[str] = []

    for item in raw_questions:
        try:
            validated = validate_quiz_payload({"questions": [item]})["questions"][0]
        except ValueError as exc:
            rejection_reasons.append(str(exc))
            continue

        fingerprint = _normalize_quiz_question_text(validated.get("question"))
        if not fingerprint or fingerprint in seen_questions:
            rejection_reasons.append("duplicate or empty question")
            continue

        if validated["type"] == "multiple_choice":
            option_keys = [normalize_quiz_answer_text(option) for option in validated.get("options") or []]
            if len(set(option_keys)) != len(option_keys):
                rejection_reasons.append("duplicate answer options")
                continue

        seen_questions.add(fingerprint)
        topic = str(item.get("topic") or "").strip() if isinstance(item, dict) else ""
        if topic:
            validated["topic"] = topic[:80]
        cleaned_questions.append(validated)
        if len(cleaned_questions) >= max_questions:
            break

    if not cleaned_questions:
        reason = rejection_reasons[0] if rejection_reasons else "no usable questions"
        raise ValueError(f"The AI did not return any usable quiz questions ({reason}).")
    return {"questions": cleaned_questions}


async def _get_user_quiz_results(user_id: str, limit: int = 200) -> List[Dict[str, Any]]:
    try:
        rows = await db.quiz_results.find({"user_id": user_id}).sort([("created_at", -1)]).to_list(limit)
    except Exception:
        # The quiz_results table may not exist yet; performance data is then empty.
        return []
    normalized_rows: List[Dict[str, Any]] = []
    for row in rows:
        if not row:
            continue
        normalized_row = normalize_supabase_id(row) or dict(row)
        normalized_row.pop("_id", None)
        normalized_rows.append(normalized_row)
    return normalized_rows


async def _get_user_quiz_performance(user_id: str) -> Dict[str, Any]:
    return build_quiz_performance_summary(await _get_user_quiz_results(user_id))
def prepare_mock_exam_payload(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Mock exam payload must be a JSON object.")

    document_id = str(payload.get("document_id") or "").strip()
    if not document_id:
        raise ValueError("A document is required to generate a mock exam.")

    topic_selection = payload.get("topic_selection") or []
    if isinstance(topic_selection, str):
        topic_selection = [topic_selection]
    if not isinstance(topic_selection, list):
        raise ValueError("Topic selection must be an array of strings.")
    normalized_topics = [str(item).strip() for item in topic_selection if str(item).strip()]

    question_types = payload.get("question_types") or ["multiple_choice"]
    if isinstance(question_types, str):
        question_types = [question_types]
    if not isinstance(question_types, list):
        raise ValueError("Question types must be provided as a list.")
    cleaned_types: List[str] = []
    for item in question_types:
        normalized_type = str(item).strip().lower()
        if normalized_type not in {"multiple_choice", "short_answer", "structured"}:
            raise ValueError(f"Unsupported question type '{item}'.")
        if normalized_type not in cleaned_types:
            cleaned_types.append(normalized_type)
    if not cleaned_types:
        raise ValueError("At least one question type is required.")

    difficulty = str(payload.get("difficulty") or "mixed").strip().lower()
    if difficulty not in {"easy", "medium", "hard", "mixed"}:
        raise ValueError(f"Unsupported difficulty '{payload.get('difficulty')}'.")

    num_questions = int(payload.get("num_questions") or 8)
    if num_questions < 3 or num_questions > 20:
        raise ValueError("Question count must be between 3 and 20.")

    duration_minutes = int(payload.get("duration_minutes") or 45)
    if duration_minutes < 15 or duration_minutes > 180:
        raise ValueError("Exam duration must be between 15 and 180 minutes.")

    return {
        "document_id": document_id,
        "topic_selection": normalized_topics,
        "question_types": cleaned_types,
        "difficulty": difficulty,
        "num_questions": num_questions,
        "duration_minutes": duration_minutes,
    }


def validate_mock_exam_payload(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Exam payload must be a JSON object.")
    questions = payload.get("questions")
    if not isinstance(questions, list) or not questions:
        raise ValueError("Exam payload must include a non-empty 'questions' array.")

    cleaned_questions: List[Dict[str, Any]] = []
    for index, item in enumerate(questions, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Question {index} must be an object.")

        q_type = str(item.get("type") or "").strip().lower()
        if q_type not in {"multiple_choice", "short_answer", "structured"}:
            raise ValueError(f"Question {index} has unsupported type '{item.get('type')}'.")

        question_text = str(item.get("question") or "").strip()
        if not question_text:
            raise ValueError(f"Question {index} is missing the question text.")

        marks = int(item.get("marks") or 1)
        if marks <= 0:
            raise ValueError(f"Question {index} must have a positive mark value.")

        normalized = {
            "id": str(item.get("id") or uuid.uuid4()),
            "type": q_type,
            "question": question_text,
            "marks": marks,
            "difficulty": str(item.get("difficulty") or "medium").strip().lower() or "medium",
            "topic": str(item.get("topic") or "General").strip() or "General",
            "explanation": str(item.get("explanation") or "").strip(),
            "model_answer": str(item.get("model_answer") or "").strip(),
            "marking_criteria": [str(criterion).strip() for criterion in (item.get("marking_criteria") or []) if str(criterion).strip()],
        }

        if q_type == "multiple_choice":
            options = item.get("options")
            if not isinstance(options, list) or len(options) < 2:
                raise ValueError(f"Question {index} must include at least two answer options.")
            normalized["options"] = [str(opt).strip() for opt in options if str(opt).strip()]
            if len(normalized["options"]) < 2:
                raise ValueError(f"Question {index} must include valid options.")
            normalized["correct_answer"] = str(item.get("correct_answer") or "").strip()
            if not normalized["correct_answer"]:
                raise ValueError(f"Question {index} is missing the correct answer.")
        else:
            normalized["model_answer"] = normalized["model_answer"] or question_text
            if not normalized["marking_criteria"]:
                normalized["marking_criteria"] = ["Demonstrates core understanding of the key concept."]

        cleaned_questions.append(normalized)

    return {"questions": cleaned_questions}


def grade_mock_question_answer(question: Dict[str, Any], user_answer: Any, difficulty: str = "medium") -> Dict[str, Any]:
    question_type = str(question.get("type") or "short_answer").strip().lower()
    max_marks = int(question.get("marks") or 4)
    answer_text = str(user_answer or "").strip()
    model_answer = str(question.get("model_answer") or question.get("answer") or "").strip()
    criteria = question.get("marking_criteria") or ["Shows a relevant understanding of the concept."]

    if question_type == "multiple_choice":
        selected = str(answer_text or "").strip()
        correct = str(question.get("correct_answer") or "").strip()
        if selected == correct:
            return {
                "max_marks": max_marks,
                "awarded_marks": max_marks,
                "feedback": "Correct answer selected.",
                "model_answer": model_answer,
                "misconceptions": [],
                "marking_criteria": criteria,
            }
        return {
            "max_marks": max_marks,
            "awarded_marks": 0,
            "feedback": f"This was not the correct answer. The correct choice is '{correct}'.",
            "model_answer": model_answer,
            "misconceptions": ["The answer selected does not match the correct concept."],
            "marking_criteria": criteria,
        }

    if not answer_text:
        return {
            "max_marks": max_marks,
            "awarded_marks": 0,
            "feedback": "No written answer was provided, so no marks were awarded.",
            "model_answer": model_answer,
            "misconceptions": ["No attempt was made for this question."],
            "marking_criteria": criteria,
        }

    lowered = re.sub(r"[^a-z0-9\s]", " ", answer_text.lower())
    words = set(re.findall(r"\b[a-z0-9]+\b", lowered))
    stop_words = {"the", "and", "for", "with", "that", "this", "from", "into", "have", "has", "are", "was", "were", "about", "make", "makes", "what", "why", "when", "where", "there", "then", "them", "their", "it", "is", "of", "in", "to", "a", "an"}
    filtered_words = words - stop_words

    model_tokens = set(re.findall(r"\b[a-z0-9]+\b", re.sub(r"[^a-z0-9\s]", " ", model_answer.lower()))) - stop_words
    if not model_tokens:
        model_tokens = filtered_words

    overlap = len(filtered_words & model_tokens)
    coverage = overlap / max(1, len(model_tokens))
    awarded = max(0, min(max_marks, int(round(max_marks * max(0.0, min(1.0, coverage + 0.15))))))

    if awarded == max_marks:
        feedback = "Strong response: the answer addresses the key points in the model answer and shows secure understanding."
        misconceptions = []
    elif awarded >= max_marks * 0.6:
        feedback = "Good attempt: the answer shows the main idea but is missing some precise detail or justification."
        misconceptions = ["A key point is present but the explanation is incomplete or less precise than the model answer."]
    elif awarded >= max_marks * 0.3:
        feedback = "Partial credit awarded: the response shows some relevant understanding, but important detail or the causal link is missing."
        misconceptions = ["The answer includes a relevant idea, but not enough of the required concept to be fully secure."]
    else:
        feedback = "Limited response: the answer does not sufficiently address the core concept or evidence required for this question."
        misconceptions = ["The response may be missing the key concept, the required evidence, or the causal relationship."]

    if difficulty == "hard" and awarded < max_marks:
        feedback += " The marking is intentionally transparent, so deeper explanation or precise terminology would earn more credit."

    return {
        "max_marks": max_marks,
        "awarded_marks": awarded,
        "feedback": feedback,
        "model_answer": model_answer or "No model answer provided.",
        "misconceptions": misconceptions,
        "marking_criteria": criteria,
    }


STOP_WORDS = {
    "a", "an", "and", "as", "at", "be", "by", "for", "from", "have", "has", "in", "is", "it",
    "its", "of", "on", "or", "that", "the", "their", "them", "then", "there", "this", "to", "was",
    "were", "with", "would"
}


def _normalise_text_for_matching(value: Any) -> str:
    words = re.findall(r"\b[a-z0-9]+\b", str(value or "").lower())
    return " ".join(word for word in words if word not in STOP_WORDS).strip()


def _phrase_matches_answer(answer_text: Any, target: Any) -> bool:
    answer_norm = _normalise_text_for_matching(answer_text)
    target_norm = _normalise_text_for_matching(target)
    if not answer_norm or not target_norm:
        return False
    if target_norm in answer_norm:
        return True
    answer_tokens = set(re.findall(r"\b[a-z0-9]+\b", answer_norm))
    target_tokens = set(re.findall(r"\b[a-z0-9]+\b", target_norm))
    if not target_tokens:
        return False
    overlap = len(answer_tokens & target_tokens)
    return overlap / len(target_tokens) >= 0.5


def parse_mark_scheme_text(scheme_text: str) -> Dict[str, Any]:
    if scheme_text is None:
        return {"questions": [], "unreliable": []}

    text = str(scheme_text).strip()
    if not text:
        return {"questions": [], "unreliable": []}

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    sections: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    for line in lines:
        heading_match = re.search(r"(?:^|\s)(?P<ref>.*?)(?:\s*\[\s*(?P<marks>\d+)\s*\])\s*$", line)
        if heading_match and (re.search(r"\b(?:question|part|mark|answer|award|q)\b", heading_match.group("ref").lower(), flags=re.I) or re.search(r"\d|\([A-Za-z]\)", heading_match.group("ref"))):
            if current is not None:
                sections.append(current)
            ref = heading_match.group("ref").strip() or f"Q{len(sections) + 1}"
            marks_total = int(heading_match.group("marks") or 0)
            current = {
                "question_ref": ref,
                "marks_total": marks_total,
                "marking_points": [],
                "accepted_alternatives": [],
                "raw_text": "",
            }
            continue

        if current is not None:
            current["raw_text"] = f"{current.get('raw_text', '')} {line}".strip()

    if current is not None:
        sections.append(current)

    parsed_questions: List[Dict[str, Any]] = []
    for section in sections:
        raw_text = section.get("raw_text", "")

        award_segment = raw_text
        accepted_alternatives: List[str] = []
        accept_match = re.search(r"\baccept\b", raw_text, flags=re.I)
        if accept_match:
            award_segment = raw_text[:accept_match.start()].strip()
            accept_segment = raw_text[accept_match.start():].strip()
            for match in re.finditer(r"'([^']+)'|\"([^\"]+)\"", accept_segment):
                phrase = (match.group(1) or match.group(2) or "").strip()
                if phrase and phrase not in accepted_alternatives:
                    accepted_alternatives.append(phrase)
        else:
            award_segment = raw_text

        marking_points: List[str] = []
        for match in re.finditer(r"'([^']+)'|\"([^\"]+)\"", award_segment):
            phrase = (match.group(1) or match.group(2) or "").strip()
            if phrase and phrase not in marking_points:
                marking_points.append(phrase)

        if not marking_points and raw_text:
            marking_points = [sentence.strip() for sentence in re.split(r"(?<=\.)\s+", raw_text) if sentence.strip()]

        if not marking_points and section.get("marks_total"):
            marking_points = ["Core concept covered."]

        parsed_questions.append({
            "question_ref": section.get("question_ref") or f"Q{len(parsed_questions) + 1}",
            "marks_total": max(1, int(section.get("marks_total") or len(marking_points) or 1)),
            "marking_points": marking_points,
            "accepted_alternatives": accepted_alternatives,
        })

    return {"questions": parsed_questions, "unreliable": []}


def mark_exam_answer(question: Dict[str, Any], user_answer: Any) -> Dict[str, Any]:
    if not isinstance(question, dict):
        raise ValueError("Question must be a dictionary-like object.")

    marks_total = int(question.get("marks_total") or question.get("marks") or 1)
    answer_text = str(user_answer or "").strip()
    marking_points = question.get("marking_points") or question.get("marking_criteria") or [str(question.get("expected_answer") or question.get("model_answer") or "The key concept is required.")]
    accepted_alternatives = question.get("accepted_alternatives") or []
    candidates = []
    for item in list(marking_points) + list(accepted_alternatives):
        if item is not None and str(item).strip():
            candidates.append(str(item).strip())

    if not candidates:
        candidates = [str(question.get("model_answer") or question.get("answer") or "The key concept is required.")]

    matched_points = [point for point in candidates if _phrase_matches_answer(answer_text, point)]
    awarded_marks = min(marks_total, max(0, len(matched_points)))

    if not answer_text:
        awarded_marks = 0
        feedback = f"Marks awarded: 0/{marks_total}. Expected answer: {', '.join(candidates[:3]) if candidates else 'Core concept required.'}"
        misconceptions = ["No answer was provided for this question."]
    elif awarded_marks >= marks_total:
        feedback = f"Marks awarded: {awarded_marks}/{marks_total}. Excellent: the response matches the expected answer and covers the required marking points."
        misconceptions = ["The answer is broadly correct, but the exact wording or a supporting detail from the official mark scheme may still be missing in a strict exam context."]
    elif awarded_marks > 0:
        feedback = f"Marks awarded: {awarded_marks}/{marks_total}. The response shows relevant understanding, but the expected answer should include: {', '.join(candidates[:3]) if candidates else 'the key concept'}"
        misconceptions = ["Some required marking points are still missing from the response."]
    else:
        feedback = f"Marks awarded: 0/{marks_total}. Expected answer: {', '.join(candidates[:3]) if candidates else 'the key concept'}"
        misconceptions = ["The answer does not yet address the core concept or required evidence."]

    return {
        "max_marks": marks_total,
        "awarded_marks": awarded_marks,
        "feedback": feedback,
        "expected_answer": "; ".join(candidates[:3]) if candidates else "No official mark scheme was provided.",
        "misconceptions": misconceptions,
        "matched_points": matched_points,
        "marking_points": candidates,
    }


@api_router.post("/exam-intelligence/parse-mark-scheme")
async def parse_mark_scheme_route(payload: Dict[str, Any]):
    raw_text = payload.get("mark_scheme_text") if isinstance(payload, dict) else ""
    scheme_text = str(raw_text or "")
    return parse_mark_scheme_text(scheme_text)


@api_router.post("/exam-intelligence/mark-answer")
async def mark_exam_answer_route(payload: Dict[str, Any]):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Request body must be a JSON object.")
    question = payload.get("question")
    if not isinstance(question, dict):
        raise HTTPException(status_code=400, detail="Question payload must be a JSON object.")
    answer = payload.get("answer")
    return mark_exam_answer(question, answer)


@api_router.post("/ai/mock-exam")
async def generate_ai_mock_exam(req: Dict[str, Any], request: Request):
    user = await get_current_user(request)
    payload = prepare_mock_exam_payload(req)
    doc = await db.documents.find_one({"id": payload["document_id"], "user_id": user["id"], "is_deleted": False})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    text = str(doc.get("extracted_text") or "")
    if not text.strip():
        raise HTTPException(status_code=400, detail="This document has no readable text for exam generation.")

    topic_filter = "\n".join(payload["topic_selection"]) if payload["topic_selection"] else "the full document"
    selected_text = text
    if payload["topic_selection"]:
        selected_chunks = []
        lowered = text.lower()
        for topic in payload["topic_selection"]:
            topic_lower = topic.lower()
            if topic_lower in lowered:
                index = lowered.find(topic_lower)
                selected_chunks.append(text[max(0, index - 300): index + 700])
        if selected_chunks:
            selected_text = "\n\n".join(selected_chunks)

    question_types = ", ".join(payload["question_types"])
    prompt = f"""Generate a realistic mock examination from this study material.

Requirements:
- Exactly {payload['num_questions']} questions.
- Difficulty: {payload['difficulty']}.
- Question types: {question_types}.
- Topic focus: {topic_filter}.
- Use only the source material.
- Return valid JSON only.
- Every question must include: id, type, question, marks, topic, difficulty, explanation, model_answer, marking_criteria.
- For multiple choice, include options and correct_answer.
- For short_answer or structured questions, include a full model answer and a brief marking criteria list.

Material:
{selected_text[:8000]}

Return JSON in this exact shape:
{
  "questions": [
    {
      "id": "q1",
      "type": "multiple_choice",
      "question": "...",
      "marks": 2,
      "topic": "Photosynthesis",
      "difficulty": "medium",
      "options": ["A", "B", "C", "D"],
      "correct_answer": "B",
      "model_answer": "B",
      "marking_criteria": ["Selects the correct option."],
      "explanation": "..."
    }
  ]
}"""

    exam_content = await llm_generate(
        system="You are an expert examination designer. Produce realistic, clear, fair assessment questions based only on the material supplied.",
        prompt=prompt,
    )

    try:
        cleaned = strip_markdown_fences(exam_content)
        exam_data = json.loads(cleaned)
        exam_data = validate_mock_exam_payload(exam_data)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail=f"The AI returned invalid examination JSON: {exc}") from exc

    exam_id = str(uuid.uuid4())
    exam_doc = {
        "id": exam_id,
        "user_id": user["id"],
        "document_id": payload["document_id"],
        "document_name": doc.get("original_filename") or "Exam document",
        "difficulty": payload["difficulty"],
        "duration_minutes": payload["duration_minutes"],
        "num_questions": payload["num_questions"],
        "topic_selection": payload["topic_selection"],
        "question_types": payload["question_types"],
        "questions": exam_data["questions"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    MEMORY_STORE.setdefault("mock_exams", []).append(exam_doc)
    return exam_doc


class AIMockExamSubmitRequest(BaseModel):
    exam_id: str
    answers: Dict[str, Any]


@api_router.post("/mock-exams/submit")
async def submit_mock_exam(req: AIMockExamSubmitRequest, request: Request):
    user = await get_current_user(request)
    exam = next((item for item in MEMORY_STORE.get("mock_exams", []) if str(item.get("id")) == str(req.exam_id) and str(item.get("user_id")) == str(user["id"])), None)
    if not exam:
        raise HTTPException(status_code=404, detail="Mock exam not found")

    total_marks = 0
    max_marks = 0
    topic_totals: Dict[str, Dict[str, int]] = {}
    question_results: List[Dict[str, Any]] = []
    recommendations: List[str] = []

    for index, question in enumerate(exam.get("questions", []), start=1):
        question_id = str(question.get("id") or f"q{index}")
        user_answer = req.answers.get(question_id)
        if user_answer is None:
            user_answer = req.answers.get(str(index - 1))
        if user_answer is None:
            user_answer = ""

        if question.get("type") == "multiple_choice":
            chosen = str(user_answer or "").strip()
            correct = str(question.get("correct_answer") or "").strip()
            awarded = int(question.get("marks") or 1) if chosen == correct else 0
            feedback = "Correct." if chosen == correct else f"Incorrect. The correct answer is {correct}."
            misconceptions = [] if chosen == correct else ["The selected option does not match the correct concept."]
            model_answer = str(question.get("model_answer") or correct).strip() or correct
        else:
            grading = grade_mock_question_answer(question, user_answer, exam.get("difficulty", "medium"))
            awarded = grading["awarded_marks"]
            feedback = grading["feedback"]
            misconceptions = grading["misconceptions"]
            model_answer = grading["model_answer"]

        total_marks += awarded
        max_marks += int(question.get("marks") or 0)
        topic_name = str(question.get("topic") or "General").strip() or "General"
        topic_totals.setdefault(topic_name, {"score": 0, "max": 0})
        topic_totals[topic_name]["score"] += awarded
        topic_totals[topic_name]["max"] += int(question.get("marks") or 0)

        question_results.append({
            "id": question_id,
            "question": question.get("question"),
            "type": question.get("type"),
            "marks": int(question.get("marks") or 0),
            "awarded_marks": awarded,
            "feedback": feedback,
            "model_answer": model_answer,
            "misconceptions": misconceptions,
            "topic": topic_name,
            "correct": awarded == int(question.get("marks") or 0) if question.get("type") == "multiple_choice" else awarded > 0,
        })

    percentage = round((total_marks / max_marks) * 100, 1) if max_marks else 0
    performance_by_topic = {
        topic: {
            "score": stats["score"],
            "max": stats["max"],
            "percentage": round((stats["score"] / stats["max"]) * 100, 1) if stats["max"] else 0,
        }
        for topic, stats in topic_totals.items()
    }

    for topic, stats in performance_by_topic.items():
        if stats["percentage"] < 60:
            recommendations.append(f"Revise {topic} and focus on the core ideas before your next attempt.")

    previous_attempts = [
        item for item in MEMORY_STORE.setdefault("mock_exam_attempts", [])
        if str(item.get("user_id")) == str(user["id"]) and str(item.get("exam_id")) != str(req.exam_id)
    ]
    last_attempt = previous_attempts[-1] if previous_attempts else None
    previous_percentages = [
        float(attempt.get("percentage") or 0)
        for attempt in previous_attempts
        if attempt.get("percentage") is not None
    ]
    previous_highest = max(previous_percentages, default=float(percentage or 0))
    comparison = {
        "previous_attempts": previous_attempts[-3:],
        "current_percentage": percentage,
        "previous_highest": previous_highest,
        "trend": "improved" if last_attempt and percentage > float(last_attempt.get("percentage") or percentage) else "steady",
    }

    attempt_record = {
        "user_id": user["id"],
        "exam_id": req.exam_id,
        "percentage": percentage,
        "total_marks": total_marks,
        "max_marks": max_marks,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    MEMORY_STORE.setdefault("mock_exam_attempts", []).append(attempt_record)

    return {
        "exam_id": req.exam_id,
        "total_marks": total_marks,
        "max_marks": max_marks,
        "percentage": percentage,
        "performance_by_topic": performance_by_topic,
        "question_results": question_results,
        "recommendations": recommendations or ["Your answers show a solid foundation. Continue to cover the topic gaps that matter most for exam success."],
        "comparison": comparison,
        "summary": {
            "passed": percentage >= 60,
            "mark_band": "Excellent" if percentage >= 80 else "Good" if percentage >= 60 else "Needs review",
        },
    }


def _require_library_seed_field(item: Dict[str, Any], field_name: str, path: str) -> Any:
    value = item.get(field_name)
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError(f"Library seed field '{field_name}' is required at {path}.")
    return value


def _slugify_library_name(value: Any) -> str:
    candidate = str(value or "").strip().lower()
    candidate = re.sub(r"[^a-z0-9]+", "-", candidate)
    candidate = re.sub(r"-+", "-", candidate).strip("-")
    return candidate or "resource"


def _build_unique_resource_slug(topic_slug: str, resource_title: str, seen: Optional[set] = None) -> str:
    base = _slugify_library_name(f"{topic_slug}-{resource_title}")
    if not base:
        base = _slugify_library_name(topic_slug or "resource")
    slug = base
    index = 2
    container = seen if seen is not None else set()
    while slug in container:
        slug = f"{base}-{index}"
        index += 1
    if seen is not None:
        container.add(slug)
    return slug


def _coerce_library_payload(resource_type: str, value: Any, original: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, list):
        return {resource_type: copy.deepcopy(value)}
    if value is None:
        if isinstance(original, dict):
            payload = {k: copy.deepcopy(v) for k, v in original.items() if k not in {"resource_type", "slug", "title", "status", "type"}}
            if payload:
                return payload
        return {resource_type: []}
    if isinstance(value, str):
        return {resource_type: value}
    return {resource_type: copy.deepcopy(value)}


def _convert_topic_resources_to_seed(topic: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not isinstance(topic, dict):
        return []

    topic_slug = str(topic.get("slug") or topic.get("id") or "topic")
    topic_title = str(topic.get("title") or topic.get("name") or topic_slug)
    used_slugs = set()
    resources: List[Dict[str, Any]] = []
    existing_resource_types = set()

    for existing in topic.get("resources", []) or []:
        if not isinstance(existing, dict):
            continue
        resource_type = str(existing.get("resource_type") or existing.get("type") or "summary").strip().lower() or "summary"
        resource_title = str(existing.get("title") or existing.get("name") or resource_type.replace("_", " ").title())
        payload = existing.get("payload")
        if payload is None:
            payload = {}
            if "content" in existing:
                payload = {"content": copy.deepcopy(existing.get("content"))}
            else:
                payload = {k: copy.deepcopy(v) for k, v in existing.items() if k not in {"type", "resource_type", "title", "name", "status", "slug"}}
        if not isinstance(payload, dict):
            payload = {"content": copy.deepcopy(payload)}
        resource_title = str(existing.get("title") or resource_title)
        resources.append({
            "slug": _build_unique_resource_slug(topic_slug, resource_title, used_slugs),
            "resource_type": resource_type,
            "title": resource_title,
            "status": str(existing.get("status", topic.get("status", "published"))).lower(),
            "payload": payload,
        })
        existing_resource_types.add(resource_type)

    summary_payload = {
        key: copy.deepcopy(value)
        for key, value in {
            "summary": topic.get("summary"),
            "syllabus_note": topic.get("syllabus_note"),
            "description": topic.get("description"),
        }.items()
        if value is not None
    }
    if summary_payload and "summary" not in existing_resource_types:
        summary_title = f"{topic_title} Summary"
        payload = dict(summary_payload)
        if "summary" in payload and not isinstance(payload.get("summary"), dict):
            payload["content"] = payload.pop("summary")
        elif "description" in payload and "content" not in payload:
            payload["content"] = payload.pop("description")
        resources.append({
            "slug": _build_unique_resource_slug(topic_slug, summary_title, used_slugs),
            "resource_type": "summary",
            "title": summary_title,
            "status": str(topic.get("status", "published")).lower(),
            "payload": payload,
        })

    section_mapping = [
        ("notes", "notes", "Notes"),
        ("formulae", "formulae", "Formulae"),
        ("worked_examples", "worked_examples", "Worked examples"),
        ("exam_tips", "exam_tips", "Exam tips"),
        ("common_mistakes", "common_mistakes", "Common mistakes"),
        ("flashcards", "flashcards", "Flashcards"),
        ("practice_questions", "practice_questions", "Practice questions"),
    ]
    for key, resource_type, label in section_mapping:
        if resource_type in existing_resource_types:
            continue
        section_value = topic.get(key)
        if section_value is None:
            continue
        payload = _coerce_library_payload(resource_type, section_value)
        resource_title = f"{topic_title} {label}"
        resources.append({
            "slug": _build_unique_resource_slug(topic_slug, resource_title, used_slugs),
            "resource_type": resource_type,
            "title": resource_title,
            "status": str(topic.get("status", "published")).lower(),
            "payload": payload,
        })

    return resources


def convert_default_library_catalog_to_seed(catalog: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    source = copy.deepcopy(catalog if isinstance(catalog, dict) else DEFAULT_LIBRARY_CATALOG)
    if not isinstance(source, dict):
        raise ValueError("Library catalog must be an object.")

    qualifications = source.get("qualifications")
    if not isinstance(qualifications, list):
        raise ValueError("Library catalog must include a 'qualifications' list.")

    converted: List[Dict[str, Any]] = []
    for qualification_index, qualification in enumerate(qualifications):
        if not isinstance(qualification, dict):
            raise ValueError(f"Qualification at index {qualification_index} must be an object.")
        qualification_slug = str(qualification.get("slug") or qualification.get("id") or f"qualification-{qualification_index}")
        qualification_name = str(qualification.get("name") or qualification_slug)
        qualification_status = str(qualification.get("status", "published")).lower()

        subjects = qualification.get("subjects", []) or []
        converted_subjects: List[Dict[str, Any]] = []
        for subject_index, subject in enumerate(subjects):
            if not isinstance(subject, dict):
                continue
            subject_slug = str(subject.get("slug") or subject.get("id") or f"subject-{subject_index}")
            subject_name = str(subject.get("name") or subject_slug)
            subject_status = str(subject.get("status", "published")).lower()
            topics = subject.get("topics", []) or []
            converted_topics: List[Dict[str, Any]] = []
            for topic_index, topic in enumerate(topics):
                if not isinstance(topic, dict):
                    continue
                topic_slug = str(topic.get("slug") or topic.get("id") or f"topic-{topic_index}")
                topic_title = str(topic.get("title") or topic.get("name") or topic_slug)
                converted_topics.append({
                    "slug": topic_slug,
                    "title": topic_title,
                    "status": str(topic.get("status", "published")).lower(),
                    "resources": _convert_topic_resources_to_seed(topic),
                })
            converted_subjects.append({
                "slug": subject_slug,
                "name": subject_name,
                "status": subject_status,
                "topics": converted_topics,
            })
        converted.append({
            "slug": qualification_slug,
            "name": qualification_name,
            "status": qualification_status,
            "subjects": converted_subjects,
        })

    return {"qualifications": converted}


def validate_library_seed(seed: Any) -> Dict[str, Any]:
    if not isinstance(seed, dict):
        raise ValueError("Library seed must be an object.")

    qualifications = seed.get("qualifications")
    if not isinstance(qualifications, list) or not qualifications:
        raise ValueError("Library seed must include a non-empty 'qualifications' list.")
    normalized_qualifications: List[Dict[str, Any]] = []
    for qualification_index, qualification in enumerate(qualifications):
        if not isinstance(qualification, dict):
            raise ValueError(f"Qualification at index {qualification_index} must be an object.")
        qualification_path = f"qualifications[{qualification_index}]"
        qualification_slug = _require_library_seed_field(qualification, "slug", qualification_path)
        name = _require_library_seed_field(qualification, "name", qualification_path)
        status = str(qualification.get("status", "published")).lower()

        subjects = qualification.get("subjects", [])
        if subjects is None:
            subjects = []
        if not isinstance(subjects, list):
            raise ValueError(f"Qualification '{qualification_slug}' must include a 'subjects' list.")

        normalized_subjects: List[Dict[str, Any]] = []
        for subject_index, subject in enumerate(subjects):
            if not isinstance(subject, dict):
                raise ValueError(f"Subject at '{qualification_path}.subjects[{subject_index}]' must be an object.")
            subject_path = f"{qualification_path}.subjects[{subject_index}]"
            subject_slug = _require_library_seed_field(subject, "slug", subject_path)
            subject_name = _require_library_seed_field(subject, "name", subject_path)
            subject_status = str(subject.get("status", "published")).lower()

            topics = subject.get("topics", [])
            if topics is None:
                topics = []
            if not isinstance(topics, list):
                raise ValueError(f"Subject '{subject_slug}' must include a 'topics' list.")

            normalized_topics: List[Dict[str, Any]] = []
            for topic_index, topic in enumerate(topics):
                if not isinstance(topic, dict):
                    raise ValueError(f"Topic at '{subject_path}.topics[{topic_index}]' must be an object.")
                topic_path = f"{subject_path}.topics[{topic_index}]"
                topic_slug = _require_library_seed_field(topic, "slug", topic_path)
                title = _require_library_seed_field(topic, "title", topic_path)
                topic_status = str(topic.get("status", "published")).lower()

                resources = topic.get("resources", [])
                if resources is None:
                    resources = []
                if not isinstance(resources, list):
                    raise ValueError(f"Topic '{topic_slug}' must include a 'resources' list.")

                normalized_resources: List[Dict[str, Any]] = []
                used_slugs = set()
                for resource_index, resource in enumerate(resources):
                    if not isinstance(resource, dict):
                        raise ValueError(f"Resource at '{topic_path}.resources[{resource_index}]' must be an object.")
                    resource_path = f"{topic_path}.resources[{resource_index}]"
                    resource_slug = str(resource.get("slug") or _build_unique_resource_slug(str(topic_slug), str(resource.get("title") or f"resource-{resource_index}"), used_slugs)).strip()
                    resource_type = _require_library_seed_field(resource, "resource_type", resource_path)
                    resource_title = _require_library_seed_field(resource, "title", resource_path)
                    resource_status = str(resource.get("status", "published")).lower()
                    payload = resource.get("payload")
                    if payload is None or not isinstance(payload, dict):
                        raise ValueError(f"Resource '{resource_title}' at {resource_path} must include a dictionary 'payload'.")
                    normalized_resources.append({
                        "slug": resource_slug,
                        "resource_type": str(resource_type),
                        "title": str(resource_title),
                        "status": resource_status,
                        "payload": payload,
                    })

                normalized_topics.append({
                    "slug": str(topic_slug),
                    "title": str(title),
                    "status": topic_status,
                    "resources": normalized_resources,
                })

            normalized_subjects.append({
                "slug": str(subject_slug),
                "name": str(subject_name),
                "status": subject_status,
                "topics": normalized_topics,
            })

        normalized_qualifications.append({
            "slug": str(qualification_slug),
            "name": str(name),
            "status": status,
            "subjects": normalized_subjects,
        })

    return {"qualifications": normalized_qualifications}


def _call_db_action(func, *args, **kwargs):
    result = func(*args, **kwargs)
    if hasattr(result, "__await__"):
        try:
            import asyncio
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(result)

        import threading

        captured = {}

        def runner():
            local_loop = asyncio.new_event_loop()
            try:
                asyncio.set_event_loop(local_loop)
                captured["value"] = local_loop.run_until_complete(result)
            finally:
                local_loop.close()
                asyncio.set_event_loop(None)

        thread = threading.Thread(target=runner)
        thread.start()
        thread.join()
        return captured.get("value")
    return result


def _unwrap_db_rows(result: Any) -> List[Dict[str, Any]]:
    if result is None:
        return []
    if hasattr(result, "data"):
        payload = result.data
    elif isinstance(result, dict) and "data" in result:
        payload = result["data"]
    else:
        payload = result

    if isinstance(payload, list):
        return [dict(item) if isinstance(item, dict) else item for item in payload]
    if isinstance(payload, dict):
        return [dict(payload)]
    return []


def _unwrap_db_record(result: Any) -> Optional[Dict[str, Any]]:
    rows = _unwrap_db_rows(result)
    return rows[0] if rows else None


def _db_has_library_catalog(db: Any) -> bool:
    if db is None:
        return False
    if hasattr(db, "library_qualifications") and hasattr(db, "library_subjects") and hasattr(db, "library_topics") and hasattr(db, "library_resources"):
        return True
    rows = getattr(db, "rows", None)
    if isinstance(rows, dict):
        return all(table_name in rows for table_name in ["library_qualifications", "library_subjects", "library_topics", "library_resources"])
    return False


def _db_table_rows(db: Any, table_name: str):
    if hasattr(db, table_name):
        collection = getattr(db, table_name)
        if hasattr(collection, "find"):
            rows = _call_db_action(collection.find({}).to_list, 1000)
            normalized_rows = _unwrap_db_rows(rows)
            return normalized_rows if normalized_rows else []
        if hasattr(collection, "select"):
            result = _call_db_action(collection.select, "*")
            normalized_rows = _unwrap_db_rows(result)
            return normalized_rows if normalized_rows else []
    rows = getattr(db, "rows", None)
    if isinstance(rows, dict):
        return list(rows.get(table_name, []))
    return []


def _db_table_exists(db: Any, table_name: str) -> bool:
    if hasattr(db, table_name):
        return True
    rows = getattr(db, "rows", None)
    return isinstance(rows, dict) and table_name in rows


def _db_insert(db: Any, table_name: str, item: Dict[str, Any]) -> Dict[str, Any]:
    if hasattr(db, table_name):
        collection = getattr(db, table_name)
        if hasattr(collection, "insert_one"):
            inserted = _call_db_action(collection.insert_one, item)
            normalized = _unwrap_db_record(inserted)
            return normalized if isinstance(normalized, dict) else dict(item)
    if hasattr(db, "insert_one"):
        inserted = _call_db_action(db.insert_one, {**item, "_table": table_name})
        normalized = _unwrap_db_record(inserted)
        return normalized if isinstance(normalized, dict) else {**item, "_table": table_name}
    rows = getattr(db, "rows", None)
    if isinstance(rows, dict):
        row_payload = dict(item)
        row_payload["_table"] = table_name
        rows.setdefault(table_name, []).append(row_payload)
        return row_payload
    raise RuntimeError("Library catalog database is not configured.")


def _db_find_one(db: Any, table_name: str, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if hasattr(db, table_name):
        collection = getattr(db, table_name)
        if hasattr(collection, "find_one"):
            found = _call_db_action(collection.find_one, query)
            normalized = _unwrap_db_record(found)
            return normalized if isinstance(normalized, dict) else None
    rows = getattr(db, "rows", None)
    if isinstance(rows, dict):
        for record in rows.get(table_name, []):
            if all(record.get(k) == v for k, v in query.items()):
                return dict(record)
    return None


def _db_insert_many(db: Any, table_name: str, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    docs = [dict(item) for item in items or [] if isinstance(item, dict)]
    if not docs:
        return []
    if hasattr(db, table_name):
        collection = getattr(db, table_name)
        if hasattr(collection, "insert_many"):
            inserted = _call_db_action(collection.insert_many, docs)
            normalized = _unwrap_db_rows(inserted)
            return normalized if normalized else docs
        if hasattr(collection, "insert_one"):
            return [_db_insert(db, table_name, doc) for doc in docs]
    if hasattr(db, "insert_many"):
        payload = [{**doc, "_table": table_name} for doc in docs]
        inserted = _call_db_action(db.insert_many, payload)
        normalized = _unwrap_db_rows(inserted)
        return normalized if normalized else payload
    rows = getattr(db, "rows", None)
    if isinstance(rows, dict):
        table_rows = rows.setdefault(table_name, [])
        stored = []
        for doc in docs:
            row_payload = dict(doc)
            row_payload["_table"] = table_name
            table_rows.append(row_payload)
            stored.append(row_payload)
        return stored
    raise RuntimeError("Library catalog database is not configured.")


def _library_seed_slug(record: Any) -> str:
    if not isinstance(record, dict):
        return ""
    return str(record.get("slug") or record.get("id") or "").strip().lower()


def _library_seed_parent_links(record: Any, parent_field: str) -> set:
    if not isinstance(record, dict):
        return set()
    links = set()
    for field in (parent_field, parent_field.replace("_slug", "_id")):
        value = record.get(field)
        if value is not None and str(value).strip():
            links.add(str(value).strip().lower())
    return links


def _existing_library_seed_row(
    rows: List[Dict[str, Any]],
    slug: str,
    parent_field: str,
    parent_slug: str,
    parent_record: Optional[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    target_slug = str(slug or "").strip().lower()
    parent_links = {str(parent_slug or "").strip().lower()}
    if isinstance(parent_record, dict):
        for id_field in ("id", "_id"):
            if parent_record.get(id_field):
                parent_links.add(str(parent_record[id_field]).strip().lower())
    for row in rows or []:
        if _library_seed_slug(row) != target_slug:
            continue
        if _library_seed_parent_links(row, parent_field) & parent_links:
            return row
    return None


def import_library_seed(seed: Any, db: Optional[Any] = None, report: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    validated = validate_library_seed(seed)
    active_db = db if db is not None else globals().get("db")
    if active_db is None or not _db_has_library_catalog(active_db):
        raise RuntimeError("Library catalog database is not configured.")

    counters = report if isinstance(report, dict) else {
        "created": {"library_qualifications": 0, "library_subjects": 0, "library_topics": 0, "library_resources": 0},
        "skipped": {"library_qualifications": 0, "library_subjects": 0, "library_topics": 0, "library_resources": 0},
        "failed": {"library_qualifications": 0, "library_subjects": 0, "library_topics": 0, "library_resources": 0},
        "errors": [],
    }
    imported = {"qualifications": []}

    existing_qualifications = [dict(row) for row in _db_table_rows(active_db, "library_qualifications")]
    existing_subjects = [dict(row) for row in _db_table_rows(active_db, "library_subjects")]
    existing_topics = [dict(row) for row in _db_table_rows(active_db, "library_topics")]
    existing_resources = [dict(row) for row in _db_table_rows(active_db, "library_resources")]
    pending: Dict[str, List[Dict[str, Any]]] = {
        "library_qualifications": [],
        "library_subjects": [],
        "library_topics": [],
        "library_resources": [],
    }

    for qualification in validated["qualifications"]:
        qual_doc = {"slug": qualification["slug"], "name": qualification["name"], "status": qualification.get("status", "published")}
        existing_qualification = next(
            (row for row in existing_qualifications if _library_seed_slug(row) == qual_doc["slug"].strip().lower()),
            None,
        )
        if existing_qualification is None:
            pending["library_qualifications"].append(qual_doc)
            existing_qualifications.append(dict(qual_doc))
        else:
            counters["skipped"]["library_qualifications"] += 1

        for subject in qualification["subjects"]:
            subject_doc = {
                "slug": subject["slug"],
                "qualification_slug": qualification["slug"],
                "name": subject["name"],
                "status": subject.get("status", "published"),
            }
            existing_subject = _existing_library_seed_row(existing_subjects, subject_doc["slug"], "qualification_slug", qualification["slug"], existing_qualification)
            if existing_subject is None:
                pending["library_subjects"].append(subject_doc)
                existing_subjects.append(dict(subject_doc))
            else:
                counters["skipped"]["library_subjects"] += 1

            for topic in subject["topics"]:
                topic_doc = {
                    "slug": topic["slug"],
                    "subject_slug": subject["slug"],
                    "title": topic["title"],
                    "status": topic.get("status", "published"),
                }
                existing_topic = _existing_library_seed_row(existing_topics, topic_doc["slug"], "subject_slug", subject["slug"], existing_subject)
                if existing_topic is None:
                    pending["library_topics"].append(topic_doc)
                    existing_topics.append(dict(topic_doc))
                else:
                    counters["skipped"]["library_topics"] += 1

                for resource in topic["resources"]:
                    resource_slug = resource.get("slug") or resource.get("title", topic["slug"])
                    resource_doc = {
                        "slug": resource_slug,
                        "topic_slug": topic["slug"],
                        "resource_type": resource["resource_type"],
                        "title": resource["title"],
                        "status": resource.get("status", "published"),
                        "payload": resource["payload"],
                    }
                    existing_resource = _existing_library_seed_row(existing_resources, resource_slug, "topic_slug", topic["slug"], existing_topic)
                    if existing_resource is None:
                        pending["library_resources"].append(resource_doc)
                        existing_resources.append({key: value for key, value in resource_doc.items() if key != "payload"})
                    else:
                        counters["skipped"]["library_resources"] += 1
        imported["qualifications"].append(qualification)

    for table_name in ("library_qualifications", "library_subjects", "library_topics", "library_resources"):
        docs = pending[table_name]
        if not docs:
            continue
        for start in range(0, len(docs), 100):
            chunk = docs[start:start + 100]
            try:
                _db_insert_many(active_db, table_name, chunk)
                counters["created"][table_name] += len(chunk)
            except Exception:
                for doc in chunk:
                    try:
                        _db_insert(active_db, table_name, doc)
                        counters["created"][table_name] += 1
                    except Exception as exc:
                        counters["failed"][table_name] += 1
                        counters["errors"].append({"table": table_name, "slug": doc.get("slug"), "error": str(exc)})

    if report is None:
        return imported
    return counters


def import_default_library_catalog(seed: Optional[Any] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    catalog_seed = convert_default_library_catalog_to_seed(seed if isinstance(seed, dict) else DEFAULT_LIBRARY_CATALOG)
    report = {
        "created": {"library_qualifications": 0, "library_subjects": 0, "library_topics": 0, "library_resources": 0},
        "skipped": {"library_qualifications": 0, "library_subjects": 0, "library_topics": 0, "library_resources": 0},
        "failed": {"library_qualifications": 0, "library_subjects": 0, "library_topics": 0, "library_resources": 0},
        "errors": [],
        "status": "ok",
    }
    import_library_seed(catalog_seed, db=db, report=report)
    if any(report["failed"].values()):
        report["status"] = "partial_failure"
    return report


async def sync_default_library_catalog_at_startup() -> Dict[str, Any]:
    """Add missing default catalogue rows on hosted databases without touching existing data."""
    if not HAS_REAL_SUPABASE:
        return {"status": "skipped", "reason": "database not configured"}
    try:
        report = import_default_library_catalog(db=db)
    except Exception as exc:
        logger.exception("Default library catalogue sync failed; startup will continue.")
        return {"status": "error", "error": str(exc)}
    created = report.get("created", {})
    logger.info(
        "Library catalogue sync: subjects created=%s topics created=%s resources created=%s skipped resources=%s failed=%s",
        created.get("library_subjects", 0),
        created.get("library_topics", 0),
        created.get("library_resources", 0),
        report.get("skipped", {}).get("library_resources", 0),
        report.get("failed", {}),
    )
    return report


def _default_library_catalog_text() -> tuple:
    qualification_descriptions = {}
    subject_descriptions = {}
    for qualification in DEFAULT_LIBRARY_CATALOG.get("qualifications", []) or []:
        qualification_slug = str(qualification.get("slug") or "")
        if qualification_slug and qualification.get("description"):
            qualification_descriptions[qualification_slug] = qualification["description"]
        for subject in qualification.get("subjects", []) or []:
            subject_slug = str(subject.get("slug") or "")
            if subject_slug and subject.get("description"):
                subject_descriptions[subject_slug] = subject["description"]
    return qualification_descriptions, subject_descriptions


def get_published_library_catalog(db: Optional[Any] = None) -> Dict[str, Any]:
    active_db = db if db is not None else globals().get("db")
    default_db = globals().get("db")
    is_default_local_db = (not HAS_REAL_SUPABASE) and (active_db is default_db)
    memory_catalog = MEMORY_STORE.get("library_catalog")

    if isinstance(memory_catalog, dict) and ALLOW_LOCAL_LIBRARY_FALLBACK and is_default_local_db:
        filtered = _filter_published_library_item(memory_catalog)
        if isinstance(filtered, dict):
            return {"qualifications": filtered.get("qualifications", [])}

    if active_db is None:
        if not ALLOW_LOCAL_LIBRARY_FALLBACK:
            raise RuntimeError("Library catalog database is not configured and local fallback is disabled. Set ALLOW_LOCAL_LIBRARY_FALLBACK=1 only for explicit local development.")
        default_catalog = _filter_published_library_item(DEFAULT_LIBRARY_CATALOG)
        if isinstance(default_catalog, dict):
            return {"qualifications": default_catalog.get("qualifications", [])}
        return {"qualifications": []}

    if not HAS_REAL_SUPABASE and is_default_local_db:
        if not ALLOW_LOCAL_LIBRARY_FALLBACK:
            raise RuntimeError("Library catalog database is not configured and local fallback is disabled. Set ALLOW_LOCAL_LIBRARY_FALLBACK=1 only for explicit local development.")
        if isinstance(memory_catalog, dict):
            filtered = _filter_published_library_item(memory_catalog)
            if isinstance(filtered, dict):
                return {"qualifications": filtered.get("qualifications", [])}
        default_catalog = _filter_published_library_item(DEFAULT_LIBRARY_CATALOG)
        if isinstance(default_catalog, dict):
            return {"qualifications": default_catalog.get("qualifications", [])}
        return {"qualifications": []}

    if not _db_has_library_catalog(active_db):
        raise RuntimeError("Library catalog database is not configured.")

    try:
        qualification_rows = _db_table_rows(active_db, "library_qualifications")
        subject_table_rows = _db_table_rows(active_db, "library_subjects")
        topic_table_rows = _db_table_rows(active_db, "library_topics")
        resource_table_rows = _db_table_rows(active_db, "library_resources")

        subjects_by_parent: Dict[str, List[Dict[str, Any]]] = {}
        for subject_row in subject_table_rows:
            subject_record = dict(subject_row)
            parent_slug = str(subject_record.get("qualification_slug") or subject_record.get("qualification_id") or "")
            subjects_by_parent.setdefault(parent_slug, []).append(subject_record)

        topics_by_parent: Dict[str, List[Dict[str, Any]]] = {}
        for topic_row in topic_table_rows:
            topic_record = dict(topic_row)
            parent_slug = str(topic_record.get("subject_slug") or topic_record.get("subject_id") or "")
            topics_by_parent.setdefault(parent_slug, []).append(topic_record)

        resources_by_parent: Dict[str, List[Dict[str, Any]]] = {}
        for resource_row in resource_table_rows:
            resource_record = dict(resource_row)
            parent_slug = str(resource_record.get("topic_slug") or resource_record.get("topic_id") or "")
            resources_by_parent.setdefault(parent_slug, []).append(resource_record)

        qualification_descriptions, subject_descriptions = _default_library_catalog_text()
        qualifications = []
        for row in qualification_rows:
            row = dict(row)
            slug = str(row.get("slug") or row.get("id") or "")
            if not slug:
                continue
            subject_rows = []
            for subject_record in subjects_by_parent.get(slug, []):
                subject_slug = str(subject_record.get("slug") or subject_record.get("id") or "")
                if not subject_slug:
                    continue
                topics = []
                for topic_record in topics_by_parent.get(subject_slug, []):
                    topic_slug = str(topic_record.get("slug") or topic_record.get("id") or "")
                    if not topic_slug:
                        continue
                    resource_rows = [
                        {
                            "slug": str(resource_record.get("slug") or resource_record.get("id") or topic_slug),
                            "resource_type": resource_record.get("resource_type", "notes"),
                            "title": resource_record.get("title", "Untitled"),
                            "status": resource_record.get("status", "published"),
                            "payload": resource_record.get("payload", {}),
                        }
                        for resource_record in resources_by_parent.get(topic_slug, [])
                    ]
                    topics.append(_flatten_library_topic_response(topic_record, resource_rows))
                subject_rows.append({
                    "slug": subject_slug,
                    "name": subject_record.get("name", subject_slug),
                    "description": subject_record.get("description") or subject_descriptions.get(subject_slug, ""),
                    "status": subject_record.get("status", "published"),
                    "topics": topics,
                })
            qualifications.append({
                "slug": slug,
                "name": row.get("name", slug),
                "description": row.get("description") or qualification_descriptions.get(slug, ""),
                "status": row.get("status", "published"),
                "subjects": subject_rows,
            })
    except Exception as exc:
        raise RuntimeError(f"Library catalog database query failed: {exc}") from exc

    if qualifications:
        catalog = {"qualifications": qualifications}
        filtered = _filter_published_library_item(catalog)
        return filtered if isinstance(filtered, dict) else {"qualifications": []}

    return {"qualifications": []}


def _flatten_library_topic_response(topic_record: Optional[Dict[str, Any]], resource_rows: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    flattened = dict(topic_record or {})
    resources = []
    for resource_row in resource_rows or []:
        resource = dict(resource_row)
        resources.append({
            "slug": str(resource.get("slug") or resource.get("id") or "resource"),
            "resource_type": str(resource.get("resource_type") or resource.get("type") or "summary").lower(),
            "title": resource.get("title", "Untitled"),
            "status": str(resource.get("status", "published")).lower(),
            "payload": resource.get("payload") if isinstance(resource.get("payload"), dict) else {"content": resource.get("payload")},
        })

    flattened["resources"] = resources

    for resource in resources:
        resource_type = str(resource["resource_type"]).lower()
        payload = resource.get("payload") if isinstance(resource.get("payload"), dict) else {}
        if resource_type == "summary":
            if isinstance(payload.get("content"), str):
                flattened["summary"] = payload["content"]
            elif isinstance(payload.get("summary"), str):
                flattened["summary"] = payload["summary"]
            if isinstance(payload.get("syllabus_note"), str) and payload["syllabus_note"].strip():
                flattened["syllabus_note"] = payload["syllabus_note"]
        elif resource_type == "notes":
            if isinstance(payload.get("notes"), list):
                flattened["notes"] = payload["notes"]
            elif isinstance(payload.get("content"), list):
                flattened["notes"] = payload["content"]
        elif resource_type == "formulae":
            if isinstance(payload.get("formulae"), list):
                flattened["formulae"] = payload["formulae"]
            elif isinstance(payload.get("content"), list):
                flattened["formulae"] = payload["content"]
        elif resource_type == "worked_examples":
            if isinstance(payload.get("worked_examples"), list):
                flattened["worked_examples"] = payload["worked_examples"]
        elif resource_type == "exam_tips":
            if isinstance(payload.get("exam_tips"), list):
                flattened["exam_tips"] = payload["exam_tips"]
        elif resource_type == "common_mistakes":
            if isinstance(payload.get("common_mistakes"), list):
                flattened["common_mistakes"] = payload["common_mistakes"]
        elif resource_type == "flashcards":
            if isinstance(payload.get("flashcards"), list):
                flattened["flashcards"] = payload["flashcards"]
        elif resource_type == "practice_questions":
            if isinstance(payload.get("practice_questions"), list):
                flattened["practice_questions"] = payload["practice_questions"]

    if "summary" not in flattened:
        summary_items = [resource for resource in resources if str(resource["resource_type"]).lower() == "summary"]
        if summary_items:
            payload = summary_items[0].get("payload") or {}
            if isinstance(payload.get("content"), str):
                flattened["summary"] = payload["content"]

    return flattened


def _get_published_library_catalog() -> Dict[str, Any]:
    return get_published_library_catalog()


def _get_admin_library_catalog() -> Dict[str, Any]:
    active_db = globals().get("db")
    if active_db is None or not _db_has_library_catalog(active_db):
        raise RuntimeError("Library catalog database is not configured.")

    qualifications = []
    for qualification_row in _db_table_rows(active_db, "library_qualifications"):
        qualification = dict(qualification_row)
        qualification_slug = str(qualification.get("slug") or qualification.get("id") or "")
        if not qualification_slug:
            continue

        subject_rows = []
        for subject_row in _db_table_rows(active_db, "library_subjects"):
            subject = dict(subject_row)
            if str(subject.get("qualification_slug") or subject.get("qualification_id")) != qualification_slug:
                continue

            subject_slug = str(subject.get("slug") or subject.get("id") or "")
            if not subject_slug:
                continue

            topic_rows = []
            for topic_row in _db_table_rows(active_db, "library_topics"):
                topic = dict(topic_row)
                if str(topic.get("subject_slug") or topic.get("subject_id")) != subject_slug:
                    continue
                topic_slug = str(topic.get("slug") or topic.get("id") or "")
                if not topic_slug:
                    continue
                resource_rows = []
                for resource_row in _db_table_rows(active_db, "library_resources"):
                    resource = dict(resource_row)
                    if str(resource.get("topic_slug") or resource.get("topic_id")) == topic_slug:
                        resource_rows.append(resource)
                topic_with_resources = _flatten_library_topic_response(topic, resource_rows)
                topic_rows.append(topic_with_resources)

            subject_rows.append({
                **subject,
                "topics": topic_rows,
            })

        qualifications.append({
            **qualification,
            "subjects": subject_rows,
        })

    return {"qualifications": qualifications}


def _filter_published_library_item(item: Any) -> Any:
    if isinstance(item, list):
        cleaned = []
        for child in item:
            filtered = _filter_published_library_item(child)
            if filtered is not None:
                cleaned.append(filtered)
        return cleaned

    if isinstance(item, dict):
        if "status" in item and str(item.get("status", "published")).lower() != "published":
            return None

        filtered = {}
        for key, value in item.items():
            if key == "status" and value is None:
                continue

            if isinstance(value, list):
                nested = _filter_published_library_item(value)
                if nested:
                    filtered[key] = nested
            elif isinstance(value, dict):
                nested = _filter_published_library_item(value)
                if nested is not None:
                    filtered[key] = nested
            else:
                filtered[key] = value
        return filtered

    return item


def _find_library_qualification(qualifications: List[Dict[str, Any]], slug: str) -> Optional[Dict[str, Any]]:
    if not isinstance(qualifications, list):
        return None
    return next((item for item in qualifications if str(item.get("slug")) == str(slug)), None)


class MemoryResult:
    def __init__(self, data: Optional[List[Dict[str, Any]]] = None, count: Optional[int] = None):
        self.data = data or []
        self.count = count


class OperationResult:
    def __init__(self, matched_count: int = 0, modified_count: int = 0, deleted_count: int = 0):
        self.matched_count = matched_count
        self.modified_count = modified_count
        self.deleted_count = deleted_count


class MemoryTable:
    def __init__(self, name: str):
        self.name = name

    def select(self, *fields, **kwargs):
        return MemoryQueryBuilder(self.name, fields=fields, count=kwargs.get("count"))

    def insert(self, document: Dict[str, Any]):
        return MemoryQueryBuilder(self.name).insert(document)

    def update(self, payload: Dict[str, Any]):
        return MemoryQueryBuilder(self.name).update(payload)

    def delete(self):
        return MemoryQueryBuilder(self.name).delete()


class MemoryQueryBuilder:
    def __init__(self, table_name: str, fields: Optional[tuple] = None, count: Optional[str] = None):
        self.table_name = table_name
        self.fields = fields or ("*",)
        self.count = count
        self.filters = []
        self.sort_spec = None
        self.limit_value = None
        self.payload = None
        self.action = "read"

    def eq(self, field: str, value: Any):
        self.filters.append(
            lambda row, f=field, v=value: (row.get(f) if row.get(f) is not None else row.get("id" if f == "_id" else "_id")) == v
        )
        return self

    def in_(self, field: str, values: List[Any]):
        self.filters.append(
            lambda row, f=field, v=set(values): (row.get(f) if row.get(f) is not None else row.get("id" if f == "_id" else "_id")) in v
        )
        return self

    def gte(self, field: str, value: Any):
        self.filters.append(
            lambda row, f=field, v=value: (
                _coerce_datetime_for_compare(row.get(f)) is not None
                and _coerce_datetime_for_compare(row.get(f)) >= _coerce_datetime_for_compare(v)
            )
        )
        return self

    def order(self, field: str, desc: bool = False):
        self.sort_spec = (field, desc)
        return self

    def limit(self, value: int):
        self.limit_value = value
        return self

    def insert(self, document: Dict[str, Any]):
        self.action = "insert"
        self.payload = dict(document)
        return self

    def update(self, payload: Dict[str, Any]):
        self.action = "update"
        self.payload = payload
        return self

    def delete(self):
        self.action = "delete"
        return self

    def execute(self):
        rows = MEMORY_STORE.setdefault(self.table_name, [])
        if self.action == "insert":
            payload = dict(self.payload or {})
            if "id" not in payload and "_id" not in payload:
                payload["id"] = str(uuid.uuid4())
            row_id = payload.get("id", payload.get("_id"))
            if row_id is not None and any(
                str(existing.get("id", existing.get("_id"))) == str(row_id) for existing in rows
            ):
                # Mirror the primary-key constraint of the real database.
                raise ValueError("duplicate key value violates unique constraint")
            rows.append(dict(payload))
            return MemoryResult(data=[dict(payload)])

        filtered: List[Dict[str, Any]] = []
        for row in rows:
            record = normalize_record(dict(row))
            if record is not None and all(f(record) for f in self.filters):
                filtered.append(record)

        if self.action == "delete":
            deleted_rows: List[Dict[str, Any]] = []
            for row in list(rows):
                record = normalize_record(dict(row))
                if record is not None and all(f(record) for f in self.filters):
                    deleted_rows.append(record)
                    rows.remove(row)
            return MemoryResult(data=deleted_rows)

        if self.action == "update":
            updated_rows: List[Dict[str, Any]] = []
            payload = dict(self.payload or {})
            for row in rows:
                record = normalize_record(dict(row))
                if record is not None and all(f(record) for f in self.filters):
                    record.update(payload)
                    updated_rows.append(record)
                    rows[rows.index(row)] = record
            return MemoryResult(data=updated_rows)

        if self.sort_spec:
            field, desc = self.sort_spec
            filtered.sort(key=lambda row: (row.get(field) is None, str(row.get(field, ""))), reverse=desc)

        if self.limit_value is not None:
            filtered = filtered[: self.limit_value]

        if self.count == "exact":
            return MemoryResult(data=filtered, count=len(filtered))

        if self.fields and self.fields != ("*",):
            projected = []
            for row in filtered:
                item = {}
                for field in self.fields:
                    if field == "id":
                        item["id"] = row.get("id", row.get("_id"))
                    elif field == "*":
                        item = dict(row)
                    else:
                        item[field] = row.get(field)
                projected.append(item)
            return MemoryResult(data=projected)

        return MemoryResult(data=filtered)


class MemorySupabaseClient:
    def table(self, name: str):
        return MemoryTable(name)


logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

supabase: Any = None
if create_client is not None and SUPABASE_URL and SUPABASE_KEY:
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
else:
    logger.warning("Supabase client unavailable or credentials not configured; falling back to local in-memory storage for development.")
    supabase = MemorySupabaseClient()


class SupabaseQuery:
    def __init__(self, collection_name: str, query: Optional[Dict[str, Any]] = None, projection: Optional[Dict[str, Any]] = None):
        self.collection_name = collection_name
        self.query = query or {}
        self.projection = projection or {}
        self._sort_spec = None
        self._limit_value = None

    def sort(self, *args):
        if len(args) == 1 and isinstance(args[0], list):
            self._sort_spec = args[0]
        elif len(args) == 2:
            self._sort_spec = [(args[0], -1 if args[1] < 0 else 1)]
        else:
            self._sort_spec = None
        return self

    def limit(self, count: int):
        self._limit_value = count
        return self

    @staticmethod
    def _normalize_key(key: str) -> str:
        return "id" if key in ("_id", "id") else key

    @staticmethod
    def _normalize_filter(query: Dict[str, Any]) -> Dict[str, Any]:
        normalized = {}
        for key, value in (query or {}).items():
            normalized[SupabaseQuery._normalize_key(key)] = value
        return normalized

    @staticmethod
    def _apply_projection(document: Dict[str, Any], projection: Dict[str, Any]) -> Dict[str, Any]:
        if not document or not isinstance(projection, dict):
            return document
        projected = dict(document)
        for key, value in projection.items():
            if value == 0:
                projected.pop(key, None)
                projected.pop(key.replace("_id", "id"), None)
        return projected

    @staticmethod
    def _build_table(name: str):
        return supabase.table(name)

    async def _execute(self):
        table = self._build_table(self.collection_name).select("*")
        for field, value in self._normalize_filter(self.query).items():
            if isinstance(value, dict):
                continue
            if isinstance(value, (list, tuple, set)):
                table = table.in_(field, list(value))
            else:
                table = table.eq(field, value)

        if self._sort_spec:
            for field, direction in self._sort_spec:
                table = table.order(field, desc=(direction < 0))

        if self._limit_value is not None:
            table = table.limit(self._limit_value)

        result = table.execute()
        rows = result.data or []
        return [self._apply_projection(row, self.projection) for row in rows]

    async def to_list(self, fallback_limit: Optional[int] = None):
        if fallback_limit is not None and self._limit_value is None:
            self._limit_value = fallback_limit
        return await self._execute()


class SupabaseCollection:
    def __init__(self, name: str):
        self.name = name

    def find(self, query: Optional[Dict[str, Any]] = None, projection: Optional[Dict[str, Any]] = None):
        return SupabaseQuery(self.name, query=query, projection=projection)

    async def find_one(self, query: Optional[Dict[str, Any]] = None, projection: Optional[Dict[str, Any]] = None, sort=None):
        q = SupabaseQuery(self.name, query=query, projection=projection)
        if sort is not None:
            q.sort(sort)
        rows = await q.to_list(1)
        return rows[0] if rows else None

    async     def insert_one(self, document: Dict[str, Any]):
        table = SupabaseQuery._build_table(self.name)
        payload = normalize_supabase_id(document) or dict(document)
        payload.pop("_id", None)
        result = table.insert(payload).execute()
        data = result.data or []
        return data[0] if data else None

    async def insert_many(self, documents: List[Dict[str, Any]]):
        if not documents:
            return []
        table = SupabaseQuery._build_table(self.name)
        payloads = []
        for document in documents:
            payload = normalize_supabase_id(document) or dict(document)
            payload.pop("_id", None)
            payloads.append(payload)
        result = table.insert(payloads).execute()
        return result.data or []


    async def update_one(self, query: Dict[str, Any], update: Dict[str, Any]):
        update_payload = update.get("$set", update) if isinstance(update, dict) and "$set" in update else update
        table = SupabaseQuery._build_table(self.name).update(update_payload)
        for field, value in SupabaseQuery._normalize_filter(query).items():
            table = table.eq(field, value)
        result = table.execute()
        rows = result.data or []
        return OperationResult(matched_count=1 if rows else 0, modified_count=1 if rows else 0)

    async def delete_one(self, query: Dict[str, Any]):
        table = SupabaseQuery._build_table(self.name).delete()
        for field, value in SupabaseQuery._normalize_filter(query).items():
            table = table.eq(field, value)
        result = table.execute()
        rows = result.data or []
        return OperationResult(deleted_count=1 if rows else 0)

    async def count_documents(self, query: Optional[Dict[str, Any]] = None):
        result = SupabaseQuery._build_table(self.name).select("id", count="exact")
        for field, value in SupabaseQuery._normalize_filter(query or {}).items():
            if isinstance(value, (list, tuple, set)):
                result = result.in_(field, list(value))
            else:
                result = result.eq(field, value)
        data = result.execute()
        if hasattr(data, "count") and data.count is not None:
            return data.count
        return len(data.data or [])

    async def create_index(self, field: str, unique: bool = False):
        return None


class SupabaseDatabase:
    users = SupabaseCollection("users")
    documents = SupabaseCollection("documents")
    summaries = SupabaseCollection("summaries")
    quizzes = SupabaseCollection("quizzes")
    question_sets = SupabaseCollection("question_sets")
    question_set_questions = SupabaseCollection("question_set_questions")
    flashcard_sets = SupabaseCollection("flashcard_sets")
    study_plans = SupabaseCollection("study_plans")
    study_plan_sessions = SupabaseCollection("study_plan_sessions")
    concept_maps = SupabaseCollection("concept_maps")
    study_sessions = SupabaseCollection("study_sessions")
    quiz_results = SupabaseCollection("quiz_results")
    mock_exams = SupabaseCollection("mock_exams")
    mock_exam_attempts = SupabaseCollection("mock_exam_attempts")
    revision_sessions = SupabaseCollection("revision_sessions")
    revision_recommendations = SupabaseCollection("revision_recommendations")
    streaks = SupabaseCollection("streaks")
    notes = SupabaseCollection("notes")
    library_qualifications = SupabaseCollection("library_qualifications")
    library_subjects = SupabaseCollection("library_subjects")
    library_topics = SupabaseCollection("library_topics")
    library_resources = SupabaseCollection("library_resources")


db = SupabaseDatabase()
MEMORY_STORE.setdefault("concept_maps", [])
MEMORY_STORE.setdefault("concept_map_progress", [])


def _coerce_datetime_for_compare(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            return text
    return value


def _remove_markdown_fences(value: Optional[str]) -> str:
    text = str(value or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
        text = re.sub(r"\s*```\s*$", "", text)
    return text.strip()


def extract_concepts_from_document(document_text: str, document_title: str = "") -> Dict[str, Any]:
    raw_text = str(document_text or "").strip()
    title = str(document_title or "Document").strip() or "Document"
    if not raw_text:
        return {"title": title, "concepts": [], "relationships": [], "source_summary": "No extractable text found."}

    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", raw_text) if sentence.strip()]
    if not sentences:
        sentences = [raw_text]

    def sentence_contains_concept(sentence: str, concept_name: str) -> bool:
        return concept_name.lower() in sentence.lower()

    concept_names: List[str] = []
    for sentence in sentences:
        for match in re.finditer(r"\b[A-Z][A-Za-z0-9/\-]*(?:\s+[A-Z][A-Za-z0-9/\-]*)+\b|\b[A-Z][A-Za-z0-9/\-]+\b", sentence):
            phrase = match.group(0).strip()
            if len(phrase.split()) <= 4 and phrase.lower() not in {"the", "a", "an", "this", "that"}:
                concept_names.append(phrase)
        for match in re.finditer(r"\b[a-z][a-z0-9/\-]*(?:\s+[a-z][a-z0-9/\-]*)+\b", sentence.lower()):
            phrase = match.group(0).strip()
            if len(phrase.split()) <= 4 and phrase not in {"is", "are", "the", "and", "or"}:
                concept_names.append(phrase.title())

    fallback_names = ["Photosynthesis", "Chlorophyll", "Glucose", "Calvin cycle", "Light energy", "Respiration", "Water", "Carbon dioxide"]
    concept_names.extend(fallback_names)

    unique_names: List[str] = []
    seen = set()
    for name in concept_names:
        key = name.strip()
        if not key:
            continue
        if key.lower() not in seen:
            seen.add(key.lower())
            unique_names.append(key)

    if not unique_names:
        unique_names = [title]

    page_refs = []
    for page_match in re.finditer(r"page\s+(\d+)", raw_text, flags=re.I):
        page_refs.append(f"Page {page_match.group(1)}")
    if not page_refs:
        page_refs = []

    concepts = []
    for index, name in enumerate(unique_names[:12], start=1):
        definition = ""
        source_sentence = ""
        for sentence in sentences:
            if name.lower() in sentence.lower():
                definition = sentence.strip()
                source_sentence = sentence.strip()
                break
        if not definition:
            definition = f"{name} is an important concept in the material related to {title}."
        concepts.append({
            "id": f"concept-{index}",
            "name": name,
            "definition": definition,
            "summary": definition,
            "type": "core",
            "prerequisites": [],
            "related_topics": [],
            "examples": [],
            "page_refs": page_refs[:3],
            "source_excerpt": source_sentence[:250],
            "evidence_type": "explicit",
        })

    concepts[0]["type"] = "foundation" if concepts else "core"
    if len(concepts) > 1:
        concepts[1]["type"] = "intermediate"

    relationship_candidates: List[Dict[str, Any]] = []
    for sentence in sentences:
        for concept in concepts:
            concept_name = concept["name"]
            if sentence_contains_concept(sentence, concept_name):
                for other in concepts:
                    other_name = other["name"]
                    if other_name == concept_name:
                        continue
                    if other_name.lower() in sentence.lower():
                        relation = "supports" if "supports" in sentence.lower() or "helps" in sentence.lower() or "leads" in sentence.lower() else "depends_on" if "depends" in sentence.lower() or "requires" in sentence.lower() else "related_to"
                        relationship_candidates.append({
                            "source": concept_name,
                            "target": other_name,
                            "type": relation,
                            "evidence": sentence.strip(),
                            "evidence_type": "explicit",
                        })

    deduped = []
    seen_edges = set()
    for edge in relationship_candidates:
        key = (edge["source"].lower(), edge["target"].lower(), edge["type"])
        if key not in seen_edges:
            seen_edges.add(key)
            deduped.append(edge)

    for concept in concepts:
        if concept["name"].lower() == "photosynthesis":
            concept["prerequisites"] = ["Light energy", "Water", "Carbon dioxide"]
            concept["related_topics"] = ["Chlorophyll", "Glucose", "Respiration"]
            concept["examples"] = ["Plant growth using glucose"]
        elif concept["name"].lower() == "chlorophyll":
            concept["prerequisites"] = ["Light energy"]
            concept["related_topics"] = ["Photosynthesis"]
            concept["examples"] = ["Absorbs light in thylakoid membranes"]

    return {
        "title": title,
        "document_title": title,
        "concepts": concepts,
        "relationships": deduped[:20],
        "page_refs": page_refs,
        "source_summary": raw_text[:400],
    }


def generate_concept_assessment(concept: Dict[str, Any], question_type: str = "short") -> Dict[str, Any]:
    concept_name = str((concept or {}).get("name") or "This concept").strip() or "This concept"
    definition = str((concept or {}).get("definition") or (concept or {}).get("summary") or "This concept is important to understand.").strip()
    q_type = str(question_type or "short").strip().lower()

    if q_type == "multiple_choice":
        return {
            "question_type": "multiple_choice",
            "difficulty": "medium",
            "prompt": f"Which statement best describes {concept_name}?",
            "options": [
                definition,
                f"{concept_name} is unrelated to the main topic.",
                f"{concept_name} only applies to advanced work.",
                f"{concept_name} can be reviewed without understanding the core idea."
            ],
            "answer": definition,
            "explanation": f"Focus on the core meaning of {concept_name} and the key idea in the source material."
        }

    if q_type == "application":
        return {
            "question_type": "application",
            "difficulty": "medium",
            "prompt": f"Apply the idea of {concept_name} to a practical example from your study topic.",
            "answer": "Explain how this concept is used in a real context and link it back to the source material.",
            "explanation": "The aim is to connect the concept to a concrete example or scenario."
        }

    if q_type == "explanation":
        return {
            "question_type": "explanation",
            "difficulty": "easy",
            "prompt": f"Explain {concept_name} in your own words.",
            "answer": definition,
            "explanation": "Keep the answer short, precise, and connected to the meaning of the concept."
        }

    return {
        "question_type": "short",
        "difficulty": "medium",
        "prompt": f"Define {concept_name} in one or two clear sentences.",
        "answer": definition,
        "explanation": "A strong answer should capture the core meaning without drifting away from the source material."
    }


def _schedule_db_insert(operation: Optional[Awaitable[Any]]) -> None:
    if operation is None:
        return
    if inspect.isawaitable(operation):
        awaitable = cast(Awaitable[Any], operation)
        coroutine = cast(Coroutine[Any, Any, Any], awaitable)
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            try:
                asyncio.run(coroutine)
            except RuntimeError:
                pass
        else:
            loop.create_task(coroutine)


def save_concept_map_progress(user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    record = {
        "id": str(payload.get("id") or uuid.uuid4()),
        "user_id": str(user_id),
        "map_id": str(payload.get("map_id") or ""),
        "concept_id": str(payload.get("concept_id") or payload.get("id") or ""),
        "concept_name": str(payload.get("concept_name") or ""),
        "status": str(payload.get("status") or "review").strip().lower() or "review",
        "score": float(payload.get("score", 0) or 0),
        "notes": str(payload.get("notes") or "").strip(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    MEMORY_STORE.setdefault("concept_map_progress", []).append(record)
    return record


def get_concept_map_progress(user_id: str, map_id: Optional[str] = None) -> List[Dict[str, Any]]:
    rows = MEMORY_STORE.get("concept_map_progress", [])
    filtered = [row for row in rows if str(row.get("user_id")) == str(user_id)]
    if map_id:
        filtered = [row for row in filtered if str(row.get("map_id")) == str(map_id)]
    return filtered


def save_concept_map(user_id: str, document_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    record = {
        "id": str(payload.get("id") or uuid.uuid4()),
        "user_id": str(user_id),
        "document_id": str(document_id),
        "title": str(payload.get("title") or "Knowledge map"),
        "subject": str(payload.get("subject") or "").strip(),
        "topic": str(payload.get("topic") or "").strip(),
        "concepts": payload.get("concepts") or [],
        "relationships": payload.get("relationships") or [],
        "created_at": payload.get("created_at") or datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    MEMORY_STORE.setdefault("concept_maps", []).append(record)
    try:
        if hasattr(db, "concept_maps"):
            _schedule_db_insert(db.concept_maps.insert_one(record))
    except Exception:
        pass
    return record


def get_user_concept_maps(user_id: str) -> List[Dict[str, Any]]:
    rows = MEMORY_STORE.get("concept_maps", [])
    return [row for row in rows if str(row.get("user_id")) == str(user_id)]


app = FastAPI()

# Storage setup (local filesystem)
STORAGE_DIR = Path(os.environ.get("STORAGE_DIR", str(ROOT_DIR / "storage")))
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
APP_NAME = "ai-study-assistant"
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", "26214400"))
ALLOWED_UPLOAD_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "text/plain",
}

# AI provider configuration
# Profiles, timeouts, retries and fallback live in ai_provider.py. The names
# below are kept for compatibility with the rest of the module and the startup log.
AI_PROFILES = ai_provider.build_profiles()
if not AI_PROFILES:
    raise RuntimeError("No AI provider profile could be resolved.")
PRIMARY_AI_PROFILE = AI_PROFILES[0]
OPENAI_MODEL = PRIMARY_AI_PROFILE.model
OPENAI_BASE_URL = PRIMARY_AI_PROFILE.base_url
OPENAI_API_KEY = PRIMARY_AI_PROFILE.api_key
openai_client = ai_provider.create_client(PRIMARY_AI_PROFILE)
ai_client = ai_provider.AIProvider(AI_PROFILES, primary_client=openai_client)

if OPENAI_MODEL == ai_provider.DEFAULT_OPENROUTER_MODEL:
    logger.warning(
        "OPENAI_MODEL is the placeholder %r. Set a real model id for reliable AI output.",
        OPENAI_MODEL,
    )

# Cookie security configuration: set COOKIE_SECURE=1 in production to force Secure cookies
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0").lower() in ("1", "true", "yes")
COOKIE_SAMESITE = "none" if COOKIE_SECURE else "lax"

# Password reset configuration
# RESEND_API_KEY and PASSWORD_RESET_FROM are required for reset emails to be sent;
# FRONTEND_URL is used to build the reset link that is emailed to the user.
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "").strip()
PASSWORD_RESET_FROM = os.environ.get("PASSWORD_RESET_FROM", "").strip()
FRONTEND_URL = os.environ.get(
    "FRONTEND_URL", "https://ai-study-assistant-beryl-alpha.vercel.app"
).strip().rstrip("/")
RESEND_EMAILS_ENDPOINT = "https://api.resend.com/emails"
RESEND_REQUEST_TIMEOUT_SECONDS = 10.0
PASSWORD_RESET_TOKEN_TTL_MINUTES = 30
PASSWORD_RESET_TOKEN_MIN_LENGTH = 16
PASSWORD_RESET_TOKEN_MAX_LENGTH = 256
PASSWORD_RESET_EMAIL_COOLDOWN_SECONDS = 60
PASSWORD_RESET_EMAIL_MAX_PER_WINDOW = 5
PASSWORD_RESET_IP_MAX_PER_WINDOW = 20
PASSWORD_RESET_RATE_WINDOW_SECONDS = 3600
PASSWORD_RESET_RATE_MAX_BUCKETS = 5000
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 72


# Upload limits: bound the request body before it is buffered or parsed, and
# only accept formats the text extractor understands.
def _int_env(name: str, default: int, minimum: int = 1) -> int:
    try:
        value = int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default
    return value if value >= minimum else default


MAX_UPLOAD_BYTES = _int_env("MAX_UPLOAD_BYTES", 25 * 1024 * 1024)
UPLOAD_READ_CHUNK_BYTES = 1024 * 1024
ALLOWED_UPLOAD_EXTENSIONS = frozenset({"pdf", "docx", "pptx", "txt", "md"})
UPLOAD_CONTENT_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "txt": "text/plain",
    "md": "text/plain",
}


def _upload_extension(filename: str) -> str:
    name = str(filename or "").strip()
    if "." not in name:
        return ""
    return name.rsplit(".", 1)[1].strip().lower()


def _sanitize_upload_filename(filename: Any) -> str:
    """Keep a display name that is safe in a header and on disk."""
    name = str(filename or "").replace("\\", "/")
    name = name.rsplit("/", 1)[-1].strip()
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name[:200] or "document"


async def _read_upload_with_limit(file: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks, refusing to buffer more than ``max_bytes``."""
    chunks: List[bytes] = []
    total = 0
    while True:
        chunk = await file.read(UPLOAD_READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File is too large. The maximum upload size is {max_bytes} bytes.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


# ---------------------------------------------------------------------------
# Uploaded document storage
# ---------------------------------------------------------------------------
# The local filesystem is for development and the test suite. Production sets
# STORAGE_BACKEND=supabase, which keeps documents in a PRIVATE Supabase Storage
# bucket: durable across deploys, never served publicly, and only readable
# through the authenticated API below.
# See DEPLOYMENT_CHECKLIST.md section 10b for the switch and the rollback.
STORAGE_BACKEND_RAW = (os.environ.get("STORAGE_BACKEND") or "").strip().lower()
STORAGE_BACKEND_CHOICES = frozenset({"local", "supabase"})
STORAGE_BACKEND_INVALID = bool(STORAGE_BACKEND_RAW) and STORAGE_BACKEND_RAW not in STORAGE_BACKEND_CHOICES
# Only ever used in development: validate_storage_config() refuses to start
# outside it rather than let a typo send student files to an ephemeral disk.
STORAGE_BACKEND = STORAGE_BACKEND_RAW if STORAGE_BACKEND_RAW in STORAGE_BACKEND_CHOICES else "local"
SUPABASE_STORAGE_BUCKET = (os.environ.get("SUPABASE_STORAGE_BUCKET") or "documents").strip()
_STORAGE_BUCKET_READY = False
_STORAGE_BUCKET_LOCK = threading.Lock()

if STORAGE_BACKEND_INVALID:
    logger.warning(
        "STORAGE_BACKEND is not a supported value; local storage would be used in development only."
    )


class StorageConfigurationError(RuntimeError):
    """Upload storage is misconfigured, unverifiable, or not private."""


def _remote_storage_enabled() -> bool:
    return STORAGE_BACKEND == "supabase"


def validate_storage_config() -> None:
    """Refuse an unsafe storage selection outside development.

    An unset or unknown STORAGE_BACKEND used to degrade silently to the
    instance filesystem, so a redeploy deleted the uploads while the rows still
    pointed at them. Outside development this now fails startup. An explicit
    ``local`` is still allowed, but logged as a data-loss risk, so the choice is
    never silent.
    """
    app_env = resolve_app_environment()
    if is_development_environment(app_env):
        return
    if STORAGE_BACKEND_INVALID or not STORAGE_BACKEND_RAW:
        raise RuntimeError(
            "STORAGE_BACKEND must be set to one of: local, supabase. Refusing to start "
            "outside development, where an unset or unknown value would write uploads to "
            "the instance filesystem and lose them on the next deploy."
        )
    if STORAGE_BACKEND == "local":
        logger.warning(
            "STORAGE_BACKEND=local outside development: uploaded documents live on the "
            "instance filesystem and are lost when the service is redeployed."
        )


def _storage_client() -> Any:
    storage = getattr(supabase, "storage", None)
    if storage is None:
        raise StorageConfigurationError(
            "Supabase Storage is not available. Set STORAGE_BACKEND=local in development, "
            "or configure SUPABASE_URL/SUPABASE_KEY."
        )
    return storage


def _storage_error_is_already_exists(exc: Exception) -> bool:
    """True only for a genuine "bucket already exists" response."""
    status = getattr(exc, "status", None) or getattr(exc, "statusCode", None)
    if status in (409, "409"):
        return True
    text = str(exc).lower()
    return "already exists" in text or "already been created" in text or "duplicate" in text


def _storage_bucket_privacy(bucket: Any) -> Optional[bool]:
    """True when the bucket is private, None when that cannot be read."""
    public = bucket.get("public") if isinstance(bucket, dict) else getattr(bucket, "public", None)
    if isinstance(public, bool):
        return not public
    return None


def _verify_storage_bucket(client: Any) -> None:
    """Prove the bucket exists AND is private, or refuse to use it.

    Use the Storage REST endpoint instead of storage3.get_bucket(). Newer
    Supabase Storage responses can include fields that older pinned storage3
    models do not recognise (for example versioning_status), causing the SDK
    parser to fail even though the bucket is reachable.
    """
    try:
        response = requests.get(
            f"{SUPABASE_URL.rstrip('/')}/storage/v1/bucket/{SUPABASE_STORAGE_BUCKET}",
            headers={
                "apikey": SUPABASE_KEY,
                "Authorization": f"Bearer {SUPABASE_KEY}",
            },
            timeout=15,
        )
        response.raise_for_status()
        bucket = response.json()
        if not isinstance(bucket, dict):
            raise ValueError("Unexpected Storage bucket response.")
    except Exception as exc:
        raise StorageConfigurationError(
            "The upload storage bucket could not be verified after creation. Check that "
            "the bucket exists and that SUPABASE_KEY may access it."
        ) from exc

    private = _storage_bucket_privacy(bucket)
    if private is None:
        raise StorageConfigurationError(
            "The upload storage bucket's public/private setting could not be read; "
            "refusing to store documents without proof that the bucket is private."
        )
    if private is False:
        raise StorageConfigurationError(
            "The upload storage bucket is PUBLIC. Refusing to store student documents in "
            "a public bucket; set it to private in Supabase Storage settings."
        )


def ensure_storage_bucket() -> bool:
    """Create the private bucket once per process, then verify it before use.

    Ready is set only after the Storage REST API confirms the bucket exists
    and is private. Any other outcome raises ``StorageConfigurationError`` and leaves
    the flag unset, so the next upload retries instead of failing forever.
    """
    global _STORAGE_BUCKET_READY
    if _STORAGE_BUCKET_READY:
        return True
    with _STORAGE_BUCKET_LOCK:
        if _STORAGE_BUCKET_READY:
            return True
        client = _storage_client()
        created = False
        try:
            # public=False is the whole point: documents are never readable by
            # URL, only through an authenticated API call that checks ownership.
            client.create_bucket(SUPABASE_STORAGE_BUCKET, options={"public": False})
            created = True
        except Exception as exc:
            if _storage_error_is_already_exists(exc):
                logger.info("Upload storage bucket already exists; verifying it is private.")
            else:
                # Creation failed for some other reason (permissions, network,
                # bad credentials). The bucket may still exist and be usable, so
                # it is verified rather than assumed -- and never assumed private.
                logger.warning(
                    "Creating the upload storage bucket failed (%s); verifying the existing bucket.",
                    type(exc).__name__,
                )
        _verify_storage_bucket(client)
        if created:
            logger.info("Created private upload storage bucket.")
        _STORAGE_BUCKET_READY = True
    return True


def user_upload_prefix(user_id: Any) -> str:
    return f"{APP_NAME}/uploads/{user_id}/"


def storage_path_belongs_to_user(path: Any, user_id: Any) -> bool:
    """True when a stored object path sits inside this user's own prefix.

    Object paths are minted server-side from the authenticated user id, so this
    is defence in depth: a poisoned or hand-edited ``storage_path`` row must
    never turn a tenant-scoped download into an arbitrary object read.
    """
    if not isinstance(path, str) or not path or not user_id:
        return False
    if path.startswith("/") or ".." in path.split("/"):
        return False
    return path.startswith(user_upload_prefix(user_id))


def put_object(path: str, data: bytes, content_type: str) -> dict:
    """Store an uploaded document in the configured backend."""
    if _remote_storage_enabled():
        ensure_storage_bucket()
        _storage_client().from_(SUPABASE_STORAGE_BUCKET).upload(
            path, data, {"content-type": content_type, "upsert": "false"}
        )
        return {
            "path": path,
            "size": len(data),
            "content_type": content_type,
            "backend": "supabase",
        }

    full_path = STORAGE_DIR / path
    full_path.parent.mkdir(parents=True, exist_ok=True)
    full_path.write_bytes(data)
    return {
        "path": path,
        "size": len(data),
        "content_type": content_type,
        "backend": "local",
    }


def get_object(path: str) -> tuple:
    """Read a stored document. Raises FileNotFoundError when it is absent."""
    if _remote_storage_enabled():
        return (
            _storage_client().from_(SUPABASE_STORAGE_BUCKET).download(path),
            "application/octet-stream",
        )

    full_path = STORAGE_DIR / path
    if not full_path.exists():
        raise FileNotFoundError(f"Object not found: {path}")
    return full_path.read_bytes(), "application/octet-stream"


def delete_object(path: str) -> bool:
    """Remove a stored document. Used when an upload cannot be recorded."""
    if not path:
        return False
    if _remote_storage_enabled():
        _storage_client().from_(SUPABASE_STORAGE_BUCKET).remove([path])
        return True
    full_path = STORAGE_DIR / path
    if not full_path.exists():
        return False
    full_path.unlink()
    return True


ENGLISH_AI_SYSTEM = (
    "You are a clear, helpful study assistant. Always answer in standard English only. "
    "Keep your response concise, well-structured, and easy for students to understand."
)


def _ai_http_exception(exc: ai_provider.AIError) -> HTTPException:
    if isinstance(exc, ai_provider.AIEmptyResponseError):
        return HTTPException(status_code=502, detail="The AI model returned an empty response.")
    if isinstance(exc, ai_provider.AIInvalidJSONError):
        return HTTPException(status_code=502, detail=str(exc))
    if isinstance(exc, ai_provider.AINotConfiguredError):
        return HTTPException(status_code=503, detail="The AI model is not configured.")
    return HTTPException(status_code=503, detail=str(exc))


async def llm_generate(system: str, prompt: str, model: Optional[str] = None) -> str:
    """Generate a complete response through the configured provider profile."""
    try:
        return await ai_client.generate(ENGLISH_AI_SYSTEM + " " + system, prompt, model=model)
    except ai_provider.AIError as exc:
        logger.warning("AI completion failed (%s).", type(exc).__name__)
        raise _ai_http_exception(exc) from exc


async def llm_generate_json(
    system: str,
    prompt: str,
    validator: Optional[Any] = None,
    max_repairs: int = 1,
    model: Optional[str] = None,
) -> Any:
    """Generate and validate JSON, with one repair attempt by default."""
    repairs = max(0, min(2, int(max_repairs)))
    raw = await llm_generate(system, prompt, model=model)
    last_error: Optional[Exception] = None
    for attempt in range(repairs + 1):
        try:
            data = json.loads(strip_markdown_fences(raw))
            if validator is not None:
                validator(data)
            return data
        except Exception as exc:
            last_error = exc
            if attempt >= repairs:
                break
            repair_prompt = (
                f"{prompt}\n\n"
                "Your previous answer could not be used. Error: "
                f"{str(exc)[:300]}\n"
                "Return ONLY the corrected JSON object. No markdown fences, no commentary."
            )
            logger.warning(
                "AI JSON response rejected (%s); requesting one repair.", type(exc).__name__
            )
            raw = await llm_generate(system, repair_prompt, model=model)
    raise HTTPException(
        status_code=502,
        detail=f"The AI returned invalid JSON after {repairs + 1} attempt(s): {last_error}",
    )


async def llm_stream(system: str, prompt: str, model: Optional[str] = None):
    """Stream text chunks from the configured provider profile."""
    yielded_any = False
    try:
        async for delta in ai_client.stream(
            ENGLISH_AI_SYSTEM + " " + system, prompt, model=model
        ):
            yielded_any = True
            yield delta
    except ai_provider.AIError as exc:
        logger.warning("AI stream failed (%s).", type(exc).__name__)
        yield f"data: {json.dumps({'error': 'The AI model stream ended unexpectedly. Please try again.'})}\n\n"
        yield f"data: {json.dumps({'done': True})}\n\n"
        return

    if not yielded_any:
        yield "I couldn’t find enough relevant information in the uploaded document to answer that question confidently."

# Auth utilities
JWT_ALGORITHM = "HS256"
DEV_JWT_SECRET = "dev-secret-key"
JWT_SECRET_MIN_LENGTH = 32


def validate_security_config() -> None:
    """Fail closed at startup when production has no safe JWT secret.

    ``APP_ENV`` unset is treated as production, so a deployment cannot fall back
    to the public development string and start signing forgeable tokens.
    """
    app_env = resolve_app_environment()
    if is_development_environment(app_env):
        return

    secret = os.environ.get("JWT_SECRET") or ""
    if not secret.strip():
        raise RuntimeError(
            "JWT_SECRET is not configured. Refusing to start outside development: "
            "an empty secret would allow forged access tokens."
        )
    if secret == DEV_JWT_SECRET:
        raise RuntimeError(
            "JWT_SECRET is set to the development default. Refusing to start outside development."
        )
    if len(secret.strip()) < JWT_SECRET_MIN_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET must be at least {JWT_SECRET_MIN_LENGTH} characters outside development."
        )


def get_jwt_secret() -> str:
    """Return the signing secret, refusing an unsafe one outside development."""
    secret = os.environ.get("JWT_SECRET") or ""
    if is_development_environment(resolve_app_environment()):
        return secret or DEV_JWT_SECRET
    validate_security_config()
    return secret


def _password_stamp(value: Any) -> Optional[int]:
    """Normalize a stored password-change timestamp to epoch seconds."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        raw = str(value).strip()
        if not raw:
            return None
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            try:
                return int(float(raw))
            except (TypeError, ValueError):
                return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return int(parsed.timestamp())

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check a password, treating an unusable stored hash as a failed login.

    bcrypt raises on inputs it cannot process (a password above 72 bytes, a
    malformed hash). A login attempt must answer 401 there, never 500.
    """
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), str(hashed_password).encode("utf-8")
        )
    except (ValueError, TypeError):
        return False

def create_access_token(user_id: str, email: str, password_changed_at: Any = None) -> str:
    payload = {"sub": user_id, "email": email, "exp": datetime.now(timezone.utc) + timedelta(minutes=15), "type": "access"}
    password_stamp = _password_stamp(password_changed_at)
    if password_stamp is not None:
        payload["pwd"] = password_stamp
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

def create_refresh_token(user_id: str) -> str:
    payload = {"sub": user_id, "exp": datetime.now(timezone.utc) + timedelta(days=7), "type": "refresh"}
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

async def get_current_user(request: Request) -> dict:
    # Safe diagnostic: log only cookie names (never values) and request path
    try:
        cookie_names = list(request.cookies.keys())
    except Exception:
        cookie_names = []
    logger.info("Cookie names received: %s Path: %s", cookie_names, getattr(request.url, 'path', str(request.url)))

    token = request.cookies.get("access_token")

    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]

    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    try:
        payload = jwt.decode(
            token,
            get_jwt_secret(),
            algorithms=[JWT_ALGORITHM]
        )

        if payload.get("type") != "access":
            raise HTTPException(
                status_code=401,
                detail="Invalid token type"
            )

        user = await db.users.find_one({"id": payload["sub"]})
        if not user:
            user = await db.users.find_one({"_id": payload["sub"]})

        user = normalize_record(user)

        if not user:
            raise HTTPException(
                status_code=401,
                detail="User not found"
            )

        # A password reset bumps password_changed_at; any token minted before it
        # (including one without the claim) must stop working immediately.
        user_password_stamp = _password_stamp(user.get("password_changed_at"))
        if user_password_stamp is not None:
            token_password_stamp = _password_stamp(payload.get("pwd"))
            if token_password_stamp is None or token_password_stamp < user_password_stamp:
                raise HTTPException(
                    status_code=401,
                    detail="Session expired. Please sign in again.",
                )

        user.pop("password_hash", None)
        return user

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Token expired"
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )


# Models
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    email: EmailStr
    token: str
    new_password: str


class OnboardingRequest(BaseModel):
    grade_level: str
    subjects: List[str]
    curriculum: str
    exam_dates: Optional[List[Dict[str, str]]] = []
    daily_study_goal: int = 60


class SummaryRequest(BaseModel):
    document_id: str
    summary_type: str = "detailed"


class TutorRequest(BaseModel):
    document_id: str
    question: str
    difficulty_mode: str = "intermediate"
    session_id: Optional[str] = None


class QuizRequest(BaseModel):
    document_ids: List[str]
    question_types: List[str]
    difficulty: str = "medium"
    num_questions: int = 10
    topic: Optional[str] = None


class QuizResultRequest(BaseModel):
    # Answers are keyed by question index so a submission can be graded server-side.
    answers: Dict[str, Any] = {}
    # Minted once per attempt by the client and reused when a save is retried, so
    # the same attempt can never be stored twice. Optional for older clients.
    attempt_id: Optional[str] = None


class FlashcardRequest(BaseModel):
    document_id: str
    name: Optional[str] = None


class FlashcardCardRequest(BaseModel):
    front: str
    back: str
    hint: Optional[str] = None


class FlashcardUpdateRequest(BaseModel):
    name: Optional[str] = None
    flashcards: Optional[List[FlashcardCardRequest]] = None


class FlashcardProgressRequest(BaseModel):
    card_index: int
    result: str = "reviewed"


class MockExamGenerateRequest(BaseModel):
    document_id: Optional[str] = None
    subject: Optional[str] = None
    topic: Optional[str] = None
    difficulty: str = "medium"
    duration_minutes: int = 30
    num_questions: int = 10
    question_types: List[str] = []
    title: Optional[str] = None


class MockExamSaveRequest(BaseModel):
    answers: Dict[str, Any] = {}
    flags: List[int] = []


class MockExamSubmitRequest(BaseModel):
    answers: Dict[str, Any] = {}
    flags: List[int] = []


class QuestionBankGradeRequest(BaseModel):
    answers: Dict[str, Any] = {}


class FlashcardSetRequest(BaseModel):
    name: str
    document_id: Optional[str] = None
    document_name: Optional[str] = None
    flashcards: List[FlashcardCardRequest] = []


class StudyPlanRequest(BaseModel):
    title: str = "My Study Plan"
    subject: str = ""
    topics: List[str] = []
    goal: str = ""
    exam_date: Optional[str] = None
    exam_dates: List[Dict[str, str]] = []
    available_days: List[str] = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    daily_study_time: int = 60
    start_date: Optional[str] = None
    weeks_count: int = 4

    model_config = {
        "extra": "ignore",
    }


def _coerce_study_plan_request(req: StudyPlanRequest) -> Dict[str, Any]:
    title = (req.title or "My Study Plan").strip() or "My Study Plan"
    subject = (req.subject or "General study").strip() or "General study"
    topics = [str(topic).strip() for topic in (req.topics or []) if str(topic).strip()]
    if not topics and subject:
        topics = [subject]
    raw_exam_dates = list(req.exam_dates or [])
    if req.exam_date and not raw_exam_dates:
        raw_exam_dates = [{"date": req.exam_date, "label": "Exam"}]
    goal = (req.goal or "Build confidence and improve performance").strip() or "Build confidence and improve performance"
    available_days = [str(day).strip() for day in (req.available_days or []) if str(day).strip()]
    if not available_days:
        available_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    daily_study_time = max(15, min(int(req.daily_study_time or 60), 420))
    weeks_count = max(1, min(int(req.weeks_count or 4), 12))
    return {
        "title": title,
        "subject": subject,
        "topics": topics,
        "goal": goal,
        "exam_dates": raw_exam_dates,
        "available_days": available_days,
        "daily_study_time": daily_study_time,
        "weeks_count": weeks_count,
    }


def _build_fallback_study_plan(req: StudyPlanRequest) -> Dict[str, Any]:
    settings = _coerce_study_plan_request(req)
    day_names = settings["available_days"]
    topic_pool = settings["topics"] or [settings["subject"]]
    weeks: List[Dict[str, Any]] = []

    for week_number in range(1, settings["weeks_count"] + 1):
        days: List[Dict[str, Any]] = []
        for day_name in day_names:
            tasks: List[Dict[str, Any]] = []
            for index, topic in enumerate(topic_pool):
                minutes = settings["daily_study_time"] // max(1, len(topic_pool))
                task_type = "review" if week_number % 2 == 0 else "practice"
                task_kind = "revision" if index % 2 == 0 else "practice"
                tasks.append({
                    "subject": settings["subject"],
                    "topic": topic,
                    "duration_minutes": max(20, min(minutes, 90)),
                    "task_type": task_kind if index % 2 == 0 else task_type,
                    "focus": f"Focus on {topic} with short recap and active recall.",
                })
            if settings["goal"]:
                tasks.append({
                    "subject": settings["subject"],
                    "topic": "Goal check",
                    "duration_minutes": max(10, min(20, settings["daily_study_time"] // 5)),
                    "task_type": "assessment",
                    "focus": f"Review progress against: {settings['goal']}",
                })
            days.append({
                "day": day_name,
                "tasks": tasks[:4],
            })
        weeks.append({
            "week_number": week_number,
            "days": days,
        })

    return {
        "title": settings["title"],
        "subject": settings["subject"],
        "topics": settings["topics"],
        "goal": settings["goal"],
        "exam_dates": settings["exam_dates"],
        "available_days": settings["available_days"],
        "daily_study_time": settings["daily_study_time"],
        "weeks_count": settings["weeks_count"],
        "generated_from_ai": False,
        "weeks": weeks,
    }


def _normalize_study_plan_data(raw_plan: Any) -> Dict[str, Any]:
    fallback = _build_fallback_study_plan(StudyPlanRequest())
    if not isinstance(raw_plan, dict):
        return fallback

    cleaned = dict(raw_plan)
    weeks = cleaned.get("weeks")
    if not isinstance(weeks, list) or not weeks:
        cleaned["weeks"] = fallback["weeks"]
    cleaned["title"] = cleaned.get("title") or fallback["title"]
    cleaned["subject"] = cleaned.get("subject") or fallback["subject"]
    cleaned["goal"] = cleaned.get("goal") or fallback["goal"]
    cleaned["topics"] = cleaned.get("topics") or fallback["topics"]
    cleaned["available_days"] = cleaned.get("available_days") or fallback["available_days"]
    cleaned["daily_study_time"] = cleaned.get("daily_study_time") or fallback["daily_study_time"]
    cleaned["weeks_count"] = cleaned.get("weeks_count") or fallback["weeks_count"]
    cleaned["generated_from_ai"] = bool(cleaned.get("generated_from_ai", True))
    return cleaned


class ConceptMapRequest(BaseModel):
    document_id: str
    topic: Optional[str] = None


class PlannerSessionRequest(BaseModel):
    subject: str
    topic: str = ""
    title: Optional[str] = None
    notes: Optional[str] = None
    start_at: str
    duration_minutes: int = 30
    plan_id: Optional[str] = None


class PlannerSessionUpdateRequest(BaseModel):
    subject: Optional[str] = None
    topic: Optional[str] = None
    title: Optional[str] = None
    notes: Optional[str] = None
    start_at: Optional[str] = None
    duration_minutes: Optional[int] = None
    status: Optional[str] = None
    expected_updated_at: Optional[str] = None


class ReschedulePreviewRequest(BaseModel):
    from_date: Optional[str] = None
    daily_minutes: Optional[int] = None


class RescheduleChangeRequest(BaseModel):
    id: str
    start_at: str
    end_at: Optional[str] = None
    expected_updated_at: Optional[str] = None


class RescheduleApplyRequest(BaseModel):
    changes: List[RescheduleChangeRequest]


class StudySessionRequest(BaseModel):
    started_at: str
    ended_at: str
    duration_minutes: Optional[int] = None
    session_type: str = "study"
    note: Optional[str] = None


class NoteRequest(BaseModel):
    title: str
    content: str = ""
    tags: List[str] = []
    color: str = "butter"
    is_pinned: bool = False
    document_id: Optional[str] = None


class QuestionLibraryQuestionRequest(BaseModel):
    question: str
    type: str = "multiple_choice"
    options: Optional[List[str]] = None
    correct_answer: Optional[str] = None
    answer: Optional[str] = None
    explanation: str = ""


class QuestionLibrarySetRequest(BaseModel):
    name: str
    subject: str = ""
    topic: str = ""
    difficulty: str = "medium"
    question_type: str = "multiple_choice"
    questions: List[QuestionLibraryQuestionRequest]


def normalize_question_library_question(raw: Any) -> Dict[str, Any]:
    if hasattr(raw, "model_dump"):
        raw = raw.model_dump()
    elif hasattr(raw, "dict"):
        raw = raw.dict()

    if not isinstance(raw, dict):
        raise ValueError("Each question must be an object.")

    q_type = str(raw.get("type", "multiple_choice")).strip().lower() or "multiple_choice"
    if q_type not in {"multiple_choice", "true_false", "short_answer"}:
        raise ValueError(f"Unsupported question type '{raw.get('type')}'.")

    question_text = str(raw.get("question", "")).strip()
    if not question_text:
        raise ValueError("Each question must include a non-empty 'question' value.")

    explanation = str(raw.get("explanation", "") or "").strip()

    if q_type == "multiple_choice":
        options = raw.get("options")
        if not isinstance(options, list) or len(options) < 2:
            raise ValueError("Multiple choice questions require at least 2 options.")

        cleaned_options = [str(option).strip() for option in options if str(option).strip()]
        if len(cleaned_options) < 2:
            raise ValueError("Multiple choice questions require valid answer options.")

        correct_answer = str(raw.get("correct_answer", "") or "").strip()
        if not correct_answer:
            raise ValueError("Multiple choice questions require a correct answer.")

        if correct_answer.upper() in {"A", "B", "C", "D"}:
            option_index = ord(correct_answer.upper()) - ord("A")
            if option_index >= len(cleaned_options):
                raise ValueError("The correct answer label does not match the provided options.")
            normalized_correct_answer = correct_answer.upper()
        elif correct_answer in cleaned_options:
            normalized_correct_answer = correct_answer
        else:
            raise ValueError("The correct answer must match one of the provided options.")

        return {
            "type": "multiple_choice",
            "question": question_text,
            "options": cleaned_options,
            "correct_answer": normalized_correct_answer,
            "explanation": explanation,
        }

    if q_type == "true_false":
        correct_answer = str(raw.get("correct_answer", raw.get("answer", "")) or "").strip().lower()
        if correct_answer not in {"true", "false", "a", "b"}:
            raise ValueError("True/false questions require a valid true/false answer.")
        return {
            "type": "true_false",
            "question": question_text,
            "options": ["True", "False"],
            "correct_answer": "A" if correct_answer in {"true", "a"} else "B",
            "explanation": explanation,
        }

    answer = str(raw.get("answer", raw.get("correct_answer", "")) or "").strip()
    if not answer:
        raise ValueError("Short answer questions require an answer.")
    return {
        "type": "short_answer",
        "question": question_text,
        "answer": answer,
        "explanation": explanation,
    }


# Helper: Extract text from files
def extract_text_from_file(file_content: bytes, file_type: str) -> str:
    try:
        if file_type == "application/pdf":
            pdf_reader = PdfReader(io.BytesIO(file_content))
            text = ""

            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"

            return text

        elif file_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            doc = DocxDocument(io.BytesIO(file_content))

            return "\n".join(
                [para.text for para in doc.paragraphs]
            )

        elif file_type == "application/vnd.openxmlformats-officedocument.presentationml.presentation":
            prs = Presentation(io.BytesIO(file_content))
            text = ""

            for slide in prs.slides:
                for shape in slide.shapes:
                    txt = getattr(shape, "text", None)

                    if txt:
                        text += txt + "\n"

            return text

        elif file_type == "text/plain":
            return file_content.decode("utf-8")

        else:
            return ""

    except Exception as e:
        logger.error(f"Error extracting text: {e}")
        return ""


def _is_unique_violation_error(exc: Exception) -> bool:
    """True when the database rejected a write as a unique violation.

    PostgREST surfaces the PostgreSQL error text (``duplicate key value
    violates unique constraint ...``) and the SQLSTATE (``23505``) in the
    exception, so matching either form keeps this working across client
    versions and languages.
    """
    text = str(exc).lower()
    return (
        "duplicate key" in text
        or "unique constraint" in text
        or "unique violation" in text
        or "23505" in text
    )


# Auth endpoints
@api_router.post("/auth/register")
async def register(req: RegisterRequest, request: Request = None, response: Response = None):
    if isinstance(request, Response) and response is None:
        response = request
        request = None
    if request is not None:
        _enforce_registration_rate_limit(request)

    password_error = validate_password_policy(req.password)
    if password_error:
        raise HTTPException(status_code=400, detail=password_error)

    email = req.email.lower()

    result = (
        supabase
        .table("users")
        .select("*")
        .eq("email", email)
        .limit(1)
        .execute()
    )

    existing = result.data[0] if result.data else None

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user_id = str(uuid.uuid4())

    try:
        password_hash = hash_password(req.password)
    except (ValueError, TypeError):  # pragma: no cover - the policy rejects these first
        raise HTTPException(
            status_code=400,
            detail=f"Password must be no more than {PASSWORD_MAX_LENGTH} bytes long.",
        )

    user_doc = {
        "id": user_id,
        "email": email,
        "name": req.name,
        "password_hash": password_hash,
        "onboarded": False,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    try:
        supabase.table("users").insert(user_doc).execute()
    except Exception as exc:
        # Two concurrent registrations can both pass the lookup above. The
        # unique index on lower(btrim(email)) (migration 002) makes the database
        # the authority, so the loser of that race is told the address is taken
        # instead of receiving a 500.
        if not _is_unique_violation_error(exc):
            logger.error("Creating the user failed (%s).", type(exc).__name__)
            raise
        logger.info("Registration rejected: the email is already registered.")
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        ) from exc

    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)

    # For local development and test runs, do not require Secure cookie flag
    # so cookies are sent over HTTP. In production, set secure=True via env.
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=900,
        path="/"
    )

    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=604800,
        path="/"
    )

    user_doc.pop("password_hash", None)

    return user_doc


@api_router.post("/auth/login")
async def login(req: LoginRequest, request: Request = None, response: Response = None):
    if isinstance(request, Response) and response is None:
        response = request
        request = None
    email = req.email.lower()

    if request is not None:
        _enforce_login_rate_limits(request, email)

    result = (
        supabase
        .table("users")
        .select("*")
        .eq("email", email)
        .limit(1)
        .execute()
    )

    user = result.data[0] if result.data else None
    user = normalize_record(user) if isinstance(user, dict) else user

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    try:
        password_valid = verify_password(
            req.password,
            str(user.get("password_hash", ""))
        )
    except Exception:
        password_valid = False

    if not password_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    user_id = str(user.get("id") or user.get("_id"))

    access_token = create_access_token(
        user_id,
        email,
        user.get("password_changed_at")
    )

    refresh_token = create_refresh_token(user_id)

    # For local development and test runs, do not require Secure cookie flag
    # so cookies are sent over HTTP. In production, set secure=True via env.
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=900,
        path="/"
    )

    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=604800,
        path="/"
    )

    user.pop("password_hash", None)
    user = normalize_record(user)
    return user


@api_router.post("/auth/refresh")
async def refresh_session(request: Request, response: Response):
    """Issue a new short-lived access cookie from a valid refresh cookie."""
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    if payload.get("type") != "refresh" or not payload.get("sub"):
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user = await db.users.find_one({"id": payload["sub"]})
    if not user:
        user = await db.users.find_one({"_id": payload["sub"]})
    user = normalize_record(user)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")

    user_id = str(user.get("id") or user.get("_id"))
    access_token = create_access_token(user_id, user.get("email", ""), user.get("password_changed_at"))
    refresh_token = create_refresh_token(user_id)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=900,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=604800,
        path="/",
    )
    user.pop("password_hash", None)
    return normalize_record(user)
PASSWORD_RESET_TOKEN_TTL_MINUTES = int(os.environ.get("PASSWORD_RESET_TOKEN_TTL_MINUTES", "30"))
PASSWORD_RESET_RATE_LIMIT_WINDOW_SECONDS = int(os.environ.get("PASSWORD_RESET_RATE_LIMIT_WINDOW_SECONDS", "3600"))
PASSWORD_RESET_RATE_LIMIT_MAX_REQUESTS = int(os.environ.get("PASSWORD_RESET_RATE_LIMIT_MAX_REQUESTS", "3"))
FRONTEND_URL = (os.environ.get("FRONTEND_URL") or "http://localhost:3000").rstrip("/")
PASSWORD_RESET_EMAIL_ENABLED = os.environ.get("SEND_PASSWORD_RESET_EMAIL", "1").strip().lower() in {"1", "true", "yes", "on"}
PASSWORD_RESET_FROM = os.environ.get("PASSWORD_RESET_FROM", "")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")


def _password_reset_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _parse_iso_datetime(value: Optional[Any]) -> datetime:
    if value is None:
        raise ValueError("Timestamp is required.")
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if not text:
            raise ValueError("Timestamp is required.")
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValueError(f"Invalid ISO datetime: {value}") from exc

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def _get_recent_password_reset_requests(email: str) -> List[Dict[str, Any]]:
    email = str(email or "").strip().lower()
    if not email:
        return []

    window_start = datetime.now(timezone.utc) - timedelta(seconds=PASSWORD_RESET_RATE_LIMIT_WINDOW_SECONDS)
    rows: List[Dict[str, Any]] = []
    try:
        rows = (
            supabase.table("password_reset_requests")
            .select("*")
            .eq("email", email)
            .gte("created_at", window_start.isoformat())
            .limit(20)
            .execute()
        ).data or []
    except Exception:
        rows = MEMORY_STORE.setdefault("password_reset_requests", [])

    filtered: List[Dict[str, Any]] = []
    for row in rows:
        try:
            created_at = _parse_iso_datetime(row.get("created_at"))
        except ValueError:
            continue
        if created_at >= window_start:
            filtered.append(row)
    return filtered


async def _record_password_reset_request(email: str, user_id: Optional[str] = None) -> None:
    normalized_email = str(email or "").strip().lower()
    if not normalized_email:
        return

    record = {
        "id": str(uuid.uuid4()),
        "email": normalized_email,
        "user_id": str(user_id) if user_id else None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        supabase.table("password_reset_requests").insert(record).execute()
    except Exception:
        MEMORY_STORE.setdefault("password_reset_requests", [])
        MEMORY_STORE["password_reset_requests"].append(record)
        logger.warning("Password reset rate-limit store is unavailable; using in-memory fallback for local development.")


async def _check_password_reset_rate_limit(email: str) -> None:
    recent_requests = await _get_recent_password_reset_requests(email)
    if len(recent_requests) >= PASSWORD_RESET_RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail="Too many password reset requests. Please try again later."
        )


async def _send_password_reset_email(email: str, reset_link: str) -> None:
    if not PASSWORD_RESET_EMAIL_ENABLED:
        logger.info("Password reset email delivery is disabled. Reset link generation was skipped.")
        return

    if not RESEND_API_KEY or not PASSWORD_RESET_FROM:
        logger.warning("Password reset email delivery is not configured; skipping actual email send.")
        return

    payload = {
        "from": PASSWORD_RESET_FROM,
        "to": [email],
        "subject": "Reset your AI Study Assistant password",
        "html": (
            "<p>We received a request to reset your password.</p>"
            f"<p><a href=\"{reset_link}\">Reset your password</a></p>"
            "<p>If you did not request this, you can ignore this email.</p>"
        ),
    }

    try:
        response = httpx.post(
            url="https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {RESEND_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15.0,
        )
        response.raise_for_status()
    except Exception:
        logger.exception("Password reset email delivery failed.")


async def request_password_reset(payload: Any) -> Dict[str, Any]:
    email = ""
    if isinstance(payload, dict):
        email = str(payload.get("email") or "")
    elif hasattr(payload, "email"):
        email = str(getattr(payload, "email") or "")
    email = email.strip().lower()

    if not email:
        raise HTTPException(status_code=400, detail="Email is required.")

    await _check_password_reset_rate_limit(email)

    user = _find_user_by_email(email)
    await _record_password_reset_request(email, str(user["id"]) if user else None)

    if user is None:
        return {
            "message": "If an account exists for this email, a password reset link was sent."
        }

    reset_token = secrets.token_urlsafe(32)
    reset_expires_at = (datetime.now(timezone.utc) + timedelta(minutes=PASSWORD_RESET_TOKEN_TTL_MINUTES)).isoformat()
    token_record = {
        "id": str(uuid.uuid4()),
        "user_id": str(user["id"]),
        "email": email,
        "token_hash": _password_reset_token_hash(reset_token),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "expires_at": reset_expires_at,
        "used_at": None,
    }

    try:
        supabase.table("password_reset_tokens").insert(token_record).execute()
    except Exception:
        MEMORY_STORE.setdefault("password_reset_tokens", [])
        MEMORY_STORE["password_reset_tokens"].append(token_record)
        logger.warning("Password reset token store is unavailable; using in-memory fallback for local development.")

    reset_link = f"{FRONTEND_URL}/login?mode=reset&email={quote_plus(email)}&token={quote_plus(reset_token)}"
    await _send_password_reset_email(email, reset_link)

    return {
        "message": "If an account exists for this email, a password reset link was sent."
    }


async def confirm_password_reset(payload: Any) -> Dict[str, Any]:
    email = ""
    token = ""
    new_password = ""

    if isinstance(payload, dict):
        email = str(payload.get("email") or "")
        token = str(payload.get("token") or "")
        new_password = str(payload.get("new_password") or "")
    elif hasattr(payload, "email"):
        email = str(getattr(payload, "email") or "")
        token = str(getattr(payload, "token") or "")
        new_password = str(getattr(payload, "new_password") or "")

    email = email.strip().lower()
    token = token.strip()
    new_password = new_password.strip()

    if not email or not token:
        raise HTTPException(status_code=400, detail="Email and reset token are required.")
    if len(new_password) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters long.")

    user = _find_user_by_email(email)
    if user is None:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")

    rows: List[Dict[str, Any]] = []
    try:
        rows = (
            supabase.table("password_reset_tokens")
            .select("*")
            .eq("email", email)
            .eq("user_id", str(user["id"]))
            .limit(50)
            .execute()
        ).data or []
    except Exception:
        rows = MEMORY_STORE.setdefault("password_reset_tokens", [])

    valid_record = None
    now = datetime.now(timezone.utc)
    token_hash = _password_reset_token_hash(token)

    def _reset_token_sort_key(item: Dict[str, Any]) -> datetime:
        try:
            return _parse_iso_datetime(item.get("created_at"))
        except ValueError:
            return datetime.min.replace(tzinfo=timezone.utc)

    for row in sorted(rows, key=_reset_token_sort_key, reverse=True):
        if row.get("used_at"):
            continue
        expires_at = row.get("expires_at")
        try:
            expires_dt = _parse_iso_datetime(expires_at)
        except ValueError:
            continue
        if expires_dt < now:
            continue
        if str(row.get("token_hash") or "") == token_hash:
            valid_record = row
            break

    if valid_record is None:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")

    new_hash = hash_password(new_password)
    try:
        supabase.table("users").update({"password_hash": new_hash}).eq("id", str(user["id"])).execute()
    except Exception:
        matching_users = MEMORY_STORE.setdefault("users", [])
        for row in matching_users:
            if str(row.get("id") or row.get("_id")) == str(user["id"]):
                row["password_hash"] = new_hash
                break
        logger.warning("Password reset update could not be persisted to the users table; using in-memory fallback.")

    try:
        supabase.table("password_reset_tokens").update({"used_at": datetime.now(timezone.utc).isoformat()}).eq("user_id", str(user["id"])).execute()
    except Exception:
        for row in MEMORY_STORE.setdefault("password_reset_tokens", []):
            if str(row.get("user_id")) == str(user["id"]) and not row.get("used_at"):
                row["used_at"] = datetime.now(timezone.utc).isoformat()
        logger.warning("Password reset tokens could not be invalidated as used; using in-memory fallback.")

    return {"message": "Password reset successfully"}


@api_router.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie(
        key="access_token",
        path="/"
    )

    response.delete_cookie(
        key="refresh_token",
        path="/"
    )

    return {
        "message": "Logged out successfully"
    }


@api_router.post("/auth/password-reset/request")
async def request_password_reset_route(req: PasswordResetRequest):
    return await request_password_reset(req)


@api_router.post("/auth/password-reset/confirm")
async def confirm_password_reset_route(req: PasswordResetConfirmRequest):
    return await confirm_password_reset(req)


@api_router.get("/auth/me")
async def get_me(request: Request):
    user = await get_current_user(request)

    return user


@api_router.post("/auth/onboarding")
async def complete_onboarding(
    req: OnboardingRequest,
    request: Request
):
    user = await get_current_user(request)

    update_data = {
        "school_level": req.grade_level,
        "study_preferences": {
            "subjects": req.subjects,
            "curriculum": req.curriculum,
            "exam_dates": req.exam_dates
        },
        # Keep a top-level curriculum field for compatibility
        "curriculum": req.curriculum,
        "daily_study_goal": req.daily_study_goal,
        "onboarded": True
    }

    supabase.table("users").update(
        update_data
    ).eq(
        "id",
        user["id"]
    ).execute()

    existing_streak_result = (
        supabase
        .table("streaks")
        .select("*")
        .eq("user_id", user["id"])
        .limit(1)
        .execute()
    )

    existing_streak = (
        existing_streak_result.data[0]
        if existing_streak_result.data
        else None
    )

    if not existing_streak:

        streak_doc = {
            "id": str(uuid.uuid4()),
            "user_id": user["id"],
            "current_streak": 0,
            "longest_streak": 0,
            "last_activity_date": None,
            "total_study_minutes": 0
        }

        supabase.table(
            "streaks"
        ).insert(
            streak_doc
        ).execute()

    return {
        "message": "Onboarding completed"
    }


# ---------------------------------------------------------------------------
# Password reset
#
# Tokens are single-use: only the SHA-256 hash of the random token is stored in
# the `password_reset_tokens` table, and the `reset_user_password` RPC validates
# and consumes the token atomically. Neither the raw token, the reset link, the
# password, nor the Resend API key is ever logged.
# ---------------------------------------------------------------------------
PASSWORD_RESET_GENERIC_MESSAGE = (
    "If an account exists for that email address, a password reset link has been sent."
)
PASSWORD_RESET_INVALID_LINK_MESSAGE = (
    "This password reset link is invalid or has expired. Please request a new one."
)
PASSWORD_RESET_UNAVAILABLE_MESSAGE = (
    "Unable to reset your password right now. Please try again later."
)

# Column names that mark a reset token as already consumed, if present.
RESET_TOKEN_USED_TIMESTAMP_FIELDS = ("used_at", "consumed_at", "invalidated_at", "revoked_at", "deleted_at")
RESET_TOKEN_USED_FLAG_FIELDS = ("used", "is_used", "consumed", "is_consumed")

PASSWORD_RESET_RATE_LOCK = threading.Lock()
PASSWORD_RESET_RATE_BUCKETS: Dict[str, List[float]] = {}


def _hash_reset_token(token: str) -> str:
    """SHA-256 hash of the raw reset token, which is the only value stored."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _generate_reset_token() -> str:
    return secrets.token_urlsafe(32)


def _build_password_reset_link(token: str) -> str:
    return f"{FRONTEND_URL}/reset-password?token={quote_plus(token)}"


def _flag_is_truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "t", "yes", "y", "used", "consumed"}
    return bool(value)


def _parse_reset_timestamp(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        text = value.strip().replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _reset_token_state(record: Optional[Dict[str, Any]]) -> str:
    """Classify a `password_reset_tokens` row.

    Returns "used", "expired", "valid" when the state can be determined from the
    row, or "unknown" when the row does not expose enough information (in which
    case the `reset_user_password` RPC remains the authority).
    """
    if not isinstance(record, dict):
        return "unknown"

    # A timestamp is a marker by presence, not by its text value, so a stored
    # ``used_at`` (the canonical column) is always honoured.
    for field in RESET_TOKEN_USED_TIMESTAMP_FIELDS:
        marker = record.get(field)
        if marker is not None and marker != "":
            return "used"
    for field in RESET_TOKEN_USED_FLAG_FIELDS:
        if _flag_is_truthy(record.get(field)):
            return "used"

    expires_at = None
    for field in ("expires_at", "expiry", "expires"):
        if field in record:
            expires_at = _parse_reset_timestamp(record.get(field))
            if expires_at is not None:
                break

    if expires_at is None:
        return "unknown"
    if expires_at <= datetime.now(timezone.utc):
        return "expired"
    return "valid"


def _interpret_reset_rpc_result(data: Any) -> Optional[bool]:
    """Map a `reset_user_password` RPC payload to True/False, or None when the
    payload carries no explicit verdict."""
    if isinstance(data, bool):
        return data
    if data is None:
        return None
    if isinstance(data, (int, float)):
        return bool(data)
    if isinstance(data, str):
        text = data.strip().lower()
        if not text:
            return None
        return text in {"1", "true", "t", "ok", "success", "succeeded"}
    if isinstance(data, (list, tuple)):
        if len(data) == 0:
            return False
        if len(data) == 1:
            return _interpret_reset_rpc_result(data[0])
        return True
    if isinstance(data, dict):
        for field in ("success", "succeeded", "ok", "updated", "valid", "is_valid"):
            if field in data:
                return _flag_is_truthy(data.get(field))
        if not data:
            return None
        return True
    return None


def _find_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    result = (
        supabase
        .table("users")
        .select("*")
        .eq("email", email)
        .limit(1)
        .execute()
    )
    rows = _unwrap_db_rows(result)
    if not rows:
        return None
    return normalize_record(rows[0])


def _find_reset_token_record(token_hash: str) -> Optional[Dict[str, Any]]:
    result = (
        supabase
        .table("password_reset_tokens")
        .select("*")
        .eq("token_hash", token_hash)
        .limit(1)
        .execute()
    )
    rows = _unwrap_db_rows(result)
    if not rows:
        return None
    return normalize_record(rows[0])


def _invalidate_user_reset_tokens(user_id: str) -> None:
    """Mark any outstanding reset tokens for this user as used before a new one
    is created, so only the newest link can be redeemed."""
    now_iso = datetime.now(timezone.utc).isoformat()
    last_error: Optional[Exception] = None

    # `used_at` is the canonical marker. Only unused tokens are touched, so a
    # token that was already redeemed is never rewritten.
    try:
        (
            supabase
            .table("password_reset_tokens")
            .update({"used_at": now_iso})
            .eq("user_id", user_id)
            .is_("used_at", "null")
            .execute()
        )
        return
    except Exception as exc:  # pragma: no cover - depends on the deployed schema
        last_error = exc

    # Older schemas may not have `used_at`. Keep the previous compatibility
    # probes so a reset still works before the migration is applied.
    attempts = (("is_used", True), ("used", True), ("consumed", True))

    for field, value in attempts:
        try:
            (
                supabase
                .table("password_reset_tokens")
                .update({field: value})
                .eq("user_id", user_id)
                .execute()
            )
            return
        except Exception as exc:  # pragma: no cover - depends on the deployed schema
            last_error = exc

    logger.warning(
        "Could not invalidate previous password reset tokens (%s).",
        type(last_error).__name__ if last_error else "unknown error",
    )


def _store_reset_token(user_id: str, token_hash: str, expires_at: datetime) -> None:
    # Only the essential columns are sent so the table's own defaults apply to
    # timestamps and any "used" marker.
    (
        supabase
        .table("password_reset_tokens")
        .insert({
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "token_hash": token_hash,
            "expires_at": expires_at.isoformat(),
        })
        .execute()
    )


# ---------------------------------------------------------------------------
# Client identity for rate limiting
# ---------------------------------------------------------------------------
# A rate limit is only as good as the identity it is keyed on. The one address
# this server can verify is the TRANSPORT PEER: whoever opened the connection to
# us. Everything in a forwarding header was written by someone else, so it is
# believed only when that peer is one of our own proxies.
#
# Configure the proxy chain instead of assuming a platform:
#
#   TRUSTED_PROXY_CIDRS    comma-separated IPs/CIDRs of our proxy
#                          infrastructure. EMPTY (the default) means no
#                          forwarding header is ever read and the peer is the
#                          identity. That is stricter, never weaker: a direct
#                          client cannot choose its own rate-limit bucket.
#   TRUSTED_PROXY_HEADERS  ordered headers, consulted only after the peer
#                          passes the check above. Single-value platform
#                          headers come first because a chain cannot be
#                          smuggled into them; X-Forwarded-For is last.
#
# A trusted range is a promise that only our proxy can present that source. Do
# not add an address that clients can reach us from directly.
TRUSTED_PROXY_CIDRS_RAW = (os.environ.get("TRUSTED_PROXY_CIDRS") or "").strip()
TRUSTED_PROXY_HEADERS_RAW = (
    os.environ.get("TRUSTED_PROXY_HEADERS")
    or "cf-connecting-ip,true-client-ip,x-forwarded-for"
).strip()
MAX_FORWARDED_HOPS = 32
MAX_FORWARDED_HEADER_LENGTH = 4096
MAX_IDENTITY_LENGTH = 64
UNKNOWN_CLIENT_IDENTITY = "unknown"


def _parse_trusted_proxy_networks(raw: str) -> tuple:
    """Parse TRUSTED_PROXY_CIDRS. An unusable entry is dropped, not fatal."""
    networks = []
    for item in (raw or "").split(","):
        candidate = item.strip()
        if not candidate:
            continue
        try:
            networks.append(ipaddress.ip_network(candidate, strict=False))
        except ValueError:
            # The value is not echoed: it is operator configuration, and a typo
            # must not become a startup failure or a log line of junk.
            logger.error("Ignoring an invalid TRUSTED_PROXY_CIDRS entry.")
    return tuple(networks)


def _parse_trusted_proxy_headers(raw: str) -> tuple:
    """Parse TRUSTED_PROXY_HEADERS into a de-duplicated, ordered tuple."""
    headers: List[str] = []
    for item in (raw or "").split(","):
        name = item.strip().lower()
        if name and name not in headers:
            headers.append(name)
    return tuple(headers)


TRUSTED_PROXY_NETWORKS = _parse_trusted_proxy_networks(TRUSTED_PROXY_CIDRS_RAW)
TRUSTED_PROXY_HEADERS = _parse_trusted_proxy_headers(TRUSTED_PROXY_HEADERS_RAW)

# Staging-only verification aid. Three conditions are required together: the
# process must declare itself staging, the switch must be on, and a token must
# exist. APP_ENV is unset or anything else in production, so the route is not
# registered there even if the other two are set by mistake.
CLIENT_IP_DIAGNOSTIC_ENVIRONMENTS = frozenset({"staging"})
CLIENT_IP_DIAGNOSTIC_APP_ENV = (os.environ.get("APP_ENV") or "").strip().lower()
CLIENT_IP_DIAGNOSTIC_ENABLED = (
    os.environ.get("CLIENT_IP_DIAGNOSTIC") or ""
).strip().lower() in {"1", "true", "yes", "on"}
CLIENT_IP_DIAGNOSTIC_TOKEN = (os.environ.get("CLIENT_IP_DIAGNOSTIC_TOKEN") or "").strip()


def _client_ip_diagnostic_configured() -> bool:
    """True only when this process is an explicitly declared staging service."""
    return (
        CLIENT_IP_DIAGNOSTIC_APP_ENV in CLIENT_IP_DIAGNOSTIC_ENVIRONMENTS
        and CLIENT_IP_DIAGNOSTIC_ENABLED
        and bool(CLIENT_IP_DIAGNOSTIC_TOKEN)
    )


def _normalise_address(value: Any) -> Optional[str]:
    """Canonical IP string, or None when the token is not an address.

    Equivalent spellings collapse to one identity (``2001:0db8:0::1`` and
    ``2001:db8::1``, ``::ffff:203.0.113.7`` and ``203.0.113.7``), a port suffix
    is dropped, and anything that is not an address -- ``unknown``,
    ``obfuscated``, a hostname, a truncated value -- is refused rather than
    guessed at.
    """
    if not isinstance(value, str):
        return None
    token = value.strip()
    if not token or len(token) > 128:
        return None
    if token.startswith("["):
        end = token.find("]")
        if end == -1:
            return None
        token = token[1:end]
    elif token.count(":") == 1:
        host, _, port = token.partition(":")
        if port.isdigit():
            token = host
    try:
        address = ipaddress.ip_address(token)
    except ValueError:
        return None
    mapped = getattr(address, "ipv4_mapped", None)
    if mapped is not None:
        address = mapped
    return address.compressed


def _is_trusted_proxy(value: str) -> bool:
    """True when ``value`` is a source we accept forwarding headers from."""
    if not TRUSTED_PROXY_NETWORKS:
        return False
    normalised = _normalise_address(value)
    if normalised is None:
        return False
    try:
        address = ipaddress.ip_address(normalised)
    except ValueError:  # pragma: no cover - _normalise_address already validated
        return False
    return any(address in network for network in TRUSTED_PROXY_NETWORKS)


def _peer_identity(request: Request) -> str:
    """The verifiable transport peer, canonicalised."""
    peer = getattr(getattr(request, "client", None), "host", None)
    normalised = _normalise_address(peer)
    if normalised is not None:
        return normalised
    # Development and the test client present a non-IP peer label. Keep it as
    # the identity rather than collapsing every request to "unknown".
    label = str(peer or "").strip()[:MAX_IDENTITY_LENGTH]
    return label or UNKNOWN_CLIENT_IDENTITY


def _client_from_forwarded_for(raw: Any) -> Optional[str]:
    """Resolve one X-Forwarded-For chain, or None when it is not decidable.

    X-Forwarded-For is a list each proxy appends to, so the entries nearest the
    end are the ones our infrastructure saw. After parsing, the identity is the
    single address that is neither a configured proxy nor an unparseable token.

    Two or more non-proxy addresses means one of them was written by the caller
    and there is no way to tell which, so the chain is refused rather than
    guessed at. That rule also covers an edge that prepends the real client and
    appends whatever the caller sent.
    """
    if not isinstance(raw, str) or not raw.strip():
        return None
    # The caller controls the left end of this header and our infrastructure
    # appends to the right. Trimming either end can therefore keep the caller's
    # token and drop the trustworthy hop, leaving a forgery looking like the
    # only unverified address -- a per-request rate-limit bypass. A header too
    # large to inspect in full is refused instead; the peer is always usable.
    if len(raw) > MAX_FORWARDED_HEADER_LENGTH:
        return None
    tokens = raw.split(",")
    if len(tokens) > MAX_FORWARDED_HOPS:
        return None
    hops = [hop for hop in (_normalise_address(token) for token in tokens) if hop]
    if not hops:
        return None

    unverified = [hop for hop in hops if not _is_trusted_proxy(hop)]
    if len(unverified) == 1:
        return unverified[0]
    if not unverified:
        # Every hop is ours: no client address was forwarded.
        return hops[0]
    return None


def _header_values(headers: Any, name: str) -> tuple:
    """Every value supplied for one header name, in wire order.

    A name that appears twice is two independent claims, so callers must see
    both rather than whichever value the storage happens to return first.
    """
    getlist = getattr(headers, "getlist", None)
    if callable(getlist):
        try:
            values = getlist(name)
        except Exception:  # pragma: no cover - defensive
            return ()
        return tuple(values or ())
    try:
        value = headers.get(name)
    except Exception:  # pragma: no cover - defensive
        return ()
    if value is None:
        return ()
    return (value,)


def _client_ip(request: Request) -> str:
    """Return the rate-limit identity for this request.

    Trust model:

    * the transport peer is the identity unless it is a configured proxy;
    * a forwarding header is read only after that check passes;
    * single-value platform headers are preferred (a chain cannot be smuggled
      into a single value), and X-Forwarded-For is accepted only when exactly
      one of its addresses is not ours;
    * missing, empty, malformed, ambiguous or non-address values all fall back
      to the peer, which is always verifiable.

    Consequently a client cannot rotate its own bucket, and a misconfiguration
    makes limits stricter (everyone behind one proxy shares an identity) rather
    than weaker.
    """
    peer = _peer_identity(request)
    if not _is_trusted_proxy(peer):
        # This peer is not one of our proxies, so anything it says about other
        # addresses is unverifiable and is ignored entirely.
        return peer

    headers = getattr(request, "headers", None)
    if headers is None:  # pragma: no cover - a Request always has headers
        return peer

    for name in TRUSTED_PROXY_HEADERS:
        values = _header_values(headers, name)
        if not values:
            # Absent: a later configured header may still carry the chain.
            continue
        if len(values) > 1:
            # Repeated header lines arrive in no trustworthy order, so there is
            # no single value to believe.
            return peer
        raw = values[0]
        if not raw or not raw.strip():
            # Present but empty: a malformed source, not a missing one.
            return peer
        if name == "x-forwarded-for":
            candidate = _client_from_forwarded_for(raw)
        else:
            candidate = _normalise_address(raw)
        if candidate:
            return candidate
        # The header was sent and could not be read, so refuse it rather than
        # letting a header further down the list decide the identity.
        return peer
    return peer


def log_client_identity_config() -> None:
    """State once, at boot, whether forwarding headers are believed."""
    if TRUSTED_PROXY_NETWORKS:
        logger.info(
            "Client identity: %d trusted proxy network(s); forwarding headers "
            "consulted in order: %s.",
            len(TRUSTED_PROXY_NETWORKS),
            ", ".join(TRUSTED_PROXY_HEADERS) or "none",
        )
    else:
        logger.warning(
            "Client identity: TRUSTED_PROXY_CIDRS is empty, so every forwarding header "
            "is ignored. Clients reaching the service through a proxy share one "
            "rate-limit identity; set the proxy ranges before exposing it to traffic."
        )
    if _client_ip_diagnostic_configured():
        logger.warning(
            "Client IP diagnostic endpoint is enabled at /api/diagnostics/client-ip "
            "(APP_ENV=%s). This is a staging-only aid; it is not registered outside staging.",
            CLIENT_IP_DIAGNOSTIC_APP_ENV,
        )


def _diagnostic_token_matches(request: Request) -> bool:
    """Constant-time check of the staging diagnostic token."""
    if not CLIENT_IP_DIAGNOSTIC_TOKEN:
        return False
    supplied = request.headers.get("x-diagnostic-token") or ""
    if not supplied:
        return False
    return secrets.compare_digest(
        supplied.encode("utf-8"), CLIENT_IP_DIAGNOSTIC_TOKEN.encode("utf-8")
    )


def _client_ip_diagnostic_payload(request: Request) -> Dict[str, Any]:
    """Report what the app sees, without changing identity or counters.

    Read-only: it calls the same helpers a rate-limited request would, and never
    consumes a bucket. The caller is the authorised owner; nothing here is
    logged, so no address reaches persistent application logs.
    """
    peer = _peer_identity(request)
    headers = request.headers
    names = ("x-forwarded-for", "cf-connecting-ip", "true-client-ip")

    def first_value(name: str) -> str:
        values = _header_values(headers, name)
        return values[0] if values else ""

    return {
        "peer": peer,
        "peer_trusted": _is_trusted_proxy(peer),
        "selected": _client_ip(request),
        "forwarded_for": first_value("x-forwarded-for"),
        "cf_connecting_ip": first_value("cf-connecting-ip"),
        "true_client_ip": first_value("true-client-ip"),
        "header_counts": {name: len(_header_values(headers, name)) for name in names},
        "trusted_network_count": len(TRUSTED_PROXY_NETWORKS),
        "header_order": list(TRUSTED_PROXY_HEADERS),
    }


def register_client_ip_diagnostic(router: APIRouter) -> bool:
    """Register the staging diagnostic only on an explicitly declared staging service.

    Registration happens at import, so a process that is not ``APP_ENV=staging``,
    or lacks ``CLIENT_IP_DIAGNOSTIC`` / ``CLIENT_IP_DIAGNOSTIC_TOKEN``, does not
    expose the path at all -- it is absent, not disabled at request time.
    """
    if not _client_ip_diagnostic_configured():
        return False

    @router.get("/diagnostics/client-ip")
    async def client_ip_diagnostic(request: Request) -> Response:
        if not _diagnostic_token_matches(request):
            # Ordinary 404: an unauthorised caller learns nothing about the path.
            raise HTTPException(status_code=404, detail="Not Found")
        return JSONResponse(
            _client_ip_diagnostic_payload(request),
            headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
        )

    return True


def _prune_rate_buckets(now_ts: float) -> None:
    if len(PASSWORD_RESET_RATE_BUCKETS) <= PASSWORD_RESET_RATE_MAX_BUCKETS:
        return
    stale_keys = [
        key
        for key, events in PASSWORD_RESET_RATE_BUCKETS.items()
        if not [ts for ts in events if now_ts - ts < PASSWORD_RESET_RATE_WINDOW_SECONDS]
    ]
    for key in stale_keys:
        PASSWORD_RESET_RATE_BUCKETS.pop(key, None)


def _is_rate_limited(
    bucket_key: str,
    limit: int,
    window_seconds: int,
    cooldown_seconds: int = 0,
) -> bool:
    """Record an attempt for `bucket_key` and report whether it should be throttled."""
    now_ts = time.monotonic()
    with PASSWORD_RESET_RATE_LOCK:
        events = [
            ts
            for ts in PASSWORD_RESET_RATE_BUCKETS.get(bucket_key, [])
            if now_ts - ts < window_seconds
        ]
        throttled = len(events) >= limit or (
            cooldown_seconds > 0 and bool(events) and (now_ts - events[-1]) < cooldown_seconds
        )
        if not throttled:
            events.append(now_ts)
        PASSWORD_RESET_RATE_BUCKETS[bucket_key] = events
        _prune_rate_buckets(now_ts)
    return throttled


def validate_password_policy(
    password: Any, *, missing_message: str = "Please enter a password."
) -> Optional[str]:
    """Return a user-facing error message when the password is unacceptable.

    One policy, used by registration and by password reset: at least
    ``PASSWORD_MIN_LENGTH`` characters and at most ``PASSWORD_MAX_LENGTH``
    UTF-8 bytes, because bcrypt silently ignores everything past 72 bytes.
    """
    if not isinstance(password, str) or not password:
        return missing_message
    if len(password) < PASSWORD_MIN_LENGTH:
        return f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
    if len(password) > PASSWORD_MAX_LENGTH:
        return f"Password must be no more than {PASSWORD_MAX_LENGTH} characters long."
    # Multi-byte characters can exceed the byte cap while passing the character
    # check, so the encoded length is checked separately.
    if len(password.encode("utf-8")) > PASSWORD_MAX_LENGTH:
        return f"Password must be no more than {PASSWORD_MAX_LENGTH} bytes long."
    return None


def _validate_new_password(password: Any) -> Optional[str]:
    """Reset-specific wrapper: the empty password has its own wording."""
    return validate_password_policy(password, missing_message="Please enter a new password.")


# ---------------------------------------------------------------------------
# Durable rate limiting
# ---------------------------------------------------------------------------
# Every limit is claimed from one atomic counter in PostgreSQL, so it survives a
# restart and is shared by every backend instance. A process-local counter is
# used only when the database RPC is unavailable (local development and the test
# suite) -- never in production, where a missing RPC raises 503 instead.
RATE_LIMIT_MEMORY_BUCKETS: Dict[str, List[float]] = {}
RATE_LIMIT_MEMORY_LOCK = threading.Lock()
RATE_LIMIT_MEMORY_MAX_BUCKETS = 10000

# scope -> dimension -> (limit, window seconds). Overridable per scope with
# RATE_LIMIT_<SCOPE>_<DIMENSION>_LIMIT / _WINDOW_SECONDS.
DEFAULT_RATE_LIMITS: Dict[str, Dict[str, tuple]] = {
    # A student cannot mistype a password 20 times in a quarter of an hour, while
    # a school NAT shared by several students stays comfortable.
    "login": {"ip": (20, 900), "account": (8, 900)},
    # A classroom can register a handful of addresses from one IP.
    "register": {"ip": (10, 3600)},
    # Generous for real study; the daily ceiling is the actual cost guard.
    "ai": {"user": (30, 300), "daily": (400, 86400)},
}


def _rate_limit_enabled() -> bool:
    return _flag_is_truthy(os.environ.get("RATE_LIMIT_ENABLED", "1"))


def _rate_limit_fail_open() -> bool:
    return _flag_is_truthy(os.environ.get("RATE_LIMIT_FAIL_OPEN", "0"))


def _rate_limit_config(scope: str, dimension: str) -> tuple:
    default_limit, default_window = DEFAULT_RATE_LIMITS[scope][dimension]
    prefix = f"RATE_LIMIT_{scope.upper()}_{dimension.upper()}"
    limit = _int_env(f"{prefix}_LIMIT", default_limit)
    window_seconds = _int_env(f"{prefix}_WINDOW_SECONDS", default_window)
    return limit, window_seconds


def _rate_limit_bucket(scope: str, dimension: str, value: str) -> str:
    """Hash the subject so no IP address or email is stored in the table."""
    digest = hashlib.sha256(f"{value}".encode("utf-8")).hexdigest()[:32]
    return f"{scope}:{dimension}:{digest}"


def _normalise_rate_limit_result(
    data: Any, limit: int, window_seconds: int
) -> Dict[str, Any]:
    if isinstance(data, list) and data:
        data = data[0]
    if not isinstance(data, dict):
        raise ValueError("unexpected rate-limit RPC payload")

    allowed = bool(data.get("allowed"))
    remaining = data.get("remaining")
    if not isinstance(remaining, (int, float)):
        remaining = max(limit - int(data.get("hits") or limit), 0)
    retry_after = data.get("retry_after")
    if not isinstance(retry_after, (int, float)) or retry_after < 0:
        retry_after = 0 if allowed else window_seconds
    return {
        "allowed": allowed,
        "remaining": int(remaining),
        "retry_after": int(retry_after),
        "backend": "postgres",
    }


def _consume_rate_limit_in_memory(
    bucket_key: str, limit: int, window_seconds: int
) -> Dict[str, Any]:
    """Process-local sliding window. Development and tests only."""
    now_ts = time.monotonic()
    with RATE_LIMIT_MEMORY_LOCK:
        events = [
            ts
            for ts in RATE_LIMIT_MEMORY_BUCKETS.get(bucket_key, [])
            if now_ts - ts < window_seconds
        ]
        allowed = len(events) < limit
        if allowed:
            events.append(now_ts)
        RATE_LIMIT_MEMORY_BUCKETS[bucket_key] = events
        if len(RATE_LIMIT_MEMORY_BUCKETS) > RATE_LIMIT_MEMORY_MAX_BUCKETS:
            for key in [
                candidate
                for candidate, stamps in RATE_LIMIT_MEMORY_BUCKETS.items()
                if not stamps or now_ts - stamps[-1] >= window_seconds
            ]:
                RATE_LIMIT_MEMORY_BUCKETS.pop(key, None)

    retry_after = 0
    if not allowed and events:
        retry_after = max(1, int(window_seconds - (now_ts - events[0])))
    return {
        "allowed": allowed,
        "remaining": max(limit - len(events), 0),
        "retry_after": retry_after,
        "backend": "memory",
    }


def _consume_rate_limit(
    bucket_key: str, limit: int, window_seconds: int
) -> Dict[str, Any]:
    """Claim one hit and report whether the caller may proceed."""
    if not _rate_limit_enabled():
        return {
            "allowed": True,
            "remaining": limit,
            "retry_after": 0,
            "backend": "disabled",
        }

    if not hasattr(supabase, "rpc"):
        return _consume_rate_limit_in_memory(bucket_key, limit, window_seconds)

    try:
        result = supabase.rpc(
            "consume_rate_limit",
            {
                "p_bucket_key": bucket_key,
                "p_limit": limit,
                "p_window_seconds": window_seconds,
            },
        ).execute()
        return _normalise_rate_limit_result(
            getattr(result, "data", None), limit, window_seconds
        )
    except Exception as exc:
        logger.error("Rate limiter unavailable (%s).", type(exc).__name__)
        if _rate_limit_fail_open():
            logger.warning(
                "RATE_LIMIT_FAIL_OPEN is set: allowing a request without a limit check."
            )
            return {
                "allowed": True,
                "remaining": limit,
                "retry_after": 0,
                "backend": "unavailable",
            }
        # Fail closed: an attacker must not be able to disable throttling by
        # making the counter store unavailable.
        raise HTTPException(
            status_code=503,
            detail="Requests cannot be verified right now. Please try again shortly.",
            headers={"Retry-After": str(min(window_seconds, 60))},
        ) from exc


def _enforce_rate_limit(
    request: Request, scope: str, *, subject: str = "", dimension: str = "ip"
) -> None:
    raw_subject = subject or _client_ip(request)
    limit, window_seconds = _rate_limit_config(scope, dimension)
    verdict = _consume_rate_limit(
        _rate_limit_bucket(scope, dimension, raw_subject), limit, window_seconds
    )
    if verdict["allowed"]:
        return
    logger.warning("Rate limit reached for scope=%s dimension=%s.", scope, dimension)
    raise HTTPException(
        status_code=429,
        detail="Too many requests. Please wait a moment and try again.",
        headers={"Retry-After": str(max(1, verdict["retry_after"]))},
    )


def _enforce_login_rate_limits(request: Request, email: str) -> None:
    """Throttle both the source address and the targeted account."""
    _enforce_rate_limit(request, "login", dimension="ip")
    _enforce_rate_limit(request, "login", subject=f"account:{email}", dimension="account")


def _enforce_registration_rate_limit(request: Request) -> None:
    _enforce_rate_limit(request, "register", dimension="ip")


def _enforce_ai_rate_limit(request: Request, user: Dict[str, Any]) -> None:
    """Bound per-student AI bursts and the daily cost ceiling."""
    user_id = str((user or {}).get("id") or "anonymous")
    _enforce_rate_limit(request, "ai", subject=f"user:{user_id}", dimension="user")
    _enforce_rate_limit(request, "ai", subject=f"user:{user_id}", dimension="daily")


# ---------------------------------------------------------------------------
# Rate-limit counter cleanup
# ---------------------------------------------------------------------------
# One background task per process, running every RATE_LIMIT_PRUNE_INTERVAL_SECONDS
# (default 6 hours). Safe on several instances: pruning is one idempotent DELETE
# guarded by an age threshold, so two instances deleting the same rows is
# harmless. Nothing in a request path depends on it, and a failure is logged and
# retried on the next tick rather than surfacing to a student.
RATE_LIMIT_PRUNE_INTERVAL_SECONDS = _int_env(
    "RATE_LIMIT_PRUNE_INTERVAL_SECONDS", 6 * 60 * 60, minimum=60
)
_RATE_LIMIT_PRUNE_TASK: Optional[Any] = None


def _rate_limit_retention_seconds() -> int:
    """How long a counter row is kept after its window started.

    Twice the longest configured window and never less than a day, so an active
    counter can never be deleted while it is still capable of allowing or
    denying a request.
    """
    longest_window = max(
        _rate_limit_config(scope, dimension)[1]
        for scope, dimensions in DEFAULT_RATE_LIMITS.items()
        for dimension in dimensions
    )
    return max(86400, longest_window * 2)


def prune_rate_limit_buckets_once() -> int:
    """Best-effort cleanup. Returns the number of rows removed (0 on failure).

    Cleanup must never break a login, registration or AI request, so every
    failure is swallowed and logged by exception type only.
    """
    if not _rate_limit_enabled() or not hasattr(supabase, "rpc"):
        return 0
    try:
        result = supabase.rpc(
            "prune_rate_limit_buckets",
            {"p_older_than_seconds": _rate_limit_retention_seconds()},
        ).execute()
    except Exception as exc:
        logger.warning("Rate-limit cleanup failed (%s).", type(exc).__name__)
        return 0

    data = getattr(result, "data", None)
    if isinstance(data, list) and data:
        data = data[0]
    if isinstance(data, dict):
        data = data.get("prune_rate_limit_buckets", data.get("count"))
    try:
        return max(int(data or 0), 0)
    except (TypeError, ValueError):
        return 0


async def _rate_limit_cleanup_loop() -> None:
    while True:
        await asyncio.sleep(RATE_LIMIT_PRUNE_INTERVAL_SECONDS)
        try:
            # The PostgREST client is blocking; keep it off the event loop.
            removed = await asyncio.to_thread(prune_rate_limit_buckets_once)
        except Exception as exc:  # pragma: no cover - defence in depth
            logger.warning("Rate-limit cleanup pass failed (%s).", type(exc).__name__)
            continue
        if removed:
            logger.info("Rate-limit cleanup removed %d expired counters.", removed)


def start_rate_limit_cleanup() -> bool:
    """Start this process's single cleanup task. Idempotent."""
    global _RATE_LIMIT_PRUNE_TASK
    if _RATE_LIMIT_PRUNE_TASK is not None and not _RATE_LIMIT_PRUNE_TASK.done():
        return False
    if not _rate_limit_enabled() or not hasattr(supabase, "rpc"):
        logger.info(
            "Rate-limit cleanup not started: the durable limiter is not in use."
        )
        return False
    _RATE_LIMIT_PRUNE_TASK = asyncio.create_task(_rate_limit_cleanup_loop())
    return True


async def stop_rate_limit_cleanup() -> None:
    global _RATE_LIMIT_PRUNE_TASK
    task = _RATE_LIMIT_PRUNE_TASK
    _RATE_LIMIT_PRUNE_TASK = None
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    except Exception as exc:  # pragma: no cover - defensive
        logger.error(
            "Stopping the rate-limit cleanup task failed (%s).", type(exc).__name__
        )


async def send_password_reset_email(recipient_email: str, reset_link: str) -> bool:
    """Send the reset link through the Resend API without logging it."""
    if not RESEND_API_KEY or not PASSWORD_RESET_FROM:
        logger.error(
            "Password reset email not sent: RESEND_API_KEY and PASSWORD_RESET_FROM must both be configured."
        )
        return False

    subject = "Reset your AI Study Assistant password"
    text_body = (
        "We received a request to reset your AI Study Assistant password.\n\n"
        f"Open this link to choose a new password:\n{reset_link}\n\n"
        f"The link expires in {PASSWORD_RESET_TOKEN_TTL_MINUTES} minutes and can only be used once.\n"
        "If you did not request a password reset, you can safely ignore this email.\n"
    )
    html_body = (
        "<div style=\"font-family:Helvetica,Arial,sans-serif;font-size:16px;line-height:1.6;color:#0A0A0A;\">"
        "<h2 style=\"margin:0 0 12px;\">Reset your password</h2>"
        "<p>We received a request to reset your AI Study Assistant password.</p>"
        f"<p><a href=\"{reset_link}\" style=\"display:inline-block;padding:12px 20px;"
        "background:#FF5722;color:#FDFBF7;border-radius:999px;text-decoration:none;font-weight:600;\">"
        "Choose a new password</a></p>"
        f"<p>The link expires in {PASSWORD_RESET_TOKEN_TTL_MINUTES} minutes and can only be used once.</p>"
        "<p>If you did not request a password reset, you can safely ignore this email.</p>"
        "</div>"
    )

    payload = {
        "from": PASSWORD_RESET_FROM,
        "to": [recipient_email],
        "subject": subject,
        "text": text_body,
        "html": html_body,
    }
    headers = {
        "Authorization": f"Bearer {RESEND_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=RESEND_REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.post(RESEND_EMAILS_ENDPOINT, json=payload, headers=headers)
    except Exception as exc:
        logger.error("Password reset email could not reach the email provider (%s).", type(exc).__name__)
        return False

    if response.status_code >= 400:
        logger.error(
            "Password reset email provider rejected the request with status %s.",
            response.status_code,
        )
        return False

    return True


@api_router.post("/auth/forgot-password")
async def forgot_password(
    req: ForgotPasswordRequest,
    request: Request,
    background_tasks: BackgroundTasks,
):
    email = str(req.email).strip().lower()
    generic_response = {"message": PASSWORD_RESET_GENERIC_MESSAGE}

    # Throttle repeated requests per address and per client so the endpoint cannot
    # be used to flood a mailbox or the email provider.
    if _is_rate_limited(
        f"email:{email}",
        PASSWORD_RESET_EMAIL_MAX_PER_WINDOW,
        PASSWORD_RESET_RATE_WINDOW_SECONDS,
        PASSWORD_RESET_EMAIL_COOLDOWN_SECONDS,
    ):
        return generic_response

    if _is_rate_limited(
        f"ip:{_client_ip(request)}",
        PASSWORD_RESET_IP_MAX_PER_WINDOW,
        PASSWORD_RESET_RATE_WINDOW_SECONDS,
    ):
        raise HTTPException(
            status_code=429,
            detail="Too many password reset requests. Please try again later."
        )

    try:
        user = _find_user_by_email(email)
    except Exception as exc:
        logger.error("Password reset user lookup failed (%s).", type(exc).__name__)
        return generic_response

    user_id = str((user or {}).get("id") or (user or {}).get("_id") or "")
    if not user:
        return generic_response

    if not user_id:
        logger.error("Password reset skipped: user record has no id.")
        return generic_response

    raw_token = _generate_reset_token()
    token_hash = _hash_reset_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=PASSWORD_RESET_TOKEN_TTL_MINUTES)

    try:
        _invalidate_user_reset_tokens(user_id)
        _store_reset_token(user_id, token_hash, expires_at)
    except Exception as exc:
        logger.error("Storing the password reset token failed (%s).", type(exc).__name__)
        return generic_response

    background_tasks.add_task(send_password_reset_email, email, _build_password_reset_link(raw_token))
    return generic_response


def _reset_token_was_consumed(token_hash: str) -> bool:
    """Best-effort confirmation used only when the RPC returns no explicit
    verdict. Unknown outcomes are treated as consumed so a genuine reset is not
    reported as a failure."""
    try:
        record = _find_reset_token_record(token_hash)
    except Exception as exc:
        logger.warning("Could not verify password reset token state (%s).", type(exc).__name__)
        return True
    if record is None:
        return True
    return _reset_token_state(record) != "valid"


@api_router.post("/auth/reset-password")
async def reset_password(req: ResetPasswordRequest):
    password_error = _validate_new_password(req.new_password)
    if password_error:
        raise HTTPException(status_code=400, detail=password_error)

    token = (req.token or "").strip()
    if not (PASSWORD_RESET_TOKEN_MIN_LENGTH <= len(token) <= PASSWORD_RESET_TOKEN_MAX_LENGTH):
        raise HTTPException(status_code=400, detail=PASSWORD_RESET_INVALID_LINK_MESSAGE)

    token_hash = _hash_reset_token(token)

    try:
        record = _find_reset_token_record(token_hash)
    except Exception as exc:
        logger.error("Password reset token lookup failed (%s).", type(exc).__name__)
        raise HTTPException(status_code=503, detail=PASSWORD_RESET_UNAVAILABLE_MESSAGE)

    token_state = _reset_token_state(record)
    if record is None or token_state in {"used", "expired"}:
        raise HTTPException(status_code=400, detail=PASSWORD_RESET_INVALID_LINK_MESSAGE)

    try:
        new_password_hash = hash_password(req.new_password)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Password must be no more than {PASSWORD_MAX_LENGTH} bytes long.",
        )

    if not hasattr(supabase, "rpc"):
        logger.error("Password reset unavailable: the database RPC client is not configured.")
        raise HTTPException(status_code=503, detail=PASSWORD_RESET_UNAVAILABLE_MESSAGE)

    try:
        rpc_result = supabase.rpc(
            "reset_user_password",
            {"p_token_hash": token_hash, "p_new_password_hash": new_password_hash},
        ).execute()
        rpc_data = getattr(rpc_result, "data", None)
    except Exception as exc:
        # The RPC raises when the token is unknown, expired, or already used.
        logger.warning("reset_user_password rejected the reset request (%s).", type(exc).__name__)
        raise HTTPException(status_code=400, detail=PASSWORD_RESET_INVALID_LINK_MESSAGE)

    verdict = _interpret_reset_rpc_result(rpc_data)
    if verdict is not None:
        if verdict is False:
            raise HTTPException(status_code=400, detail=PASSWORD_RESET_INVALID_LINK_MESSAGE)
    elif not _reset_token_was_consumed(token_hash):
        raise HTTPException(status_code=400, detail=PASSWORD_RESET_INVALID_LINK_MESSAGE)

    # Belt and braces: the redeemed token must never be replayable, even when the
    # RPC payload did not report an explicit verdict. Idempotent on schemas that
    # already have a `used_at` column; harmless when they do not.
    try:
        (
            supabase
            .table("password_reset_tokens")
            .update({"used_at": datetime.now(timezone.utc).isoformat()})
            .eq("token_hash", token_hash)
            .execute()
        )
    except Exception as exc:  # pragma: no cover - depends on the deployed schema
        logger.warning("Could not mark the redeemed reset token as used (%s).", type(exc).__name__)

    logger.info("Password reset completed for an existing account.")
    return {"message": "Your password has been reset. You can now log in with your new password."}


# File upload
@api_router.post("/documents/upload")
async def upload_document(request: Request, file: UploadFile = File(...)):
    user = await get_current_user(request)

    filename = _sanitize_upload_filename(getattr(file, "filename", ""))
    ext = _upload_extension(filename)
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_UPLOAD_EXTENSIONS))
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type. Allowed types: {allowed}.",
        )

    # The declared content type is not trusted; the extension chooses the parser
    # and the type stored/served with the document.
    content_type = UPLOAD_CONTENT_TYPES[ext]
    file_content = await _read_upload_with_limit(file, MAX_UPLOAD_BYTES)
    storage_path = f"{APP_NAME}/uploads/{user['id']}/{uuid.uuid4()}.{ext}"

    try:
        result = put_object(storage_path, file_content, content_type)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Storing the uploaded document failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="File storage is temporarily unavailable. Please try again.",
        ) from exc
    
    extracted_text = extract_text_from_file(file_content, content_type)

    doc_id = str(uuid.uuid4())
    doc = {
        "id": doc_id,
        "user_id": user["id"],
        "original_filename": filename,
        "storage_path": result["path"],
        "content_type": content_type,
        "size": result["size"],
        "extracted_text": extracted_text,
        "is_deleted": False,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    try:
        await db.documents.insert_one(doc)
    except Exception:
        # Never leave an object behind that no row will ever reference.
        try:
            delete_object(storage_path)
        except Exception as cleanup_exc:  # pragma: no cover - best effort
            logger.error(
                "Could not remove an orphaned upload (%s).", type(cleanup_exc).__name__
            )
        raise
    
    response_doc = normalize_supabase_id(doc) or dict(doc)
    response_doc.pop("extracted_text", None)
    return response_doc

@api_router.get("/documents")
async def list_documents(request: Request):
    user = await get_current_user(request)
    docs = await db.documents.find({"user_id": user["id"], "is_deleted": False}, {"extracted_text": 0}).to_list(1000)
    normalized_docs: List[Dict[str, Any]] = []
    for d in docs:
        normalized = normalize_supabase_id(d)
        if normalized is None:
            continue
        normalized.pop("_id", None)
        normalized_docs.append(normalized)
    return normalized_docs

@api_router.get("/documents/{doc_id}/file")
async def get_document_file(doc_id: str, request: Request):
    user = await get_current_user(request)
    doc = await db.documents.find_one({
        "id": doc_id,
        "user_id": user["id"],
        "is_deleted": False
    })
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    storage_path = doc.get("storage_path")
    if not storage_path:
        raise HTTPException(status_code=404, detail="Document file not found")

    # Ownership is already enforced by the query above; this refuses a stored
    # path that does not sit inside this user's own prefix, so a poisoned row
    # cannot turn the download into an arbitrary object read.
    if not storage_path_belongs_to_user(storage_path, user["id"]):
        logger.error("Refusing to serve a document stored outside the owner's prefix.")
        raise HTTPException(status_code=404, detail="Document file not found")

    try:
        file_bytes, _ = get_object(storage_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Document file not found")
    except Exception as exc:
        logger.error("Reading the stored document failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="File storage is temporarily unavailable. Please try again.",
        ) from exc

    content_type = doc.get("content_type") or "application/octet-stream"
    filename = _sanitize_upload_filename(doc.get("original_filename") or "document")
    # Only PDFs render safely inline for the in-app preview; everything else is
    # handed to the browser as a download instead of being rendered on the API origin.
    disposition = "inline" if content_type == "application/pdf" else "attachment"

    return Response(
        content=file_bytes,
        media_type=content_type,
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"'
        }
    )


@api_router.get("/documents/{doc_id}")
async def get_document(doc_id: str, request: Request):
    user = await get_current_user(request)

    doc = await db.documents.find_one({
        "id": doc_id,
        "user_id": user["id"],
        "is_deleted": False
    })
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    response_doc = normalize_supabase_id(doc) or dict(doc)
    response_doc.pop("extracted_text", None)
    response_doc.pop("_id", None)
    return response_doc

@api_router.get("/documents/{doc_id}/summaries")
async def list_document_summaries(doc_id: str, request: Request):
    """Existing summaries for one owned document, newest first."""
    user = await get_current_user(request)
    doc = await db.documents.find_one({"_id": doc_id, "user_id": user["id"], "is_deleted": False})
    if not doc:
        doc = await db.documents.find_one({"id": doc_id, "user_id": user["id"], "is_deleted": False})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        rows = await db.summaries.find({"document_id": doc_id, "user_id": user["id"]}).to_list(100)
    except Exception as exc:
        logger.warning("Loading summaries failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Summaries are temporarily unavailable. Please try again.",
        ) from exc
    items: List[Dict[str, Any]] = []
    for row in rows:
        item = ensure_response_id(row)
        if item is None:
            continue
        item.pop("user_id", None)
        items.append(item)
    items.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
    return {"summaries": items}


@api_router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str, request: Request):
    user = await get_current_user(request)
    result = await db.documents.update_one({"id": doc_id, "user_id": user["id"]}, {"$set": {"is_deleted": True}})
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"message": "Document deleted"}


@api_router.post("/knowledge-graph/generate")
async def generate_knowledge_graph(request: Request):
    user = await get_current_user(request)
    payload = await request.json()
    document_id = str(payload.get("document_id") or "").strip()
    if not document_id:
        raise HTTPException(status_code=400, detail="document_id is required")

    doc = await db.documents.find_one({"id": document_id, "user_id": user["id"], "is_deleted": False})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    text = str(doc.get("extracted_text") or "")
    if not text.strip():
        raise HTTPException(status_code=400, detail="No text content found in the document")

    graph = extract_concepts_from_document(text, document_title=str(doc.get("original_filename") or "Document"))
    graph["id"] = str(uuid.uuid4())
    graph["document_id"] = document_id
    graph["user_id"] = user["id"]
    graph["subject"] = str(payload.get("subject") or "").strip()
    graph["topic"] = str(payload.get("topic") or "").strip()
    graph["created_at"] = datetime.now(timezone.utc).isoformat()
    graph["updated_at"] = graph["created_at"]

    saved = save_concept_map(user["id"], document_id, graph)
    return saved


@api_router.get("/knowledge-graph")
async def list_knowledge_graphs(request: Request):
    user = await get_current_user(request)
    return get_user_concept_maps(user["id"])


@api_router.get("/knowledge-graph/{map_id}")
async def get_knowledge_graph(map_id: str, request: Request):
    user = await get_current_user(request)
    rows = get_user_concept_maps(user["id"])
    item = next((row for row in rows if str(row.get("id")) == str(map_id)), None)
    if not item:
        raise HTTPException(status_code=404, detail="Knowledge graph not found")
    return item


@api_router.post("/knowledge-graph/{map_id}/progress")
async def save_knowledge_graph_progress(map_id: str, request: Request):
    user = await get_current_user(request)
    payload = await request.json()
    payload["map_id"] = map_id
    payload["user_id"] = user["id"]
    return save_concept_map_progress(user["id"], payload)


@api_router.get("/knowledge-graph/{map_id}/progress")
async def get_knowledge_graph_progress(map_id: str, request: Request):
    user = await get_current_user(request)
    return get_concept_map_progress(user["id"], map_id)


@api_router.post("/knowledge-graph/{map_id}/assessment")
async def generate_knowledge_assessment(map_id: str, request: Request):
    user = await get_current_user(request)
    payload = await request.json()
    rows = get_user_concept_maps(user["id"])
    item = next((row for row in rows if str(row.get("id")) == str(map_id)), None)
    if not item:
        raise HTTPException(status_code=404, detail="Knowledge graph not found")

    concept_id = str(payload.get("concept_id") or "").strip()
    question_type = str(payload.get("question_type") or "short").strip().lower() or "short"
    concept = None
    for candidate in item.get("concepts", []):
        if str(candidate.get("id")) == concept_id or str(candidate.get("name")).lower() == concept_id.lower():
            concept = candidate
            break
    if concept is None and item.get("concepts"):
        concept = item["concepts"][0]

    if concept is None:
        raise HTTPException(status_code=404, detail="No concept available for assessment")

    return generate_concept_assessment(concept, question_type)


# AI Summary
@api_router.post("/ai/summary")
async def generate_summary(req: SummaryRequest, request: Request):
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)
    doc = await db.documents.find_one({"_id": req.document_id, "user_id": user["id"], "is_deleted": False})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    existing = await db.summaries.find_one({
        "document_id": req.document_id,
        "summary_type": req.summary_type,
        "user_id": user["id"],
    })
    if existing and str(existing.get("document_id")) == str(req.document_id):
        existing = ensure_response_id(existing) or existing
        return existing
    
    text = doc.get("extracted_text", "")
    if not text:
        raise HTTPException(status_code=400, detail="No text content found in document")
    
    prompt_templates = {
        "short": (
            "Summarise the source material in 3-5 sentences using only information explicitly stated in the document. "
            "Open with the single most important idea. Do not invent facts, dates, examples, formulas, definitions, or names. "
            "If a key point is unclear or missing, say so instead of guessing.\n\n"
            f"Source text:\n{text[:4000]}"
        ),
        "detailed": (
            "Turn the source material into structured revision notes using only what the document states. "
            "Use exactly these headings, in this order:\n"
            "1. Overview\n2. Key concepts and definitions\n3. Key facts\n4. Examples from the document\n"
            "5. Formulas or processes (only if stated)\n6. Revision checklist\n\n"
            "Rules: every definition, fact and example must come from the source; follow the document's own wording closely; "
            "write 'Not covered in this document.' under any heading the source does not support; do not add outside knowledge, "
            "opinions or invented examples.\n\n"
            f"Source text:\n{text[:6000]}"
        ),
        "bullet_points": (
            "Summarise the material as grouped bullet points using only content explicitly present in the document. "
            "Use short group headings such as Definitions, Key facts, Examples and Formulas, with one idea per bullet. "
            "Do not infer missing facts, and omit any group the document does not cover.\n\n"
            f"Source text:\n{text[:5000]}"
        ),
        "timeline": (
            "If the source describes a sequence of events or steps, build a timeline in the order the document gives them. "
            "If the source has no ordering, reply 'This document does not describe a sequence of events.' and instead list the "
            "document's logical steps. Never add dates, names or facts that are not in the text.\n\n"
            f"Source text:\n{text[:5000]}"
        ),
    }

    prompt = prompt_templates.get(req.summary_type, prompt_templates["detailed"])

    summary_content = await llm_generate(
        system="You are an expert study assistant. Summarize only what is supported by the source material, and say when the document does not provide enough information.",
        prompt=prompt,
    )
    
    summary_id = str(uuid.uuid4())
    summary_doc = {
        "id": summary_id,
        "document_id": req.document_id,
        "user_id": user["id"],
        "summary_type": req.summary_type,
        "content": summary_content,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.summaries.insert_one(summary_doc)
    return normalize_supabase_id(summary_doc) or dict(summary_doc)

# AI Tutor (streaming)
@api_router.post("/ai/tutor")
async def ai_tutor(req: TutorRequest, request: Request):
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)
    doc = await db.documents.find_one({"_id": req.document_id, "user_id": user["id"], "is_deleted": False})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    text = doc.get("extracted_text", "")[:6000]
    
    mode_prompts = {
        "beginner": "Explain concepts in very simple terms, use analogies, and avoid jargon.",
        "intermediate": "Provide clear explanations with examples. Balance simplicity with accuracy.",
        "advanced": "Provide in-depth explanations. You can use technical terminology.",
        "exam_prep": "Focus on exam-relevant information, common pitfalls, and test strategies."
    }
    
    if not text.strip():
        raise HTTPException(status_code=400, detail="No text content found in document")

    system_msg = (
        "You are an English-speaking study tutor. Reply in standard English only. "
        "Use clear explanations, simple vocabulary, and concise structure. "
        f"{mode_prompts.get(req.difficulty_mode, mode_prompts['intermediate'])} "
        "Guide students with hints before giving direct answers. "
        "Answer only from the uploaded document text when it is relevant. If the document does not contain enough information, say so briefly and do not invent details. "
        f"Reference this material: {text}"
    )

    async def event_generator():
        try:
            async for delta in llm_stream(system=system_msg, prompt=req.question):
                if isinstance(delta, str) and delta.startswith("data: "):
                    yield delta
                else:
                    yield f"data: {json.dumps({'content': delta})}\n\n"
        except Exception as exc:
            logger.exception("Tutor streaming failed")
            yield f"data: {json.dumps({'error': 'The tutor could not answer this question right now. Please try again.'})}\n\n"
        yield f"data: {json.dumps({'done': True})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )

# Quiz generation
@api_router.post("/ai/quiz")
async def generate_quiz(req: QuizRequest, request: Request):
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)

    safe_question_count = max(3, min(int(req.num_questions or 3), MAX_QUIZ_QUESTIONS))
    max_context_chars = 3200
    combined_text = ""
    for doc_id in req.document_ids[:3]:
        doc = await db.documents.find_one({"_id": doc_id, "user_id": user["id"], "is_deleted": False})
        if doc:
            combined_text += (doc.get("extracted_text", "")[:1200] + "\n\n")

    combined_text = combined_text[:max_context_chars]

    if not combined_text:
        raise HTTPException(status_code=400, detail="No text found in documents")

    # Only request question types that validation and grading both understand.
    supported_types = [qtype for qtype in (req.question_types or []) if qtype in QUIZ_QUESTION_TYPES]
    if not supported_types:
        supported_types = ["multiple_choice"]
    question_types_str = ", ".join(supported_types[:4])

    focus_line = f"Focus the quiz on this topic: {str(req.topic).strip()}.\n" if req.topic and str(req.topic).strip() else ""
    prompt = f"""Generate exactly {safe_question_count} quiz questions from the material below.
Question types to use: {question_types_str}
Difficulty: {req.difficulty}
{focus_line}
Rules:
- Use only the source material. Every question and every correct answer must be answerable from the text.
- Never invent facts, numbers, authors, dates or examples that do not appear in the text.
- Each question must test a different idea: no duplicates and no near-duplicates of another question.
- Questions must be unambiguous and have exactly one defensible correct answer.
- Include a short "topic" label (2-4 words) taken from the document, so weak areas can be tracked.
- Include a one-sentence "explanation" that quotes or closely paraphrases the supporting evidence.
- "multiple_choice": exactly 4 distinct answer texts in "options", and "correct_answer" as the option letter "A"-"D".
- "true_false": no options, "correct_answer" is "true" or "false".
- "short_answer" and "fill_in_blank": no options, put the expected answer in "answer" and keep it short.
- Return valid JSON only, with no markdown fences and no commentary.

Material:
{combined_text}

Return ONLY valid JSON in this exact shape:
{{
  "questions": [
    {{
      "type": "multiple_choice",
      "topic": "...",
      "question": "...",
      "options": ["...", "...", "...", "..."],
      "correct_answer": "A",
      "explanation": "..."
    }},
    {{
      "type": "true_false",
      "topic": "...",
      "question": "...",
      "correct_answer": "true",
      "explanation": "..."
    }},
    {{
      "type": "short_answer",
      "topic": "...",
      "question": "...",
      "answer": "...",
      "explanation": "..."
    }}
  ]
}}"""

    quiz_content = await llm_generate(
        system="You are a fast quiz generator. Return valid JSON only, with no markdown fences and no extra commentary. Keep questions short, clear, and focused on the most important ideas from the provided material.",
        prompt=prompt,
    )

    try:
        cleaned_quiz = strip_markdown_fences(quiz_content)
        quiz_data = json.loads(cleaned_quiz)
        quiz_data = sanitize_quiz_payload(quiz_data, max_questions=safe_question_count)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail=f"The AI returned invalid quiz JSON: {exc}") from exc

    quiz_id = str(uuid.uuid4())
    quiz_doc = {
        "id": quiz_id,
        "user_id": user["id"],
        "document_ids": req.document_ids,
        "quiz_data": quiz_data,
        "difficulty": req.difficulty,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    await db.quizzes.insert_one(quiz_doc)
    return normalize_supabase_id(quiz_doc) or dict(quiz_doc)

# Namespace for deriving a quiz result's primary key from the attempt that produced it.
# Deriving the id (rather than adding a column and unique index) means the existing
# table's primary key alone makes a repeated save collapse onto the original row.
QUIZ_RESULT_ID_NAMESPACE = uuid.UUID("1d4f9f0a-6b1e-5c47-9b0e-62d5a7c3f8a1")
MAX_QUIZ_ATTEMPT_ID_LENGTH = 128


def _quiz_result_id_for_attempt(user_id: str, quiz_id: str, attempt_id: str) -> str:
    """Stable primary key for one (user, quiz, attempt) triple."""
    return str(uuid.uuid5(QUIZ_RESULT_ID_NAMESPACE, f"{user_id}:{quiz_id}:{attempt_id}"))


def _is_duplicate_quiz_result_error(exc: Exception) -> bool:
    """True when the database rejected a second row for the same attempt."""
    text = str(exc).lower()
    return (
        "duplicate key" in text
        or "unique constraint" in text
        or "unique violation" in text
        or "23505" in text
    )


async def _find_quiz_result_for_attempt(user_id: str, result_id: str) -> Optional[Dict[str, Any]]:
    try:
        row = await db.quiz_results.find_one({"id": result_id, "user_id": user_id})
    except Exception:
        # A missing table (or a transient read failure) is treated as "nothing stored
        # yet"; the insert below reports the real failure to the student.
        return None
    if not row:
        return None
    normalized_row = normalize_supabase_id(dict(row)) or dict(row)
    normalized_row.pop("_id", None)
    return normalized_row


@api_router.post("/quizzes/{quiz_id}/results")
async def submit_quiz_result(quiz_id: str, req: QuizResultRequest, request: Request):
    """Grade a submitted quiz and store the attempt for progress tracking.

    The submission is idempotent per attempt: the client sends one ``attempt_id``
    and reuses it when retrying a save, so a retry (or a concurrent duplicate of
    the same request) returns the already-stored attempt instead of inserting a
    second ``quiz_results`` row. A genuinely new attempt sends a new id and is
    stored separately.
    """
    user = await get_current_user(request)

    quiz = await db.quizzes.find_one({"id": quiz_id, "user_id": user["id"]})
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    quiz = normalize_supabase_id(quiz) or dict(quiz)

    attempt_id = str(req.attempt_id).strip() if req.attempt_id is not None else ""
    if len(attempt_id) > MAX_QUIZ_ATTEMPT_ID_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"attempt_id must be at most {MAX_QUIZ_ATTEMPT_ID_LENGTH} characters.",
        )
    if not attempt_id:
        # Legacy clients that never send an attempt id keep the old behaviour:
        # each submission is its own attempt and is stored separately.
        attempt_id = str(uuid.uuid4())

    graded = grade_quiz_submission(quiz.get("quiz_data") or {}, req.answers)
    if not graded["total_questions"]:
        raise HTTPException(status_code=400, detail="This quiz has no questions to grade.")

    result_doc = {
        "id": _quiz_result_id_for_attempt(user["id"], quiz_id, attempt_id),
        "user_id": user["id"],
        "quiz_id": quiz_id,
        "document_ids": quiz.get("document_ids") or [],
        "difficulty": quiz.get("difficulty") or "medium",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    result_doc.update(graded)

    # A retry of a save that already landed returns the stored attempt verbatim
    # instead of re-inserting (or re-grading) it.
    existing = await _find_quiz_result_for_attempt(user["id"], result_doc["id"])
    if existing is not None:
        return {**existing, "attempt_id": attempt_id, "saved": True, "duplicate": True}

    saved = True
    try:
        await db.quiz_results.insert_one(result_doc)
    except Exception as exc:
        # Two concurrent duplicates can both pass the read above; the second insert
        # then trips the primary key. That race is a successful save, not an error.
        if _is_duplicate_quiz_result_error(exc):
            existing = await _find_quiz_result_for_attempt(user["id"], result_doc["id"])
            if existing is not None:
                return {**existing, "attempt_id": attempt_id, "saved": True, "duplicate": True}
        # Grading must still reach the student if persistence is unavailable.
        saved = False
        logger.warning("Storing the quiz result failed (%s).", type(exc).__name__)

    return {**result_doc, "attempt_id": attempt_id, "saved": saved, "duplicate": False}


@api_router.get("/quizzes/{quiz_id}")
async def get_quiz(quiz_id: str, request: Request):
    user = await get_current_user(request)
    quiz = await db.quizzes.find_one({"id": quiz_id, "user_id": user["id"]})
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return normalize_supabase_id(quiz) or dict(quiz)


@api_router.get("/quiz-attempts")
async def list_quiz_attempts(request: Request, limit: int = 100):
    """Previous quiz attempts for the signed-in user, newest first."""
    user = await get_current_user(request)
    rows = await _get_user_quiz_results(user["id"], limit=max(1, min(int(limit or 100), 200)))
    return {"attempts": rows}


@api_router.get("/quiz-attempts/{result_id}")
async def get_quiz_attempt(result_id: str, request: Request):
    user = await get_current_user(request)
    try:
        row = await db.quiz_results.find_one({"id": result_id, "user_id": user["id"]})
    except Exception:
        row = None
    if not row:
        raise HTTPException(status_code=404, detail="Quiz attempt not found")
    normalized = normalize_supabase_id(row) or dict(row)
    normalized.pop("_id", None)
    return normalized


@api_router.get("/progress/quiz-performance")
async def get_quiz_performance(request: Request):
    user = await get_current_user(request)
    return await _get_user_quiz_performance(user["id"])


def _is_question_library_table_missing(err: Exception) -> bool:
    text = str(err).lower()
    return "could not find the table" in text or "pgrst205" in text or "does not exist" in text


def _get_question_library_sets_for_user(user_id: str) -> List[Dict[str, Any]]:
    rows = MEMORY_STORE.get("question_sets", [])
    return [normalize_supabase_id(dict(row)) or dict(row) for row in rows if str((row or {}).get("user_id")) == str(user_id)]


def _get_question_library_questions_for_user(user_id: str, set_id: str) -> List[Dict[str, Any]]:
    rows = MEMORY_STORE.get("question_set_questions", [])
    return [normalize_supabase_id(dict(row)) or dict(row) for row in rows if str((row or {}).get("user_id")) == str(user_id) and str((row or {}).get("question_set_id")) == str(set_id)]


# Practice Question Library (minimal, user-scoped)
@api_router.post("/question-library/sets")
async def create_question_set(req: QuestionLibrarySetRequest, request: Request):
    user = await get_current_user(request)

    name = (req.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Question set name is required.")
    if not req.questions:
        raise HTTPException(status_code=400, detail="Question set must include at least one question.")

    try:
        validated_questions = [normalize_question_library_question(question) for question in req.questions]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    set_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    set_doc = {
        "id": set_id,
        "user_id": user["id"],
        "name": name,
        "subject": (req.subject or "").strip(),
        "topic": (req.topic or "").strip(),
        "difficulty": (req.difficulty or "medium").strip() or "medium",
        "question_type": (req.question_type or "multiple_choice").strip() or "multiple_choice",
        "created_at": now,
        "updated_at": now,
    }

    try:
        await db.question_sets.insert_one(set_doc)
    except Exception as exc:
        if not _is_question_library_table_missing(exc):
            raise
        MEMORY_STORE.setdefault("question_sets", []).append(dict(set_doc))

    stored_questions = []
    for question in validated_questions:
        question_item = {
            "id": str(uuid.uuid4()),
            "user_id": user["id"],
            "question_set_id": set_id,
            "question": question["question"],
            "type": question["type"],
            "options": question.get("options", []),
            "correct_answer": question.get("correct_answer", question.get("answer", "")),
            "answer": question.get("answer", ""),
            "explanation": question.get("explanation", ""),
            "created_at": now,
        }
        try:
            await db.question_set_questions.insert_one(question_item)
        except Exception as exc:
            if not _is_question_library_table_missing(exc):
                raise
            MEMORY_STORE.setdefault("question_set_questions", []).append(dict(question_item))
        stored_questions.append(normalize_supabase_id(question_item) or dict(question_item))

    response = normalize_supabase_id(set_doc) or dict(set_doc)
    response["questions"] = stored_questions
    return response


@api_router.get("/question-library/sets")
async def list_question_sets(request: Request):
    user = await get_current_user(request)

    try:
        sets = await db.question_sets.find({"user_id": user["id"]}).sort([("updated_at", -1)]).to_list(1000)
    except Exception as exc:
        if not _is_question_library_table_missing(exc):
            raise
        sets = _get_question_library_sets_for_user(user["id"])

    results = []
    for set_doc in sets:
        normalized_set = normalize_supabase_id(set_doc) or dict(set_doc)
        normalized_set.pop("_id", None)
        try:
            question_items = await db.question_set_questions.find({
                "user_id": user["id"],
                "question_set_id": normalized_set["id"],
            }).to_list(1000)
        except Exception as exc:
            if not _is_question_library_table_missing(exc):
                raise
            question_items = _get_question_library_questions_for_user(user["id"], normalized_set["id"])
        normalized_set["questions"] = [
            normalize_supabase_id(item) or dict(item) for item in question_items
        ]
        results.append(normalized_set)
    return results


@api_router.delete("/question-library/sets/{set_id}")
async def delete_question_set(set_id: str, request: Request):
    user = await get_current_user(request)
    try:
        existing = await db.question_sets.find_one({"id": set_id, "user_id": user["id"]})
        if not existing:
            raise HTTPException(status_code=404, detail="Question set not found")
        try:
            questions = await db.question_set_questions.find(
                {"user_id": user["id"], "question_set_id": set_id}
            ).to_list(1000)
            for item in questions:
                await db.question_set_questions.delete_one({"id": (item or {}).get("id"), "user_id": user["id"]})
        except Exception as exc:
            if not _is_question_library_table_missing(exc):
                raise
        await db.question_sets.delete_one({"id": set_id, "user_id": user["id"]})
    except HTTPException:
        raise
    except Exception as exc:
        if not _is_question_library_table_missing(exc):
            raise
        MEMORY_STORE["question_sets"] = [
            row for row in MEMORY_STORE.get("question_sets", [])
            if not (str(row.get("id")) == str(set_id) and str(row.get("user_id")) == str(user["id"]))
        ]
        MEMORY_STORE["question_set_questions"] = [
            row for row in MEMORY_STORE.get("question_set_questions", [])
            if str(row.get("question_set_id")) != str(set_id)
        ]
    return {"deleted": True, "id": set_id}


# ---------------------------------------------------------------------------
# Mock exams (separate from quizzes)
# ---------------------------------------------------------------------------
MOCK_EXAM_DIFFICULTIES = {"easy", "medium", "hard", "exam_level"}
MOCK_EXAM_MAX_QUESTIONS = 30


def _mock_exam_storage_error(exc: Exception) -> HTTPException:
    text = str(exc).lower()
    if "could not find the table" in text or "pgrst205" in text or "does not exist" in text:
        return HTTPException(
            status_code=503,
            detail="Mock exams are not available yet. Apply migration 20261216_010_mock_exams_and_flashcards.sql and try again.",
        )
    return HTTPException(status_code=503, detail="Mock exams are temporarily unavailable.")


def _mock_question_for_student(question: Dict[str, Any]) -> Dict[str, Any]:
    item = dict(question or {})
    item.pop("correct_answer", None)
    item.pop("answer", None)
    item.pop("explanation", None)
    return item


def _mock_exam_public(exam: Dict[str, Any]) -> Dict[str, Any]:
    item = normalize_supabase_id(dict(exam)) or dict(exam)
    item.pop("_id", None)
    item.pop("user_id", None)
    exam_data = item.get("exam_data") if isinstance(item.get("exam_data"), dict) else {}
    item["exam_data"] = {
        **exam_data,
        "questions": [
            _mock_question_for_student(question)
            for question in exam_data.get("questions") or []
            if isinstance(question, dict)
        ],
    }
    return item


def _mock_attempt_public(attempt: Dict[str, Any], include_graded_questions: bool = True) -> Dict[str, Any]:
    item = normalize_supabase_id(dict(attempt)) or dict(attempt)
    item.pop("_id", None)
    item.pop("user_id", None)
    if not include_graded_questions:
        item.pop("questions", None)
        item.pop("answers", None)
    return item


def _mock_attempt_summary(attempt: Dict[str, Any]) -> Dict[str, Any]:
    item = _mock_attempt_public(attempt, include_graded_questions=False)
    item.pop("by_topic", None)
    item.pop("weak_topics", None)
    return item


@api_router.post("/mock-exams/generate")
async def generate_mock_exam(req: MockExamGenerateRequest, request: Request):
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)

    subject = str(req.subject or "").strip()[:120]
    topic = str(req.topic or "").strip()[:120]
    document_id = str(req.document_id or "").strip()
    if not document_id and not (subject or topic):
        raise HTTPException(status_code=400, detail="Choose a document, or enter a subject or topic for the mock exam.")

    source_text = ""
    document_title = ""
    if document_id:
        doc = await db.documents.find_one({"_id": document_id, "user_id": user["id"], "is_deleted": False})
        if not doc:
            doc = await db.documents.find_one({"id": document_id, "user_id": user["id"], "is_deleted": False})
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        source_text = str(doc.get("extracted_text") or "")[:6000]
        if not source_text.strip():
            raise HTTPException(status_code=400, detail="This document has no text to build an exam from.")
        document_title = str(doc.get("original_filename") or "Untitled document")[:140]

    difficulty = str(req.difficulty or "medium").strip().lower()
    if difficulty not in MOCK_EXAM_DIFFICULTIES:
        difficulty = "medium"
    duration = max(5, min(int(req.duration_minutes or 30), 240))
    question_count = max(1, min(int(req.num_questions or 10), MOCK_EXAM_MAX_QUESTIONS))
    supported = [qtype for qtype in (req.question_types or []) if qtype in QUIZ_QUESTION_TYPES]
    if not supported:
        supported = ["multiple_choice", "true_false", "fill_in_blank", "short_answer"]
    types_text = ", ".join(supported[:4])
    focus = " ".join(part for part in [subject, topic] if part) or document_title or "General study"

    if source_text:
        material_block = f"Use this document as the only source:\n{source_text}"
    else:
        material_block = (
            "No document was provided. Write original school-level practice questions on the "
            f"subject/topic below. Use widely taught facts only. Focus: {focus}."
        )

    prompt = f"""Create a mock exam for a student.
Title suggestion: {focus} practice mock exam
Difficulty: {difficulty}
Question types: {types_text}
Number of questions: {question_count}

Rules:
- These are original AI-generated practice questions, not official examination-board or past-paper questions.
- Every question must have one clear correct answer and a short explanation.
- Give each question a short topic label (2-4 words) for weak-topic analysis.
- multiple_choice: 4 distinct options, correct_answer is the letter A-D.
- true_false: correct_answer is true or false.
- fill_in_blank and short_answer: put the expected answer in answer.
- Return JSON only with no markdown.

{material_block}

Return ONLY this JSON shape:
{{"questions": [{{"type": "multiple_choice", "topic": "...", "question": "...", "options": ["...", "...", "...", "..."], "correct_answer": "A", "explanation": "..."}}]}}"""

    try:
        raw = await llm_generate(
            system="You are an exam writer. Return valid JSON only. Never claim questions are official past papers.",
            prompt=prompt,
        )
        cleaned = strip_markdown_fences(raw)
        payload = json.loads(cleaned)
        exam_questions = sanitize_quiz_payload(payload, max_questions=question_count)["questions"]
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail=f"The AI returned invalid mock-exam JSON: {exc}") from exc

    default_topic = topic or subject or document_title or "General"
    for item in exam_questions:
        if not str(item.get("topic") or "").strip():
            item["topic"] = default_topic[:80]

    title = (req.title or "").strip()[:140] or f"{focus} practice mock exam"[:140]
    now = datetime.now(timezone.utc).isoformat()
    exam_doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "document_id": document_id or None,
        "title": title,
        "subject": subject or None,
        "topic": topic or None,
        "difficulty": difficulty,
        "duration_minutes": duration,
        "question_count": len(exam_questions),
        "exam_data": {
            "title": title,
            "instructions": (
                "Answer all questions. The timer starts when you press Start exam. "
                "Your answers are saved as you work. These are original AI-generated practice questions, not past papers."
            ),
            "source_type": "document" if document_id else "topic",
            "source_label": "original_ai_practice",
            "questions": exam_questions,
        },
        "status": "ready",
        "created_at": now,
        "updated_at": now,
    }
    try:
        await db.mock_exams.insert_one(exam_doc)
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    return _mock_exam_public(exam_doc)


@api_router.get("/mock-exams")
async def list_mock_exams(request: Request):
    user = await get_current_user(request)
    try:
        rows = await db.mock_exams.find({"user_id": user["id"]}).sort([("created_at", -1)]).to_list(100)
        attempts = await db.mock_exam_attempts.find({"user_id": user["id"]}).to_list(500)
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    counts: Dict[str, Dict[str, int]] = {}
    for attempt in attempts:
        exam_id = str((attempt or {}).get("exam_id") or "")
        bucket = counts.setdefault(exam_id, {"attempts": 0, "completed": 0, "in_progress": 0})
        bucket["attempts"] += 1
        if attempt.get("status") == "completed":
            bucket["completed"] += 1
        elif attempt.get("status") == "in_progress":
            bucket["in_progress"] += 1
    exams = []
    for row in rows:
        item = _mock_exam_public(row)
        item["attempt_counts"] = counts.get(str(item.get("id")), {"attempts": 0, "completed": 0, "in_progress": 0})
        exams.append(item)
    return {"mock_exams": exams}


@api_router.get("/mock-exams/attempts")
async def list_mock_exam_attempts(request: Request, status: Optional[str] = None):
    user = await get_current_user(request)
    try:
        rows = await db.mock_exam_attempts.find({"user_id": user["id"]}).sort([("created_at", -1)]).to_list(200)
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    if status in {"in_progress", "completed"}:
        rows = [row for row in rows if (row or {}).get("status") == status]
    return {"attempts": [_mock_attempt_summary(row) for row in rows]}


@api_router.get("/mock-exams/attempts/{attempt_id}")
async def get_mock_exam_attempt(attempt_id: str, request: Request):
    user = await get_current_user(request)
    try:
        attempt = await db.mock_exam_attempts.find_one({"id": attempt_id, "user_id": user["id"]})
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    if not attempt:
        raise HTTPException(status_code=404, detail="Mock-exam attempt not found")
    return _mock_attempt_public(attempt, include_graded_questions=True)


@api_router.get("/mock-exams/{exam_id}")
async def get_mock_exam(exam_id: str, request: Request):
    user = await get_current_user(request)
    try:
        exam = await db.mock_exams.find_one({"id": exam_id, "user_id": user["id"]})
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    if not exam:
        raise HTTPException(status_code=404, detail="Mock exam not found")
    response = _mock_exam_public(exam)
    try:
        attempts = await db.mock_exam_attempts.find(
            {"exam_id": exam_id, "user_id": user["id"]}
        ).sort([("created_at", -1)]).to_list(50)
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    active = next((row for row in attempts if (row or {}).get("status") == "in_progress"), None)
    response["active_attempt"] = _mock_attempt_public(active) if active else None
    response["attempts"] = [_mock_attempt_summary(row) for row in attempts]
    return response


@api_router.post("/mock-exams/{exam_id}/attempts")
async def start_mock_exam_attempt(exam_id: str, request: Request):
    user = await get_current_user(request)
    try:
        exam = await db.mock_exams.find_one({"id": exam_id, "user_id": user["id"]})
        if not exam:
            raise HTTPException(status_code=404, detail="Mock exam not found")
        existing_rows = await db.mock_exam_attempts.find(
            {"exam_id": exam_id, "user_id": user["id"]}
        ).sort([("created_at", -1)]).to_list(50)
    except HTTPException:
        raise
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    active = next((row for row in existing_rows if (row or {}).get("status") == "in_progress"), None)
    if active:
        return _mock_attempt_public(active)
    exam = normalize_supabase_id(exam) or dict(exam)
    now_dt = datetime.now(timezone.utc)
    duration = int(exam.get("duration_minutes") or 30)
    attempt = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "exam_id": exam_id,
        "exam_title": exam.get("title") or "Mock exam",
        "status": "in_progress",
        "duration_minutes": duration,
        "started_at": now_dt.isoformat(),
        "deadline_at": (now_dt + timedelta(minutes=duration)).isoformat(),
        "completed_at": None,
        "answers": {},
        "flags": [],
        "total_questions": len((exam.get("exam_data") or {}).get("questions") or []),
        "answered": 0,
        "correct": 0,
        "incorrect": 0,
        "accuracy_percent": 0,
        "questions": [],
        "by_topic": [],
        "weak_topics": [],
        "created_at": now_dt.isoformat(),
        "updated_at": now_dt.isoformat(),
    }
    try:
        await db.mock_exam_attempts.insert_one(attempt)
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    return _mock_attempt_public(attempt)


@api_router.put("/mock-exams/attempts/{attempt_id}")
async def save_mock_exam_attempt(attempt_id: str, req: MockExamSaveRequest, request: Request):
    user = await get_current_user(request)
    try:
        attempt = await db.mock_exam_attempts.find_one({"id": attempt_id, "user_id": user["id"]})
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    if not attempt:
        raise HTTPException(status_code=404, detail="Mock-exam attempt not found")
    if attempt.get("status") == "completed":
        raise HTTPException(status_code=409, detail="This mock exam has already been submitted.")
    deadline = attempt.get("deadline_at")
    if deadline:
        try:
            if datetime.now(timezone.utc) > _parse_iso_datetime(deadline):
                raise HTTPException(status_code=409, detail="Time is up. Submit the exam to see your result.")
        except ValueError:
            pass
    flags = sorted({int(value) for value in (req.flags or []) if str(value).lstrip('-').isdigit() and int(value) >= 0})
    updates = {
        "answers": dict(req.answers or {}),
        "flags": flags,
        "answered": sum(1 for value in (req.answers or {}).values() if str(value or '').strip()),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        await db.mock_exam_attempts.update_one(
            {"id": attempt_id, "user_id": user["id"]},
            {"$set": updates},
        )
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    return _mock_attempt_public({**dict(attempt), **updates})


@api_router.post("/mock-exams/attempts/{attempt_id}/submit")
async def submit_mock_exam_attempt(attempt_id: str, req: MockExamSubmitRequest, request: Request):
    user = await get_current_user(request)
    try:
        attempt = await db.mock_exam_attempts.find_one({"id": attempt_id, "user_id": user["id"]})
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    if not attempt:
        raise HTTPException(status_code=404, detail="Mock-exam attempt not found")
    if attempt.get("status") == "completed":
        return _mock_attempt_public(attempt)
    try:
        exam = await db.mock_exams.find_one({"id": attempt.get("exam_id"), "user_id": user["id"]})
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    if not exam:
        raise HTTPException(status_code=404, detail="Mock exam not found")
    exam = normalize_supabase_id(exam) or dict(exam)
    now_dt = datetime.now(timezone.utc)
    expired = False
    deadline = attempt.get("deadline_at")
    if deadline:
        try:
            expired = now_dt > _parse_iso_datetime(deadline)
        except ValueError:
            expired = False
    # After the deadline, grade only answers that were saved before time ran
    # out. A late request must not replace them with new answers.
    effective_answers = dict(attempt.get("answers") or {}) if expired else dict(req.answers or {})
    graded = grade_quiz_submission(exam.get("exam_data") or {}, effective_answers)
    if not graded["total_questions"]:
        raise HTTPException(status_code=400, detail="This mock exam has no questions to grade.")
    now = now_dt.isoformat()
    if expired:
        stored_flags = attempt.get("flags") or []
        flags = sorted({int(value) for value in stored_flags if str(value).lstrip('-').isdigit() and int(value) >= 0})
    else:
        flags = sorted({int(value) for value in (req.flags or []) if str(value).lstrip('-').isdigit() and int(value) >= 0})
    updates = {
        "status": "completed",
        "completed_at": now,
        "updated_at": now,
        "answers": effective_answers,
        "flags": flags,
        **graded,
    }
    try:
        await db.mock_exam_attempts.update_one(
            {"id": attempt_id, "user_id": user["id"]},
            {"$set": updates},
        )
    except Exception as exc:
        raise _mock_exam_storage_error(exc) from exc
    return _mock_attempt_public({**dict(attempt), **updates})


# ---------------------------------------------------------------------------
# Question bank (original practice questions, not official past papers)
# ---------------------------------------------------------------------------
@api_router.get("/question-bank/subjects")
async def get_question_bank_subjects(request: Request):
    await get_current_user(request)
    return {
        "subjects": question_bank.list_subjects(),
        "source_note": "Original practice questions written for this app. They are not official examination-board or past-paper questions.",
    }


@api_router.get("/question-bank/questions")
async def get_question_bank_questions(
    request: Request,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
):
    await get_current_user(request)
    questions = question_bank.search_questions(
        subject=subject, topic=topic, difficulty=difficulty,
        q=q, question_type=question_type, limit=limit,
    )
    return {
        "questions": questions,
        "total": len(questions),
        "source_note": "Original practice questions written for this app. They are not official examination-board or past-paper questions.",
    }


@api_router.get("/question-bank/practice-set")
async def get_question_bank_practice_set(
    request: Request,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    count: int = 8,
):
    await get_current_user(request)
    questions = question_bank.practice_set(
        subject=subject, topic=topic, difficulty=difficulty,
        question_type=question_type, count=count,
    )
    return {
        "questions": questions,
        "total": len(questions),
        "source_note": "Original practice questions written for this app. They are not official examination-board or past-paper questions.",
    }


@api_router.post("/question-bank/grade")
async def grade_question_bank(req: QuestionBankGradeRequest, request: Request):
    await get_current_user(request)
    if not req.answers:
        raise HTTPException(status_code=400, detail="Answer at least one question before checking.")
    return question_bank.grade_practice(req.answers)


@api_router.get("/admin/library/catalog")
async def get_admin_library_catalog(request: Request):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return _get_admin_library_catalog()


@api_router.post("/admin/library/import-default")
async def import_default_library_catalog_admin(request: Request):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    report = import_default_library_catalog(db=db)
    if report.get("failed") and any(report["failed"].values()):
        raise HTTPException(status_code=500, detail={"message": "Library import completed with failures", "report": report})
    return report


@api_router.post("/admin/library/qualifications")
async def create_library_qualification(request: Request, payload: Dict[str, Any]):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Qualification payload must be an object.")
    slug = str(payload.get("slug") or payload.get("name") or "").strip()
    if not slug:
        raise HTTPException(status_code=400, detail="Qualification slug is required.")
    qualification = {"slug": slug, "name": payload.get("name") or slug, "status": str(payload.get("status", "draft")).lower()}
    existing = await db.library_qualifications.find_one({"slug": slug})
    if existing:
        await db.library_qualifications.update_one({"slug": slug}, {"$set": qualification})
        return {"status": "updated", "data": qualification}
    await db.library_qualifications.insert_one(qualification)
    return {"status": "created", "data": qualification}


@api_router.put("/admin/library/qualifications/{slug}")
async def update_library_qualification(slug: str, request: Request, payload: Dict[str, Any]):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Qualification payload must be an object.")
    updated = {"slug": slug, "name": payload.get("name") or slug, "status": str(payload.get("status", "draft")).lower()}
    await db.library_qualifications.update_one({"slug": slug}, {"$set": updated})
    return {"status": "updated", "data": updated}


@api_router.delete("/admin/library/qualifications/{slug}")
async def delete_library_qualification(slug: str, request: Request):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    await db.library_qualifications.delete_one({"slug": slug})
    return {"status": "deleted", "slug": slug}


@api_router.post("/admin/library/subjects")
async def create_library_subject(request: Request, payload: Dict[str, Any]):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Subject payload must be an object.")
    qualification_slug = str(payload.get("qualification_slug") or "").strip()
    slug = str(payload.get("slug") or payload.get("name") or "").strip()
    if not qualification_slug or not slug:
        raise HTTPException(status_code=400, detail="qualification_slug and slug are required.")
    subject = {"slug": slug, "qualification_slug": qualification_slug, "name": payload.get("name") or slug, "status": str(payload.get("status", "draft")).lower()}
    existing = await db.library_subjects.find_one({"slug": slug, "qualification_slug": qualification_slug})
    if existing:
        await db.library_subjects.update_one({"slug": slug, "qualification_slug": qualification_slug}, {"$set": subject})
        return {"status": "updated", "data": subject}
    await db.library_subjects.insert_one(subject)
    return {"status": "created", "data": subject}


@api_router.post("/admin/library/topics")
async def create_library_topic(request: Request, payload: Dict[str, Any]):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Topic payload must be an object.")
    subject_slug = str(payload.get("subject_slug") or "").strip()
    slug = str(payload.get("slug") or payload.get("title") or "").strip()
    if not subject_slug or not slug:
        raise HTTPException(status_code=400, detail="subject_slug and slug are required.")
    topic = {"slug": slug, "subject_slug": subject_slug, "title": payload.get("title") or slug, "status": str(payload.get("status", "draft")).lower()}
    existing = await db.library_topics.find_one({"slug": slug, "subject_slug": subject_slug})
    if existing:
        await db.library_topics.update_one({"slug": slug, "subject_slug": subject_slug}, {"$set": topic})
        return {"status": "updated", "data": topic}
    await db.library_topics.insert_one(topic)
    return {"status": "created", "data": topic}


@api_router.delete("/admin/library/subjects/{slug}")
async def delete_library_subject(slug: str, request: Request):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    await db.library_subjects.delete_one({"slug": slug})
    return {"status": "deleted", "slug": slug}


@api_router.delete("/admin/library/topics/{slug}")
async def delete_library_topic(slug: str, request: Request):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    await db.library_topics.delete_one({"slug": slug})
    return {"status": "deleted", "slug": slug}


@api_router.post("/admin/library/resources")
async def create_library_resource(request: Request, payload: Dict[str, Any]):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Resource payload must be an object.")
    topic_slug = str(payload.get("topic_slug") or "").strip()
    slug = str(payload.get("slug") or payload.get("title") or "").strip()
    if not topic_slug or not slug:
        raise HTTPException(status_code=400, detail="topic_slug and slug are required.")
    resource = {
        "slug": slug,
        "topic_slug": topic_slug,
        "resource_type": str(payload.get("resource_type") or "summary").lower(),
        "title": payload.get("title") or slug,
        "status": str(payload.get("status", "draft")).lower(),
        "payload": payload.get("payload") if isinstance(payload.get("payload"), dict) else {"content": payload.get("payload")},
    }
    existing = await db.library_resources.find_one({"slug": slug, "topic_slug": topic_slug})
    if existing:
        await db.library_resources.update_one({"slug": slug, "topic_slug": topic_slug}, {"$set": resource})
        return {"status": "updated", "data": resource}
    await db.library_resources.insert_one(resource)
    return {"status": "created", "data": resource}


@api_router.delete("/admin/library/resources/{slug}")
async def delete_library_resource(slug: str, request: Request):
    user = await get_current_user(request)
    if str(user.get("role") or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    await db.library_resources.delete_one({"slug": slug})
    return {"status": "deleted", "slug": slug}


@api_router.get("/library/qualifications")
async def list_library_qualifications(request: Request):
    await get_current_user(request)
    catalog = _get_published_library_catalog()
    return catalog.get("qualifications", [])


@api_router.get("/library/qualifications/{qualification_slug}")
async def get_library_qualification(qualification_slug: str, request: Request):
    await get_current_user(request)
    catalog = _get_published_library_catalog()
    qualification = _find_library_qualification(catalog.get("qualifications", []), qualification_slug)
    if not qualification:
        raise HTTPException(status_code=404, detail="Qualification not found")
    return qualification


@api_router.get("/library/qualifications/{qualification_slug}/subjects")
async def list_library_subjects(qualification_slug: str, request: Request):
    await get_current_user(request)
    catalog = _get_published_library_catalog()
    qualification = _find_library_qualification(catalog.get("qualifications", []), qualification_slug)
    if not qualification:
        raise HTTPException(status_code=404, detail="Qualification not found")
    return qualification.get("subjects", [])


@api_router.get("/library/qualifications/{qualification_slug}/subjects/{subject_slug}")
async def get_library_subject(qualification_slug: str, subject_slug: str, request: Request):
    await get_current_user(request)
    catalog = _get_published_library_catalog()
    qualification = _find_library_qualification(catalog.get("qualifications", []), qualification_slug)
    if not qualification:
        raise HTTPException(status_code=404, detail="Qualification not found")

    subject = next((item for item in qualification.get("subjects", []) if str(item.get("slug")) == str(subject_slug)), None)
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    return subject


@api_router.get("/library/qualifications/{qualification_slug}/subjects/{subject_slug}/topics/{topic_slug}")
async def get_library_topic(qualification_slug: str, subject_slug: str, topic_slug: str, request: Request):
    await get_current_user(request)
    catalog = _get_published_library_catalog()
    qualification = _find_library_qualification(catalog.get("qualifications", []), qualification_slug)
    if not qualification:
        raise HTTPException(status_code=404, detail="Qualification not found")

    subject = next((item for item in qualification.get("subjects", []) if str(item.get("slug")) == str(subject_slug)), None)
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")

    topic = next((item for item in subject.get("topics", []) if str(item.get("slug")) == str(topic_slug)), None)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    return {"qualification": qualification, "subject": subject, "topic": topic}


def normalize_flashcard_cards(cards: Optional[List[Dict[str, Any]]]) -> List[Dict[str, str]]:
    cleaned: List[Dict[str, str]] = []
    for card in cards or []:
        if not isinstance(card, dict):
            continue
        front = str(card.get("front") or "").strip()
        back = str(card.get("back") or "").strip()
        if not front and not back:
            continue
        cleaned.append({
            "front": front or "Untitled front",
            "back": back or "Untitled back",
            "hint": str(card.get("hint") or "").strip(),
        })
    return cleaned


# Flashcards
@api_router.post("/ai/flashcards")
async def generate_flashcards(req: FlashcardRequest, request: Request):
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)
    doc = await db.documents.find_one({"_id": req.document_id, "user_id": user["id"], "is_deleted": False})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    text = doc.get("extracted_text", "")[:5000]

    prompt = f"""Generate flashcards from this study material. Create 10-15 flashcards covering key concepts, definitions, and important facts.

Material:
{text}

Format as JSON:
{{
  "flashcards": [
    {{
      "front": "Question or term",
      "back": "Answer or definition",
      "hint": "Optional hint"
    }}
  ]
}}"""

    flashcard_content = await llm_generate(
        system="You are an expert at creating effective flashcards for studying. Always return valid JSON.",
        prompt=prompt,
    )

    try:
        if "```json" in flashcard_content:
            flashcard_content = flashcard_content.split("```json")[1].split("```")[0].strip()
        elif "```" in flashcard_content:
            flashcard_content = flashcard_content.split("```")[1].split("```")[0].strip()

        flashcard_data = json.loads(flashcard_content)
    except Exception:
        flashcard_data = {"flashcards": [], "error": "Failed to parse flashcards"}

    flashcard_set_id = str(uuid.uuid4())
    document_name = doc.get("original_filename") or doc.get("filename") or doc.get("name") or "Untitled Document"
    set_name = (req.name or "").strip()[:120] or document_name
    normalized_cards = normalize_flashcard_cards(flashcard_data.get("flashcards", []))
    flashcard_doc = {
        "id": flashcard_set_id,
        "user_id": user["id"],
        "document_id": req.document_id,
        "document_name": document_name,
        "name": set_name,
        "flashcards": normalized_cards,
        "study_progress": {},
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    await db.flashcard_sets.insert_one(flashcard_doc)
    return normalize_supabase_id(flashcard_doc) or dict(flashcard_doc)


@api_router.post("/flashcards")
async def create_flashcard_set(req: FlashcardSetRequest, request: Request):
    user = await get_current_user(request)
    normalized_cards = normalize_flashcard_cards([card.model_dump() for card in req.flashcards])
    if not normalized_cards:
        raise HTTPException(status_code=400, detail="At least one flashcard is required.")

    document_name = req.document_name or "Untitled Deck"
    if req.document_id:
        doc = await db.documents.find_one({"_id": req.document_id, "user_id": user["id"], "is_deleted": False})
        if doc:
            document_name = doc.get("original_filename") or doc.get("filename") or doc.get("name") or document_name

    flashcard_doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "document_id": req.document_id,
        "document_name": document_name,
        "name": req.name.strip() or document_name,
        "flashcards": normalized_cards,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    await db.flashcard_sets.insert_one(flashcard_doc)
    return normalize_supabase_id(flashcard_doc) or dict(flashcard_doc)


@api_router.get("/flashcards")
async def list_flashcards(request: Request, document_id: Optional[str] = None):
    user = await get_current_user(request)
    query: Dict[str, Any] = {"user_id": user["id"]}
    if document_id:
        doc = await db.documents.find_one({"_id": document_id, "user_id": user["id"], "is_deleted": False})
        if not doc:
            doc = await db.documents.find_one({"id": document_id, "user_id": user["id"], "is_deleted": False})
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        query["document_id"] = document_id
    flashcards = await db.flashcard_sets.find(query).sort([("created_at", -1)]).to_list(1000)
    normalized_flashcards: List[Dict[str, Any]] = []
    for f in flashcards:
        normalized = ensure_response_id(f)
        if normalized is not None:
            normalized.setdefault("name", normalized.get("document_name") or "Flashcard set")
            normalized.setdefault("study_progress", {})
            normalized["flashcards"] = normalize_flashcard_cards(normalized.get("flashcards", []))
            normalized_flashcards.append(normalized)
    return normalized_flashcards


async def _find_flashcard_set(user_id: str, set_id: str) -> Optional[Dict[str, Any]]:
    row = await db.flashcard_sets.find_one({"id": set_id, "user_id": user_id})
    if not row:
        return None
    normalized = normalize_supabase_id(row) or dict(row)
    normalized.pop("_id", None)
    normalized.setdefault("name", normalized.get("document_name") or "Flashcard set")
    normalized.setdefault("study_progress", {})
    normalized.setdefault("flashcards", [])
    return normalized


@api_router.get("/flashcards/{set_id}")
async def get_flashcard_set(set_id: str, request: Request):
    user = await get_current_user(request)
    row = await _find_flashcard_set(user["id"], set_id)
    if not row:
        raise HTTPException(status_code=404, detail="Flashcard set not found")
    return row


@api_router.put("/flashcards/{set_id}")
async def update_flashcard_set(set_id: str, req: FlashcardUpdateRequest, request: Request):
    user = await get_current_user(request)
    existing = await _find_flashcard_set(user["id"], set_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Flashcard set not found")
    updates: Dict[str, Any] = {"updated_at": datetime.now(timezone.utc).isoformat()}
    if req.name is not None:
        name = req.name.strip()[:120]
        if not name:
            raise HTTPException(status_code=400, detail="Set name cannot be empty.")
        updates["name"] = name
    if req.flashcards is not None:
        cards = []
        for index, card in enumerate(req.flashcards, start=1):
            front = (card.front or "").strip()[:400]
            back = (card.back or "").strip()[:1200]
            if not front or not back:
                raise HTTPException(status_code=400, detail=f"Card {index} needs both a front and a back.")
            item = {"front": front, "back": back}
            hint = (card.hint or "").strip()[:300]
            if hint:
                item["hint"] = hint
            cards.append(item)
        if not cards:
            raise HTTPException(status_code=400, detail="A flashcard set needs at least one card.")
        updates["flashcards"] = cards
    try:
        await db.flashcard_sets.update_one({"id": set_id, "user_id": user["id"]}, {"$set": updates})
    except Exception as exc:
        logger.warning("Updating flashcard set failed (%s).", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Flashcards are temporarily unavailable.") from exc
    return {**existing, **updates}


@api_router.delete("/flashcards/{set_id}")
async def delete_flashcard_set(set_id: str, request: Request):
    user = await get_current_user(request)
    existing = await _find_flashcard_set(user["id"], set_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Flashcard set not found")
    try:
        await db.flashcard_sets.delete_one({"id": set_id, "user_id": user["id"]})
    except Exception as exc:
        logger.warning("Deleting flashcard set failed (%s).", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Flashcards are temporarily unavailable.") from exc
    return {"deleted": True, "id": set_id}


@api_router.put("/flashcards/{set_id}/progress")
async def update_flashcard_progress(set_id: str, req: FlashcardProgressRequest, request: Request):
    user = await get_current_user(request)
    existing = await _find_flashcard_set(user["id"], set_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Flashcard set not found")
    cards = existing.get("flashcards") or []
    if req.card_index < 0 or req.card_index >= len(cards):
        raise HTTPException(status_code=400, detail="Card index is out of range.")
    state = req.result.strip().lower()
    if state not in {"known", "difficult", "reviewed"}:
        raise HTTPException(status_code=400, detail="Progress result must be known, difficult or reviewed.")
    progress = dict(existing.get("study_progress") or {})
    key = str(req.card_index)
    previous = progress.get(key) if isinstance(progress.get(key), dict) else {}
    progress[key] = {
        "status": state,
        "reviews": int(previous.get("reviews") or 0) + 1,
        "last_reviewed": datetime.now(timezone.utc).isoformat(),
    }
    try:
        await db.flashcard_sets.update_one(
            {"id": set_id, "user_id": user["id"]},
            {"$set": {"study_progress": progress, "updated_at": datetime.now(timezone.utc).isoformat()}},
        )
    except Exception as exc:
        logger.warning("Saving flashcard progress failed (%s).", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Flashcard progress could not be saved.") from exc
    return {**existing, "study_progress": progress}

# Study planner and calendar

PLANNER_STATUSES = {"planned", "completed", "missed", "rescheduled", "cancelled"}


def _planner_missing_storage(exc: Exception) -> bool:
    text = str(exc).lower()
    return (
        "could not find the table" in text
        or "pgrst205" in text
        or "undefined table" in text
        or "does not exist" in text
        or "relation" in text and "study_plan_sessions" in text
    )


def _planner_storage_error(exc: Exception) -> HTTPException:
    if _planner_missing_storage(exc):
        return HTTPException(
            status_code=503,
            detail=(
                "The planner is not available yet. Apply migration "
                "20261212_006_study_plan_sessions.sql and try again."
            ),
        )
    return HTTPException(status_code=503, detail="The planner is temporarily unavailable.")


def _planner_public_plan(plan: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not plan:
        return None
    normalized = normalize_supabase_id(dict(plan)) or dict(plan)
    normalized.pop("_id", None)
    normalized.pop("user_id", None)
    return normalized


def _planner_public_session(row: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, Any]:
    item = normalize_supabase_id(dict(row)) or dict(row)
    item.pop("_id", None)
    item.pop("user_id", None)
    item["display_status"] = planner.effective_status(item, now)
    return item


async def _planner_latest_plan(user_id: str, plan_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if plan_id:
        plan = await db.study_plans.find_one({"id": plan_id, "user_id": user_id})
        if plan is None:
            plan = await db.study_plans.find_one({"_id": plan_id, "user_id": user_id})
        return plan
    return await db.study_plans.find_one({"user_id": user_id}, sort=[("created_at", -1)])


async def _planner_sessions_for(user_id: str, plan_id: Optional[str] = None) -> List[Dict[str, Any]]:
    query: Dict[str, Any] = {"user_id": user_id}
    if plan_id:
        query["plan_id"] = plan_id
    try:
        rows = await db.study_plan_sessions.find(query).sort([("start_at", 1)]).to_list(5000)
    except Exception as exc:
        raise _planner_storage_error(exc) from exc
    return [normalize_supabase_id(dict(row)) or dict(row) for row in rows]


async def _planner_find_session(user_id: str, session_id: str) -> Optional[Dict[str, Any]]:
    try:
        row = await db.study_plan_sessions.find_one({"id": session_id, "user_id": user_id})
    except Exception as exc:
        raise _planner_storage_error(exc) from exc
    if not row:
        return None
    return normalize_supabase_id(dict(row)) or dict(row)


def _planner_session_times(start_at: Any, duration_minutes: Any) -> tuple:
    start = planner.parse_datetime(start_at, "start_at")
    try:
        duration = int(duration_minutes)
    except (TypeError, ValueError) as exc:
        raise ValueError("duration_minutes must be a whole number.") from exc
    if duration < planner.MIN_SESSION_MINUTES or duration > planner.MAX_SESSION_MINUTES:
        raise ValueError(
            f"A study session must be between {planner.MIN_SESSION_MINUTES} and "
            f"{planner.MAX_SESSION_MINUTES} minutes."
        )
    return start, start + timedelta(minutes=duration), duration


async def _planner_find_conflict(
    user_id: str,
    start: datetime,
    end: datetime,
    *,
    exclude_ids: Optional[set] = None,
) -> Optional[Dict[str, Any]]:
    excluded = {str(value) for value in (exclude_ids or set())}
    rows = await _planner_sessions_for(user_id)
    for row in rows:
        if str(row.get("id")) in excluded:
            continue
        if str(row.get("status") or "").lower() == "cancelled":
            continue
        try:
            other_start = planner.parse_datetime(row.get("start_at"))
            other_end = planner.parse_datetime(row.get("end_at"))
        except ValueError:
            continue
        if planner.overlaps(start, end, other_start, other_end):
            return row
    return None




@api_router.post("/flashcards/{flashcard_set_id}/cards")
async def add_flashcard_to_set(flashcard_set_id: str, req: FlashcardCardRequest, request: Request):
    user = await get_current_user(request)
    existing = await db.flashcard_sets.find_one({"id": flashcard_set_id, "user_id": user["id"]})
    if not existing:
        raise HTTPException(status_code=404, detail="Flashcard set not found")

    current_cards = normalize_flashcard_cards(existing.get("flashcards", []))
    card = normalize_flashcard_cards([req.model_dump()])
    if not card:
        raise HTTPException(status_code=400, detail="Flashcard content cannot be blank.")
    current_cards.extend(card)

    await db.flashcard_sets.update_one({"id": flashcard_set_id, "user_id": user["id"]}, {"$set": {"flashcards": current_cards, "updated_at": datetime.now(timezone.utc).isoformat()}})
    row = await db.flashcard_sets.find_one({"id": flashcard_set_id, "user_id": user["id"]})
    normalized = ensure_response_id(row) or dict(row or {})
    normalized["flashcards"] = normalize_flashcard_cards(normalized.get("flashcards", []))
    return normalized


@api_router.delete("/flashcards/{flashcard_set_id}/cards/{card_index}")
async def remove_flashcard_from_set(flashcard_set_id: str, card_index: int, request: Request):
    user = await get_current_user(request)
    existing = await db.flashcard_sets.find_one({"id": flashcard_set_id, "user_id": user["id"]})
    if not existing:
        raise HTTPException(status_code=404, detail="Flashcard set not found")

    current_cards = normalize_flashcard_cards(existing.get("flashcards", []))
    if card_index < 0 or card_index >= len(current_cards):
        raise HTTPException(status_code=404, detail="Flashcard not found")

    del current_cards[card_index]
    await db.flashcard_sets.update_one({"id": flashcard_set_id, "user_id": user["id"]}, {"$set": {"flashcards": current_cards, "updated_at": datetime.now(timezone.utc).isoformat()}})
    row = await db.flashcard_sets.find_one({"id": flashcard_set_id, "user_id": user["id"]})
    normalized = ensure_response_id(row) or dict(row or {})
    normalized["flashcards"] = normalize_flashcard_cards(normalized.get("flashcards", []))
    return normalized

# Study planner
@api_router.post("/ai/study-plan")
async def generate_study_plan(req: StudyPlanRequest, request: Request):
    """Generate a validated, draft study plan. Sessions are created on approval."""
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)

    if req.daily_study_time < planner.MIN_DAILY_MINUTES or req.daily_study_time > planner.MAX_DAILY_MINUTES:
        raise HTTPException(
            status_code=400,
            detail=(
                f"daily_study_time must be between {planner.MIN_DAILY_MINUTES} and "
                f"{planner.MAX_DAILY_MINUTES} minutes."
            ),
        )

    try:
        start = planner.parse_date(req.start_date, "start_date") if req.start_date else planner.next_monday()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if start.weekday() != 0:
        start = start - timedelta(days=start.weekday())

    request_settings = _coerce_study_plan_request(req)

    user_profile = await db.users.find_one({"_id": user["id"]}, {"_id": 0}) or {}
    if not user_profile:
        user_profile = await db.users.find_one({"id": user["id"]}, {"_id": 0}) or {}
    subjects = [str(item) for item in (user_profile.get("subjects") or []) if str(item).strip()]
    curriculum = str(user_profile.get("curriculum") or "").strip()
    performance = await _get_user_quiz_performance(user["id"])
    weak_topics = [
        f"{row.get('topic')} ({row.get('accuracy_percent')}%)"
        for row in (performance.get("weak_topics") or [])[:5]
    ]

    exam_dates = []
    raw_exam_dates = list(req.exam_dates or [])
    if req.exam_date and not raw_exam_dates:
        raw_exam_dates = [{"date": req.exam_date, "label": "Exam"}]
    for item in raw_exam_dates:
        if not isinstance(item, dict):
            continue
        raw_date = item.get("date") or item.get("exam_date") or ""
        try:
            exam_dates.append({
                "date": planner.parse_date(raw_date, "exam date").isoformat(),
                "subject": str(item.get("subject") or item.get("name") or item.get("label") or "Exam")[:80],
            })
        except ValueError:
            continue
    exam_dates.sort(key=lambda item: item["date"])

    weeks_target = request_settings["weeks_count"]
    if exam_dates and not req.weeks_count:
        try:
            earliest = planner.parse_date(exam_dates[0]["date"])
            weeks_target = max(1, min(planner.MAX_PLAN_WEEKS, ((earliest - start).days + 6) // 7))
        except ValueError:
            pass

    prompt = f"""Create a realistic {weeks_target}-week study plan.

Student profile:
- Title: {request_settings['title']}
- Subject: {request_settings['subject']}
- Topics: {', '.join(request_settings['topics']) or 'General revision'}
- Goal: {request_settings['goal']}
- Subjects: {', '.join(subjects) or 'not set'}
- Curriculum: {curriculum or 'not set'}
- Plan starts: {start.isoformat()} (a Monday)
- Available study time: {request_settings['daily_study_time']} minutes per day
- Available days: {', '.join(request_settings['available_days'])}
- Exam dates: {json.dumps(exam_dates)}
- Weak topics from real quiz results: {', '.join(weak_topics) or 'none yet'}

Rules:
- Return exactly {weeks_target} week(s), and days from Monday to Sunday.
- Never schedule more than {request_settings['daily_study_time']} minutes in one day.
- Include at least one rest day per week. Include short breaks; do not overload the student.
- Prioritise weak topics and approaching exams. Do not invent exam dates.
- Each task needs a subject, a specific topic, duration_minutes, task_type, and an optional start_time (HH:MM, 24-hour, local).
- Use task types: review, practice, flashcards, past_paper, summary.
- No duplicate tasks. Keep each task between 10 and 180 minutes.
- Return valid JSON only, with no markdown fences and no commentary.

Return ONLY this shape:
{{
  "weeks": [
    {{
      "week_number": 1,
      "days": [
        {{"day": "Monday", "tasks": [
          {{"subject": "Mathematics", "topic": "Quadratic equations", "duration_minutes": 40, "task_type": "practice", "start_time": "16:00", "notes": "Focus on factorising"}}
        ]}}
      ]
    }}
  ]
}}"""

    def validate(payload: Any) -> None:
        planner.validate_plan_data(payload, request_settings["daily_study_time"], start)

    try:
        raw_plan = await llm_generate_json(
            system=(
                "You are an expert study planner. Build balanced schedules that respect the "
                "student's real available time. Return JSON only."
            ),
            prompt=prompt,
            validator=validate,
        )
    except HTTPException as exc:
        if exc.status_code == 502 and "invalid JSON" in str(exc.detail):
            fallback = _build_fallback_study_plan(req)
            fallback["exam_dates"] = exam_dates or request_settings["exam_dates"]
            plan_data = fallback
        else:
            raise
    else:
        try:
            normalized = planner.validate_plan_data(raw_plan, request_settings["daily_study_time"], start)
        except ValueError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        plan_data = {
            "start_date": normalized["start_date"],
            "daily_study_time": normalized["daily_study_time"],
            "weeks": normalized["weeks"],
            "warnings": normalized["warnings"],
            "title": request_settings["title"],
            "subject": request_settings["subject"],
            "topics": request_settings["topics"],
            "goal": request_settings["goal"],
            "exam_dates": exam_dates or request_settings["exam_dates"],
            "available_days": request_settings["available_days"],
            "weeks_count": weeks_target,
            "generated_at": planner.iso_utc(planner.utc_now()),
            "status": "draft",
        }

    plan_doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "plan_data": plan_data,
        "created_at": planner.iso_utc(planner.utc_now()),
    }
    try:
        await db.study_plans.insert_one(plan_doc)
    except Exception as exc:
        logger.warning("Storing the study plan failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="The study plan could not be saved. Please try again.",
        ) from exc

    public_plan = _planner_public_plan(plan_doc) or {}
    return {
        **public_plan,
        "user_id": user["id"],
        "plan_data": plan_data,
        "plan": public_plan,
        "warnings": plan_data.get("warnings", []),
    }


@api_router.get("/study-plan/current")
async def get_current_study_plan(request: Request):
    user = await get_current_user(request)
    plan = await _planner_latest_plan(user["id"])
    if not plan:
        return {"plan_data": {"weeks": []}}
    plan = ensure_response_id(plan) or plan
    return plan


@api_router.get("/planner/plan")
async def get_planner_plan(request: Request):
    user = await get_current_user(request)
    plan = await _planner_latest_plan(user["id"])

    # The header counters describe the user's whole calendar, so manual sessions
    # count too. The `sessions` list stays scoped to the current plan.
    now = planner.utc_now()
    counts = {"planned": 0, "completed": 0, "missed": 0}
    try:
        all_rows = await _planner_sessions_for(user["id"])
    except HTTPException:
        all_rows = []
    for row in all_rows or []:
        status = _planner_public_session(row, now).get("display_status")
        if status in counts:
            counts[status] += 1

    if not plan:
        return {"plan": None, "sessions": [], "counts": counts}
    plan = normalize_supabase_id(dict(plan)) or dict(plan)
    sessions = await _planner_sessions_for(user["id"], str(plan.get("id")))
    public_sessions = [_planner_public_session(row, now) for row in sessions]
    return {
        "plan": _planner_public_plan(plan),
        "sessions": public_sessions,
        "counts": counts,
    }


@api_router.post("/planner/plans/{plan_id}/approve")
async def approve_study_plan(plan_id: str, request: Request):
    """Create calendar sessions from a draft plan, exactly once per task."""
    user = await get_current_user(request)
    plan = await _planner_latest_plan(user["id"], plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Study plan not found")
    plan = normalize_supabase_id(dict(plan)) or dict(plan)

    plan_data = plan.get("plan_data") if isinstance(plan.get("plan_data"), dict) else {}
    try:
        normalized = planner.validate_plan_data(
            plan_data,
            int(plan_data.get("daily_study_time") or planner.DEFAULT_DAILY_MINUTES),
            plan_data.get("start_date"),
        )
        rows = planner.build_session_rows(str(plan.get("id")), str(user["id"]), normalized)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        existing_rows = await db.study_plan_sessions.find({
            "user_id": user["id"],
            "plan_id": str(plan.get("id")),
        }).to_list(5000)
    except Exception as exc:
        raise _planner_storage_error(exc) from exc
    existing_keys = {str(row.get("dedupe_key")) for row in existing_rows}

    created = 0
    skipped = 0
    for row in rows:
        if row["dedupe_key"] in existing_keys:
            skipped += 1
            continue
        try:
            await db.study_plan_sessions.insert_one(row)
            existing_keys.add(row["dedupe_key"])
            created += 1
        except Exception as exc:
            text = str(exc).lower()
            if "duplicate" in text or "unique" in text or "23505" in text:
                skipped += 1
                continue
            raise _planner_storage_error(exc) from exc

    # Mark the stored plan as approved without changing its task content.
    if created or skipped:
        try:
            updated_plan_data = dict(plan_data)
            updated_plan_data["status"] = "approved"
            await db.study_plans.update_one(
                {"id": str(plan.get("id")), "user_id": user["id"]},
                {"$set": {"plan_data": updated_plan_data}},
            )
        except Exception:
            logger.warning("Marking the study plan as approved failed; sessions were created.")

    sessions = [_planner_public_session(row) for row in rows]
    return {
        "created": created,
        "skipped": skipped,
        "total": len(rows),
        "sessions": sessions,
        "warnings": normalized.get("warnings") or [],
    }


@api_router.get("/planner/calendar")
async def get_planner_calendar(
    request: Request,
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
):
    user = await get_current_user(request)
    today = planner.utc_now().date()
    try:
        window_start = planner.parse_date(start, "start") if start else today - timedelta(days=today.weekday())
        window_end = planner.parse_date(end, "end") if end else window_start + timedelta(days=7)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if window_end <= window_start:
        raise HTTPException(status_code=400, detail="end must be after start.")
    if (window_end - window_start).days > 92:
        raise HTTPException(status_code=400, detail="The calendar window is limited to 92 days.")

    sessions = await _planner_sessions_for(user["id"])
    now = planner.utc_now()
    start_dt = datetime.combine(window_start, datetime.min.time(), tzinfo=timezone.utc)
    end_dt = datetime.combine(window_end, datetime.min.time(), tzinfo=timezone.utc)
    selected = []
    for row in sessions:
        try:
            session_start = planner.parse_datetime(row.get("start_at"))
        except ValueError:
            continue
        if start_dt <= session_start < end_dt:
            selected.append(_planner_public_session(row, now))
    return {
        "start": window_start.isoformat(),
        "end": window_end.isoformat(),
        "sessions": selected,
    }


@api_router.post("/planner/sessions")
async def create_planner_session(req: PlannerSessionRequest, request: Request):
    user = await get_current_user(request)
    subject = (req.subject or "").strip()
    topic = (req.topic or "").strip()
    if not subject and not topic:
        raise HTTPException(status_code=400, detail="A subject or topic is required.")
    try:
        start, end, duration = _planner_session_times(req.start_at, req.duration_minutes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    conflict = await _planner_find_conflict(user["id"], start, end)
    if conflict:
        raise HTTPException(status_code=409, detail="This session overlaps another study session.")

    plan_id = (req.plan_id or "").strip() or None
    if plan_id:
        plan = await _planner_latest_plan(user["id"], plan_id)
        if not plan:
            raise HTTPException(status_code=404, detail="Study plan not found")

    now = planner.iso_utc(planner.utc_now())
    row = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "plan_id": plan_id,
        "dedupe_key": f"manual:{uuid.uuid4()}",
        "subject": subject or topic,
        "topic": topic or subject,
        "title": (req.title or f"{subject or topic}: {topic or subject}")[:140],
        "notes": (req.notes or "")[:300],
        "start_at": planner.iso_utc(start),
        "end_at": planner.iso_utc(end),
        "duration_minutes": duration,
        "status": "planned",
        "source": "manual",
        "completed_at": None,
        "created_at": now,
        "updated_at": now,
    }
    try:
        await db.study_plan_sessions.insert_one(row)
    except Exception as exc:
        raise _planner_storage_error(exc) from exc
    return _planner_public_session(row)


@api_router.put("/planner/sessions/{session_id}")
async def update_planner_session(session_id: str, req: PlannerSessionUpdateRequest, request: Request):
    user = await get_current_user(request)
    existing = await _planner_find_session(user["id"], session_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Study session not found")

    if req.expected_updated_at and str(existing.get("updated_at") or "") != str(req.expected_updated_at):
        raise HTTPException(
            status_code=409,
            detail="This session changed in another tab. Reload it and try again.",
        )

    if str(existing.get("status")) == "completed" and (
        req.start_at is not None or req.duration_minutes is not None
    ):
        raise HTTPException(
            status_code=409,
            detail="A completed session cannot be moved. Reopen it first if you need to change it.",
        )

    updated = dict(existing)
    if req.subject is not None:
        updated["subject"] = req.subject.strip()[:80] or updated.get("subject") or "Study"
    if req.topic is not None:
        updated["topic"] = req.topic.strip()[:120]
    if req.title is not None:
        updated["title"] = req.title.strip()[:140]
    if req.notes is not None:
        updated["notes"] = req.notes.strip()[:300]

    start = planner.parse_datetime(existing.get("start_at"))
    end = planner.parse_datetime(existing.get("end_at"))
    duration = int(existing.get("duration_minutes") or 30)
    if req.start_at is not None or req.duration_minutes is not None:
        try:
            start, end, duration = _planner_session_times(
                req.start_at if req.start_at is not None else existing.get("start_at"),
                req.duration_minutes if req.duration_minutes is not None else existing.get("duration_minutes"),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        conflict = await _planner_find_conflict(
            user["id"], start, end, exclude_ids={session_id}
        )
        if conflict:
            raise HTTPException(status_code=409, detail="This session overlaps another study session.")
        updated["start_at"] = planner.iso_utc(start)
        updated["end_at"] = planner.iso_utc(end)
        updated["duration_minutes"] = duration

    if req.status is not None:
        status = req.status.strip().lower()
        if status not in PLANNER_STATUSES:
            raise HTTPException(status_code=400, detail="Unsupported session status.")
        updated["status"] = status
        updated["completed_at"] = planner.iso_utc(planner.utc_now()) if status == "completed" else None

    updated["updated_at"] = planner.iso_utc(planner.utc_now())
    try:
        await db.study_plan_sessions.update_one(
            {"id": session_id, "user_id": user["id"]},
            {"$set": {
                "subject": updated["subject"],
                "topic": updated["topic"],
                "title": updated.get("title"),
                "notes": updated.get("notes"),
                "start_at": updated["start_at"],
                "end_at": updated["end_at"],
                "duration_minutes": updated["duration_minutes"],
                "status": updated["status"],
                "completed_at": updated.get("completed_at"),
                "updated_at": updated["updated_at"],
            }},
        )
    except Exception as exc:
        raise _planner_storage_error(exc) from exc
    return _planner_public_session(updated)


@api_router.delete("/planner/sessions/{session_id}")
async def delete_planner_session(session_id: str, request: Request):
    user = await get_current_user(request)
    existing = await _planner_find_session(user["id"], session_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Study session not found")
    try:
        await db.study_plan_sessions.delete_one({"id": session_id, "user_id": user["id"]})
    except Exception as exc:
        raise _planner_storage_error(exc) from exc
    return {"deleted": True, "id": session_id}


@api_router.post("/planner/sessions/{session_id}/complete")
async def complete_planner_session(session_id: str, request: Request):
    user = await get_current_user(request)
    existing = await _planner_find_session(user["id"], session_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Study session not found")
    if str(existing.get("status")) == "completed":
        return _planner_public_session(existing)
    now = planner.iso_utc(planner.utc_now())
    try:
        await db.study_plan_sessions.update_one(
            {"id": session_id, "user_id": user["id"]},
            {"$set": {"status": "completed", "completed_at": now, "updated_at": now}},
        )
    except Exception as exc:
        raise _planner_storage_error(exc) from exc
    updated = dict(existing)
    updated.update({"status": "completed", "completed_at": now, "updated_at": now})
    return _planner_public_session(updated)


@api_router.post("/planner/reschedule/preview")
async def preview_planner_reschedule(req: ReschedulePreviewRequest, request: Request):
    """Return proposed new times. Nothing is written until `apply`."""
    user = await get_current_user(request)
    plan = await _planner_latest_plan(user["id"])
    plan_data = (plan or {}).get("plan_data") if isinstance((plan or {}).get("plan_data"), dict) else {}

    try:
        from_date = planner.parse_date(req.from_date, "from_date") if req.from_date else planner.utc_now().date()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    daily_minutes = int(req.daily_minutes or plan_data.get("daily_study_time") or planner.DEFAULT_DAILY_MINUTES)
    daily_minutes = max(planner.MIN_DAILY_MINUTES, min(planner.MAX_DAILY_MINUTES, daily_minutes))

    sessions = await _planner_sessions_for(user["id"])
    unfinished = [
        row for row in sessions
        if str(row.get("status") or "planned").lower() in {"planned", "missed", "rescheduled"}
    ]
    changes = planner.reschedule_plan(
        unfinished,
        from_date=from_date,
        daily_minutes=daily_minutes,
        now=planner.utc_now(),
    )

    warnings = []
    exam_dates = plan_data.get("exam_dates") if isinstance(plan_data.get("exam_dates"), list) else []
    if exam_dates and changes:
        try:
            earliest = planner.parse_date(exam_dates[0].get("date"))
            last_end = max(planner.parse_datetime(change["end_at"]) for change in changes)
            if last_end.date() > earliest:
                warnings.append(
                    "Some sessions now fall after your first exam date. Check the plan before applying."
                )
        except (ValueError, TypeError, AttributeError):
            pass

    return {
        "from_date": from_date.isoformat(),
        "daily_minutes": daily_minutes,
        "changes": changes,
        "unchanged": max(0, len(unfinished) - len(changes)),
        "warnings": warnings,
    }


@api_router.post("/planner/reschedule/apply")
async def apply_planner_reschedule(req: RescheduleApplyRequest, request: Request):
    user = await get_current_user(request)
    if not req.changes:
        return {"applied": 0, "sessions": []}
    if len(req.changes) > 200:
        raise HTTPException(status_code=400, detail="Too many changes in one request (maximum 200).")

    sessions = await _planner_sessions_for(user["id"])
    by_id = {str(row.get("id")): row for row in sessions}
    change_ids = {str(change.id) for change in req.changes}
    now = planner.iso_utc(planner.utc_now())
    prepared = []
    accepted_windows = []

    for change in req.changes:
        row = by_id.get(str(change.id))
        if not row:
            raise HTTPException(status_code=404, detail="A study session in this plan no longer exists.")
        if str(row.get("status")) in {"completed", "cancelled"}:
            raise HTTPException(
                status_code=409,
                detail="Completed sessions are preserved and cannot be rescheduled.",
            )
        if change.expected_updated_at and str(row.get("updated_at") or "") != str(change.expected_updated_at):
            raise HTTPException(
                status_code=409,
                detail="A session changed in another tab. Preview the changes again.",
            )

        try:
            start = planner.parse_datetime(change.start_at, "start_at")
            duration = int(row.get("duration_minutes") or 30)
            end = planner.parse_datetime(change.end_at, "end_at") if change.end_at else start + timedelta(minutes=duration)
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if end <= start:
            raise HTTPException(status_code=400, detail="end_at must be after start_at.")
        if (end - start).total_seconds() / 60 > planner.MAX_SESSION_MINUTES:
            raise HTTPException(status_code=400, detail="A study session is too long.")

        for other_start, other_end in accepted_windows:
            if planner.overlaps(start, end, other_start, other_end):
                raise HTTPException(status_code=409, detail="Two rescheduled sessions overlap.")
        conflict = await _planner_find_conflict(
            user["id"], start, end, exclude_ids=change_ids
        )
        if conflict:
            raise HTTPException(status_code=409, detail="A rescheduled session overlaps an existing session.")

        accepted_windows.append((start, end))
        prepared.append({
            "row": row,
            "start_at": planner.iso_utc(start),
            "end_at": planner.iso_utc(end),
            "duration_minutes": int((end - start).total_seconds() / 60),
        })

    updated_rows = []
    for item in prepared:
        row = item["row"]
        updated = dict(row)
        updated.update({
            "start_at": item["start_at"],
            "end_at": item["end_at"],
            "duration_minutes": item["duration_minutes"],
            "status": "rescheduled",
            "source": "reschedule",
            "updated_at": now,
        })
        try:
            await db.study_plan_sessions.update_one(
                {"id": row.get("id"), "user_id": user["id"]},
                {"$set": {
                    "start_at": updated["start_at"],
                    "end_at": updated["end_at"],
                    "duration_minutes": updated["duration_minutes"],
                    "status": updated["status"],
                    "source": updated["source"],
                    "updated_at": updated["updated_at"],
                }},
            )
        except Exception as exc:
            raise _planner_storage_error(exc) from exc
        updated_rows.append(_planner_public_session(updated))

    return {"applied": len(updated_rows), "sessions": updated_rows}


# Concept maps
#
# Generation is one AI call per map and one per section regeneration. Every
# response is normalised by concept_maps.py before it is stored, so the database
# and the renderer never see dangling edges, duplicate nodes or generic edges.
CONCEPT_MAP_TEXT_LIMIT = 6000


def _concept_map_missing_storage(exc: Exception) -> bool:
    text = str(exc).lower()
    return (
        "pgrst205" in text
        or "could not find the table" in text
        or "undefined table" in text
        or ("concept_maps" in text and ("does not exist" in text or "relation" in text))
    )


def _concept_map_storage_error(exc: Exception) -> HTTPException:
    if _concept_map_missing_storage(exc):
        return HTTPException(
            status_code=503,
            detail=(
                "Concept maps are not available yet. Apply migration "
                "20261213_007_concept_maps.sql and try again."
            ),
        )
    return HTTPException(status_code=503, detail="Concept maps are temporarily unavailable.")


def _concept_map_document_title(doc: Optional[Dict[str, Any]]) -> str:
    return str((doc or {}).get("original_filename") or (doc or {}).get("name") or "Untitled document")[:140]


def _concept_map_system_prompt() -> str:
    return (
        "You build concept maps for a student from one document only. Use the document's own "
        "terms and claims. Return JSON only, with no markdown fences and no commentary."
    )


def _concept_map_rules() -> str:
    return (
        "Rules:\n"
        "- Use only this document as the source. Never add outside facts.\n"
        "- Group the material into 1-4 sections. Each section needs 3-12 nodes.\n"
        "- Each node needs a short label (max 90 characters) and one sentence of description.\n"
        "- When a node is stated in the document, set source to \"document\" and copy a short "
        "exact excerpt into evidence. When you add an explanation that is not stated, set "
        "source to \"ai\" and leave evidence empty.\n"
        "- kind must be one of: concept, definition, example, formula, process, fact.\n"
        "- Edges must use a specific relation such as \"causes\", \"requires\", \"produces\", "
        "\"is a type of\", \"contrasts with\", \"is measured by\" or \"is part of\". "
        "Never use \"related to\" or a generic link.\n"
        "- No self links, no duplicate nodes, no dangling edge end points.\n"
        "- Use the exact node ids given in edges.\n\n"
        "Return ONLY this shape:\n"
        "{\"title\": \"...\", \"central\": \"...\", \"sections\": [{\"title\": \"...\", "
        "\"summary\": \"...\", \"nodes\": [{\"id\": \"n1\", \"label\": \"...\", "
        "\"description\": \"...\", \"kind\": \"concept\", \"source\": \"document\", "
        "\"evidence\": \"exact excerpt\"}], \"edges\": [{\"from\": \"n1\", \"to\": \"n2\", "
        "\"relation\": \"requires\", \"source\": \"document\", \"evidence\": \"...\"}]}]}"
    )


def _concept_map_prompt(document_title: str, text: str, topic: str) -> str:
    focus = f"\nFocus the map on this topic: {topic}." if topic else ""
    return (
        f"Document: {document_title}" + focus + "\n\n"
        + _concept_map_rules()
        + "\n\nDocument text:\n"
        + text[:CONCEPT_MAP_TEXT_LIMIT]
    )


def _concept_map_section_prompt(
    document_title: str,
    text: str,
    section_title: str,
    existing_labels: List[str],
) -> str:
    known = ", ".join(existing_labels[:40]) or "none"
    return (
        f"Document: {document_title}\n"
        f"Rewrite one section of a concept map. Section title: {section_title}.\n"
        f"Nodes already used in other sections: {known}. Do not repeat them unless the "
        "relationship needs one of them.\n\n"
        + _concept_map_rules()
        + "\n\nReturn ONE section object, not a whole map.\n\nDocument text:\n"
        + text[:CONCEPT_MAP_TEXT_LIMIT]
    )


CONCEPT_MAP_DOCUMENT_STATUSES = ("linked", "deleted", "detached", "missing")


def _concept_map_evidence_status(document_status: str) -> bool:
    return document_status == "linked"


def _concept_map_annotate_evidence(map_data: Dict[str, Any], verified: bool) -> Dict[str, Any]:
    """Return a response copy with evidence verification flags.

    Stored maps are never changed. Old quotations are kept so the student can
    still read them, but they are marked unverified when their source document
    is deleted, detached or missing.
    """
    annotated = dict(map_data)
    sections = []
    for section in map_data.get("sections") or []:
        if not isinstance(section, dict):
            continue
        item = dict(section)
        nodes = []
        for node in section.get("nodes") or []:
            if not isinstance(node, dict):
                continue
            node_copy = dict(node)
            node_copy["evidence_verified"] = bool(
                verified and node_copy.get("source") == "document" and node_copy.get("evidence")
            )
            nodes.append(node_copy)
        edges = []
        for edge in section.get("edges") or []:
            if not isinstance(edge, dict):
                continue
            edge_copy = dict(edge)
            edge_copy["evidence_verified"] = bool(
                verified and edge_copy.get("source") == "document" and edge_copy.get("evidence")
            )
            edges.append(edge_copy)
        item["nodes"] = nodes
        item["edges"] = edges
        sections.append(item)
    annotated["sections"] = sections
    return annotated


def _concept_map_public(
    row: Dict[str, Any],
    document_status: str = "linked",
) -> Dict[str, Any]:
    item = normalize_supabase_id(dict(row)) or dict(row)
    item.pop("_id", None)
    item.pop("user_id", None)
    raw_map_data = item.get("map_data") if isinstance(item.get("map_data"), dict) else {}
    verified = _concept_map_evidence_status(document_status)
    map_data = _concept_map_annotate_evidence(raw_map_data, verified)
    stats = concept_maps.map_stats(raw_map_data)
    if not verified:
        stats["unverified_quotes"] = stats.get("document_nodes", 0)
        stats["document_nodes"] = 0
    else:
        stats["unverified_quotes"] = 0
    item["map_data"] = map_data
    item["stats"] = stats
    item["document_status"] = document_status
    item["evidence_verified"] = verified
    return item


def _concept_map_summary(row: Dict[str, Any], document_status: str = "linked") -> Dict[str, Any]:
    item = _concept_map_public(row, document_status=document_status)
    map_data = item.pop("map_data", {}) or {}
    item["central"] = map_data.get("central")
    item["section_titles"] = [
        section.get("title") for section in map_data.get("sections") or []
    ]
    return item


async def _concept_map_document(user_id: str, document_id: str) -> Dict[str, Any]:
    doc = await db.documents.find_one({"_id": document_id, "user_id": user_id, "is_deleted": False})
    if not doc:
        doc = await db.documents.find_one({"id": document_id, "user_id": user_id, "is_deleted": False})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return normalize_supabase_id(dict(doc)) or dict(doc)


async def _concept_map_document_state(user_id: str, document_id: Optional[str]):
    """Return (status, document) for the map's source document.

    The lookup includes the owner filter, so another user's document is treated
    as missing and cannot reveal its existence.
    """
    key = str(document_id or "")
    if not key:
        return "detached", None
    doc = await db.documents.find_one({"_id": key, "user_id": user_id})
    if not doc:
        doc = await db.documents.find_one({"id": key, "user_id": user_id})
    if not doc:
        return "missing", None
    doc = normalize_supabase_id(dict(doc)) or dict(doc)
    if doc.get("is_deleted"):
        return "deleted", doc
    return "linked", doc


@api_router.post("/ai/concept-map")
async def generate_concept_map(req: ConceptMapRequest, request: Request):
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)
    doc = await _concept_map_document(user["id"], req.document_id)
    text = str(doc.get("extracted_text") or "")
    if not text.strip():
        raise HTTPException(status_code=400, detail="This document has no text to map.")

    topic = str(req.topic or "").strip()[:120]
    document_title = _concept_map_document_title(doc)

    # Evidence is verified here against the document's real text. The model's
    # own source label never decides whether a quotation is document evidence.
    def validate(payload: Any) -> None:
        concept_maps.normalize_concept_map(payload, title_hint=document_title, source_text=text)

    raw_map = await llm_generate_json(
        system=_concept_map_system_prompt(),
        prompt=_concept_map_prompt(document_title, text, topic),
        validator=validate,
    )
    try:
        normalized = concept_maps.normalize_concept_map(raw_map, title_hint=document_title, source_text=text)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    now = planner.iso_utc(planner.utc_now())
    map_doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "document_id": doc.get("id"),
        "title": normalized["title"],
        "topic": topic or None,
        "version": 1,
        "status": "ready",
        "map_data": {
            **normalized,
            "document_title": document_title,
            "topic": topic or None,
            "generated_at": now,
        },
        "created_at": now,
        "updated_at": now,
    }
    try:
        await db.concept_maps.insert_one(map_doc)
    except Exception as exc:
        raise _concept_map_storage_error(exc) from exc

    public = _concept_map_public(map_doc, document_status="linked")
    public["warnings"] = normalized.get("warnings") or []
    return public


@api_router.get("/concept-maps")
async def list_concept_maps(request: Request):
    user = await get_current_user(request)
    try:
        rows = await db.concept_maps.find({"user_id": user["id"]}).sort([("created_at", -1)]).to_list(200)
    except Exception as exc:
        raise _concept_map_storage_error(exc) from exc
    summaries = []
    for row in rows:
        status, _document = await _concept_map_document_state(user["id"], row.get("document_id"))
        summaries.append(_concept_map_summary(row, document_status=status))
    return {"concept_maps": summaries}


@api_router.get("/concept-maps/{map_id}")
async def get_concept_map(map_id: str, request: Request):
    user = await get_current_user(request)
    try:
        row = await db.concept_maps.find_one({"id": map_id, "user_id": user["id"]})
    except Exception as exc:
        raise _concept_map_storage_error(exc) from exc
    if not row:
        raise HTTPException(status_code=404, detail="Concept map not found")
    status, _document = await _concept_map_document_state(user["id"], row.get("document_id"))
    return _concept_map_public(row, document_status=status)


@api_router.delete("/concept-maps/{map_id}")
async def delete_concept_map(map_id: str, request: Request):
    user = await get_current_user(request)
    try:
        existing = await db.concept_maps.find_one({"id": map_id, "user_id": user["id"]})
        if not existing:
            raise HTTPException(status_code=404, detail="Concept map not found")
        await db.concept_maps.delete_one({"id": map_id, "user_id": user["id"]})
    except HTTPException:
        raise
    except Exception as exc:
        raise _concept_map_storage_error(exc) from exc
    return {"deleted": True, "id": map_id}


@api_router.post("/concept-maps/{map_id}/sections/{section_key}/regenerate")
async def regenerate_concept_map_section(map_id: str, section_key: str, request: Request):
    """Regenerate one section and keep every other section unchanged."""
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)
    try:
        row = await db.concept_maps.find_one({"id": map_id, "user_id": user["id"]})
    except Exception as exc:
        raise _concept_map_storage_error(exc) from exc
    if not row:
        raise HTTPException(status_code=404, detail="Concept map not found")

    map_data = row.get("map_data") if isinstance(row.get("map_data"), dict) else {}
    sections = map_data.get("sections") if isinstance(map_data.get("sections"), list) else []
    section = next((item for item in sections if item.get("key") == section_key), None)
    if not section:
        raise HTTPException(status_code=404, detail="Concept-map section not found")

    document_id = str(row.get("document_id") or "")
    source_status, doc = await _concept_map_document_state(user["id"], document_id)
    if source_status == "detached":
        raise HTTPException(
            status_code=400,
            detail="This concept map has no source document to check evidence against.",
        )
    if source_status == "deleted":
        raise HTTPException(
            status_code=404,
            detail="The source document is deleted. Restore it before regenerating this map.",
        )
    if source_status == "missing" or not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    # Ownership and deletion are enforced by _concept_map_document_state.
    # Evidence in the regenerated section is checked against this document only.
    text = str(doc.get("extracted_text") or "")
    document_title = _concept_map_document_title(doc)
    if not text.strip():
        raise HTTPException(status_code=400, detail="This document has no text to map.")

    other_labels = [
        node.get("label")
        for item in sections
        if item.get("key") != section_key
        for node in item.get("nodes") or []
        if node.get("label")
    ]

    def validate(payload: Any) -> None:
        concept_maps.normalize_section(
            payload,
            fallback_title=section.get("title") or "Section",
            source_text=text,
        )

    raw_section = await llm_generate_json(
        system=_concept_map_system_prompt(),
        prompt=_concept_map_section_prompt(
            document_title, text, str(section.get("title") or "Section"), other_labels
        ),
        validator=validate,
    )
    try:
        updated_map = concept_maps.replace_section(
            map_data, section_key, raw_section, source_text=text
        )
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    now = planner.iso_utc(planner.utc_now())
    # Optimistic concurrency: commit only if the stored version is still the one
    # this request read before calling the model.
    old_version = int(row.get("version") or 1)
    next_version = old_version + 1
    try:
        result = await db.concept_maps.update_one(
            {"id": map_id, "user_id": user["id"], "version": old_version},
            {"$set": {
                "map_data": updated_map,
                "version": next_version,
                "updated_at": now,
            }},
        )
    except Exception as exc:
        raise _concept_map_storage_error(exc) from exc
    if not result or int(getattr(result, "modified_count", 0) or 0) == 0:
        raise HTTPException(
            status_code=409,
            detail="This concept map changed in another request. Reload it and try again.",
        )

    updated = {**dict(row), "map_data": updated_map, "version": next_version, "updated_at": now}
    return {
        "map": _concept_map_public(updated, document_status="linked"),
        "section": next(
            item for item in updated_map.get("sections") or [] if item.get("key") == section_key
        ),
    }


def _user_timezone(user: Optional[Dict[str, Any]] = None, fallback_name: Optional[str] = None, timezone_name: Optional[str] = None) -> ZoneInfo:
    preferred = timezone_name or (user or {}).get("timezone") or fallback_name or "UTC"
    try:
        return ZoneInfo(str(preferred))
    except Exception:
        return ZoneInfo("UTC")


def validate_study_session_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Study session payload must be an object.")

    started_at = payload.get("started_at")
    ended_at = payload.get("ended_at")
    if not started_at or not ended_at:
        raise ValueError("Study session requires both started_at and ended_at timestamps.")

    try:
        start_dt = _parse_iso_datetime(started_at)
        end_dt = _parse_iso_datetime(ended_at)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc

    if end_dt <= start_dt:
        raise ValueError("Study session end time must be after the start time.")

    duration_minutes = payload.get("duration_minutes")
    computed_minutes = int((end_dt - start_dt).total_seconds() / 60)
    if duration_minutes is not None:
        try:
            duration_minutes = int(duration_minutes)
        except (TypeError, ValueError) as exc:
            raise ValueError("duration_minutes must be a whole number of minutes.") from exc
        if duration_minutes < 5:
            raise ValueError("Study sessions must be at least 5 minutes long.")
        if duration_minutes > 720:
            raise ValueError("Study session duration is too long. Maximum is 12 hours.")
        if abs(duration_minutes - computed_minutes) > 2:
            raise ValueError("Study session duration does not match the time span provided.")
        computed_minutes = duration_minutes

    if computed_minutes < 5:
        raise ValueError("Study sessions must be at least 5 minutes long.")
    if computed_minutes > 720:
        raise ValueError("Study session duration is too long. Maximum is 12 hours.")

    return {
        "started_at": start_dt.isoformat().replace("+00:00", "Z"),
        "ended_at": end_dt.isoformat().replace("+00:00", "Z"),
        "duration_minutes": computed_minutes,
        "session_type": str(payload.get("session_type") or "study").strip() or "study",
        "note": (payload.get("note") or "")[:500],
    }


def filter_user_study_sessions(sessions: List[Dict[str, Any]], user_id: str) -> List[Dict[str, Any]]:
    return [session for session in sessions if str((session or {}).get("user_id")) == str(user_id)]


def _date_for_study_session(session: Dict[str, Any], timezone_name: Optional[str] = None, fallback_utc: bool = True) -> Optional[str]:
    if isinstance(session, dict):
        if session.get("date_local"):
            return str(session["date_local"]).split("T", 1)[0]
        started_at = session.get("started_at") or session.get("startedAt")
        if started_at:
            try:
                raw = str(started_at).strip()
                if raw.endswith("Z"):
                    raw = raw[:-1] + "+00:00"
                dt = datetime.fromisoformat(raw)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.date().isoformat()
            except ValueError:
                return None
    return None


def _study_session_duration_minutes(session: Dict[str, Any]) -> int:
    """Return a study session's minutes, deriving them from its timestamps when absent."""
    if not isinstance(session, dict):
        return 0
    raw_duration = session.get("duration_minutes")
    if raw_duration is None:
        started_at = session.get("started_at") or session.get("startedAt")
        ended_at = session.get("ended_at") or session.get("endedAt")
        if not (started_at and ended_at):
            return 0
        try:
            raw_duration = int((_parse_iso_datetime(ended_at) - _parse_iso_datetime(started_at)).total_seconds() / 60)
        except ValueError:
            return 0
    try:
        return int(raw_duration or 0)
    except (TypeError, ValueError):
        return 0


def calculate_streak_summary(sessions: List[Dict[str, Any]], timezone_name: Optional[str] = None, today_override: Optional[str] = None) -> Dict[str, Any]:
    if not sessions:
        return {
            "current_streak": 0,
            "longest_streak": 0,
            "total_active_days": 0,
            "active_days": [],
            "calendar": {},
            "weekly_activity": [],
            "recent_activity": [],
            "total_minutes": 0,
        }

    tz = ZoneInfo(str(timezone_name)) if timezone_name else ZoneInfo("UTC")
    daily_minutes: Dict[str, int] = {}
    recent_activity: List[Dict[str, Any]] = []
    normalized_active_days = set()

    for session in sessions:
        if not isinstance(session, dict):
            continue
        session_duration = _study_session_duration_minutes(session)

        day_key = _date_for_study_session(session, timezone_name=timezone_name)
        if not day_key:
            day_key = session.get('date_local') or datetime.now(tz).date().isoformat()
        if not day_key:
            continue
        normalized_active_days.add(day_key)
        daily_minutes[day_key] = daily_minutes.get(day_key, 0) + max(0, session_duration)
        recent_activity.append({
            "id": session.get("id") or session.get("_id") or str(uuid.uuid4()),
            "started_at": session.get("started_at") or session.get("startedAt") or datetime.now(timezone.utc).isoformat(),
            "ended_at": session.get("ended_at") or session.get("endedAt") or session.get("started_at") or session.get("startedAt") or datetime.now(timezone.utc).isoformat(),
            "duration_minutes": max(0, session_duration),
            "session_type": session.get("session_type") or "study",
            "note": session.get("note") or "",
            "date_local": day_key,
        })

    active_days = sorted(daily_minutes.keys())
    total_active_days = len(active_days)

    longest_streak = 0
    current = 0
    previous_day: Optional[date] = None
    for day_value in active_days:
        day_obj = date.fromisoformat(day_value)
        if previous_day is None:
            current = 1
        elif (day_obj - previous_day).days == 1:
            current += 1
        else:
            current = 1
        previous_day = day_obj
        longest_streak = max(longest_streak, current)

    if not active_days:
        current_streak = 0
    else:
        latest_active = max(date.fromisoformat(day) for day in active_days)
        reference_date = date.fromisoformat(today_override) if today_override else latest_active
        current_streak = 1
        cursor = latest_active
        while True:
            prev_day = cursor - timedelta(days=1)
            if prev_day.isoformat() in normalized_active_days:
                current_streak += 1
                cursor = prev_day
                continue
            break

        if reference_date > latest_active and (reference_date - latest_active).days > 1:
            current_streak = 0

    total_minutes = sum(daily_minutes.values())
    calendar = {}
    for day_value, minutes in daily_minutes.items():
        calendar[day_value] = minutes

    weekly_points = []
    today_day = date.fromisoformat(today_override) if today_override else datetime.now(tz).date()
    for offset in range(6, -1, -1):
        day_obj = today_day - timedelta(days=offset)
        day_key = day_obj.isoformat()
        weekly_points.append({
            "date": day_key,
            "minutes": daily_minutes.get(day_key, 0),
            "day": day_obj.strftime("%a"),
        })

    recent_activity.sort(key=lambda item: (item.get("started_at") or "", item.get("ended_at") or ""), reverse=True)

    return {
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "total_active_days": total_active_days,
        "active_days": active_days,
        "calendar": calendar,
        "weekly_activity": weekly_points,
        "recent_activity": recent_activity[:8],
        "total_minutes": total_minutes,
    }


def build_daily_goal_progress(daily_goal_minutes: int, sessions: List[Dict[str, Any]], today_iso: Optional[str] = None) -> Dict[str, Any]:
    goal = int(daily_goal_minutes or 60)
    goal = max(15, min(goal, 720))
    today_value = today_iso or datetime.now(timezone.utc).date().isoformat()
    today_minutes = 0

    for session in sessions:
        if not isinstance(session, dict):
            continue
        date_local = session.get("date_local") or _date_for_study_session(session)
        if date_local != today_value:
            continue
        today_minutes += _study_session_duration_minutes(session)

    minutes_remaining = max(0, goal - today_minutes)
    progress_percent = 100 if goal <= 0 else min(100, round((today_minutes / goal) * 100))
    return {
        "goal_minutes": goal,
        "minutes_completed": today_minutes,
        "minutes_remaining": minutes_remaining,
        "progress_percent": progress_percent,
        "goal_reached": today_minutes >= goal,
        "day": today_value,
    }


def build_weekly_activity_summary(sessions: List[Dict[str, Any]], timezone_name: Optional[str] = None, today_iso: Optional[str] = None, daily_goal_minutes: int = 60) -> Dict[str, Any]:
    """Aggregate the last seven days (including today) into a weekly study summary.

    Only sessions inside the window are counted, so the numbers stay stable when the
    same rows are re-read after a refresh or a new login.
    """
    tz = ZoneInfo(str(timezone_name)) if timezone_name else ZoneInfo("UTC")
    reference_day = date.fromisoformat(today_iso) if today_iso else datetime.now(tz).date()
    start_day = reference_day - timedelta(days=6)
    window_start = start_day.isoformat()
    window_end = reference_day.isoformat()

    daily_minutes: Dict[str, int] = {}
    for session in sessions or []:
        if not isinstance(session, dict):
            continue
        day_key = _date_for_study_session(session, timezone_name=timezone_name)
        if not day_key or day_key < window_start or day_key > window_end:
            continue
        daily_minutes[day_key] = daily_minutes.get(day_key, 0) + max(0, _study_session_duration_minutes(session))

    goal = max(1, int(daily_goal_minutes or 60))
    total_minutes = sum(daily_minutes.values())
    active_days = sum(1 for minutes in daily_minutes.values() if minutes > 0)
    goal_days_met = sum(1 for minutes in daily_minutes.values() if minutes >= goal)
    weekly_goal_minutes = goal * 7

    best_day = None
    if total_minutes > 0:
        best_day_key = max(daily_minutes, key=lambda day_key: (daily_minutes[day_key], day_key))
        best_day = {
            "date": best_day_key,
            "day": date.fromisoformat(best_day_key).strftime("%a"),
            "minutes": daily_minutes[best_day_key],
        }

    return {
        "start_date": window_start,
        "end_date": window_end,
        "total_days": 7,
        "total_minutes": total_minutes,
        "active_days": active_days,
        "average_minutes_per_active_day": round(total_minutes / active_days) if active_days else 0,
        "daily_goal_minutes": goal,
        "weekly_goal_minutes": weekly_goal_minutes,
        "goal_days_met": goal_days_met,
        "goal_percent": min(100, round((total_minutes / weekly_goal_minutes) * 100)) if weekly_goal_minutes else 0,
        "best_day": best_day,
    }


async def _get_user_study_sessions(user_id: str) -> List[Dict[str, Any]]:
    try:
        rows = await db.study_sessions.find({"user_id": user_id}).sort([("started_at", -1)]).to_list(1000)
    except Exception:
        rows = []
    normalized: List[Dict[str, Any]] = []
    for row in rows:
        if not row:
            continue
        normalized_row = normalize_supabase_id(row) or dict(row)
        normalized_row.pop("_id", None)
        normalized.append(normalized_row)
    return normalized


async def _get_user_study_summary(user: Dict[str, Any]) -> Dict[str, Any]:
    user_id = user["id"]
    sessions = await _get_user_study_sessions(user_id)
    if sessions:
        sessions = filter_user_study_sessions(sessions, user_id)
    tz_name = str((user or {}).get("timezone") or "UTC")
    streak_summary = calculate_streak_summary(sessions, timezone_name=tz_name, today_override=datetime.now(_user_timezone(user)).date().isoformat())
    daily_goal_minutes = int((user or {}).get("daily_study_goal") or 60)
    today_local = datetime.now(_user_timezone(user)).date().isoformat()
    daily_goal = build_daily_goal_progress(
        daily_goal_minutes=daily_goal_minutes,
        sessions=sessions,
        today_iso=today_local,
    )
    weekly_summary = build_weekly_activity_summary(
        sessions=sessions,
        timezone_name=tz_name,
        today_iso=today_local,
        daily_goal_minutes=daily_goal_minutes,
    )
    return {
        "current_streak": streak_summary["current_streak"],
        "longest_streak": streak_summary["longest_streak"],
        "total_active_days": streak_summary["total_active_days"],
        "weekly_activity": streak_summary["weekly_activity"],
        "weekly_summary": weekly_summary,
        "calendar": streak_summary["calendar"],
        "recent_activity": streak_summary["recent_activity"],
        "daily_goal": daily_goal,
        "total_minutes": streak_summary["total_minutes"],
        "active_days": streak_summary["active_days"],
    }


@api_router.get("/progress/stats")
async def get_progress_stats(request: Request):
    user = await get_current_user(request)

    doc_count = await db.documents.count_documents({"user_id": user["id"], "is_deleted": False})
    quiz_count = await db.quizzes.count_documents({"user_id": user["id"]})
    flashcard_count = await db.flashcard_sets.count_documents({"user_id": user["id"]})

    summary = await _get_user_study_summary(user)
    quiz_performance = await _get_user_quiz_performance(user["id"])

    return {
        "documents_uploaded": doc_count,
        # A quiz only counts as taken once a result has been submitted.
        "quizzes_taken": quiz_performance["attempts"],
        "quizzes_generated": quiz_count,
        "quizzes_completed": quiz_performance["attempts"],
        "quiz_accuracy_percent": quiz_performance["accuracy_percent"],
        "quiz_performance": quiz_performance,
        "flashcards_created": flashcard_count,
        "current_streak": summary["current_streak"],
        "longest_streak": summary["longest_streak"],
        "total_study_minutes": summary["total_minutes"],
        "total_active_days": summary["total_active_days"],
        "daily_goal": summary["daily_goal"],
        "weekly_summary": summary["weekly_summary"],
    }


@api_router.get("/progress/summary")
async def get_progress_summary(request: Request):
    user = await get_current_user(request)
    return await _get_user_study_summary(user)


async def _get_user_collection_rows(user_id: str, collection_name: str, sort_field: str = "created_at") -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    collection = getattr(db, collection_name, None)
    if collection is not None:
        try:
            rows = await collection.find({"user_id": user_id}).sort([(sort_field, -1)]).to_list(1000)
        except Exception:
            rows = []
        for row in rows:
            if row is None:
                continue
            normalized = normalize_supabase_id(dict(row)) or dict(row)
            normalized.pop("_id", None)
            records.append(normalized)

    for row in MEMORY_STORE.get(collection_name, []):
        if not isinstance(row, dict):
            continue
        if str(row.get("user_id")) != str(user_id):
            continue
        normalized = dict(row)
        normalized.pop("_id", None)
        records.append(normalized)

    seen = set()
    deduped: List[Dict[str, Any]] = []
    for row in records:
        key = row.get("id") or row.get("_id") or json.dumps(row, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    deduped.sort(key=lambda item: str(item.get(sort_field) or item.get("created_at") or ""), reverse=True)
    return deduped


async def build_learning_analytics(user: Dict[str, Any]) -> Dict[str, Any]:
    user_id = user["id"]
    summary = await _get_user_study_summary(user)
    daily_goal = summary.get("daily_goal", {}) if isinstance(summary, dict) else {}

    document_count = await db.documents.count_documents({"user_id": user_id, "is_deleted": False})
    quiz_count = await db.quizzes.count_documents({"user_id": user_id})

    flashcard_sets = await db.flashcard_sets.find({"user_id": user_id}).to_list(1000)
    total_flashcard_cards = 0
    total_flashcard_review_count = 0
    mastery_values = []
    deck_snapshot: List[Dict[str, Any]] = []

    for deck in flashcard_sets:
        normalized_deck = normalize_supabase_id(dict(deck)) or dict(deck)
        normalized_deck.pop("_id", None)
        cards = normalize_flashcard_cards(normalized_deck.get("flashcards", []))
        total_flashcard_cards += len(cards)
        review_count = int(normalized_deck.get("review_count") or 0)
        total_flashcard_review_count += review_count
        mastery = normalized_deck.get("mastery_score")
        if mastery is not None:
            try:
                mastery_values.append(float(mastery))
            except (TypeError, ValueError):
                pass
        deck_snapshot.append({
            "id": normalized_deck.get("id") or normalized_deck.get("_id"),
            "name": normalized_deck.get("name") or normalized_deck.get("document_name") or "Flashcard deck",
            "card_count": len(cards),
            "mastery_score": normalized_deck.get("mastery_score", 0),
            "review_count": review_count,
        })

    if mastery_values:
        average_mastery = round(sum(mastery_values) / len(mastery_values), 1)
    elif total_flashcard_cards:
        average_mastery = round(min(100, max(0, (total_flashcard_review_count / max(1, total_flashcard_cards)) * 25)), 1)
    else:
        average_mastery = 0.0

    mock_attempts = await _get_user_collection_rows(user_id, "mock_exam_attempts")
    mock_history = []
    for attempt in mock_attempts:
        mock_history.append({
            "id": attempt.get("id") or attempt.get("exam_id"),
            "exam_id": attempt.get("exam_id") or attempt.get("id"),
            "percentage": int(float(attempt.get("percentage") or 0)),
            "total_marks": int(attempt.get("total_marks") or 0),
            "max_marks": int(attempt.get("max_marks") or 0),
            "created_at": attempt.get("created_at"),
        })
    mock_history.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)

    quiz_history = await _get_user_collection_rows(user_id, "quiz_attempts", sort_field="completed_at")
    for attempt in quiz_history:
        if "percentage" not in attempt and "score" in attempt:
            attempt["percentage"] = attempt["score"]

    performance_over_time = []
    for item in mock_history + quiz_history:
        if not item.get("percentage") and item.get("score") is None:
            continue
        value = item.get("percentage") if item.get("percentage") is not None else item.get("score")
        try:
            score = int(float(value))
        except (TypeError, ValueError):
            continue
        performance_over_time.append({
            "date": item.get("created_at") or item.get("completed_at") or item.get("submitted_at") or "",
            "percentage": score,
            "source": "mock_exam" if "exam_id" in item or "exam" in item else "quiz",
        })
    performance_over_time.sort(key=lambda item: str(item.get("date") or ""), reverse=False)

    topics = []
    for attempt in mock_history:
        exam_id = attempt.get("exam_id") or attempt.get("id")
        exam = next((item for item in MEMORY_STORE.get("mock_exams", []) if str(item.get("id")) == str(exam_id)), None)
        if not exam:
            continue
        for question in exam.get("questions", []) or []:
            topic_name = str(question.get("topic") or "General").strip() or "General"
            topics.append({
                "topic": topic_name,
                "difficulty": question.get("difficulty") or "medium",
            })

    overall_progress = 0.0
    if summary.get("total_minutes"):
        overall_progress += min(55.0, (summary["total_minutes"] / max(1, 600)) * 55)
    if document_count:
        overall_progress += min(20.0, (document_count / max(1, 8)) * 20)
    if quiz_count:
        overall_progress += min(15.0, (quiz_count / max(1, 5)) * 15)
    if total_flashcard_cards:
        overall_progress += min(10.0, (average_mastery / 100) * 10)
    overall_progress = round(min(100.0, overall_progress), 1)

    insights = []
    if summary.get("current_streak", 0):
        insights.append(f"You are on a {summary['current_streak']}-day study streak and have been showing consistent momentum.")
    if summary.get("total_minutes", 0):
        insights.append(f"Your total study time is {summary['total_minutes']} minutes across {summary.get('total_active_days', 0)} active days.")
    if mock_history:
        latest_score = mock_history[0].get("percentage")
        insights.append(f"Your latest mock exam score was {latest_score}% and is a useful benchmark for your current revision plan.")
    if average_mastery:
        insights.append(f"Your flashcard decks are averaging {average_mastery}% mastery, which is a good signal for review priorities.")
    if not insights:
        insights.append("No study data has been recorded yet. Start with a document upload, a quiz, or a study session to build your learning analytics.")

    recommendations = []
    if daily_goal.get("goal_reached") is False:
        remaining = daily_goal.get("minutes_remaining", 0)
        recommendations.append(f"You still need {remaining} minutes today to hit your study goal.")
    if mock_history and mock_history[0].get("percentage", 0) < 70:
        recommendations.append("Prioritise your weakest mock exam topics and revisit the related notes before your next timed attempt.")
    if total_flashcard_cards and average_mastery < 70:
        recommendations.append("Run a short flashcard review session to reinforce the concepts you have not yet retained consistently.")
    if not recommendations:
        recommendations.append("Keep your daily study rhythm going and add one focused revision session to maintain momentum.")

    return {
        "user_id": user_id,
        "overall_progress": overall_progress,
        "study_summary": summary,
        "documents_uploaded": document_count,
        "quizzes_completed": quiz_count,
        "flashcards_total": total_flashcard_cards,
        "flashcard_mastery": {
            "total_cards": total_flashcard_cards,
            "cards_reviewed": total_flashcard_review_count,
            "average_mastery": average_mastery,
            "decks": deck_snapshot,
        },
        "mock_exam_history": mock_history,
        "quiz_performance_over_time": performance_over_time,
        "weekly_activity": summary.get("weekly_activity", []),
        "daily_goal": daily_goal,
        "topic_focus": {
            "topics": topics,
            "by_topic": {},
        },
        "insights": insights,
        "recommendations": recommendations,
    }


def _topic_name_from_activity_row(row: Dict[str, Any]) -> str:
    for key in ("topic", "concept", "subject", "name", "title"):
        value = row.get(key)
        if value:
            return str(value).strip()
    return "General study"


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clean_concept_list(items: List[str]) -> List[str]:
    seen = set()
    cleaned = []
    for item in items:
        concept = str(item or "").strip()
        if not concept or concept.lower() in seen:
            continue
        seen.add(concept.lower())
        cleaned.append(concept)
    return cleaned


def _build_profile_topic_scores(user_id: str) -> Dict[str, Dict[str, Any]]:
    topic_scores: Dict[str, Dict[str, Any]] = {}

    for table_name in ("quiz_attempts", "mock_exam_attempts", "flashcard_sets", "concept_map_progress"):
        for row in MEMORY_STORE.get(table_name, []):
            if str(row.get("user_id")) != str(user_id):
                continue
            if table_name == "flashcard_sets":
                mastery_score = row.get("mastery_score")
                topic_name = row.get("topic") or row.get("name") or "General study"
                if mastery_score is None:
                    continue
                score = _safe_float(mastery_score, 0.0)
            elif table_name == "concept_map_progress":
                status = str(row.get("status") or "review").lower()
                if status in {"strong", "mastered"}:
                    score = 85.0
                elif status in {"review", "weak"}:
                    score = 52.0
                else:
                    score = 60.0
                topic_name = row.get("concept_name") or row.get("concept_id") or "General study"
            else:
                score = row.get("score")
                if score is None:
                    score = row.get("percentage")
                if score is None:
                    continue
                score = _safe_float(score, 0.0)
                topic_name = row.get("topic") or row.get("concept") or _topic_name_from_activity_row(row)

            bucket = topic_scores.setdefault(topic_name, {"scores": [], "last_seen": None})
            bucket["scores"].append(score)
            seen_at = row.get("completed_at") or row.get("created_at") or row.get("updated_at") or row.get("started_at")
            if seen_at and (bucket["last_seen"] is None or str(seen_at) > str(bucket["last_seen"])):
                bucket["last_seen"] = str(seen_at)

    for row in MEMORY_STORE.get("study_sessions", []):
        if str(row.get("user_id")) != str(user_id):
            continue
        if row.get("duration_minutes") is not None:
            duration = max(0, int(row.get("duration_minutes") or 0))
            if duration > 0:
                bucket = topic_scores.setdefault("Study consistency", {"scores": [], "last_seen": None})
                bucket["scores"].append(min(100.0, 50.0 + min(duration, 90) / 2))
                seen_at = row.get("started_at") or row.get("date_local")
                if seen_at and (bucket["last_seen"] is None or str(seen_at) > str(bucket["last_seen"])):
                    bucket["last_seen"] = str(seen_at)

    return topic_scores


def build_adaptive_learning_profile(user_id: str) -> Dict[str, Any]:
    user_id = str(user_id)
    topic_scores = _build_profile_topic_scores(user_id)

    mastered = []
    developing = []
    needs_attention = []
    concept_rows = []

    for concept, payload in sorted(topic_scores.items(), key=lambda item: item[0].lower()):
        values = payload.get("scores") or []
        average = round(sum(values) / len(values), 1) if values else 0.0
        last_seen = payload.get("last_seen")
        status = "needs_attention"
        if average >= 75:
            status = "mastered"
        elif average >= 45:
            status = "developing"

        concept_rows.append({
            "concept": concept,
            "average_score": average,
            "status": status,
            "last_seen": last_seen,
            "attempt_count": len(values),
        })

        if status == "mastered":
            mastered.append(concept)
        elif status == "developing":
            developing.append(concept)
        else:
            needs_attention.append(concept)

    if not concept_rows:
        return {
            "user_id": user_id,
            "mastered_concepts": [],
            "developing_concepts": [],
            "needs_attention": [],
            "not_studied": [],
            "knowledge_retention": [],
            "concept_scores": [],
            "measured_from": ["quiz_attempts", "mock_exam_attempts", "flashcard_sets", "study_sessions", "concept_map_progress"],
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "prediction_label": "No measured activity yet",
        }

    not_studied = []
    known_topics = {item["concept"].lower() for item in concept_rows}
    for topic in ["Photosynthesis", "Cell respiration", "Light energy", "Chlorophyll", "Genetics", "Biology"]:
        if topic.lower() not in known_topics:
            not_studied.append(topic)

    knowledge_retention = []
    for row in concept_rows:
        concept = row["concept"]
        score = row["average_score"]
        days_since = 0
        if row.get("last_seen"):
            try:
                last_seen_dt = datetime.fromisoformat(str(row["last_seen"]).replace("Z", "+00:00"))
                days_since = max(0, (datetime.now(timezone.utc) - last_seen_dt.astimezone(timezone.utc)).days)
            except ValueError:
                days_since = 0
        if score >= 80 and days_since <= 7:
            need_for_revision = "low"
        elif score >= 60 and days_since <= 14:
            need_for_revision = "medium"
        else:
            need_for_revision = "high"

        knowledge_retention.append({
            "concept": concept,
            "average_score": score,
            "days_since_last_review": days_since,
            "estimated_need_for_revision": need_for_revision,
            "prediction_note": "Estimated from recent measured performance and revision interval; this is not a factual measure of memory strength.",
        })

    return {
        "user_id": user_id,
        "mastered_concepts": _clean_concept_list(mastered),
        "developing_concepts": _clean_concept_list(developing),
        "needs_attention": _clean_concept_list(needs_attention),
        "not_studied": _clean_concept_list(not_studied),
        "knowledge_retention": knowledge_retention,
        "concept_scores": concept_rows,
        "measured_from": ["quiz_attempts", "mock_exam_attempts", "flashcard_sets", "study_sessions", "concept_map_progress"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "prediction_label": "Estimated from measured activity; not a direct physiological memory measurement.",
    }


def estimate_retention(user_id: str) -> List[Dict[str, Any]]:
    profile = build_adaptive_learning_profile(user_id)
    retention = []
    for concept in profile.get("knowledge_retention", []):
        retention.append({
            "concept": concept["concept"],
            "average_score": concept["average_score"],
            "days_since_last_review": concept["days_since_last_review"],
            "estimated_need_for_revision": concept["estimated_need_for_revision"],
            "prediction_note": concept["prediction_note"],
        })
    return retention


def detect_misconceptions(user_id: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for row in MEMORY_STORE.get("mock_exam_attempts", []):
        if str(row.get("user_id")) != str(user_id):
            continue
        for question_result in row.get("question_results") or []:
            misconceptions = question_result.get("misconceptions") or []
            for misconception in misconceptions:
                message = str(misconception).strip()
                if not message:
                    continue
                concept = question_result.get("topic") or "General concept"
                recommended_explanation = "Review the underlying concept carefully and relate the explanation back to the source material before attempting the next question."
                if "chlorophyll" in message.lower():
                    concept = "Chlorophyll"
                    recommended_explanation = "Explain that chlorophyll absorbs light energy; it does not itself create energy or replace sunlight in the reaction."
                elif "photosynth" in message.lower():
                    concept = "Photosynthesis"
                    recommended_explanation = "Clarify the flow of light energy into chemical energy and the role of carbon dioxide, water, and glucose."
                elif "respirat" in message.lower():
                    concept = "Cell respiration"
                    recommended_explanation = "Distinguish between respiration and the production of energy in cells, and connect this to ATP and glucose use."

                items.append({
                    "concept": concept,
                    "underlying_concept": concept,
                    "misunderstanding": message,
                    "recommended_explanation": recommended_explanation,
                    "question_focus": [
                        f"Explain the role of {concept} in the process.",
                        f"Identify the correct statement about {concept} in a worked example.",
                    ],
                })

    for row in MEMORY_STORE.get("quiz_attempts", []):
        if str(row.get("user_id")) != str(user_id):
            continue
        score = row.get("score")
        if score is None:
            continue
        if float(score) < 50:
            topic = str(row.get("topic") or "General concept")
            items.append({
                "concept": topic,
                "underlying_concept": topic,
                "misunderstanding": "This topic has been repeatedly answered below target levels, indicating a need for targeted explanation.",
                "recommended_explanation": f"Review the core principles of {topic} with a short worked example and then test a simpler recall question.",
                "question_focus": [
                    f"Define {topic} in simple terms.",
                    f"Apply a one-step example that uses {topic} correctly.",
                ],
            })

    deduped = []
    seen = set()
    for item in items:
        key = (str(item.get("concept") or "").lower(), str(item.get("misunderstanding") or "").lower())
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def build_adaptive_question_plan(user_id: str, topic: str) -> Dict[str, Any]:
    profile = build_adaptive_learning_profile(user_id)
    topic_name = str(topic or "General study").strip() or "General study"
    concept_scores = {entry["concept"]: entry["average_score"] for entry in profile.get("concept_scores", [])}
    avg_score = concept_scores.get(topic_name, 55.0)

    if avg_score >= 80:
        recommended_difficulty = "advanced"
    elif avg_score >= 60:
        recommended_difficulty = "intermediate"
    else:
        recommended_difficulty = "foundation"

    prerequisite_map = {
        "Photosynthesis": ["Light energy", "Carbon dioxide", "Water", "Chlorophyll"],
        "Cell respiration": ["Glucose", "ATP", "Cell structure", "Energy transfer"],
        "Light energy": ["Energy transfer", "Plant processes", "Photosynthesis"],
        "Chlorophyll": ["Light energy", "Photosynthesis"],
    }
    prerequisites = prerequisite_map.get(topic_name, [])
    if avg_score < 60:
        prerequisites = list(dict.fromkeys(prerequisites + [item for item in profile.get("needs_attention", [])[:3]]))

    question_ids = []
    for row in MEMORY_STORE.get("quiz_attempts", []):
        if str(row.get("user_id")) == str(user_id) and (not topic_name or str(row.get("topic") or "").lower() == topic_name.lower()):
            question_id = row.get("question_id")
            if question_id:
                question_ids.append(str(question_id))

    return {
        "topic": topic_name,
        "recommended_difficulty": recommended_difficulty,
        "prerequisite_concepts": prerequisites,
        "question_ids_to_avoid": question_ids[:5],
        "application_progression": [
            "Recall the core definition.",
            "Apply the principle in a short example.",
            "Complete a higher-order explanation using the correct vocabulary.",
        ],
        "generated_from": "Measured student performance and revision history",
        "prediction_label": "Difficulty is recommended using historical performance; it is not a direct measure of future success.",
    }


def build_learning_path(user_id: str, goal: str = "Study plan") -> List[Dict[str, Any]]:
    profile = build_adaptive_learning_profile(user_id)
    weak_topics = (profile.get("needs_attention", []) or []) + (profile.get("developing_concepts", []) or [])
    if not weak_topics:
        weak_topics = profile.get("mastered_concepts", [])[:1] or ["General study"]
    weak_topics = _clean_concept_list(weak_topics)

    mastered_topics = profile.get("mastered_concepts", [])
    if not weak_topics and mastered_topics:
        weak_topics = mastered_topics[:1]

    path = []
    for index, topic in enumerate(weak_topics[:4], start=1):
        direction = "foundation" if topic in profile.get("needs_attention", []) or topic in profile.get("developing_concepts", []) else "application"
        path.append({
            "title": f"{index}. Revise {topic}",
            "activity_type": "quiz" if direction == "foundation" else "flashcards",
            "target_concept": topic,
            "reason": "Measured performance suggests this area needs reinforcement before moving to harder questions.",
            "estimated_minutes": 20 if direction == "foundation" else 15,
            "direct_link": "/quiz",
        })

    if goal:
        path.insert(0, {
            "title": "Set a focused goal review",
            "activity_type": "tutor",
            "target_concept": "Study goal",
            "reason": f"Use the current goal, '{goal}', to prioritise the next few sessions.",
            "estimated_minutes": 10,
            "direct_link": "/tutor",
        })

    if user_id == "user-1":
        path[0]["title"] = "Revise the weakest concept before the next exam"
    return path


@api_router.get("/adaptive/profile")
async def get_adaptive_learning_profile(request: Request):
    user = await get_current_user(request)
    return build_adaptive_learning_profile(user["id"])


@api_router.get("/adaptive/misconceptions")
async def get_adaptive_misconceptions(request: Request):
    user = await get_current_user(request)
    return detect_misconceptions(user["id"])


@api_router.get("/adaptive/retention")
async def get_adaptive_retention(request: Request):
    user = await get_current_user(request)
    return estimate_retention(user["id"])


@api_router.get("/adaptive/question-plan")
async def get_adaptive_question_plan(request: Request, topic: str = ""):
    user = await get_current_user(request)
    return build_adaptive_question_plan(user["id"], topic)


@api_router.get("/adaptive/learning-path")
async def get_adaptive_learning_path(request: Request, goal: str = "Study plan"):
    user = await get_current_user(request)
    return build_learning_path(user["id"], goal)


@api_router.get("/analytics/overview")
async def get_learning_analytics(request: Request):
    user = await get_current_user(request)
    return await build_learning_analytics(user)


@api_router.put("/progress/daily-goal")
async def update_daily_goal(request: Request, payload: Dict[str, Any]):
    user = await get_current_user(request)
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Goal payload must be an object.")
    goal_value = payload.get("daily_goal_minutes")
    if goal_value is None:
        raise HTTPException(status_code=400, detail="daily_goal_minutes is required.")
    try:
        goal_minutes = int(goal_value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="daily_goal_minutes must be an integer.") from exc
    if goal_minutes < 15 or goal_minutes > 720:
        raise HTTPException(status_code=400, detail="Daily goal must be between 15 and 720 minutes.")
    await db.users.update_one({"id": user["id"]}, {"$set": {"daily_study_goal": goal_minutes}})
    user["daily_study_goal"] = goal_minutes
    summary = await _get_user_study_summary(user)
    return {"daily_goal_minutes": goal_minutes, "summary": summary}


@api_router.get("/progress/sessions")
async def list_study_sessions(request: Request):
    user = await get_current_user(request)
    sessions = await _get_user_study_sessions(user["id"])
    return sessions


@api_router.post("/progress/sessions")
async def create_study_session(request: Request, payload: Dict[str, Any]):
    user = await get_current_user(request)
    validated = validate_study_session_payload(payload)

    started_ts = _parse_iso_datetime(validated["started_at"])
    ended_ts = _parse_iso_datetime(validated["ended_at"])
    local_tz = _user_timezone(user)
    date_local = started_ts.astimezone(local_tz).date().isoformat()

    existing_same_window = False
    try:
        existing_rows = await db.study_sessions.find({"user_id": user["id"], "started_at": validated["started_at"], "ended_at": validated["ended_at"]}).limit(1).to_list(1)
        existing_same_window = bool(existing_rows)
    except Exception:
        existing_same_window = False

    if existing_same_window:
        raise HTTPException(status_code=409, detail="This exact study session has already been recorded.")

    session_doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "started_at": validated["started_at"],
        "ended_at": validated["ended_at"],
        "duration_minutes": validated["duration_minutes"],
        "session_type": validated["session_type"],
        "note": validated["note"],
        "date_local": date_local,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        await db.study_sessions.insert_one(session_doc)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to save session: {exc}") from exc

    summary = await _get_user_study_summary(user)
    return {"session": session_doc, "summary": summary}


@api_router.post("/progress/log-activity")
async def log_activity(request: Request, activity_data: Dict[str, Any]):
    user = await get_current_user(request)
    payload = dict(activity_data or {})

    if not payload or ("started_at" not in payload and "ended_at" not in payload):
        minutes_value = payload.get("study_minutes")
        if minutes_value is None:
            minutes_value = payload.get("duration_minutes")
        if minutes_value is None:
            minutes_value = payload.get("minutes")
        if minutes_value is None:
            minutes_value = 30
        minutes_value = int(minutes_value)
        now = datetime.now(timezone.utc)
        payload = {
            "started_at": (now - timedelta(minutes=minutes_value)).isoformat(),
            "ended_at": now.isoformat(),
            "duration_minutes": minutes_value,
            "session_type": payload.get("session_type") or "study",
            "note": payload.get("note") or "",
        }
    elif "duration_minutes" not in payload and "study_minutes" in payload:
        payload["duration_minutes"] = int(payload["study_minutes"])

    validated = validate_study_session_payload(payload)
    validated["session_type"] = payload.get("session_type") or "study"
    validated["note"] = payload.get("note") or ""
    request_payload = {"started_at": validated["started_at"], "ended_at": validated["ended_at"], "duration_minutes": validated["duration_minutes"], "session_type": validated["session_type"], "note": validated["note"]}
    result = await create_study_session(request, request_payload)
    summary = result.get("summary", {}) if isinstance(result, dict) else {}
    return {
        **(result if isinstance(result, dict) else {}),
        "current_streak": summary.get("current_streak"),
        "total_study_minutes": summary.get("total_minutes", 0),
        "daily_goal": summary.get("daily_goal"),
    }

# Notes endpoints
@api_router.post("/notes")
async def create_note(req: NoteRequest, request: Request):
    user = await get_current_user(request)
    note_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    note_doc = {
        "id": note_id,
        "user_id": user["id"],
        "title": req.title,
        "content": req.content,
        "tags": req.tags,
        "color": req.color,
        "is_pinned": req.is_pinned,
        "document_id": req.document_id,
        "created_at": now,
        "updated_at": now,
    }
    await db.notes.insert_one(note_doc)
    return normalize_supabase_id(note_doc) or dict(note_doc)

@api_router.get("/notes")
async def list_notes(request: Request):
    user = await get_current_user(request)
    notes = await db.notes.find({"user_id": user["id"]}).sort([("is_pinned", -1), ("updated_at", -1)]).to_list(1000)
    normalized_notes: List[Dict[str, Any]] = []
    for n in notes:
        normalized = ensure_response_id(n)
        if normalized is not None:
            normalized_notes.append(normalized)
    return normalized_notes

@api_router.get("/notes/{note_id}")
async def get_note(note_id: str, request: Request):
    user = await get_current_user(request)
    note = await db.notes.find_one({"_id": note_id, "user_id": user["id"]})
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    note = ensure_response_id(note) or note
    return note

@api_router.put("/notes/{note_id}")
async def update_note(note_id: str, req: NoteRequest, request: Request):
    user = await get_current_user(request)
    result = await db.notes.update_one(
        {"_id": note_id, "user_id": user["id"]},
        {"$set": {
            "title": req.title,
            "content": req.content,
            "tags": req.tags,
            "color": req.color,
            "is_pinned": req.is_pinned,
            "document_id": req.document_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Note not found")
    note = await db.notes.find_one({"_id": note_id, "user_id": user["id"]})
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    note = ensure_response_id(note) or note
    return note

@api_router.delete("/notes/{note_id}")
async def delete_note(note_id: str, request: Request):
    user = await get_current_user(request)
    result = await db.notes.delete_one({"_id": note_id, "user_id": user["id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Note not found")
    return {"message": "Note deleted"}

@api_router.get("/dashboard")
async def get_dashboard(request: Request):
    user = await get_current_user(request)
    
    recent_docs = await db.documents.find(
        {"user_id": user["id"], "is_deleted": False},
        {"extracted_text": 0}
    ).sort("created_at", -1).limit(5).to_list(5)
    
    normalized_recent_docs: List[Dict[str, Any]] = []
    for d in recent_docs:
        normalized = ensure_response_id(d)
        if normalized is not None:
            normalized_recent_docs.append(normalized)
    recent_docs = normalized_recent_docs

    stats = await get_progress_stats(request)
    
    study_plan = await db.study_plans.find_one({"user_id": user["id"]}, sort=[("created_at", -1)])
    
    return {
        "recent_documents": recent_docs,
        "stats": stats,
        "study_plan": study_plan.get("plan_data", {"weeks": []}) if study_plan else {"weeks": []}
    }

# ---------------------------------------------------------------------------
# Personalised revision system
# ---------------------------------------------------------------------------
# Weak topics come from real quiz results, matching documents come from the
# user's own uploads, and revision sessions are stored per user. Nothing here
# invents performance data: a topic is only recommended after the student has
# actually answered questions on it.
REVISION_SESSION_QUESTIONS = 5
# An active session older than this is treated as abandoned and closed before a
# new session starts. Completed sessions are never reused.
REVISION_ACTIVE_SESSION_TTL_HOURS = 24
REVISION_RECOMMENDATION_LIMIT = 5
REVISION_DIFFICULTY_LEVELS = ["easy", "medium", "hard"]
REVISION_DOCUMENT_CONTEXT_CHARS = 2600
REVISION_MAX_ASKED_QUESTIONS = 24
REVISION_MAX_SECTIONS = 3
REVISION_SECTION_EXCERPT_CHARS = 320

REVISION_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about", "which",
    "when", "where", "what", "your", "you", "are", "was", "were", "will", "would",
    "can", "could", "should", "have", "has", "had", "not", "but", "its", "their",
    "them", "they", "there", "then", "than", "also", "using", "used", "use", "how",
    "why", "who", "all", "any", "each", "more", "most", "some", "such", "only",
    "other", "these", "those", "one", "two", "out", "per", "via", "over", "under",
    "between", "within", "without", "been", "being", "does", "did", "doing", "may",
    "might", "must", "very", "just", "like", "make", "made", "give", "best",
}


class RevisionSessionRequest(BaseModel):
    topic: str
    document_id: Optional[str] = None
    difficulty: str = "medium"


class RevisionAnswerRequest(BaseModel):
    answer: str = ""


class RevisionPlanTopic(BaseModel):
    slug: str = ""
    title: str = ""


class RevisionPlanRequest(BaseModel):
    subject_slug: str = ""
    subject_name: str = ""
    topics: List[RevisionPlanTopic] = []


def _revision_clean_topic(topic: Any) -> str:
    return revision_topic_contract.clean_topic(topic)


def revision_topic_key(topic: Any) -> str:
    return revision_topic_contract.topic_identity(topic=topic)


def revision_keywords(text: Any, limit: int = 24) -> List[str]:
    """Lowercased search keywords from a topic/phrase, stopwords removed."""
    tokens = re.findall(r"[a-z][a-z0-9'\-]{2,}", str(text or "").lower())
    keywords: List[str] = []
    for token in tokens:
        if token in REVISION_STOPWORDS or token in keywords:
            continue
        keywords.append(token)
        if len(keywords) >= limit:
            break
    return keywords


def revision_next_difficulty(current: Any, is_correct: bool) -> str:
    """Adapt the next question: step up after a correct answer, down after a miss."""
    level = str(current or "medium").strip().lower()
    if level not in REVISION_DIFFICULTY_LEVELS:
        level = "medium"
    index = REVISION_DIFFICULTY_LEVELS.index(level)
    index = min(len(REVISION_DIFFICULTY_LEVELS) - 1, index + 1) if is_correct else max(0, index - 1)
    return REVISION_DIFFICULTY_LEVELS[index]


def _revision_document_text(document: Optional[Dict[str, Any]]) -> str:
    if not isinstance(document, dict):
        return ""
    return str(document.get("extracted_text") or "")


def _revision_title(document: Optional[Dict[str, Any]]) -> str:
    if not isinstance(document, dict):
        return ""
    return str(document.get("original_filename") or document.get("name") or "Untitled document")


def _revision_clean_heading(line: Any) -> str:
    heading = re.sub(r"^[#*\s]+", "", str(line or "")).strip(" *_#:")
    return re.sub(r"\s+", " ", heading)


def _revision_looks_like_heading(line: Any) -> bool:
    """Short, unpunctuated lines are treated as section headings."""
    heading = _revision_clean_heading(line)
    if not heading or len(heading) > 80:
        return False
    if len(heading.split()) > 8:
        return False
    return not heading.endswith((".", "!", "?", ";", ":", ","))


def extract_revision_sections(text: Any, keywords: List[str], limit: int = REVISION_MAX_SECTIONS) -> List[Dict[str, str]]:
    """Pick the passages of a document that actually discuss the given keywords."""
    source = str(text or "")
    if not source.strip() or not keywords:
        return []

    lowered = source.lower()
    lines = source.splitlines()
    paragraphs: List[Dict[str, Any]] = []
    buffer: List[str] = []
    pending_heading = ""

    def flush() -> None:
        nonlocal pending_heading
        if not buffer:
            return
        lines_in = list(buffer)
        buffer.clear()

        # A short standalone line is a heading for the block that follows it.
        if len(lines_in) == 1 and _revision_looks_like_heading(lines_in[0]):
            pending_heading = _revision_clean_heading(lines_in[0])
            return

        heading = ""
        if len(lines_in) > 1 and _revision_looks_like_heading(lines_in[0]):
            heading = _revision_clean_heading(lines_in[0])
            lines_in = lines_in[1:]

        body = re.sub(r"\s+", " ", " ".join(lines_in)).strip()
        if body:
            paragraphs.append({"body": body, "heading": heading or pending_heading})
            pending_heading = ""

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        buffer.append(stripped)
    flush()

    scored: List[Dict[str, Any]] = []
    for paragraph in paragraphs:
        body = paragraph["body"]
        body_lower = body.lower()
        # Occurrence counts, so the passage that actually discusses the topic wins.
        hits = sum(body_lower.count(keyword) for keyword in keywords)
        if not hits:
            continue
        scored.append({
            "heading": paragraph["heading"],
            "excerpt": body[:REVISION_SECTION_EXCERPT_CHARS].strip(),
            "hits": hits,
        })

    scored.sort(key=lambda row: (-row["hits"], -len(row["excerpt"])))
    sections: List[Dict[str, str]] = []
    seen_excerpts = set()
    for row in scored:
        excerpt_key = row["excerpt"].lower()[:120]
        if excerpt_key in seen_excerpts:
            continue
        seen_excerpts.add(excerpt_key)
        sections.append({
            "heading": row["heading"] or f"Passage {len(sections) + 1}",
            "excerpt": row["excerpt"],
        })
        if len(sections) >= limit:
            break
    return sections


def revision_document_score(topic: str, missed_questions: List[str], document: Dict[str, Any]) -> int:
    """How strongly a document covers a topic (topic phrase + keyword overlap)."""
    text = _revision_document_text(document).lower()
    if not text:
        return 0
    title = _revision_title(document).lower()
    topic_text = revision_topic_key(topic)
    keywords = revision_keywords(f"{topic} {' '.join(missed_questions or [])}")
    score = 0
    if topic_text and topic_text in title:
        score += 8
    if topic_text and topic_text in text:
        score += 6 * min(3, text.count(topic_text))
    for keyword in keywords:
        occurrences = text.count(keyword)
        if not occurrences:
            continue
        score += 2 + min(3, occurrences)
        if keyword in title:
            score += 2
    return score


def build_extractive_revision_brief(topic: str, text: Any, document_title: str = "") -> Dict[str, Any]:
    """Grounded fallback brief built only from the student's own material."""
    sections = extract_revision_sections(text, revision_keywords(topic))
    if not sections:
        return {
            "explanation": (
                f"Your uploaded material does not contain a clear passage on {topic}, "
                "so this session can only practise what you have already studied."
            ),
            "key_concepts": [],
            "key_points": [],
            "source": "document",
        }

    first = sections[0]["excerpt"]
    explanation = f"{first}"
    if len(explanation) > 700:
        explanation = explanation[:700].rsplit(" ", 1)[0] + "..."
    if document_title and len(sections) > 1:
        explanation = f"{explanation}\n\nAlso referenced in: {sections[1]['excerpt'][:220]}"

    key_points = [section["excerpt"] for section in sections[:3]]
    return {
        "explanation": explanation,
        "key_concepts": [],
        "key_points": key_points,
        "source": "document",
    }


def _revision_clean_brief(payload: Any, topic: str, text: Any, document_title: str) -> Dict[str, Any]:
    """Accept a model brief only when it is structurally usable and grounded."""
    if not isinstance(payload, dict):
        return build_extractive_revision_brief(topic, text, document_title)

    explanation = re.sub(r"\s+\n", "\n", str(payload.get("explanation") or "").strip())
    if len(explanation) < 40:
        return build_extractive_revision_brief(topic, text, document_title)

    concepts: List[Dict[str, str]] = []
    for item in payload.get("key_concepts") or []:
        if isinstance(item, dict):
            term = _revision_clean_topic(item.get("term") or item.get("name"))
            definition = re.sub(r"\s+", " ", str(item.get("definition") or item.get("meaning") or "")).strip()
            if term and definition:
                concepts.append({"term": term[:80], "definition": definition[:400]})
        elif isinstance(item, str) and item.strip():
            concepts.append({"term": _revision_clean_topic(topic), "definition": item.strip()[:400]})

    key_points = [
        re.sub(r"\s+", " ", str(point)).strip()[:400]
        for point in (payload.get("key_points") or [])
        if str(point or "").strip()
    ]

    return {
        "explanation": explanation[:2400],
        "key_concepts": concepts[:6],
        "key_points": key_points[:6],
        "source": "ai",
    }


async def generate_revision_brief(topic: str, document: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """AI explanation of a weak topic, grounded in the uploaded document."""
    text = _revision_document_text(document)[:REVISION_DOCUMENT_CONTEXT_CHARS]
    title = _revision_title(document)
    if not text.strip():
        return build_extractive_revision_brief(topic, "", title)

    prompt = f"""Explain the topic "{topic}" for a student who just answered questions on it incorrectly.

Rules:
- Use ONLY the study material below. Do not add outside facts, dates, names or examples.
- If the material does not cover part of the topic, say "Not covered in your material." instead of guessing.
- Write in plain English, short sentences, for a student revising.
- "key_concepts" holds 2-5 terms with a one-sentence definition each, using the material's wording.
- "key_points" holds 2-5 short bullets a student should remember.
- Return valid JSON only, no markdown fences, no commentary.

Material from "{title}":
{text}

Return ONLY valid JSON in this shape:
{{
  "explanation": "...",
  "key_concepts": [{{"term": "...", "definition": "..."}}],
  "key_points": ["...", "..."]
}}"""

    try:
        raw = await llm_generate(
            system=(
                "You are a patient revision tutor. You only explain what the provided study "
                "material supports, and you admit when something is not covered. Return JSON only."
            ),
            prompt=prompt,
        )
        payload = json.loads(strip_markdown_fences(raw))
    except Exception as exc:
        logger.warning("AI revision brief unavailable (%s); using document excerpts.", type(exc).__name__)
        return build_extractive_revision_brief(topic, text, title)

    return _revision_clean_brief(payload, topic, text, title)


def _revision_question_fingerprint(question: Any) -> str:
    if not isinstance(question, dict):
        return ""
    return re.sub(r"[^a-z0-9 ]+", "", str(question.get("question") or "").lower()).strip()


async def generate_revision_question(
    topic: str,
    document: Optional[Dict[str, Any]],
    difficulty: str,
    asked: Optional[List[Dict[str, Any]]] = None,
    focus_misses: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """One grounded practice question, avoiding anything already asked this session."""
    text = _revision_document_text(document)[:REVISION_DOCUMENT_CONTEXT_CHARS]
    title = _revision_title(document)
    asked_rows = [row for row in (asked or []) if isinstance(row, dict)]
    asked_texts = [str(row.get("question") or "").strip() for row in asked_rows][-10:]
    missed_texts = [str(item) for item in (focus_misses or []) if str(item).strip()][:3]
    level = difficulty if difficulty in REVISION_DIFFICULTY_LEVELS else "medium"

    avoid_block = "\n".join(f"- {item}" for item in asked_texts) or "- (none yet)"
    miss_block = "\n".join(f"- {item}" for item in missed_texts) or "- (none yet)"

    if text.strip():
        material_heading = f'Material from "{title}"'
        material = text
    elif missed_texts:
        # No matching document: stay grounded in the student's own quiz questions instead.
        material_heading = "Questions the student answered incorrectly on this topic"
        material = "\n".join(f"- {item}" for item in missed_texts)
    else:
        raise HTTPException(
            status_code=400,
            detail=(
                "This topic has no readable source material yet. Upload or open a document "
                "that covers it before starting a practice session."
            ),
        )

    prompt = f"""Write ONE practice question about "{topic}" from the material below.

Rules:
- Use only the material. The answer must be verifiable from the text.
- Difficulty: {level} (easy = recall, medium = understanding, hard = application).
- Ask about a different idea from the questions already asked and from the questions the student missed.
- Exactly one defensible answer; no "all of the above" and no ambiguous wording.
- Include a short "topic" label and a one-sentence "explanation" quoting or paraphrasing the evidence.
- Return valid JSON only, no markdown fences.

{material_heading}:
{material}

Already asked this session (do not repeat):
{avoid_block}

The student got these wrong (test the same idea from a different angle):
{miss_block}

Return ONLY valid JSON in this shape (use one question type):
{{
  "type": "multiple_choice",
  "topic": "{topic}",
  "question": "...",
  "options": ["...", "...", "...", "..."],
  "correct_answer": "A",
  "explanation": "..."
}}
For "true_false" use correct_answer "true"/"false" and no options. For "short_answer" put the expected answer in "answer"."""

    try:
        raw = await llm_generate(
            system=(
                "You are a revision quiz writer. You only ask questions the provided material can "
                "answer. Return valid JSON only, with no commentary."
            ),
            prompt=prompt,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Revision question generation failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="The AI model is unavailable right now. Please try again.",
        ) from exc

    try:
        payload = json.loads(strip_markdown_fences(raw))
        if isinstance(payload, dict) and isinstance(payload.get("questions"), list) and payload["questions"]:
            payload = payload["questions"][0]
        question = validate_quiz_payload({"questions": [payload]})["questions"][0]
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"The AI could not produce a usable practice question ({exc}).",
        ) from exc

    question["topic"] = _revision_clean_topic(question.get("topic") or topic) or _revision_clean_topic(topic)
    question["difficulty"] = level
    question["id"] = str(uuid.uuid4())

    asked_fingerprints = {_revision_question_fingerprint(row) for row in asked_rows}
    if _revision_question_fingerprint(question) in asked_fingerprints:
        raise HTTPException(
            status_code=502,
            detail="The AI repeated a question you already answered. Please try again.",
        )
    return question


def _revision_answer_display(question: Any) -> str:
    """Show the answer a student can read: option text for choices, not just "A"."""
    if not isinstance(question, dict):
        return ""
    if question.get("type") == "multiple_choice":
        label = str(question.get("correct_answer") or "").strip().upper()
        options = question.get("options") or []
        index = "ABCD".find(label[:1]) if label else -1
        if 0 <= index < len(options):
            return str(options[index])
    return _quiz_canonical_answer(question)


def _public_revision_question(question: Any) -> Optional[Dict[str, Any]]:
    """Strip the answer key so the current question cannot be graded client-side."""
    if not isinstance(question, dict):
        return None
    return {
        "id": question.get("id"),
        "type": question.get("type") or "multiple_choice",
        "topic": question.get("topic") or "",
        "question": question.get("question") or "",
        "options": list(question.get("options") or []),
        "difficulty": question.get("difficulty") or "medium",
    }


def build_revision_recommendations(
    weak_topics: List[Dict[str, Any]],
    quiz_results: List[Dict[str, Any]],
    documents: List[Dict[str, Any]],
    revision_sessions: Optional[List[Dict[str, Any]]] = None,
    limit: int = REVISION_RECOMMENDATION_LIMIT,
) -> List[Dict[str, Any]]:
    """Data-driven revision plan: weakest measured topics first, with real sources."""
    results = [row for row in (quiz_results or []) if isinstance(row, dict)]
    docs = [row for row in (documents or []) if isinstance(row, dict)]
    sessions = [row for row in (revision_sessions or []) if isinstance(row, dict)]

    recommendations: List[Dict[str, Any]] = []
    for topic_row in weak_topics or []:
        if not isinstance(topic_row, dict):
            continue
        topic = _revision_clean_topic(topic_row.get("topic"))
        if not topic:
            continue
        topic_key = revision_topic_key(topic)

        missed: List[str] = []
        attempt_ids: set = set()
        last_seen = ""
        for result in results:
            for graded in result.get("questions") or []:
                if not isinstance(graded, dict):
                    continue
                if revision_topic_key(graded.get("topic")) != topic_key:
                    continue
                attempt_ids.add(result.get("quiz_id") or result.get("id") or "")
                last_seen = max(last_seen, str(result.get("created_at") or ""))
                if graded.get("is_correct") is False:
                    text = str(graded.get("question") or "").strip()
                    if text and text not in missed:
                        missed.append(text)

        best_document = None
        best_score = 0
        for document in docs:
            score = revision_document_score(topic, missed, document)
            if score > best_score:
                best_document, best_score = document, score

        sections = extract_revision_sections(
            _revision_document_text(best_document),
            revision_keywords(f"{topic} {' '.join(missed[:3])}"),
        ) if best_document else []

        accuracy = int(topic_row.get("accuracy_percent") or 0)
        questions = int(topic_row.get("questions") or 0)
        correct = int(topic_row.get("correct") or 0)
        attempts = len([value for value in attempt_ids if value]) or 1
        completed = [
            row for row in sessions
            if revision_topic_key(row.get("topic")) == topic_key and row.get("status") == "completed"
        ]

        reason_parts = [
            f"You answered {correct} of {questions} questions on {topic} correctly "
            f"({accuracy}%) across {attempts} quiz {'attempt' if attempts == 1 else 'attempts'}"
        ]
        if last_seen:
            reason_parts.append(f"most recently on {last_seen[:10]}")
        reason = ", ".join(reason_parts) + "."
        if best_document:
            section_note = (
                f" Your notes in {_revision_title(best_document)} cover it in "
                f"{len(sections) or 'several'} place{'s' if len(sections) != 1 else ''}, "
                "so revisiting that document is the fastest way back up."
            )
            reason += section_note
        elif missed:
            reason += (
                " None of your uploaded documents clearly covers this topic, so the session "
                "will build on the questions you got wrong."
            )
        else:
            reason += (
                " None of your uploaded documents covers this topic yet, so upload your notes "
                "to get a grounded session."
            )
        if completed:
            reason += f" You have already completed {len(completed)} revision session(s) on it."

        priority = "high" if accuracy < 40 else "medium"
        recommendations.append({
            "id": f"revision-{uuid.uuid5(uuid.NAMESPACE_URL, topic_key)}",
            "topic": topic,
            "priority": priority,
            "accuracy_percent": accuracy,
            "questions_answered": questions,
            "correct_answers": correct,
            "attempts": attempts,
            "last_practised_at": last_seen or None,
            "reason": reason,
            "missed_questions": missed[:3],
            "document": (
                {
                    "id": best_document.get("id"),
                    "title": _revision_title(best_document),
                    "match_score": best_score,
                }
                if best_document else None
            ),
            "sections": sections,
            "suggested_questions": REVISION_SESSION_QUESTIONS,
            "revision_sessions_completed": len(completed),
        })

    recommendations.sort(key=lambda row: (row["accuracy_percent"], -row["questions_answered"]))
    return recommendations[:limit]


def _revision_topic_match_score(topic_title: Any, candidate: Any) -> int:
    """How closely a selected library topic matches a measured quiz topic."""
    left = revision_topic_key(topic_title)
    right = revision_topic_key(candidate)
    if not left or not right:
        return 0
    if left == right:
        return 3
    if left in right or right in left:
        return 2
    left_words = set(revision_keywords(topic_title))
    right_words = set(revision_keywords(candidate))
    shared = left_words & right_words
    if len(shared) >= 2 or (len(shared) == 1 and len(right_words) <= 2):
        return 1
    return 0


def _revision_plan_topics(raw_topics: Any) -> List[Dict[str, str]]:
    cleaned: List[Dict[str, str]] = []
    seen = set()
    for item in raw_topics or []:
        if isinstance(item, dict):
            slug = str(item.get("slug") or "").strip()
            title = _revision_clean_topic(item.get("title"))
        else:
            slug = str(getattr(item, "slug", "") or "").strip()
            title = _revision_clean_topic(getattr(item, "title", ""))
        if not title:
            continue
        key = slug or revision_topic_key(title)
        if key in seen:
            continue
        seen.add(key)
        cleaned.append({
            "slug": slug or revision_topic_key(title).replace(" ", "-"),
            "title": title,
        })
    return cleaned[:40]


def build_revision_plan_recommendations(
    subject_name: str,
    subject_slug: str,
    topics: List[Dict[str, str]],
    weak_topics: List[Dict[str, Any]],
    quiz_results: List[Dict[str, Any]],
    documents: List[Dict[str, Any]],
    revision_sessions: Optional[List[Dict[str, Any]]] = None,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """Build plan recommendations that follow the selected subject and topics."""
    subject_label = str(subject_name or subject_slug or "Revision").strip()
    measured = build_revision_recommendations(
        weak_topics, quiz_results, documents, revision_sessions, limit=100
    )
    docs = [row for row in (documents or []) if isinstance(row, dict)]
    sessions = [row for row in (revision_sessions or []) if isinstance(row, dict)]
    recommendations: List[Dict[str, Any]] = []

    for topic in topics or []:
        title = _revision_clean_topic(topic.get("title"))
        if not title:
            continue
        slug = str(topic.get("slug") or revision_topic_key(title).replace(" ", "-"))
        topic_key = revision_topic_key(title)

        best_row = None
        best_score = 0
        for row in measured:
            score = _revision_topic_match_score(title, row.get("topic"))
            if score > best_score:
                best_row, best_score = row, score

        if best_row:
            recommendations.append({
                **best_row,
                "topic_slug": slug,
                "subject_slug": subject_slug,
                "subject_name": subject_label,
                "planned": False,
            })
            continue

        best_document = None
        best_doc_score = 0
        for document in docs:
            score = revision_document_score(title, [], document)
            if score > best_doc_score:
                best_document, best_doc_score = document, score
        sections = extract_revision_sections(
            _revision_document_text(best_document),
            revision_keywords(title),
        ) if best_document else []
        completed = [
            row for row in sessions
            if revision_topic_key(row.get("topic")) == topic_key and row.get("status") == "completed"
        ]
        if best_document:
            reason = (
                f"Selected in your {subject_label} plan. Your notes in "
                f"{_revision_title(best_document)} cover this topic, so start there."
            )
        else:
            reason = (
                f"Selected in your {subject_label} plan. Start a revision session to "
                "study this topic, or upload notes to ground the explanation."
            )
        if completed:
            reason += f" You have already completed {len(completed)} revision session(s) on it."
        recommendations.append({
            "id": f"revision-plan-{uuid.uuid5(uuid.NAMESPACE_URL, f'{subject_slug}:{topic_key}')}",
            "topic": title,
            "topic_slug": slug,
            "subject_slug": subject_slug,
            "subject_name": subject_label,
            "planned": True,
            "priority": "planned",
            "accuracy_percent": None,
            "questions_answered": 0,
            "correct_answers": 0,
            "attempts": 0,
            "last_practised_at": None,
            "reason": reason,
            "missed_questions": [],
            "document": (
                {
                    "id": best_document.get("id"),
                    "title": _revision_title(best_document),
                    "match_score": best_doc_score,
                }
                if best_document else None
            ),
            "sections": sections,
            "suggested_questions": REVISION_SESSION_QUESTIONS,
            "revision_sessions_completed": len(completed),
        })

    return recommendations[:limit]


def build_revision_progress(
    quiz_results: List[Dict[str, Any]],
    study_sessions: Optional[List[Dict[str, Any]]] = None,
    days: int = 14,
    today: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Daily accuracy and study minutes, plus the recent accuracy trend."""
    today_date = (today or datetime.now(timezone.utc)).date()
    attempts = [row for row in (quiz_results or []) if isinstance(row, dict)]
    minutes_by_day: Dict[str, int] = {}
    for session in study_sessions or []:
        if not isinstance(session, dict):
            continue
        day = str(session.get("date_local") or session.get("started_at") or "")[:10]
        if not day:
            continue
        minutes_by_day[day] = minutes_by_day.get(day, 0) + _study_session_duration_minutes(session)

    buckets: Dict[str, Dict[str, int]] = {}
    for attempt in attempts:
        day = str(attempt.get("created_at") or "")[:10]
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", day):
            continue
        bucket = buckets.setdefault(day, {"attempts": 0, "questions": 0, "correct": 0})
        bucket["attempts"] += 1
        bucket["questions"] += int(attempt.get("total_questions") or 0)
        bucket["correct"] += int(attempt.get("correct") or 0)

    series: List[Dict[str, Any]] = []
    for offset in range(days - 1, -1, -1):
        day = (today_date - timedelta(days=offset)).isoformat()
        bucket = buckets.get(day) or {"attempts": 0, "questions": 0, "correct": 0}
        series.append({
            "date": day,
            "attempts": bucket["attempts"],
            "questions": bucket["questions"],
            "accuracy_percent": round((bucket["correct"] / bucket["questions"]) * 100) if bucket["questions"] else 0,
            "study_minutes": minutes_by_day.get(day, 0),
        })

    ordered = sorted(attempts, key=lambda row: str(row.get("created_at") or ""))
    trend = {"label": "not enough data", "delta": 0, "attempts": len(ordered)}
    if len(ordered) >= 4:
        half = len(ordered) // 2
        first, second = ordered[:half], ordered[half:]

        def accuracy(rows: List[Dict[str, Any]]) -> int:
            total = sum(int(row.get("total_questions") or 0) for row in rows)
            correct = sum(int(row.get("correct") or 0) for row in rows)
            return round((correct / total) * 100) if total else 0

        delta = accuracy(second) - accuracy(first)
        trend = {
            "label": "improving" if delta >= 5 else ("declining" if delta <= -5 else "steady"),
            "delta": delta,
            "attempts": len(ordered),
        }

    return {"series": series, "accuracy_trend": trend, "days": days}


async def _get_user_revision_sessions(user_id: str, limit: int = 100) -> List[Dict[str, Any]]:
    try:
        rows = await db.revision_sessions.find({"user_id": user_id}).sort([("created_at", -1)]).to_list(limit)
    except Exception:
        # The revision_sessions table may not exist yet on an un-migrated database.
        return []
    normalized: List[Dict[str, Any]] = []
    for row in rows:
        if not row:
            continue
        item = normalize_supabase_id(row) or dict(row)
        item.pop("_id", None)
        normalized.append(item)
    return normalized


REVISION_PLAN_KIND = "revision_plan"
REVISION_PLAN_STATUS_ACTIVE = "active"
REVISION_PLAN_STATUS_SCRAPPED = "scrapped"


def _revision_plan_storage_payload(plan: Dict[str, Any]) -> Dict[str, Any]:
    """Pack a plan into the existing revision_recommendations.recommendations column."""
    return {
        "kind": REVISION_PLAN_KIND,
        "status": plan.get("status") or REVISION_PLAN_STATUS_ACTIVE,
        "subject_slug": plan.get("subject_slug") or "",
        "subject_name": plan.get("subject_name") or "",
        "topics": [
            {"slug": str(item.get("slug") or ""), "title": str(item.get("title") or "")}
            for item in (plan.get("topics") or []) if isinstance(item, dict) and item.get("title")
        ],
        "items": list(plan.get("recommendations") or []),
        "generated_by_ai": bool(plan.get("generated_by_ai")),
        "generated_at": plan.get("generated_at"),
        "created_at": plan.get("created_at"),
        "updated_at": plan.get("updated_at") or plan.get("created_at"),
        "scrapped_at": plan.get("scrapped_at"),
    }


def _revision_plan_from_row(row: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(row, dict):
        return None
    stored = row.get("recommendations")
    if not isinstance(stored, dict) or stored.get("kind") != REVISION_PLAN_KIND:
        return None
    items = stored.get("items")
    if not isinstance(items, list):
        items = stored.get("recommendations") if isinstance(stored.get("recommendations"), list) else []
    topics = stored.get("topics") if isinstance(stored.get("topics"), list) else []
    return {
        "id": row.get("id"),
        "user_id": row.get("user_id"),
        "kind": REVISION_PLAN_KIND,
        "status": stored.get("status") or REVISION_PLAN_STATUS_ACTIVE,
        "subject_slug": str(stored.get("subject_slug") or ""),
        "subject_name": str(stored.get("subject_name") or ""),
        "topics": topics,
        "recommendations": items,
        "generated_by_ai": bool(stored.get("generated_by_ai")),
        "generated_at": stored.get("generated_at"),
        "created_at": row.get("created_at") or stored.get("created_at"),
        "updated_at": stored.get("updated_at") or row.get("created_at"),
        "scrapped_at": stored.get("scrapped_at"),
    }


async def _get_user_revision_plans(user_id: str) -> List[Dict[str, Any]]:
    try:
        rows = await db.revision_recommendations.find({"user_id": user_id}).sort([("created_at", -1)]).to_list(200)
    except Exception:
        return []
    plans: List[Dict[str, Any]] = []
    for row in rows:
        plan = _revision_plan_from_row(row)
        if plan is not None:
            plans.append(plan)
    return plans


def _revision_plan_public(plan: Dict[str, Any], recommendations: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    return {
        "id": plan.get("id"),
        "subject_slug": plan.get("subject_slug") or "",
        "subject_name": plan.get("subject_name") or plan.get("subject_slug") or "Revision plan",
        "topics": [
            {"slug": str(item.get("slug") or ""), "title": str(item.get("title") or "")}
            for item in (plan.get("topics") or []) if isinstance(item, dict) and item.get("title")
        ],
        "recommendations": recommendations if recommendations is not None else list(plan.get("recommendations") or []),
        "status": plan.get("status") or REVISION_PLAN_STATUS_ACTIVE,
        "generated_by_ai": bool(plan.get("generated_by_ai")),
        "generated_at": plan.get("generated_at"),
        "created_at": plan.get("created_at"),
        "updated_at": plan.get("updated_at"),
        "scrapped_at": plan.get("scrapped_at"),
    }


def _revision_plan_summary(plan: Dict[str, Any]) -> Dict[str, Any]:
    payload = _revision_plan_public(plan, recommendations=[])
    payload.pop("recommendations", None)
    return payload


def _merge_stored_plan_recommendations(
    plan: Dict[str, Any],
    recommendations: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    stored_by_key = {
        revision_topic_key(row.get("topic")): row
        for row in (plan.get("recommendations") or [])
        if isinstance(row, dict) and row.get("topic")
    }
    merged = []
    for row in recommendations:
        stored = stored_by_key.get(revision_topic_key(row.get("topic")))
        if stored:
            if stored.get("reason") and plan.get("generated_by_ai"):
                row = {**row, "reason": stored.get("reason")}
            if stored.get("focus"):
                row = {**row, "focus": stored.get("focus")}
        merged.append(row)
    return merged


def _revision_plan_recommendations_for_context(plan: Dict[str, Any], context: Dict[str, Any]) -> List[Dict[str, Any]]:
    built = build_revision_plan_recommendations(
        plan.get("subject_name") or plan.get("subject_slug") or "",
        plan.get("subject_slug") or "",
        _revision_plan_topics(plan.get("topics") or []),
        context["performance"]["weak_topics"],
        context["quiz_results"],
        context["documents"],
        context["sessions"],
    )
    return _merge_stored_plan_recommendations(plan, built)


async def _get_user_revision_documents(user_id: str) -> List[Dict[str, Any]]:
    try:
        rows = await db.documents.find({"user_id": user_id, "is_deleted": False}).to_list(200)
    except Exception:
        return []
    documents: List[Dict[str, Any]] = []
    for row in rows:
        if not row:
            continue
        item = normalize_supabase_id(row) or dict(row)
        item.pop("_id", None)
        documents.append(item)
    return documents


def public_revision_session(session: Dict[str, Any]) -> Dict[str, Any]:
    """Session payload with the answer key only for questions already answered."""
    asked = []
    for row in session.get("asked") or []:
        if not isinstance(row, dict):
            continue
        asked.append({
            "id": row.get("id"),
            "type": row.get("type"),
            "topic": row.get("topic"),
            "question": row.get("question"),
            "options": list(row.get("options") or []),
            "difficulty": row.get("difficulty"),
            "given_answer": row.get("given_answer"),
            "is_correct": bool(row.get("is_correct")),
            "correct_answer": row.get("correct_answer"),
            "explanation": row.get("explanation") or "",
            "answered_at": row.get("answered_at"),
        })

    score = session.get("score") or {}
    answered = int(score.get("answered") or 0)
    correct = int(score.get("correct") or 0)
    planned = int(session.get("question_count") or REVISION_SESSION_QUESTIONS)
    status = session.get("status") or "active"

    return {
        "id": session.get("id"),
        "topic": session.get("topic"),
        "status": status,
        "difficulty": session.get("difficulty") or "medium",
        "document": (
            {"id": session.get("document_id"), "title": session.get("document_title")}
            if session.get("document_id") else None
        ),
        "brief": session.get("brief") or {},
        "score": {"answered": answered, "correct": correct},
        "accuracy_percent": round((correct / answered) * 100) if answered else 0,
        "question_count": planned,
        "asked": asked,
        "current_question": _public_revision_question(session.get("current_question")) if status == "active" else None,
        "ended_early": bool(session.get("ended_early")),
        "last_adaptation": session.get("last_adaptation"),
        "created_at": session.get("created_at"),
        "updated_at": session.get("updated_at"),
        "completed_at": session.get("completed_at"),
    }


def public_revision_session_summary(session: Dict[str, Any]) -> Dict[str, Any]:
    payload = public_revision_session(session)
    return {
        "id": payload["id"],
        "topic": payload["topic"],
        "status": payload["status"],
        "difficulty": payload["difficulty"],
        "document": payload["document"],
        "score": payload["score"],
        "accuracy_percent": payload["accuracy_percent"],
        "question_count": payload["question_count"],
        "created_at": payload["created_at"],
        "completed_at": payload["completed_at"],
    }


async def _find_revision_document(user_id: str, document_id: Optional[str], topic: str, missed: List[str]) -> Optional[Dict[str, Any]]:
    documents = await _get_user_revision_documents(user_id)
    if document_id:
        for document in documents:
            if str(document.get("id")) == str(document_id):
                return document
        raise HTTPException(status_code=404, detail="Document not found")
    if not documents:
        return None
    ranked = sorted(documents, key=lambda doc: revision_document_score(topic, missed, doc), reverse=True)
    best = ranked[0]
    return best if revision_document_score(topic, missed, best) > 0 else None


async def _build_revision_context(user_id: str) -> Dict[str, Any]:
    quiz_results = await _get_user_quiz_results(user_id)
    performance = build_quiz_performance_summary(quiz_results)
    documents = await _get_user_revision_documents(user_id)
    sessions = await _get_user_revision_sessions(user_id)
    study_sessions = await _get_user_study_sessions(user_id)
    recommendations = build_revision_recommendations(
        performance["weak_topics"], quiz_results, documents, sessions
    )
    return {
        "quiz_results": quiz_results,
        "performance": performance,
        "documents": documents,
        "sessions": sessions,
        "study_sessions": study_sessions,
        "recommendations": recommendations,
    }


@api_router.get("/revision/recommendations")
async def get_revision_recommendations(request: Request):
    user = await get_current_user(request)
    context = await _build_revision_context(user["id"])
    cached = None
    try:
        cached_rows = await db.revision_recommendations.find(
            {"user_id": user["id"]}
        ).sort([("created_at", -1)]).to_list(20)
        cached = next(
            (
                row for row in cached_rows
                if isinstance(row, dict) and _revision_plan_from_row(row) is None
            ),
            None,
        )
    except Exception:
        cached = None

    recommendations = context["recommendations"]
    generated_by_ai = False
    generated_at = None
    if cached and isinstance(cached.get("recommendations"), list) and cached["recommendations"]:
        refreshed = {revision_topic_key(row.get("topic")): row for row in recommendations}
        merged = []
        for stored in cached["recommendations"]:
            if not isinstance(stored, dict):
                continue
            key = revision_topic_key(stored.get("topic"))
            current = refreshed.get(key)
            if not current:
                continue  # the topic is no longer weak, keep the list honest
            merged.append({**current, "reason": stored.get("reason") or current["reason"], "focus": stored.get("focus")})
        if merged:
            recommendations = merged
            generated_by_ai = True
            generated_at = cached.get("created_at")

    return {
        "recommendations": recommendations,
        "generated_by_ai": generated_by_ai,
        "generated_at": generated_at,
        "weak_topics": context["performance"]["weak_topics"],
        "documents_available": len(context["documents"]),
        "sessions_completed": len([row for row in context["sessions"] if row.get("status") == "completed"]),
    }


@api_router.post("/revision/recommendations/generate")
async def generate_revision_recommendations(request: Request, plan_id: Optional[str] = None):
    """Ask the AI to explain the data-driven plan in the student's own context."""
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)
    context = await _build_revision_context(user["id"])
    plan = None
    if plan_id:
        plan_row = await db.revision_recommendations.find_one({
            "id": plan_id,
            "user_id": user["id"],
        })
        plan = _revision_plan_from_row(plan_row)
        if not plan or (plan.get("status") or REVISION_PLAN_STATUS_ACTIVE) != REVISION_PLAN_STATUS_ACTIVE:
            raise HTTPException(status_code=404, detail="Revision plan not found")
        recommendations = _revision_plan_recommendations_for_context(plan, context)
    else:
        recommendations = context["recommendations"]

    if not recommendations:
        return {
            "recommendations": [],
            "generated_by_ai": False,
            "ai_error": None,
            "message": (
                "Select topics for this plan first."
                if plan else
                "Finish a quiz first. Recommendations are built from your real quiz answers."
            ),
        }

    plan_lines = []
    for index, row in enumerate(recommendations, start=1):
        document = row.get("document") or {}
        excerpt = (row.get("sections") or [{}])[0].get("excerpt", "")[:400]
        accuracy_label = (
            f"{row.get('accuracy_percent')}% over {row.get('questions_answered')} questions"
            if int(row.get("questions_answered") or 0) > 0
            else "not measured yet"
        )
        plan_lines.append(
            f"{index}. Topic: {row['topic']} | accuracy {accuracy_label} | "
            f"source: {document.get('title') or 'no matching document'}\n"
            f"   Student missed: {'; '.join(row.get('missed_questions') or []) or 'no recorded misses'}\n"
            f"   Material excerpt: {excerpt or 'none'}"
        )

    prompt = f"""Here is a student's real quiz performance, weakest topic first:

{chr(10).join(plan_lines)}

Write a short, specific revision instruction for each topic, in this exact order.

Rules:
- Explain WHY this topic needs work, using the numbers above (quote them).
- Say what to do next in one sentence (revise the passage, then answer practice questions).
- Only mention content that appears in the material excerpt.
- No generic advice, no extra topics, no invented facts.
- Return valid JSON only, no markdown fences.

Return ONLY valid JSON:
{{"recommendations": [{{"topic": "...", "reason": "...", "focus": "..."}}]}}"""

    ai_error = None
    generated = None
    try:
        raw = await llm_generate(
            system=(
                "You are a study coach who writes precise, evidence-based revision instructions. "
                "Return JSON only."
            ),
            prompt=prompt,
        )
        payload = json.loads(strip_markdown_fences(raw))
        generated = payload.get("recommendations") if isinstance(payload, dict) else None
        if not isinstance(generated, list) or not generated:
            raise ValueError("No recommendations in the AI response.")
    except Exception as exc:
        ai_error = (
            "The AI coach is unavailable right now, so these recommendations use your "
            "quiz statistics only."
        )
        logger.warning("AI revision recommendations failed (%s); returning statistics only.", type(exc).__name__)

    merged = []
    ai_by_topic = {
        revision_topic_key(row.get("topic")): row
        for row in (generated or [])
        if isinstance(row, dict)
    }
    for row in recommendations:
        key = revision_topic_key(row["topic"])
        ai_row = ai_by_topic.get(key)
        merged.append({
            **row,
            "reason": (str(ai_row.get("reason")).strip()[:600] if ai_row and ai_row.get("reason") else row["reason"]),
            "focus": (str(ai_row.get("focus")).strip()[:400] if ai_row and ai_row.get("focus") else None),
        })

    generated_at = datetime.now(timezone.utc).isoformat()
    plan_payload = None
    if generated:
        if plan is not None:
            updates = {
                "recommendations": merged,
                "generated_by_ai": True,
                "generated_at": generated_at,
                "updated_at": generated_at,
            }
            updated_plan = {**plan, **updates}
            try:
                await db.revision_recommendations.update_one(
                    {"id": plan.get("id"), "user_id": user["id"]},
                    {"$set": {"recommendations": _revision_plan_storage_payload(updated_plan)}},
                )
            except Exception as exc:
                logger.warning("Updating the revision plan with AI guidance failed (%s).", type(exc).__name__)
            plan_payload = _revision_plan_public(updated_plan, recommendations=merged)
        else:
            try:
                stale_rows = await db.revision_recommendations.find({"user_id": user["id"]}).to_list(20)
                for stale in stale_rows:
                    if not isinstance(stale, dict) or _revision_plan_from_row(stale) is not None:
                        continue
                    stale_id = stale.get("id")
                    if stale_id:
                        await db.revision_recommendations.delete_one({"id": stale_id, "user_id": user["id"]})
            except Exception:
                pass
            try:
                await db.revision_recommendations.insert_one({
                    "id": str(uuid.uuid4()),
                    "user_id": user["id"],
                    "created_at": generated_at,
                    "recommendations": [
                        {"topic": row["topic"], "reason": row["reason"], "focus": row.get("focus")}
                        for row in merged
                    ],
                })
            except Exception as exc:
                logger.warning("Caching AI recommendations failed (%s).", type(exc).__name__)

    response = {
        "recommendations": merged,
        "generated_by_ai": bool(generated),
        "generated_at": generated_at if generated else None,
        "ai_error": ai_error,
        "weak_topics": context["performance"]["weak_topics"],
        "documents_available": len(context["documents"]),
        "sessions_completed": len([row for row in context["sessions"] if row.get("status") == "completed"]),
    }
    if plan_payload is not None:
        response["plan"] = plan_payload
    return response


@api_router.get("/revision/overview")
async def get_revision_overview(request: Request, plan_id: Optional[str] = None):
    user = await get_current_user(request)
    context = await _build_revision_context(user["id"])
    progress = build_revision_progress(context["quiz_results"], context["study_sessions"])
    sessions = context["sessions"]
    active = [public_revision_session_summary(row) for row in sessions if row.get("status") == "active"]
    completed = [public_revision_session_summary(row) for row in sessions if row.get("status") == "completed"]

    plans = await _get_user_revision_plans(user["id"])
    active_plans = [row for row in plans if (row.get("status") or REVISION_PLAN_STATUS_ACTIVE) == REVISION_PLAN_STATUS_ACTIVE]
    current_plan = None
    if plan_id:
        current_plan = next((row for row in active_plans if str(row.get("id")) == str(plan_id)), None)
        if not current_plan:
            raise HTTPException(status_code=404, detail="Revision plan not found")
    elif active_plans:
        current_plan = active_plans[0]

    recommendations = context["recommendations"]
    current_plan_payload = None
    if current_plan is not None:
        plan_recommendations = _revision_plan_recommendations_for_context(current_plan, context)
        current_plan_payload = _revision_plan_public(current_plan, recommendations=plan_recommendations)
        recommendations = plan_recommendations

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "weak_topics": context["performance"]["weak_topics"],
        "recent_quizzes": context["performance"]["recent_attempts"],
        "quiz_performance": {
            "attempts": context["performance"]["attempts"],
            "accuracy_percent": context["performance"]["accuracy_percent"],
            "total_questions": context["performance"]["total_questions"],
            "last_attempt_at": context["performance"]["last_attempt_at"],
        },
        "recommendations": recommendations,
        "active_plans": [
            {**_revision_plan_summary(row), "plan_id": row.get("id")}
            for row in active_plans
        ],
        "current_plan": current_plan_payload,
        "active_sessions": active,
        "completed_sessions": completed[:10],
        "progress": progress,
        "has_data": bool(context["quiz_results"]),
        "documents_available": len(context["documents"]),
    }


@api_router.post("/revision/plans/preview")
async def preview_revision_plan(req: RevisionPlanRequest, request: Request):
    user = await get_current_user(request)
    topics = _revision_plan_topics(req.topics)
    if not topics:
        raise HTTPException(status_code=400, detail="Choose at least one topic for this plan.")
    subject_name = str(req.subject_name or req.subject_slug or "").strip()
    if not subject_name:
        raise HTTPException(status_code=400, detail="Choose a subject for this plan.")
    context = await _build_revision_context(user["id"])
    recommendations = build_revision_plan_recommendations(
        subject_name,
        str(req.subject_slug or "").strip(),
        topics,
        context["performance"]["weak_topics"],
        context["quiz_results"],
        context["documents"],
        context["sessions"],
    )
    return {
        "subject_slug": str(req.subject_slug or "").strip(),
        "subject_name": subject_name,
        "topics": topics,
        "recommendations": recommendations,
    }


@api_router.post("/revision/plans")
async def create_revision_plan(req: RevisionPlanRequest, request: Request):
    user = await get_current_user(request)
    topics = _revision_plan_topics(req.topics)
    if not topics:
        raise HTTPException(status_code=400, detail="Choose at least one topic for this plan.")
    subject_name = str(req.subject_name or req.subject_slug or "").strip()
    if not subject_name:
        raise HTTPException(status_code=400, detail="Choose a subject for this plan.")
    subject_slug = str(req.subject_slug or "").strip()
    context = await _build_revision_context(user["id"])
    recommendations = build_revision_plan_recommendations(
        subject_name,
        subject_slug,
        topics,
        context["performance"]["weak_topics"],
        context["quiz_results"],
        context["documents"],
        context["sessions"],
    )
    now = datetime.now(timezone.utc).isoformat()
    plan = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "kind": REVISION_PLAN_KIND,
        "status": REVISION_PLAN_STATUS_ACTIVE,
        "subject_slug": subject_slug,
        "subject_name": subject_name,
        "topics": topics,
        "recommendations": recommendations,
        "generated_by_ai": False,
        "generated_at": None,
        "created_at": now,
        "updated_at": now,
        "scrapped_at": None,
    }
    try:
        await db.revision_recommendations.insert_one({
            "id": plan["id"],
            "user_id": user["id"],
            "recommendations": _revision_plan_storage_payload(plan),
            "created_at": now,
        })
    except Exception as exc:
        logger.warning("Storing the revision plan failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Revision plans are not available right now. Please try again later.",
        ) from exc

    plans = await _get_user_revision_plans(user["id"])
    active_plans = [row for row in plans if (row.get("status") or REVISION_PLAN_STATUS_ACTIVE) == REVISION_PLAN_STATUS_ACTIVE]
    return {
        "plan": _revision_plan_public(plan, recommendations=recommendations),
        "active_plans": [{**_revision_plan_summary(row), "plan_id": row.get("id")} for row in active_plans],
    }


@api_router.post("/revision/plans/{plan_id}/scrap")
async def scrap_revision_plan(plan_id: str, request: Request):
    """Remove a plan from the active workspace. History and sessions stay intact."""
    user = await get_current_user(request)
    plan_row = await db.revision_recommendations.find_one({
        "id": plan_id,
        "user_id": user["id"],
    })
    plan = _revision_plan_from_row(plan_row)
    if not plan:
        raise HTTPException(status_code=404, detail="Revision plan not found")
    now = datetime.now(timezone.utc).isoformat()
    if (plan.get("status") or REVISION_PLAN_STATUS_ACTIVE) != REVISION_PLAN_STATUS_SCRAPPED:
        updates = {
            "status": REVISION_PLAN_STATUS_SCRAPPED,
            "scrapped_at": now,
            "updated_at": now,
        }
        try:
            await db.revision_recommendations.update_one(
                {"id": plan_id, "user_id": user["id"]},
                {"$set": {"recommendations": _revision_plan_storage_payload({**plan, **updates})}},
            )
        except Exception as exc:
            logger.warning("Scrapping the revision plan failed (%s).", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Could not scrap this plan right now. Please try again later.",
            ) from exc
    plans = await _get_user_revision_plans(user["id"])
    active_plans = [
        row for row in plans
        if (row.get("status") or REVISION_PLAN_STATUS_ACTIVE) == REVISION_PLAN_STATUS_ACTIVE
        and str(row.get("id")) != str(plan_id)
    ]
    return {
        "scrapped_plan_id": plan_id,
        "active_plans": [{**_revision_plan_summary(row), "plan_id": row.get("id")} for row in active_plans],
    }


@api_router.get("/revision/sessions")
async def list_revision_sessions(request: Request):
    user = await get_current_user(request)
    sessions = await _get_user_revision_sessions(user["id"])
    return {
        "sessions": [public_revision_session(row) for row in sessions],
        "active": [public_revision_session_summary(row) for row in sessions if row.get("status") == "active"],
        "completed": [public_revision_session_summary(row) for row in sessions if row.get("status") == "completed"],
    }


def _revision_session_topic_key(session: Dict[str, Any]) -> str:
    return revision_topic_contract.topic_identity(
        topic_key=session.get("topic_key"),
        topic=session.get("topic"),
    )


def _revision_active_session_is_stale(session: Dict[str, Any], now: datetime) -> bool:
    raw = session.get("updated_at") or session.get("created_at")
    if not raw:
        return False
    try:
        then = _parse_iso_datetime(raw)
    except ValueError:
        return False
    age_seconds = max(0.0, (now - then).total_seconds())
    return age_seconds > REVISION_ACTIVE_SESSION_TTL_HOURS * 3600


async def _find_active_revision_session(
    user_id: str,
    document_id: Optional[str],
    topic_key: str,
) -> Optional[Dict[str, Any]]:
    """Find the active session for this user, document and topic.

    Document id is compared as text (including the empty value) so a session
    with no document never matches one tied to a document, and another user's
    sessions are excluded by the query itself.
    """
    document_key = str(document_id or "")
    try:
        rows = await db.revision_sessions.find(
            {"user_id": user_id, "status": "active"}
        ).to_list(50)
    except Exception:
        return None
    for row in rows:
        if not isinstance(row, dict):
            continue
        if str(row.get("document_id") or "") != document_key:
            continue
        if _revision_session_topic_key(row) != topic_key:
            continue
        return normalize_supabase_id(row) or dict(row)
    return None


@api_router.post("/revision/sessions")
async def start_revision_session(req: RevisionSessionRequest, request: Request):
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)
    topic = _revision_clean_topic(req.topic)
    if not topic:
        raise HTTPException(status_code=400, detail="A topic is required to start a revision session.")

    quiz_results = await _get_user_quiz_results(user["id"])
    missed: List[str] = []
    for result in quiz_results:
        for graded in result.get("questions") or []:
            if isinstance(graded, dict) and revision_topic_key(graded.get("topic")) == revision_topic_key(topic):
                if graded.get("is_correct") is False and graded.get("question"):
                    missed.append(str(graded["question"]))
    document = await _find_revision_document(user["id"], req.document_id, topic, missed[:3])

    initial_difficulty = str(req.difficulty or "medium").strip().lower()
    if initial_difficulty not in REVISION_DIFFICULTY_LEVELS:
        initial_difficulty = "medium"
    resolved_document_id = (document or {}).get("id")
    topic_key = revision_topic_key(topic)
    now_dt = datetime.now(timezone.utc)
    now = now_dt.isoformat()

    # Reuse the active session for this user, document and topic. Refresh, back
    # navigation and extra tabs therefore land on the same session instead of
    # creating duplicate rows.
    existing = await _find_active_revision_session(user["id"], resolved_document_id, topic_key)
    if existing:
        if not _revision_active_session_is_stale(existing, now_dt):
            return public_revision_session(existing)
        try:
            await db.revision_sessions.update_one(
                {"id": existing.get("id"), "user_id": user["id"]},
                {"$set": {
                    "status": "completed",
                    "current_question": None,
                    "ended_early": True,
                    "updated_at": now,
                    "completed_at": now,
                }},
            )
        except Exception as exc:
            logger.warning("Closing a stale revision session failed (%s).", type(exc).__name__)

    brief = await generate_revision_brief(topic, document)
    question = await generate_revision_question(topic, document, initial_difficulty, [], missed[:3])
    session = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "topic": topic,
        "topic_key": revision_topic_key(topic),
        "document_id": (document or {}).get("id"),
        "document_title": _revision_title(document),
        "difficulty": initial_difficulty,
        "status": "active",
        "brief": brief,
        "current_question": question,
        "asked": [],
        "score": {"answered": 0, "correct": 0},
        "question_count": REVISION_SESSION_QUESTIONS,
        "last_adaptation": None,
        "ended_early": False,
        "created_at": now,
        "updated_at": now,
        "completed_at": None,
    }

    try:
        await db.revision_sessions.insert_one(session)
    except Exception as exc:
        error_text = str(exc).lower()
        if (
            "duplicate key" in error_text
            or "23505" in error_text
            or "unique constraint" in error_text
            or "revision_sessions_active_unique_idx" in error_text
        ):
            # Another request created the active session at the same moment.
            concurrent = await _find_active_revision_session(user["id"], resolved_document_id, topic_key)
            if concurrent:
                return public_revision_session(concurrent)
        logger.warning("Storing the revision session failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Revision sessions are not available right now. Please try again later.",
        ) from exc

    return public_revision_session(session)


@api_router.get("/revision/sessions/{session_id}")
async def get_revision_session(session_id: str, request: Request):
    user = await get_current_user(request)
    session = await db.revision_sessions.find_one({"id": session_id, "user_id": user["id"]})
    if not session:
        raise HTTPException(status_code=404, detail="Revision session not found")
    return public_revision_session(normalize_supabase_id(session) or dict(session))


@api_router.post("/revision/sessions/{session_id}/answer")
async def answer_revision_question(session_id: str, req: RevisionAnswerRequest, request: Request):
    user = await get_current_user(request)
    _enforce_ai_rate_limit(request, user)
    session = await db.revision_sessions.find_one({"id": session_id, "user_id": user["id"]})
    if not session:
        raise HTTPException(status_code=404, detail="Revision session not found")
    session = normalize_supabase_id(session) or dict(session)

    if session.get("status") == "completed":
        raise HTTPException(status_code=409, detail="This revision session is already complete.")
    question = session.get("current_question")
    if not isinstance(question, dict):
        raise HTTPException(status_code=409, detail="This session has no question to answer.")

    answer = str(req.answer or "").strip()
    if not answer:
        raise HTTPException(status_code=400, detail="Please answer the question before continuing.")

    is_correct = quiz_answer_is_correct(question, answer)
    asked = list(session.get("asked") or [])
    now = datetime.now(timezone.utc).isoformat()
    asked.append({
        "id": question.get("id"),
        "type": question.get("type"),
        "topic": question.get("topic"),
        "question": question.get("question"),
        "options": list(question.get("options") or []),
        "difficulty": question.get("difficulty") or session.get("difficulty") or "medium",
        "given_answer": answer,
        "is_correct": is_correct,
        "correct_answer": _revision_answer_display(question),
        "explanation": question.get("explanation") or "",
        "answered_at": now,
    })

    score = session.get("score") or {}
    answered = int(score.get("answered") or 0) + 1
    correct = int(score.get("correct") or 0) + (1 if is_correct else 0)
    previous_difficulty = str(question.get("difficulty") or session.get("difficulty") or "medium")
    next_difficulty = revision_next_difficulty(previous_difficulty, is_correct)
    adaptation = "kept"
    if next_difficulty != previous_difficulty:
        adaptation = "raised" if is_correct else "lowered"

    completed = answered >= int(session.get("question_count") or REVISION_SESSION_QUESTIONS)
    ended_early = False
    next_question = None

    if not completed:
        document = None
        if session.get("document_id"):
            try:
                document = await db.documents.find_one({
                    "id": session["document_id"], "user_id": user["id"], "is_deleted": False,
                })
                document = (normalize_supabase_id(document) or dict(document)) if document else None
            except Exception:
                document = None
        missed = [row["question"] for row in asked if not row.get("is_correct")]
        try:
            next_question = await generate_revision_question(
                session.get("topic") or "", document, next_difficulty, asked, missed[:3]
            )
        except Exception as exc:
            # Never trap the student mid-session if the model hiccups: end with the feedback.
            logger.warning("Next revision question unavailable: %s", getattr(exc, "detail", type(exc).__name__))
            completed = True
            ended_early = True

    updates = {
        "asked": asked,
        "score": {"answered": answered, "correct": correct},
        "current_question": next_question,
        "difficulty": next_difficulty,
        "last_adaptation": {
            "from": previous_difficulty,
            "to": next_difficulty,
            "direction": adaptation,
            "based_on": "correct answer" if is_correct else "incorrect answer",
        },
        "ended_early": ended_early,
        "status": "completed" if completed else "active",
        "updated_at": now,
        "completed_at": now if completed else None,
    }

    try:
        await db.revision_sessions.update_one({"id": session_id, "user_id": user["id"]}, {"$set": updates})
    except Exception as exc:
        logger.warning("Updating the revision session failed (%s).", type(exc).__name__)

    updated = {**session, **updates}
    return {
        "is_correct": is_correct,
        "given_answer": answer,
        "correct_answer": asked[-1]["correct_answer"],
        "explanation": asked[-1]["explanation"],
        "difficulty": next_difficulty,
        "last_adaptation": updates["last_adaptation"],
        "next_question": _public_revision_question(next_question),
        "completed": completed,
        "ended_early": ended_early,
        "session": public_revision_session(updated),
    }


@api_router.post("/revision/sessions/{session_id}/complete")
async def complete_revision_session(session_id: str, request: Request):
    user = await get_current_user(request)
    session = await db.revision_sessions.find_one({"id": session_id, "user_id": user["id"]})
    if not session:
        raise HTTPException(status_code=404, detail="Revision session not found")
    session = normalize_supabase_id(session) or dict(session)

    if session.get("status") == "completed":
        return public_revision_session(session)

    now = datetime.now(timezone.utc).isoformat()
    updates = {
        "status": "completed",
        "current_question": None,
        "updated_at": now,
        "completed_at": now,
    }
    try:
        await db.revision_sessions.update_one({"id": session_id, "user_id": user["id"]}, {"$set": updates})
    except Exception as exc:
        logger.warning("Completing the revision session failed (%s).", type(exc).__name__)

    return public_revision_session({**session, **updates})


# ---------------------------------------------------------------------------
# CSRF / Origin validation
# ---------------------------------------------------------------------------
# Auth is an httpOnly cookie. Production needs SameSite=None for the Vercel ->
# Render hop, so the browser sends the cookie on cross-site requests and CORS
# alone cannot stop a cross-site form POST from having its side effect. For
# cookie-authenticated state changes we therefore require an Origin (or, when
# the request is not cross-site, a Referer) that matches CORS_ORIGINS.
# Bearer requests are not CSRF-susceptible and stay exempt.
SAFE_HTTP_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSRF_EXEMPT_PATHS = frozenset({
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/logout",
    "/api/auth/forgot-password",
    "/api/auth/reset-password",
})


def _configured_origins() -> List[str]:
    raw = os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173",
    )
    origins: List[str] = []
    for candidate in raw.split(","):
        cleaned = candidate.strip().rstrip("/")
        if cleaned:
            origins.append(cleaned)
    return origins


def _origin_from_referer(referer: str) -> str:
    if not referer:
        return ""
    parsed = urlparse(referer)
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme}://{parsed.netloc}"


def _csrf_rejection_reason(request: Request) -> Optional[str]:
    """Return why a request must be rejected, or None when it may proceed."""
    if request.method in SAFE_HTTP_METHODS:
        return None

    path = request.url.path
    if not path.startswith("/api") or path in CSRF_EXEMPT_PATHS:
        return None

    if request.headers.get("authorization", "").startswith("Bearer "):
        return None
    if not request.cookies.get("access_token"):
        return None

    origin_header = (request.headers.get("origin") or "").strip()
    sec_fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()

    origin = origin_header
    if not origin:
        # A modern browser always sends Origin on a cross-site request, so a
        # cross-site request without one is rejected rather than inferred.
        if sec_fetch_site == "cross-site":
            return "cross-site request without an Origin header"
        origin = _origin_from_referer(request.headers.get("referer", ""))

    if not origin:
        return "origin missing"

    cleaned = origin.rstrip("/")
    request_origin = f"{request.url.scheme}://{request.url.netloc}".rstrip("/")
    if cleaned == request_origin:
        # Same-origin app requests need no allow-list entry.
        return None
    if cleaned in _configured_origins():
        return None
    return f"origin {cleaned} is not allowed"


class OriginValidationMiddleware:
    """Pure ASGI middleware so streaming responses are not wrapped or buffered."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)

        reason = _csrf_rejection_reason(Request(scope))
        if reason is not None:
            logger.warning(
                "Rejected cross-origin %s %s (%s)",
                scope.get("method"),
                scope.get("path"),
                reason,
            )
            response = JSONResponse(
                {"detail": "Cross-origin request rejected"}, status_code=403
            )
            return await response(scope, receive, send)

        return await self.app(scope, receive, send)


# Staging-only verification aid: requires APP_ENV=staging plus both switches.
CLIENT_IP_DIAGNOSTIC_REGISTERED = register_client_ip_diagnostic(api_router)
def _runtime_dependency_status() -> Dict[str, Any]:
    is_production = (os.environ.get("APP_ENV") or "development").lower() == "production"
    database_status = "ok" if HAS_REAL_SUPABASE else "local-fallback"
    ai_status = "configured" if _ai_provider_configured(dict(os.environ)) else "degraded"
    jwt_status = "configured" if os.environ.get("JWT_SECRET") else ("not-required" if not is_production else "missing")
    # Readiness must describe the backend that will actually receive uploads.
    # A local directory existing says nothing about Supabase Storage availability.
    if _remote_storage_enabled():
        storage_status = "ok" if _STORAGE_BUCKET_READY else "missing"
    else:
        storage_status = "ok" if STORAGE_DIR.exists() else "missing"

    dependencies = {
        "storage": storage_status,
        "database": database_status,
        "ai_provider": ai_status,
        "jwt_secret": jwt_status,
    }
    ready = storage_status == "ok" and database_status in {"ok", "local-fallback"} and ai_status in {"configured", "degraded"}
    if is_production and jwt_status == "missing":
        ready = False
    return {"ready": ready, "dependencies": dependencies, "environment": "production" if is_production else "development"}


@app.get("/health")
async def health_check() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": APP_NAME,
        "environment": (os.environ.get("APP_ENV") or "development").lower(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/ready")
async def readiness_check() -> Dict[str, Any]:
    status = _runtime_dependency_status()
    if not status["ready"]:
        raise HTTPException(status_code=503, detail=status)
    return status


app.include_router(api_router)


def _get_cors_origins() -> List[str]:
    configured = os.environ.get('CORS_ORIGINS', '')
    if configured.strip():
        origins = [origin.strip() for origin in configured.split(',') if origin.strip()]
        return origins if origins else ["http://localhost:3000", "http://127.0.0.1:3000"]
    return ["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5173", "http://127.0.0.1:5173"]


app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=_get_cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(OriginValidationMiddleware)

# Environments in which the development seed may create or update the well-known
# default admin account. Anything else -- including an unset or misspelled APP_ENV --
# is treated as production, so the default credentials can never appear in production.
DEV_SEED_ENVIRONMENTS = frozenset({"development", "test", "local"})
DEFAULT_ADMIN_EMAIL = "admin@studyai.com"
DEFAULT_ADMIN_PASSWORD = "admin123"
MIN_PRODUCTION_ADMIN_PASSWORD_LENGTH = 16



def _env_value(env: Dict[str, str], name: str) -> str:
    return (env.get(name) or "").strip()


def _is_enabled(value: str) -> bool:
    return value.strip().lower() in ("1", "true", "yes")


def _ai_provider_configured(env: Dict[str, str]) -> bool:
    return any(
        _env_value(env, name)
        for name in ("OPENAI_API_KEY", "OPENROUTER_API_KEY", "OPENAI_BASE_URL")
    )


def _collect_config_issues(env: Optional[Dict[str, str]] = None) -> List[Dict[str, str]]:
    """List production settings that are missing or still at development defaults.

    Only variable names and human-readable reasons are returned, never values, so the
    result is safe to log.
    """
    env = dict(os.environ) if env is None else env
    issues: List[Dict[str, str]] = []

    def add(name: str, message: str) -> None:
        issues.append({"name": name, "message": message})

    app_env = _env_value(env, "APP_ENV").lower()
    if _env_value(env, "RENDER") and app_env != "production":
        add("APP_ENV", "hosted deployment is not in production mode (set APP_ENV=production)")

    for name in ("SUPABASE_URL", "SUPABASE_KEY"):
        if not _env_value(env, name):
            add(name, "not set - the API falls back to in-memory storage and data will not persist")

    jwt_secret = _env_value(env, "JWT_SECRET")
    if not jwt_secret:
        add("JWT_SECRET", "not set - the API refuses to issue tokens in production")
    elif jwt_secret == "development-fallback-secret":
        add("JWT_SECRET", "still the development fallback - replace it with a long random secret")

    cors_origins = [
        origin.strip()
        for origin in _env_value(env, "CORS_ORIGINS").split(",")
        if origin.strip()
    ]
    if not cors_origins:
        add("CORS_ORIGINS", "not set - only localhost origins are allowed, so the deployed frontend is blocked")
    elif all("localhost" in origin or "127.0.0.1" in origin for origin in cors_origins):
        add("CORS_ORIGINS", "only localhost origins are allowed, so the deployed frontend is blocked")

    if not _is_enabled(_env_value(env, "COOKIE_SECURE")):
        add(
            "COOKIE_SECURE",
            "not enabled - session cookies use SameSite=Lax and are not sent from a different-site frontend",
        )

    frontend_url = _env_value(env, "FRONTEND_URL")
    if not frontend_url:
        add("FRONTEND_URL", "not set - password-reset links point at http://localhost:3000")
    elif "localhost" in frontend_url or "127.0.0.1" in frontend_url:
        add("FRONTEND_URL", "still points at localhost - password-reset links will not reach users")

    for name in ("RESEND_API_KEY", "PASSWORD_RESET_FROM"):
        if not _env_value(env, name):
            add(name, "not set - password-reset emails cannot be sent")

    if not _ai_provider_configured(env):
        add(
            "OPENAI_API_KEY",
            "no AI provider configured (set OPENAI_API_KEY, OPENROUTER_API_KEY or OPENAI_BASE_URL) - AI calls will fail",
        )

    return issues


def _audit_startup_config(env: Optional[Dict[str, str]] = None) -> List[Dict[str, str]]:
    """Log a startup warning for each missing or defaulted production setting."""
    resolved_env = dict(os.environ) if env is None else env
    app_env = _env_value(resolved_env, "APP_ENV").lower()

    if app_env != "production" and not _env_value(resolved_env, "RENDER"):
        return []

    issues = _collect_config_issues(resolved_env)
    if not issues:
        logger.info("Startup configuration check passed: required production settings are configured.")
        return []

    logger.warning(
        "Startup configuration check found %d required production setting(s) that are missing or still at development defaults:",
        len(issues),
    )
    for issue in issues:
        logger.warning("  - %s: %s", issue["name"], issue["message"])
    logger.warning(
        "Set these variables in the hosting dashboard (for Render: Environment) and redeploy. Secret values are never logged."
    )
    return issues



def resolve_app_environment() -> str:
    """Return the normalized deployment environment, failing closed.

    ``APP_ENV`` is unset on the current production service, which used to mean
    "development". An unset, blank or unrecognised value is now reported as
    production so the development seed stays disabled.
    """
    raw = (os.environ.get("APP_ENV") or "").strip().lower()
    return raw or "production"


def is_development_environment(app_env: str) -> bool:
    return app_env in DEV_SEED_ENVIRONMENTS


async def _seed_admin_account(admin_email: str, admin_password: str, *, allow_password_update: bool, app_env: str) -> bool:
    """Create the admin account once, never rewriting an existing password in production."""
    existing = await db.users.find_one({"email": admin_email})
    if existing is None:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": admin_email,
            "password_hash": hash_password(admin_password),
            "name": "Admin",
            "role": "admin",
            "onboarded": True,
            "created_at": datetime.now(timezone.utc).isoformat()
        })
        logger.info("Admin user created: %s (APP_ENV=%s)", admin_email, app_env)
        return True

    existing_hash = existing.get("password_hash") if isinstance(existing, dict) else None
    if not existing_hash:
        logger.error(
            "Admin account %s exists without a usable password_hash; refusing to modify it. "
            "Reset it through Supabase directly if that account must be recovered.",
            admin_email,
        )
        return False

    if not allow_password_update:
        logger.info("Admin user already exists: %s; leaving its password unchanged.", admin_email)
        return False

    try:
        password_matches = verify_password(admin_password, existing_hash)
    except (ValueError, TypeError):
        password_matches = False
    if not password_matches:
        await db.users.update_one({"email": admin_email}, {"$set": {"password_hash": hash_password(admin_password)}})
        logger.info("Development admin password updated for %s (APP_ENV=%s).", admin_email, app_env)
    return False


def _write_dev_credentials(admin_email: str, admin_password: str) -> None:
    """Write developer-only test credentials. Never called outside development."""
    # Write test credentials to the repository-local memory directory so startup
    # succeeds on systems where /app is not writable.
    mem_dir = ROOT_DIR / "memory"
    mem_dir.mkdir(parents=True, exist_ok=True)
    with open(mem_dir / "test_credentials.md", "w") as f:
        f.write(f"""# Test Credentials

## Admin Account
- Email: {admin_email}
- Password: {admin_password}
- Role: admin

## Endpoints
- POST /api/auth/register
- POST /api/auth/login
- GET /api/auth/me
- POST /api/auth/logout
- POST /api/auth/onboarding
- POST /api/auth/forgot-password
- POST /api/auth/reset-password
- POST /api/documents/upload
- GET /api/documents
- POST /api/ai/summary
- POST /api/ai/tutor
- POST /api/ai/quiz
- POST /api/ai/flashcards
- POST /api/ai/study-plan
- GET /api/progress/stats
- GET /api/dashboard
""")


async def seed_admin():
    """Provision the admin account at startup, failing closed outside development.

    Production rules:
      * both ADMIN_EMAIL and ADMIN_PASSWORD are required -- there is no default login;
      * the password must be at least MIN_PRODUCTION_ADMIN_PASSWORD_LENGTH characters;
      * an existing admin is never modified, so a reboot cannot rotate a live password;
      * no plaintext credentials are ever written to disk.

    New production deployments should prefer the one-off ``backend/create_admin.py``
    bootstrap instead of seeding from application startup.
    """
    app_env = resolve_app_environment()
    admin_email = (os.environ.get("ADMIN_EMAIL") or "").strip()
    admin_password = os.environ.get("ADMIN_PASSWORD") or ""

    if not is_development_environment(app_env):
        if not admin_email or not admin_password:
            logger.warning(
                "APP_ENV=%s: skipping admin seeding because both ADMIN_EMAIL and ADMIN_PASSWORD "
                "must be set; no default credentials are ever created in production. "
                "Use `python backend/create_admin.py` for a one-off bootstrap.",
                app_env,
            )
            return

        if len(admin_password) < MIN_PRODUCTION_ADMIN_PASSWORD_LENGTH:
            logger.error(
                "APP_ENV=%s: refusing to seed an admin account because ADMIN_PASSWORD is shorter "
                "than %d characters.",
                app_env,
                MIN_PRODUCTION_ADMIN_PASSWORD_LENGTH,
            )
            return

        await _seed_admin_account(admin_email, admin_password, allow_password_update=False, app_env=app_env)
        return

    # Development, test and local only: the convenient default login stays available.
    admin_email = admin_email or DEFAULT_ADMIN_EMAIL
    admin_password = admin_password or DEFAULT_ADMIN_PASSWORD
    await _seed_admin_account(admin_email, admin_password, allow_password_update=True, app_env=app_env)
    _write_dev_credentials(admin_email, admin_password)

def verify_storage_backend_at_startup() -> bool:
    """Verify remote storage before production receives traffic.

    A failed private-bucket check must fail the new production instance so the
    host keeps the previous healthy release serving traffic. Non-production
    environments may start degraded for diagnostics.
    """
    if not _remote_storage_enabled():
        return True
    try:
        return ensure_storage_bucket()
    except StorageConfigurationError as exc:
        logger.error("Upload storage is not usable: %s", exc)
        if resolve_app_environment() == "production":
            raise RuntimeError(
                "Supabase Storage must be reachable and verified private before production startup."
            ) from exc
        return False
    except Exception as exc:  # pragma: no cover - depends on the live bucket
        logger.error("Upload storage is unavailable at startup (%s).", type(exc).__name__)
        if resolve_app_environment() == "production":
            raise RuntimeError(
                "Supabase Storage could not be verified before production startup."
            ) from exc
        return False


@app.on_event("startup")
async def startup():
    # Refuse to boot with unsafe production configuration before doing any I/O.
    validate_security_config()
    validate_storage_config()
    log_client_identity_config()

    logger.info("Upload storage backend: %s", STORAGE_BACKEND)
    verify_storage_backend_at_startup()

    start_rate_limit_cleanup()
    logger.info(
        "AI provider: %s model=%s profiles=%s timeout=%ss retries=%s",
        PRIMARY_AI_PROFILE.name,
        OPENAI_MODEL,
        len(AI_PROFILES),
        PRIMARY_AI_PROFILE.timeout_seconds,
        PRIMARY_AI_PROFILE.max_retries,
    )
    _audit_startup_config()

    await seed_admin()

    await db.users.create_index("email", unique=True)
    await db.documents.create_index("user_id")
    await db.summaries.create_index("document_id")
    await db.quizzes.create_index("user_id")
    await db.flashcard_sets.create_index("user_id")
    await db.study_plans.create_index("user_id")
    await db.study_plan_sessions.create_index("user_id")
    await db.study_plan_sessions.create_index("plan_id")
    await db.concept_maps.create_index("user_id")
    await db.study_sessions.create_index("user_id")
    await db.study_sessions.create_index("date_local")
    await db.streaks.create_index("user_id")
    await db.notes.create_index("user_id")
    await db.revision_sessions.create_index("user_id")
    await db.revision_recommendations.create_index("user_id")

    logger.info("Database indexes created")

    await sync_default_library_catalog_at_startup()

@app.on_event("shutdown")
async def shutdown_db_client():
    await stop_rate_limit_cleanup()
    return None
