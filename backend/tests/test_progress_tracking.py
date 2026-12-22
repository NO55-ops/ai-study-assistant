"""Study progress and streak tests for the progress tracking endpoints.

Two layers are covered:

* the pure aggregate helpers (``_study_session_duration_minutes``,
  ``calculate_streak_summary``, ``build_daily_goal_progress`` and
  ``build_weekly_activity_summary``) with fixed clocks, so results never depend
  on when the suite runs; and
* the real endpoint functions (``/progress/log-activity``, ``/progress/summary``,
  ``/progress/stats``, ``/progress/daily-goal``) driven through an in-memory
  stand-in for the Supabase collections, which proves that logged study time is
  persisted and stays accurate when it is read back.
"""
import asyncio
import importlib.util
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)


# ---------------------------------------------------------------------------
# In-memory stand-ins for the Supabase collections used by the progress routes
# ---------------------------------------------------------------------------
def _matches(row, query):
    return all(row.get(field) == value for field, value in (query or {}).items())


class _FakeCursor:
    """Mirrors the chained query object returned by SupabaseCollection.find()."""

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

    def find(self, query=None, projection=None):
        return _FakeCursor([row for row in self.rows if _matches(row, query)])

    async def insert_one(self, document):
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
        for name in ("users", "documents", "quizzes", "flashcard_sets", "study_sessions", "streaks", "notes"):
            setattr(self, name, _FakeCollection(name))

    def ensure_user(self, user):
        """Seed the account row, as the real database always has one for a signed-in user."""
        if not any(row.get("id") == user.get("id") for row in self.users.rows):
            self.users.rows.append(dict(user))


def _iso(moment):
    return moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _session_payload(started_at, minutes, session_type="study"):
    return {
        "started_at": _iso(started_at),
        "ended_at": _iso(started_at + timedelta(minutes=minutes)),
        "duration_minutes": minutes,
        "session_type": session_type,
    }


def _utc_today():
    return datetime.now(timezone.utc).date()


def _today_at(hour, minute=0):
    return datetime.now(timezone.utc).replace(hour=hour, minute=minute, second=0, microsecond=0)


class _ProgressEnv:
    """Drives the progress endpoints against a shared in-memory store."""

    def __init__(self, db, monkeypatch):
        self.db = db
        self._monkeypatch = monkeypatch

    def login_as(self, user):
        self.db.ensure_user(user)
        self._monkeypatch.setattr(backend_server, "get_current_user", AsyncMock(return_value=dict(user)))

    def log_activity(self, payload):
        return asyncio.run(backend_server.log_activity(None, payload))

    def summary(self):
        return asyncio.run(backend_server.get_progress_summary(None))

    def stats(self):
        return asyncio.run(backend_server.get_progress_stats(None))

    def set_daily_goal(self, minutes):
        return asyncio.run(backend_server.update_daily_goal(None, {"daily_goal_minutes": minutes}))

    def stored_rows(self, table):
        return list(getattr(self.db, table).rows)


@pytest.fixture
def progress_env(monkeypatch):
    db = _FakeDb()
    monkeypatch.setattr(backend_server, "db", db)
    env = _ProgressEnv(db, monkeypatch)
    env.login_as({"id": "u-1", "timezone": "UTC", "daily_study_goal": 60})
    return env


# ---------------------------------------------------------------------------
# Weekly activity summary (pure)
# ---------------------------------------------------------------------------
def test_weekly_summary_totals_active_days_and_goals_for_the_last_seven_days():
    sessions = [
        {"date_local": "2026-10-18", "duration_minutes": 30},
        {"date_local": "2026-10-19", "duration_minutes": 60},
        {"date_local": "2026-10-23", "duration_minutes": 45},
    ]

    summary = backend_server.build_weekly_activity_summary(
        sessions=sessions, timezone_name="UTC", today_iso="2026-10-23", daily_goal_minutes=60
    )

    assert summary["start_date"] == "2026-10-17"
    assert summary["end_date"] == "2026-10-23"
    assert summary["total_days"] == 7
    assert summary["total_minutes"] == 135
    assert summary["active_days"] == 3
    assert summary["average_minutes_per_active_day"] == 45
    assert summary["goal_days_met"] == 1
    assert summary["weekly_goal_minutes"] == 420
    assert summary["goal_percent"] == 32
    assert summary["best_day"] == {"date": "2026-10-19", "day": "Mon", "minutes": 60}


