"""Static database-security regression tests for Wave 2.

These tests do not need a database. They pin the guarantees the committed SQL
must keep:

* every table the backend talks to is covered by ``backend/supabase_rls.sql``;
* the 14 user-owned tables get own-row policies and the 7 backend-only tables
  get no policy at all;
* a permissive or unexpected pre-existing policy aborts the run instead of
  being silently left in place;
* ``reset_user_password`` stays SECURITY DEFINER, pins ``search_path``, consumes
  the token atomically and bumps ``password_changed_at``;
* execute is revoked from PUBLIC/anon/authenticated and granted only to the
  backend role;
* the email unique index is case-insensitive and the migration aborts on
  duplicates instead of deleting or merging rows;
* every statement is re-runnable.

Behavioural validation against a disposable PostgreSQL cluster lives in
``backend/tests/verify_wave2_sql.sh``; it is intentionally not part of pytest so
the normal suite never needs a database server.
"""

import re
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
SERVER_PY = BACKEND_DIR / "server.py"
RLS_SQL = BACKEND_DIR / "supabase_rls.sql"
PASSWORD_RESET_SQL = BACKEND_DIR / "migrations" / "20261124_001_password_reset_hardening.sql"
EMAIL_UNIQUE_SQL = BACKEND_DIR / "migrations" / "20261124_002_users_email_unique.sql"

# table -> (owner column, commands with a policy)
USER_OWNED_TABLES = {
    "users": ("id", {"select"}),
    "documents": ("user_id", {"select", "insert", "update", "delete"}),
    "summaries": ("user_id", {"select", "insert", "update", "delete"}),
    "quizzes": ("user_id", {"select", "insert", "update", "delete"}),
    "flashcard_sets": ("user_id", {"select", "insert", "update", "delete"}),
    "study_plans": ("user_id", {"select", "insert", "update", "delete"}),
    "streaks": ("user_id", {"select", "insert", "update", "delete"}),
    "notes": ("user_id", {"select", "insert", "update", "delete"}),
    "question_sets": ("user_id", {"select", "insert", "update", "delete"}),
    "question_set_questions": ("user_id", {"select", "insert", "update", "delete"}),
    "study_sessions": ("user_id", {"select", "insert", "update", "delete"}),
    # Completed attempts are immutable history: no UPDATE policy.
    "quiz_results": ("user_id", {"select", "insert", "delete"}),
    "revision_sessions": ("user_id", {"select", "insert", "update", "delete"}),
    "revision_recommendations": ("user_id", {"select", "insert", "update", "delete"}),
}

BACKEND_ONLY_TABLES = {
    "password_reset_tokens",
    "library_qualifications",
    "library_subjects",
    "library_topics",
    "library_resources",
    "study_plan_sessions",
    "concept_maps",
    "mock_exams",
    "mock_exam_attempts",
}

ALL_TABLES = set(USER_OWNED_TABLES) | BACKEND_ONLY_TABLES
MANIFEST_ROW = re.compile(
    r"\('([a-z_]+)',\s*'(id|user_id)',\s*(true|false),\s*(true|false),\s*(true|false)\)"
)


def _read(path: Path) -> str:
    assert path.is_file(), f"missing required SQL file: {path}"
    return path.read_text(encoding="utf-8")


def _sql_only(path: Path) -> str:
    """Strip ``--`` line comments so documentation examples are not mistaken
    for executed statements."""
    return re.sub(r"--[^\n]*", "", _read(path))


def _raw_section(raw: str, start_marker: str, end_marker: str) -> str:
    """Slice a section out of the raw file, whose headings are SQL comments."""
    start = raw.index(start_marker)
    return raw[start:raw.index(end_marker, start)]


def _section(raw: str, start_marker: str, end_marker: str) -> str:
    """Slice a section and drop its comments, leaving executable SQL only."""
    return re.sub(r"--[^\n]*", "", _raw_section(raw, start_marker, end_marker))


def _manifest() -> dict:
    rows = MANIFEST_ROW.findall(_sql_only(RLS_SQL))
    assert len(rows) == len(USER_OWNED_TABLES), (
        f"RLS manifest has {len(rows)} rows, expected {len(USER_OWNED_TABLES)}"
    )
    return {
        table: (
            owner,
            {"select"}
            | {cmd for cmd, allowed in zip(("insert", "update", "delete"), flags) if allowed == "true"},
        )
        for table, owner, *flags in rows
    }


def test_all_backend_tables_are_covered_by_rls():
    """Twenty tables, no more and no less: the backend's table list and the
    RLS file cannot drift apart."""
    server = _read(SERVER_PY)
    backend_tables = set(re.findall(r'SupabaseCollection\("([a-z_]+)"\)', server))
    backend_tables.add("password_reset_tokens")  # accessed directly via supabase.table()

    assert backend_tables == ALL_TABLES
    assert len(ALL_TABLES) == 23


