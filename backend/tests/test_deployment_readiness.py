"""Static guards for the Wave 3 deployment artifacts.

The deployment files are the ones that must never drift silently: the preflight
must stay read-only, the table-creation migration must stay additive, and the
runbook must keep the key switch ahead of the migration that revokes anon
EXECUTE. These tests pin those properties without needing a database.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "migrations"
REQUIRED_TABLES_SQL = MIGRATIONS / "20261124_003_required_tables.sql"
CREATE_TABLES_SQL = MIGRATIONS / "20261124_004_create_wave3_tables.sql"
PREFLIGHT_SCRIPT = ROOT / "tests" / "deployment_preflight.sh"
CHECKLIST = ROOT.parent / "DEPLOYMENT_CHECKLIST.md"

ALL_TABLES = [
    "users",
    "documents",
    "summaries",
    "quizzes",
    "flashcard_sets",
    "study_plans",
    "streaks",
    "notes",
    "question_sets",
    "question_set_questions",
    "study_sessions",
    "quiz_results",
    "revision_sessions",
    "revision_recommendations",
    "library_qualifications",
    "library_subjects",
    "library_topics",
    "library_resources",
    "password_reset_tokens",
]

WRITE_STATEMENT = re.compile(
    r"^\s*(insert\s+into|update\s+public\.|delete\s+from|drop\s+|alter\s+table|truncate\s+|create\s+policy|grant\s+|revoke\s+)",
    re.IGNORECASE | re.MULTILINE,
)


def _strip_comments(sql: str) -> str:
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def test_preflight_lists_every_required_table():
    sql = REQUIRED_TABLES_SQL.read_text(encoding="utf-8")
    for table in ALL_TABLES:
        assert f"'{table}'" in sql, table


def test_preflight_writes_nothing():
    sql = _strip_comments(REQUIRED_TABLES_SQL.read_text(encoding="utf-8"))
    assert WRITE_STATEMENT.search(sql) is None, "the preflight must stay read-only"
    assert "create table" not in sql.lower()
    assert "alter table" not in sql.lower()
    # The only table read must be the duplicate-email aggregate over `users.email`.
    assert re.findall(r"\bfrom\s+(public\.\w+)", sql, re.IGNORECASE) == ["public.users"]


def test_preflight_checks_version_columns_index_and_rpc():
    sql = REQUIRED_TABLES_SQL.read_text(encoding="utf-8")
    assert "server_version_num" in sql
    assert "v_version < 150000" in sql
    assert "users_email_normalized_key" in sql
    assert "reset_user_password(text, text)" in sql
    assert "has_function_privilege('anon'" in sql
    assert "has_function_privilege('service_role'" in sql
    assert "password_changed_at" in sql
    assert "used_at" in sql


def test_table_creation_is_additive_and_covers_the_new_tables():
    sql = CREATE_TABLES_SQL.read_text(encoding="utf-8")
    stripped = _strip_comments(sql)
    for table in (
        "quiz_results",
        "revision_sessions",
        "revision_recommendations",
        "study_sessions",
    ):
        assert f"create table if not exists public.{table}" in stripped
    for forbidden in ("drop table", "drop column", "truncate", "delete from"):
        assert forbidden not in stripped.lower()
    # No policies here: supabase_rls.sql owns every policy.
    assert "create policy" not in stripped.lower()


def test_preflight_script_reads_zero_rows():
    script = PREFLIGHT_SCRIPT.read_text(encoding="utf-8")
    assert "limit=0" in script
    assert "select=id&limit=0" in script
    assert not re.search(r"limit=[1-9]", script), "preflight must never fetch a row"
    assert not re.search(r"select=\*", script)
    # It must not carry credentials of its own.
    assert "sk_live" not in script and "service_role_key" not in script


def test_runbook_switches_the_key_before_the_revoking_migration():
    text = CHECKLIST.read_text(encoding="utf-8")
    runbook = text[text.index("## 3. Deployment runbook"):]
    key_switch = runbook.index("switch the backend's `SUPABASE_KEY`")
    revoke = runbook.index("20261124_001_password_reset_hardening.sql")
    assert key_switch < revoke, (
        "the runbook must switch SUPABASE_KEY to service_role before migration 001, "
        "which revokes anon EXECUTE on reset_user_password"
    )


def test_runbook_names_the_service_for_each_step_and_marks_reversibility():
    text = CHECKLIST.read_text(encoding="utf-8")
    runbook = text[text.index("## 3. Deployment runbook"):]
    section = runbook[: runbook.index("### Render environment variables")]
    for service in ("Supabase", "Render", "Vercel"):
        assert service in section
    assert "| Reversible? |" in section

    steps = [line for line in section.splitlines() if line.startswith("| **S")]
    assert len(steps) >= 10, steps
    for step in steps:
        cells = [cell.strip() for cell in step.strip("|").split("|")]
        assert len(cells) == 6, step
        assert cells[1] and cells[2] and cells[3] and cells[4], step
        assert any(
            word in cells[5].lower() for word in ("yes", "no", "n/a")
        ), f"step needs an explicit reversibility answer: {step}"

    assert "rollback" in text.lower()
    assert "## 8. Failure handling and rollback" in text


def test_runbook_migration_sequence_and_reload_after_rls():
    text = CHECKLIST.read_text(encoding="utf-8")
    runbook = text[text.index("## 3. Deployment runbook"):]
    section = runbook[: runbook.index("### Render environment variables")]
    steps = [
        "S0b", "S1", "S3", "S4", "S5", "S5b", "S5c", "S5d", "S5e",
        "S5f", "S5g", "S6", "S7",
    ]
    positions = [section.index(f"| **{step}**") for step in steps]
    assert positions == sorted(positions), steps
    s0b = section[positions[0]:positions[1]]
    assert "20261217_000_hosted_baseline.sql" in s0b
    s1 = section[positions[1]:positions[2]]
    assert "20261124_004_create_wave3_tables.sql" in s1
    s6 = section[positions[-2]:positions[-1]]
    assert "supabase_rls.sql" in s6
    s7 = section[positions[-1]:]
    assert "notify pgrst, 'reload schema';" in s7
    for filename in (
        "20261124_001_password_reset_hardening.sql",
        "20261124_002_users_email_unique.sql",
        "20261124_003_required_tables.sql",
        "20261127_005_rate_limit_buckets.sql",
        "20261212_006_study_plan_sessions.sql",
        "20261213_007_concept_maps.sql",
        "20261214_008_revision_session_dedupe.sql",
        "20261215_009_revision_topic_identity.sql",
        "20261216_010_mock_exams_and_flashcards.sql",
    ):
        assert filename in section