def test_weekly_summary_ignores_sessions_outside_the_window_but_keeps_the_boundary_day():
    sessions = [
        {"date_local": "2026-10-16", "duration_minutes": 120},
        {"date_local": "2026-10-17", "duration_minutes": 20},
        {"date_local": "2026-10-24", "duration_minutes": 90},
        {"date_local": "2026-09-30", "duration_minutes": 45},
    ]

    summary = backend_server.build_weekly_activity_summary(
        sessions=sessions, timezone_name="UTC", today_iso="2026-10-23", daily_goal_minutes=60
    )

    assert summary["total_minutes"] == 20
    assert summary["active_days"] == 1
    assert summary["best_day"] == {"date": "2026-10-17", "day": "Sat", "minutes": 20}


def test_weekly_summary_is_empty_without_sessions_and_without_a_duration():
    empty = backend_server.build_weekly_activity_summary(sessions=[], timezone_name="UTC", today_iso="2026-10-23")

    assert empty["total_minutes"] == 0
    assert empty["active_days"] == 0
    assert empty["goal_days_met"] == 0
    assert empty["goal_percent"] == 0
    assert empty["average_minutes_per_active_day"] == 0
    assert empty["best_day"] is None

    derived = backend_server.build_weekly_activity_summary(
        sessions=[
            {"date_local": "2026-10-23", "started_at": "2026-10-23T09:00:00Z", "ended_at": "2026-10-23T09:40:00Z"},
            {"date_local": "2026-10-22", "duration_minutes": "not-a-number"},
            {"date_local": "2026-10-21", "duration_minutes": None},
        ],
        timezone_name="UTC",
        today_iso="2026-10-23",
        daily_goal_minutes=60,
    )

    assert derived["total_minutes"] == 40
    assert derived["active_days"] == 1


def test_weekly_summary_caps_goal_percent_at_one_hundred():
    summary = backend_server.build_weekly_activity_summary(
        sessions=[{"date_local": "2026-10-23", "duration_minutes": 600}],
        timezone_name="UTC",
        today_iso="2026-10-23",
        daily_goal_minutes=15,
    )

    assert summary["weekly_goal_minutes"] == 105
    assert summary["total_minutes"] == 600
    assert summary["goal_percent"] == 100
    assert summary["goal_days_met"] == 1


def test_session_duration_helper_handles_stored_derived_and_invalid_values():
    assert backend_server._study_session_duration_minutes({"duration_minutes": 45}) == 45
    assert backend_server._study_session_duration_minutes({"duration_minutes": "30"}) == 30
    assert backend_server._study_session_duration_minutes(
        {"started_at": "2026-10-23T09:00:00Z", "ended_at": "2026-10-23T09:45:00Z"}
    ) == 45
    assert backend_server._study_session_duration_minutes({"duration_minutes": None}) == 0
    assert backend_server._study_session_duration_minutes({"duration_minutes": "oops"}) == 0
    assert backend_server._study_session_duration_minutes({"duration_minutes": 10, "started_at": "broken", "ended_at": "broken"}) == 10
    assert backend_server._study_session_duration_minutes(None) == 0