def test_preconditions_require_all_twenty_tables_and_owner_columns():
    raw = _read(RLS_SQL)
    sql = _sql_only(RLS_SQL)
    required_blocks = re.findall(r"required_tables text\[\] := array\[(.*?)\]", sql, re.S)
    assert len(required_blocks) == 2, "section 1 and section 5 must both list every table"
    for block in required_blocks:
        assert set(re.findall(r"'([a-z_]+)'", block)) == ALL_TABLES

    owner_pairs = set(
        re.findall(
            r"\('([a-z_]+)',\s*'(id|user_id)'\)",
            _section(raw, "1. Preconditions", "2. Unexpected-policy safeguards"),
        )
    )
    assert owner_pairs == {(table, owner) for table, (owner, _) in USER_OWNED_TABLES.items()}
    assert "missing ownership column" in sql


def test_manifest_matches_the_documented_ownership_model():
    manifest = _manifest()
    assert set(manifest) == set(USER_OWNED_TABLES)
    for table, (owner, allowed) in USER_OWNED_TABLES.items():
        assert manifest[table][0] == owner, table
        assert manifest[table][1] == allowed, table


def test_users_are_select_only_and_quiz_results_cannot_be_updated():
    manifest = _manifest()
    assert manifest["users"][1] == {"select"}
    assert "update" not in manifest["quiz_results"][1]


def test_backend_only_tables_get_rls_and_no_policy():
    raw = _read(RLS_SQL)
    sql = _sql_only(RLS_SQL)
    backend_only_section = _section(raw, "4. Backend-only tables", "5. Verify")
    listed = set(re.findall(r"'([a-z_]+)'", backend_only_section))
    assert listed == BACKEND_ONLY_TABLES
    assert not (BACKEND_ONLY_TABLES & set(_manifest()))

    # The loop enables RLS and revokes direct-client access for each of them.
    assert re.search(
        r"alter table public\.%I enable row level security.*?revoke all on table public\.%I from public, anon, authenticated",
        backend_only_section,
        re.S,
    )
    assert "backend-only table % has % policy" in sql


def test_policies_are_own_row_and_never_permissive():
    sql = _sql_only(RLS_SQL)
    lower = re.sub(r"\s+", " ", sql).lower()

    assert "create policy %i on public.%i for select using (auth.uid() is not null and auth.uid()::text = %i::text)" in lower
    assert "create policy %i on public.%i for insert with check (auth.uid() is not null and auth.uid()::text = %i::text)" in lower
    assert "using (auth.uid() is not null and auth.uid()::text = %i::text) with check (auth.uid() is not null and auth.uid()::text = %i::text)" in lower
    assert "create policy %i on public.%i for delete using (auth.uid() is not null and auth.uid()::text = %i::text)" in lower

    for forbidden in ("using (true)", "using(true)", "with check (true)", "with check(true)", "auth.uid() is null"):
        assert forbidden not in lower, forbidden


def test_every_created_policy_is_dropped_first():
    sql = _sql_only(RLS_SQL)
    drop_at = sql.index("drop policy if exists %I on public.%I")
    create_at = sql.index("create policy %I on public.%I")
    assert drop_at < create_at

    for command in ("select", "insert", "update", "delete"):
        template = f"create policy %I on public.%I for {command}"
        if template in sql:
            drop_index = sql.rindex("drop policy if exists %I on public.%I", 0, sql.index(template))
            assert drop_index < sql.index(template)


def test_unexpected_policies_abort_before_any_change():
    raw = _read(RLS_SQL)
    guard = _section(raw, "2. Unexpected-policy safeguards", "3. User-owned policies")
    apply_section = raw.index("3. User-owned policies")
    guard_index = raw.index("2. Unexpected-policy safeguards")

    assert guard_index < apply_section
    assert "from pg_policies" in guard
    assert "unexpected" in guard.lower()
    assert "raise exception" in guard.lower()
    assert "_(select|insert|update|delete)_own_rows$" in guard
    # It reports and aborts; it must not silently drop a policy it does not own.
    assert "drop policy" not in guard.lower()


def test_post_check_verifies_flags_policies_and_privileges():
    raw = _read(RLS_SQL)
    verify = _section(raw, "5. Verify", "6. Manual checks")
    assert "not c.relrowsecurity" in verify
    assert "from pg_policies" in verify
    assert "information_schema.role_table_grants" in verify
    assert "direct-client table privileges remain" in verify
    assert "has_table_privilege('anon'" in verify
    assert "has_table_privilege('authenticated'" in verify


