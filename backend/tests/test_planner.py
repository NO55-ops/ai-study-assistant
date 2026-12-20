"""Planner, calendar and reschedule tests.

The pure date/validation helpers are tested directly, and the endpoints are
driven through an in-memory stand-in for Supabase. No migration or network is
required; the SQL itself is covered by test_planner_sql.py.
"""
import asyncio
import importlib.util
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import planner

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_planner", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)

USER = {"id": "u-1", "email": "student@example.com", "timezone": "UTC"}
OTHER = {"id": "u-2", "email": "other@example.com", "timezone": "UTC"}
MONDAY = date(2030, 1, 7)


def _matches(row, query):
    return all(row.get(field) == value for field, value in (query or {}).items())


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
        stored = dict(document)
        key = (stored.get("user_id"), stored.get("dedupe_key"))
        if stored.get("dedupe_key") and any(
            (row.get("user_id"), row.get("dedupe_key")) == key for row in self.rows
        ):
            raise RuntimeError("duplicate key value violates unique constraint")
        self.rows.append(stored)
        return dict(stored)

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

    async def count_documents(self, query=None):
        return len([row for row in self.rows if _matches(row, query)])


class _Db:
    def __init__(self):
        for name in ("users", "study_plans", "study_plan_sessions", "quiz_results"):
            setattr(self, name, _Collection(name))


@pytest.fixture
def env(monkeypatch):
    db = _Db()
    db.users.rows.append(dict(USER))
    monkeypatch.setattr(backend_server, "db", db)
    monkeypatch.setattr(backend_server, "get_current_user", AsyncMock(return_value=dict(USER)))
    return db


def _plan_payload():
    return {
        "weeks": [
            {
                "week_number": 1,
                "days": [
                    {
                        "day": "Monday",
                        "tasks": [
                            {"subject": "Mathematics", "topic": "Quadratics", "duration_minutes": 40},
                            {"subject": "Physics", "topic": "Forces", "duration_minutes": 30},
                        ],
                    },
                    {
                        "day": "Wednesday",
                        "tasks": [
                            {"subject": "Biology", "topic": "Cells", "duration_minutes": 30, "start_time": "17:30"},
                        ],
                    },
                ],
            }
        ]
    }


def _stored_plan(db, plan_id="plan-1", daily=60, start="2030-01-07"):
    plan_data = planner.validate_plan_data(_plan_payload(), daily, start)
    plan_data.update({
        "daily_study_time": daily,
        "exam_dates": [{"date": "2030-02-01", "subject": "Mathematics"}],
        "status": "draft",
    })
    db.study_plans.rows.append({
        "id": plan_id,
        "user_id": USER["id"],
        "plan_data": plan_data,
        "created_at": "2029-12-01T10:00:00Z",
    })
    return plan_data


def _session(db, session_id, start_at, minutes=30, status="planned", user_id=USER["id"], plan_id="plan-1"):
    row = {
        "id": session_id,
        "user_id": user_id,
        "plan_id": plan_id,
        "dedupe_key": f"seed:{session_id}",
        "subject": "Mathematics",
        "topic": "Quadratics",
        "title": "Mathematics: Quadratics",
        "notes": "",
        "start_at": start_at,
        "end_at": start_at,
        "duration_minutes": minutes,
        "status": status,
        "source": "plan",
        "completed_at": None,
        "created_at": "2029-12-01T10:00:00Z",
        "updated_at": "2029-12-01T10:00:00Z",
    }
    # Build a real end timestamp from the ISO start.
    parsed = planner.parse_datetime(start_at)
    row["end_at"] = planner.iso_utc(parsed.replace(microsecond=0) + timedelta(minutes=minutes))
    db.study_plan_sessions.rows.append(row)
    return row


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------
def test_validation_maps_days_and_drops_over_budget_tasks():
    normalized = planner.validate_plan_data(_plan_payload(), daily_study_time=60, start_date="2030-01-09")

    assert normalized["start_date"] == "2030-01-07"  # clamped to Monday
    day_names = [day["day"] for day in normalized["weeks"][0]["days"]]
    assert day_names == ["monday", "wednesday"]
    monday_tasks = normalized["weeks"][0]["days"][0]["tasks"]
    assert len(monday_tasks) == 1
    assert monday_tasks[0]["subject"] == "Mathematics"
    assert any("exceeds the 60-minute" in warning for warning in normalized["warnings"])


def test_validation_rejects_an_empty_plan():
    with pytest.raises(ValueError):
        planner.validate_plan_data({"weeks": []}, 60, "2030-01-07")


def test_session_rows_are_dated_from_the_plan_start_and_have_stable_keys():
    normalized = planner.validate_plan_data(_plan_payload(), 60, "2030-01-07")
    rows = planner.build_session_rows("plan-1", "u-1", normalized)

    assert [row["start_at"][:10] for row in rows] == ["2030-01-07", "2030-01-09"]
    assert rows[0]["start_at"].endswith("16:00:00Z")
    assert rows[1]["start_at"].endswith("17:30:00Z")
    assert rows[0]["dedupe_key"] == "plan:plan-1:w1:dmonday:t0"

    again = planner.build_session_rows("plan-1", "u-1", normalized)
    assert [row["dedupe_key"] for row in again] == [row["dedupe_key"] for row in rows]