# ---------------------------------------------------------------------------
# Persistence and end-to-end behaviour through the endpoints
# ---------------------------------------------------------------------------
def test_logged_session_is_persisted_and_read_back_identically(progress_env):
    response = progress_env.log_activity(_session_payload(_today_at(0, 30), 30, session_type="Quiz practice"))

    stored = progress_env.stored_rows("study_sessions")
    assert len(stored) == 1
    assert stored[0]["user_id"] == "u-1"
    assert stored[0]["duration_minutes"] == 30
    assert stored[0]["session_type"] == "Quiz practice"
    assert stored[0]["date_local"] == _utc_today().isoformat()

    assert response["session"]["duration_minutes"] == 30

    # Reading the summary again is what a page refresh or a new login does: the
    # numbers must come from the stored rows, not from in-memory state.
    reloaded = progress_env.summary()
    assert reloaded["weekly_summary"]["total_minutes"] == 30
    assert reloaded["weekly_summary"]["active_days"] == 1
    assert reloaded["total_minutes"] == 30
    assert reloaded["current_streak"] == 1
    assert reloaded["longest_streak"] == 1
    assert reloaded["daily_goal"]["minutes_completed"] == 30
    assert reloaded["daily_goal"]["minutes_remaining"] == 30
    assert reloaded["daily_goal"]["progress_percent"] == 50
    assert reloaded["daily_goal"]["goal_reached"] is False
    assert reloaded["daily_goal"]["day"] == _utc_today().isoformat()

    stats = progress_env.stats()
    assert stats["current_streak"] == 1
    assert stats["longest_streak"] == 1
    assert stats["total_study_minutes"] == 30
    assert stats["weekly_summary"]["total_minutes"] == 30


def test_summary_matches_a_recomputation_from_the_stored_rows(progress_env):
    progress_env.log_activity(_session_payload(_today_at(0, 10), 30))
    progress_env.log_activity(_session_payload(_today_at(2, 0), 15))

    summary = progress_env.summary()
    recomputed = backend_server.build_weekly_activity_summary(
        sessions=progress_env.stored_rows("study_sessions"),
        timezone_name="UTC",
        today_iso=_utc_today().isoformat(),
        daily_goal_minutes=60,
    )

    assert summary["weekly_summary"] == recomputed
    assert summary["weekly_summary"]["total_minutes"] == 45
    assert summary["weekly_summary"]["active_days"] == 1