def test_reset_rpc_is_atomic_security_definer_with_pinned_search_path():
    sql = _sql_only(PASSWORD_RESET_SQL)
    function = sql[sql.index("create or replace function public.reset_user_password") :]

    assert re.search(r"p_token_hash text,\s*p_new_password_hash text", function)
    assert "returns boolean" in function
    assert re.search(r"language plpgsql\s+security definer\s+set search_path = public, pg_temp", function)

    # One token is claimed by predicate; only the claimant sees a row.
    assert re.search(r"update public\.password_reset_tokens\s+set used_at = v_now", function)
    assert "where token_hash = p_token_hash" in function
    assert "and used_at is null" in function
    assert "and expires_at > v_now" in function
    assert "returning user_id into v_user_id" in function

    # The password change and the session-invalidation stamp land together.
    assert "set password_hash = p_new_password_hash" in function
    assert "password_changed_at = v_now" in function
    assert function.count("update public.password_reset_tokens") >= 2, (
        "the redeemed token and every other open token for the user must both be consumed"
    )


def test_reset_rpc_is_not_callable_by_direct_clients():
    sql = _sql_only(PASSWORD_RESET_SQL)
    assert "revoke all on function public.reset_user_password(text, text) from public" in sql
    assert re.search(r"from pg_roles where rolname = 'anon'", sql)
    assert re.search(r"from pg_roles where rolname = 'authenticated'", sql)
    assert re.search(r"from pg_roles where rolname = 'service_role'", sql)
    assert re.search(
        r"grant execute on function public\.reset_user_password\(text, text\) to service_role", sql
    )
    assert not re.search(
        r"grant execute[^;]*to\s+(anon|authenticated|public)\b", sql, re.I
    )


def test_reset_rpc_signature_matches_the_backend_call():
    server = _read(SERVER_PY)
    call = re.search(
        r'supabase\.rpc\(\s*"reset_user_password",\s*\{(.*?)\}\s*,?\s*\)', server, re.S
    )
    assert call, "backend must still call the versioned RPC"
    params = set(re.findall(r'"([a-z_]+)"\s*:', call.group(1)))
    assert params == {"p_token_hash", "p_new_password_hash"}

    sql = _sql_only(PASSWORD_RESET_SQL)
    assert "p_token_hash text" in sql and "p_new_password_hash text" in sql


def test_password_reset_migration_adds_the_columns_wave_one_reads():
    sql = _sql_only(PASSWORD_RESET_SQL)
    assert re.search(r"alter table public\.users\s+add column if not exists password_changed_at timestamptz", sql)
    assert re.search(r"add column if not exists used_at timestamptz", sql)
    assert "create index if not exists idx_password_reset_tokens_token_hash" in sql


def test_email_unique_index_is_case_insensitive_and_preflighted():
    sql = _sql_only(EMAIL_UNIQUE_SQL)
    preflight = sql[: sql.index("create unique index")]
    postcheck = sql[sql.index("create unique index") :]

    assert "create unique index if not exists users_email_normalized_key" in sql
    assert "on public.users (lower(btrim(email)))" in sql
    assert "having count(*) > 1" in preflight, "duplicates must be detected before the index is created"
    assert "raise exception" in preflight
    assert "having count(*) > 1" in postcheck
    assert "i.indisunique" in postcheck
    assert "is not unique" in postcheck

    # Destructive de-duplication is forbidden: this migration never edits or
    # removes accounts.
    assert not re.search(r"\bdelete\s+from\s+public\.users\b", sql, re.I)
    assert not re.search(r"\btruncate\b", sql, re.I)
    assert not re.search(r"\bupdate\s+public\.users\b", sql, re.I)


def test_sql_is_re_runnable():
    password_reset = _sql_only(PASSWORD_RESET_SQL)
    assert password_reset.count("add column if not exists") == 3
    assert password_reset.count("create index if not exists") == 2
    assert "create or replace function public.reset_user_password" in password_reset

    email = _sql_only(EMAIL_UNIQUE_SQL)
    assert "create unique index if not exists" in email

    rls = _sql_only(RLS_SQL)
    assert "drop policy if exists %I on public.%I" in rls
    assert "to_regclass('public.' || name) is null" in rls
    assert "enable row level security" in rls


def test_no_destructive_or_weakening_statements_anywhere():
    for path in (RLS_SQL, PASSWORD_RESET_SQL, EMAIL_UNIQUE_SQL):
        sql = _sql_only(path)
        assert not re.search(r"\bdrop\s+table\b", sql, re.I), path
        assert not re.search(r"\bdrop\s+schema\b", sql, re.I), path
        assert not re.search(r"\btruncate\b", sql, re.I), path
        assert not re.search(r"\bdisable\s+row\s+level\s+security\b", sql, re.I), path
        assert not re.search(r"\bgrant\s+[^;]*\bto\s+(anon|authenticated|public)\b", sql, re.I), path