def test_effective_status_marks_past_planned_sessions_as_missed():
    now = datetime(2030, 1, 8, tzinfo=timezone.utc)
    assert planner.effective_status(
        {"status": "planned", "end_at": "2030-01-07T17:00:00Z"}, now
    ) == "missed"
    assert planner.effective_status(
        {"status": "completed", "end_at": "2030-01-07T17:00:00Z"}, now
    ) == "completed"
    assert planner.effective_status(
        {"status": "planned", "end_at": "2030-01-09T17:00:00Z"}, now
    ) == "planned"


def test_reschedule_keeps_order_and_avoids_overload():
    sessions = [
        {"id": "a", "status": "missed", "start_at": "2020-01-06T16:00:00Z", "end_at": "2020-01-06T16:40:00Z", "duration_minutes": 40, "updated_at": "t0"},
        {"id": "b", "status": "planned", "start_at": "2020-01-07T16:00:00Z", "end_at": "2020-01-07T16:40:00Z", "duration_minutes": 40, "updated_at": "t1"},
        {"id": "c", "status": "planned", "start_at": "2020-01-08T16:00:00Z", "end_at": "2020-01-08T16:40:00Z", "duration_minutes": 40, "updated_at": "t2"},
    ]

    changes = planner.reschedule_plan(
        sessions,
        from_date=date(2030, 1, 7),
        daily_minutes=60,
        now=datetime(2030, 1, 1, tzinfo=timezone.utc),
    )

    assert [change["id"] for change in changes] == ["a", "b", "c"]
    assert changes[0]["start_at"][:10] == "2030-01-07"
    # 40 + 10 + 40 exceeds the 60-minute budget, so the second session moves to
    # the next day rather than overloading the first.
    assert changes[1]["start_at"][:10] == "2030-01-08"
    per_day = {}
    for change in changes:
        per_day.setdefault(change["start_at"][:10], 0)
        per_day[change["start_at"][:10]] += 40
    assert all(minutes <= 60 for minutes in per_day.values())


# ---------------------------------------------------------------------------
# Generation and approval
# ---------------------------------------------------------------------------
def test_generation_stores_a_validated_draft(env, monkeypatch):
    monkeypatch.setattr(
        backend_server,
        "llm_generate_json",
        AsyncMock(return_value=_plan_payload()),
    )

    async def run():
        return await backend_server.generate_study_plan(
            backend_server.StudyPlanRequest(
                exam_dates=[{"date": "2030-02-01", "subject": "Mathematics"}],
                daily_study_time=60,
                start_date="2030-01-07",
            ),
            request=None,
        )

    response = asyncio.run(run())

    assert response["plan"]["plan_data"]["status"] == "draft"
    assert response["plan"]["plan_data"]["start_date"] == "2030-01-07"
    assert env.study_plans.rows[0]["plan_data"]["daily_study_time"] == 60


def test_generation_rejects_an_invalid_plan(env, monkeypatch):
    monkeypatch.setattr(
        backend_server,
        "llm_generate_json",
        AsyncMock(side_effect=backend_server.HTTPException(status_code=502, detail="bad json")),
    )

    async def run():
        return await backend_server.generate_study_plan(
            backend_server.StudyPlanRequest(daily_study_time=60, start_date="2030-01-07"),
            request=None,
        )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(run())
    assert exc_info.value.status_code == 502


def test_approval_creates_sessions_once(env):
    _stored_plan(env)

    async def run():
        return await backend_server.approve_study_plan("plan-1", request=None)

    first = asyncio.run(run())
    second = asyncio.run(run())

    assert first["created"] == 2
    assert first["skipped"] == 0
    assert second["created"] == 0
    assert second["skipped"] == 2
    assert len(env.study_plan_sessions.rows) == 2
    assert all(row["user_id"] == USER["id"] for row in env.study_plan_sessions.rows)


def test_approval_rejects_another_users_plan(env):
    _stored_plan(env)
    env.study_plans.rows[0]["user_id"] = OTHER["id"]

    async def run():
        return await backend_server.approve_study_plan("plan-1", request=None)

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(run())
    assert exc_info.value.status_code == 404


# ---------------------------------------------------------------------------
# Calendar and session editing
# ---------------------------------------------------------------------------
def test_plan_counts_include_manual_sessions_without_a_plan(env):
    _session(env, "manual", "2030-01-07T16:00:00Z", plan_id=None)

    response = asyncio.run(backend_server.get_planner_plan(request=None))

    assert response["plan"] is None
    assert response["counts"]["planned"] == 1


def test_calendar_returns_only_the_requested_window(env):
    _session(env, "inside", "2030-01-07T16:00:00Z")
    _session(env, "outside", "2030-01-20T16:00:00Z")
    _session(env, "foreign", "2030-01-08T16:00:00Z", user_id=OTHER["id"])

    response = asyncio.run(
        backend_server.get_planner_calendar(
            request=None, start="2030-01-07", end="2030-01-14"
        )
    )

    assert [row["id"] for row in response["sessions"]] == ["inside"]