def test_automatic_tracker_payload_is_accepted_and_counted(progress_env):
    """The study timer sends millisecond ISO timestamps in five-minute blocks."""
    ended_at = _today_at(1, 0)
    started_at = ended_at - timedelta(minutes=5)
    stored = progress_env.log_activity(
        {
            "started_at": started_at.isoformat().replace("+00:00", "Z"),
            "ended_at": ended_at.isoformat().replace("+00:00", "Z"),
            "duration_minutes": 5,
            "session_type": "Flashcard review",
            "note": "Recorded automatically while studying",
        }
    )

    assert stored["session"]["duration_minutes"] == 5
    assert progress_env.stored_rows("study_sessions")[0]["session_type"] == "Flashcard review"
    assert progress_env.summary()["weekly_summary"]["total_minutes"] == 5

    # A later five-minute block is a new session, not a duplicate of this one.
    progress_env.log_activity(
        {
            "started_at": ended_at.isoformat().replace("+00:00", "Z"),
            "ended_at": (ended_at + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
            "duration_minutes": 5,
            "session_type": "Flashcard review",
        }
    )
    assert progress_env.summary()["weekly_summary"]["total_minutes"] == 10
    assert progress_env.summary()["weekly_summary"]["active_days"] == 1


def test_duplicate_session_window_is_rejected_without_double_counting(progress_env):
    payload = _session_payload(_today_at(1, 0), 30)
    progress_env.log_activity(payload)

    with pytest.raises(backend_server.HTTPException) as excinfo:
        progress_env.log_activity(payload)
    assert excinfo.value.status_code == 409

    assert len(progress_env.stored_rows("study_sessions")) == 1
    assert progress_env.summary()["weekly_summary"]["total_minutes"] == 30


def test_progress_is_isolated_per_user_after_switching_accounts(progress_env):
    progress_env.login_as({"id": "u-1", "timezone": "UTC", "daily_study_goal": 60})
    progress_env.log_activity(_session_payload(_today_at(0, 15), 30))

    progress_env.login_as({"id": "u-2", "timezone": "UTC", "daily_study_goal": 60})
    fresh_user_summary = progress_env.summary()
    assert fresh_user_summary["total_minutes"] == 0
    assert fresh_user_summary["current_streak"] == 0
    assert fresh_user_summary["daily_goal"]["minutes_completed"] == 0

    progress_env.log_activity(_session_payload(_today_at(3, 0), 45))
    assert progress_env.summary()["total_minutes"] == 45

    progress_env.login_as({"id": "u-1", "timezone": "UTC", "daily_study_goal": 60})
    first_user_summary = progress_env.summary()
    assert first_user_summary["total_minutes"] == 30
    assert first_user_summary["weekly_summary"]["total_minutes"] == 30


def test_session_is_attributed_to_the_users_local_day(progress_env):
    new_york = ZoneInfo("America/New_York")
    progress_env.login_as({"id": "u-1", "timezone": "America/New_York", "daily_study_goal": 60})

    started_at = _today_at(1, 0)
    progress_env.log_activity(_session_payload(started_at, 30))

    expected_local_day = started_at.astimezone(new_york).date().isoformat()
    stored = progress_env.stored_rows("study_sessions")
    assert stored[0]["date_local"] == expected_local_day

    summary = progress_env.summary()
    today_local = datetime.now(new_york).date().isoformat()
    assert summary["weekly_summary"]["end_date"] == today_local
    # 01:00 UTC is still the previous local day in New York, but inside the week window.
    assert summary["weekly_summary"]["total_minutes"] == 30
    assert date.fromisoformat(summary["weekly_summary"]["start_date"]) == date.fromisoformat(today_local) - timedelta(days=6)


def test_weekly_summary_excludes_old_and_other_day_sessions(progress_env):
    today = _utc_today()
    progress_env.log_activity(_session_payload(datetime.combine(today - timedelta(days=9), datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=9), 60))
    progress_env.log_activity(_session_payload(datetime.combine(today - timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=9), 20))

    summary = progress_env.summary()
    assert summary["total_minutes"] == 80
    assert summary["weekly_summary"]["total_minutes"] == 20
    assert summary["weekly_summary"]["active_days"] == 1
    assert summary["longest_streak"] == 1


def test_daily_goal_update_persists_and_recomputes_progress(progress_env):
    progress_env.log_activity(_session_payload(_today_at(0, 30), 30))

    response = progress_env.set_daily_goal(120)
    assert response["daily_goal_minutes"] == 120
    assert response["summary"]["daily_goal"]["goal_minutes"] == 120
    assert response["summary"]["daily_goal"]["minutes_remaining"] == 90
    assert response["summary"]["daily_goal"]["progress_percent"] == 25
    assert response["summary"]["weekly_summary"]["weekly_goal_minutes"] == 840

    stored_user = progress_env.stored_rows("users")
    assert stored_user and stored_user[0]["daily_study_goal"] == 120

    reloaded = progress_env.summary()
    assert reloaded["daily_goal"]["goal_minutes"] == 120
    assert reloaded["daily_goal"]["minutes_completed"] == 30
    assert reloaded["weekly_summary"]["goal_days_met"] == 0


def test_daily_goal_update_rejects_out_of_range_values(progress_env):
    for invalid in (5, 0, -30, 5000, "not-a-number", None):
        with pytest.raises(backend_server.HTTPException) as excinfo:
            progress_env.set_daily_goal(invalid)
        assert excinfo.value.status_code == 400

    assert progress_env.summary()["daily_goal"]["goal_minutes"] == 60
