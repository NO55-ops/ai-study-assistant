"""Pure planner and calendar logic.

No database, HTTP or model calls live here, so the date maths, plan validation
and reschedule algorithm can be tested with fixed dates.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

DAY_NAMES = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAY_INDEX = {name: index for index, name in enumerate(DAY_NAMES)}
DAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

DEFAULT_DAILY_MINUTES = 60
MIN_DAILY_MINUTES = 15
MAX_DAILY_MINUTES = 720
MAX_WEEKS = 12
MAX_TASKS_PER_DAY = 6
MIN_TASK_MINUTES = 10
MAX_TASK_MINUTES = 180
MIN_SESSION_MINUTES = 5
MAX_SESSION_MINUTES = 480
SESSION_GAP_MINUTES = 10
WEEKDAY_START = time(16, 0)
WEEKEND_START = time(10, 0)
MAX_PLAN_WEEKS = 8


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_date(value: Any, field: str = "date") -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value or "").strip()
    if not raw:
        raise ValueError(f"{field} is required.")
    try:
        return date.fromisoformat(raw[:10])
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO date (YYYY-MM-DD).") from exc


def parse_datetime(value: Any, field: str = "time") -> datetime:
    if isinstance(value, datetime):
        parsed = value
    else:
        raw = str(value or "").strip()
        if not raw:
            raise ValueError(f"{field} is required.")
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise ValueError(f"{field} must be an ISO timestamp.") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def next_monday(today: Optional[date] = None) -> date:
    current = today or utc_now().date()
    return current + timedelta(days=(7 - current.weekday()) % 7)


def _parse_clock(value: Any) -> Optional[time]:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        hours, minutes = raw.split(":")[:2]
        parsed = time(int(hours), int(minutes))
    except (TypeError, ValueError):
        return None
    return parsed if 0 <= parsed.hour <= 23 and 0 <= parsed.minute <= 59 else None


def _coerce_minutes(value: Any, default: int = 30) -> int:
    try:
        parsed = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(MIN_TASK_MINUTES, min(MAX_TASK_MINUTES, parsed))


def _clean_text(value: Any, limit: int = 120) -> str:
    return str(value or "").replace("\n", " ").strip()[:limit]


def _day_entries(week: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = week.get("days")
    if isinstance(raw, dict):
        entries = []
        for name, tasks in raw.items():
            entries.append({"day": name, "tasks": tasks})
        return entries
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    return []


def _task_entries(day: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = day.get("tasks")
    return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []


def validate_plan_data(
    payload: Any,
    daily_study_time: int = DEFAULT_DAILY_MINUTES,
    start_date: Optional[Any] = None,
) -> Dict[str, Any]:
    """Normalise a generated plan and drop tasks that cannot be scheduled.

    A task is dropped when it has no subject/topic, when its duration is
    unusable, or when it would push the day past the student's available time.
    Dropping is reported in ``warnings``; the caller must not hide it.
    """
    if not isinstance(payload, dict):
        raise ValueError("The study plan must be a JSON object.")

    daily = max(MIN_DAILY_MINUTES, min(MAX_DAILY_MINUTES, int(daily_study_time or DEFAULT_DAILY_MINUTES)))
    start = parse_date(start_date, "start_date") if start_date else next_monday()
    if start.weekday() != 0:
        start = start - timedelta(days=start.weekday())

    raw_weeks = payload.get("weeks")
    if not isinstance(raw_weeks, list) or not raw_weeks:
        raise ValueError("The plan did not include any weeks.")

    warnings: List[str] = []
    weeks: List[Dict[str, Any]] = []

    for week_index, raw_week in enumerate(raw_weeks[:MAX_WEEKS]):
        if not isinstance(raw_week, dict):
            continue
        days: List[Dict[str, Any]] = []
        for day_entry in _day_entries(raw_week)[:7]:
            name = str(day_entry.get("day") or "").strip().lower()
            if name not in DAY_INDEX:
                continue
            used_minutes = 0
            tasks: List[Dict[str, Any]] = []
            for task in _task_entries(day_entry)[:MAX_TASKS_PER_DAY]:
                subject = _clean_text(task.get("subject"), 80)
                topic = _clean_text(task.get("topic"), 120)
                if not subject and not topic:
                    warnings.append(f"Dropped an unnamed task in week {week_index + 1}.")
                    continue
                duration = _coerce_minutes(task.get("duration_minutes"))
                if used_minutes + duration > daily:
                    warnings.append(
                        f"Dropped a {duration}-minute task on {name.title()} in week "
                        f"{week_index + 1}: it exceeds the {daily}-minute daily budget."
                    )
                    continue
                used_minutes += duration
                tasks.append({
                    "subject": subject or "Study",
                    "topic": topic or subject or "General revision",
                    "duration_minutes": duration,
                    "task_type": _clean_text(task.get("task_type") or "review", 30).lower(),
                    "start_time": str(task.get("start_time") or "").strip()[:5] or None,
                    "notes": _clean_text(task.get("notes"), 300),
                    "title": _clean_text(task.get("title"), 140),
                })
            if tasks:
                days.append({"day": name, "tasks": tasks})
        if days:
            weeks.append({
                "week_number": int(raw_week.get("week_number") or week_index + 1),
                "days": days,
            })

    if not weeks:
        raise ValueError(
            "The plan did not include any usable study sessions. Try generating again."
        )

    return {
        "start_date": start.isoformat(),
        "daily_study_time": daily,
        "weeks": weeks,
        "warnings": warnings,
    }


def _default_start(day: date) -> datetime:
    clock = WEEKDAY_START if day.weekday() < 5 else WEEKEND_START
    return datetime.combine(day, clock, tzinfo=timezone.utc)


def build_session_rows(
    plan_id: str,
    user_id: str,
    plan_data: Dict[str, Any],
    now: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    """Turn a validated plan into stable session rows.

    ``dedupe_key`` is based on plan, week, day and task position, never on the
    clock, so approving a plan twice cannot create a second calendar entry.
    """
    moment = (now or utc_now()).astimezone(timezone.utc)
    start = parse_date(plan_data.get("start_date"), "start_date")
    rows: List[Dict[str, Any]] = []

    for week_index, week in enumerate(plan_data.get("weeks") or []):
        for day_entry in week.get("days") or []:
            name = str(day_entry.get("day") or "").strip().lower()
            if name not in DAY_INDEX:
                continue
            day_date = start + timedelta(days=week_index * 7 + DAY_INDEX[name])
            cursor = _default_start(day_date)
            for task_index, task in enumerate(day_entry.get("tasks") or []):
                duration = _coerce_minutes(task.get("duration_minutes"))
                requested = _parse_clock(task.get("start_time"))
                if requested is not None:
                    candidate = datetime.combine(day_date, requested, tzinfo=timezone.utc)
                    if candidate >= cursor:
                        cursor = candidate
                end = cursor + timedelta(minutes=duration)
                subject = _clean_text(task.get("subject") or "Study", 80)
                topic = _clean_text(task.get("topic") or "General revision", 120)
                title = _clean_text(task.get("title"), 140) or f"{subject}: {topic}"
                rows.append({
                    "id": str(uuid.uuid4()),
                    "user_id": str(user_id),
                    "plan_id": str(plan_id),
                    "dedupe_key": f"plan:{plan_id}:w{week_index + 1}:d{name}:t{task_index}",
                    "subject": subject,
                    "topic": topic,
                    "title": title[:140],
                    "notes": _clean_text(task.get("notes"), 300),
                    "start_at": iso_utc(cursor),
                    "end_at": iso_utc(end),
                    "duration_minutes": duration,
                    "status": "planned",
                    "source": "plan",
                    "completed_at": None,
                    "created_at": iso_utc(moment),
                    "updated_at": iso_utc(moment),
                })
                cursor = end + timedelta(minutes=SESSION_GAP_MINUTES)
    return rows


def effective_status(session: Dict[str, Any], now: Optional[datetime] = None) -> str:
    status = str(session.get("status") or "planned").lower()
    if status in {"planned", "rescheduled"}:
        try:
            if parse_datetime(session.get("end_at")) < (now or utc_now()):
                return "missed"
        except ValueError:
            return status
    return status


def overlaps(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    return start_a < end_b and start_b < end_a


def reschedule_plan(
    sessions: Iterable[Dict[str, Any]],
    *,
    from_date: date,
    daily_minutes: int = DEFAULT_DAILY_MINUTES,
    now: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    """Propose new times for unfinished sessions, preserving their order.

    Completed and cancelled sessions are never in the input. The returned list
    contains only sessions whose times actually change, and each item carries
    the ``updated_at`` the client must echo when applying, so a concurrent edit
    is not silently overwritten.
    """
    moment = (now or utc_now()).astimezone(timezone.utc)
    budget = max(MIN_DAILY_MINUTES, min(MAX_DAILY_MINUTES, int(daily_minutes or DEFAULT_DAILY_MINUTES)))
    eligible = [
        row for row in sessions
        if str(row.get("status") or "planned").lower() in {"planned", "missed", "rescheduled"}
        and row.get("start_at") and row.get("end_at")
    ]
    eligible.sort(key=lambda row: str(row.get("start_at")))

    cursor_day = max(from_date, moment.date())
    cursor = _default_start(cursor_day)
    if cursor <= moment:
        cursor_day += timedelta(days=1)
        cursor = _default_start(cursor_day)
    used_minutes = 0
    changes: List[Dict[str, Any]] = []

    for row in eligible:
        try:
            duration = int(row.get("duration_minutes") or 30)
        except (TypeError, ValueError):
            duration = 30
        duration = max(MIN_SESSION_MINUTES, min(MAX_SESSION_MINUTES, duration))

        if used_minutes and used_minutes + duration > budget:
            cursor_day += timedelta(days=1)
            cursor = _default_start(cursor_day)
            used_minutes = 0
        if cursor <= moment:
            cursor_day += timedelta(days=1)
            cursor = _default_start(cursor_day)
            used_minutes = 0

        new_start = cursor
        new_end = new_start + timedelta(minutes=duration)
        used_minutes += duration
        cursor = new_end + timedelta(minutes=SESSION_GAP_MINUTES)

        old_start = parse_datetime(row.get("start_at"))
        old_end = parse_datetime(row.get("end_at"))
        if old_start == new_start and old_end == new_end:
            continue
        changes.append({
            "id": row.get("id"),
            "subject": row.get("subject"),
            "topic": row.get("topic"),
            "title": row.get("title"),
            "previous_start_at": row.get("start_at"),
            "start_at": iso_utc(new_start),
            "end_at": iso_utc(new_end),
            "expected_updated_at": row.get("updated_at"),
        })
    return changes