def test_create_update_complete_and_delete_a_session(env):
    async def create():
        return await backend_server.create_planner_session(
            backend_server.PlannerSessionRequest(
                subject="Chemistry",
                topic="Bonding",
                start_at="2030-01-08T16:00:00Z",
                duration_minutes=45,
            ),
            request=None,
        )

    created = asyncio.run(create())
    assert created["duration_minutes"] == 45
    assert created["status"] == "planned"

    async def update():
        return await backend_server.update_planner_session(
            created["id"],
            backend_server.PlannerSessionUpdateRequest(
                topic="Covalent bonding",
                start_at="2030-01-08T17:00:00Z",
                expected_updated_at=created["updated_at"],
            ),
            request=None,
        )

    updated = asyncio.run(update())
    assert updated["topic"] == "Covalent bonding"
    assert updated["start_at"].endswith("17:00:00Z")

    completed = asyncio.run(backend_server.complete_planner_session(created["id"], request=None))
    assert completed["status"] == "completed"
    assert completed["completed_at"] is not None

    # A completed session cannot be moved.
    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(
            backend_server.update_planner_session(
                created["id"],
                backend_server.PlannerSessionUpdateRequest(start_at="2030-01-09T16:00:00Z"),
                request=None,
            )
        )
    assert exc_info.value.status_code == 409

    deleted = asyncio.run(backend_server.delete_planner_session(created["id"], request=None))
    assert deleted["deleted"] is True
    assert env.study_plan_sessions.rows == []


def test_overlapping_sessions_are_rejected(env):
    _session(env, "existing", "2030-01-07T16:00:00Z", minutes=60)

    async def run():
        return await backend_server.create_planner_session(
            backend_server.PlannerSessionRequest(
                subject="Physics",
                topic="Forces",
                start_at="2030-01-07T16:30:00Z",
                duration_minutes=30,
            ),
            request=None,
        )

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(run())
    assert exc_info.value.status_code == 409


def test_a_stale_update_is_rejected(env):
    _session(env, "s-1", "2030-01-07T16:00:00Z")

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(
            backend_server.update_planner_session(
                "s-1",
                backend_server.PlannerSessionUpdateRequest(
                    topic="Changed", expected_updated_at="not-the-stored-value"
                ),
                request=None,
            )
        )
    assert exc_info.value.status_code == 409


# ---------------------------------------------------------------------------
# Reschedule preview and apply
# ---------------------------------------------------------------------------
def test_reschedule_preview_preserves_completed_sessions(env):
    _stored_plan(env)
    _session(env, "done", "2030-01-01T16:00:00Z", status="completed")
    _session(env, "missed", "2020-01-06T16:00:00Z", status="missed")

    preview = asyncio.run(
        backend_server.preview_planner_reschedule(
            backend_server.ReschedulePreviewRequest(from_date="2030-01-07", daily_minutes=60),
            request=None,
        )
    )

    assert [change["id"] for change in preview["changes"]] == ["missed"]
    assert preview["changes"][0]["start_at"] >= "2030-01-07"


def test_reschedule_apply_moves_only_requested_sessions(env):
    _stored_plan(env)
    completed = _session(env, "done", "2030-01-01T16:00:00Z", status="completed")
    missed = _session(env, "missed", "2020-01-06T16:00:00Z", status="missed")

    result = asyncio.run(
        backend_server.apply_planner_reschedule(
            backend_server.RescheduleApplyRequest(
                changes=[
                    backend_server.RescheduleChangeRequest(
                        id="missed",
                        start_at="2030-01-07T16:00:00Z",
                        end_at="2030-01-07T16:30:00Z",
                        expected_updated_at=missed["updated_at"],
                    )
                ]
            ),
            request=None,
        )
    )

    assert result["applied"] == 1
    moved = next(row for row in env.study_plan_sessions.rows if row["id"] == "missed")
    kept = next(row for row in env.study_plan_sessions.rows if row["id"] == completed["id"])
    assert moved["status"] == "rescheduled"
    assert moved["start_at"].startswith("2030-01-07")
    assert kept["start_at"] == completed["start_at"]
    assert kept["status"] == "completed"


def test_reschedule_apply_refuses_to_move_a_completed_session(env):
    _stored_plan(env)
    _session(env, "done", "2030-01-01T16:00:00Z", status="completed")

    with pytest.raises(backend_server.HTTPException) as exc_info:
        asyncio.run(
            backend_server.apply_planner_reschedule(
                backend_server.RescheduleApplyRequest(
                    changes=[
                        backend_server.RescheduleChangeRequest(
                            id="done",
                            start_at="2030-01-07T16:00:00Z",
                            end_at="2030-01-07T16:30:00Z",
                        )
                    ]
                ),
                request=None,
            )
        )
    assert exc_info.value.status_code == 409
