"""Regression tests for the confirmed authentication and database-access model.

Confirmed architecture:
  * The browser talks only to the backend API, never to Supabase directly.
  * The backend uses one module-level Supabase client built from the server-only
    SUPABASE_URL / SUPABASE_KEY (service_role) credentials.
  * Authentication uses custom HS256 JWTs signed with JWT_SECRET and sent in
    httpOnly cookies. Those tokens are never presented to Supabase/PostgREST,
    so Supabase's auth.uid() is NULL for every application database request.
  * RLS is defence in depth for direct PostgREST clients. The anon and
    authenticated roles have no table privileges, and backend-only tables have
    no policies at all.

These tests pin the access model without needing a live Supabase project.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parent
SERVER_PY = ROOT / "server.py"
CREATE_ADMIN = ROOT / "create_admin.py"
RLS_SQL = ROOT / "supabase_rls.sql"
FRONTEND = PROJECT_ROOT / "frontend"
FRONTEND_SRC = FRONTEND / "src"
FRONTEND_PACKAGE = FRONTEND / "package.json"


def _read(path: Path) -> str:
    assert path.is_file(), f"missing expected file: {path}"
    return path.read_text(encoding="utf-8")


def _strip_sql_comments(sql: str) -> str:
    return re.sub(r"--[^\n]*", "", sql)


def test_frontend_never_accesses_supabase_directly():
    forbidden = re.compile(
        r"@supabase|createclient\s*\(|/rest/v1|\.supabase\.co|"
        r"supabase_key|supabase_anon|service_role|apikey",
        re.IGNORECASE,
    )
    scanned = [FRONTEND_PACKAGE]
    scanned.extend(sorted(FRONTEND_SRC.rglob("*.js")))
    scanned.extend(sorted(FRONTEND_SRC.rglob("*.jsx")))
    scanned.extend(sorted(FRONTEND_SRC.rglob("*.ts")))
    scanned.extend(sorted(FRONTEND_SRC.rglob("*.tsx")))
    scanned.extend(sorted((FRONTEND / "public").glob("*")))

    for path in scanned:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        match = forbidden.search(text)
        assert match is None, f"direct Supabase access marker {match.group(0)!r} in {path}"

    package = _read(FRONTEND_PACKAGE)
    assert '"@supabase/supabase-js"' not in package
    api_js = _read(FRONTEND_SRC / "services" / "api.js")
    backend_config = _read(FRONTEND_SRC / "config" / "backend.js")
    assert "REACT_APP_BACKEND_URL" in backend_config
    assert "BACKEND_BASE_URL" in api_js
    assert "withCredentials: true" in api_js


def test_backend_has_one_server_side_supabase_client_and_no_anon_key():
    server = _read(SERVER_PY)
    admin = _read(CREATE_ADMIN)
    assert len(re.findall(r"\bcreate_client\(SUPABASE_URL,\s*SUPABASE_KEY\)", server)) == 1
    assert 'SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")' in server
    assert "SUPABASE_ANON_KEY" not in server
    assert "SUPABASE_ANON_KEY" not in admin
    assert "SUPABASE_SERVICE_KEY" not in server
    assert "create_client(url, key)" in admin
    # No per-request user sessions are attached to the Supabase client.
    for marker in (
        "supabase.auth",
        "set_session(",
        "sign_in_with_password",
        "sign_up(",
        "auth.set_auth",
    ):
        assert marker not in server, marker
        assert marker not in admin, marker


def test_custom_hs256_jwt_is_only_verified_by_the_backend():
    server = _read(SERVER_PY)
    assert 'JWT_ALGORITHM = "HS256"' in server
    assert "jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)" in server
    assert 'request.cookies.get("access_token")' in server
    assert 'request.headers.get("Authorization", "")' in server
    assert "algorithms=[JWT_ALGORITHM]" in server
    # The custom token is never used as a Supabase/PostgREST credential and
    # never sets PostgREST's auth.uid() claim.
    for marker in ("auth.uid", "request.jwt.claim", "supabase.auth", "set_session("):
        assert marker not in server, marker
    assert not re.search(r"jwt\.(encode|decode)\([^)]*SUPABASE_KEY", server, re.S)
    # The backend enforces ownership in its own queries using the verified sub.
    assert 'db.users.find_one({"id": payload["sub"]})' in server
    assert 'user_id: user["id"]' in server or '{"user_id": user["id"]' in server


def test_rls_grants_never_allow_direct_clients_and_policies_use_text_cast():
    sql = _strip_sql_comments(_read(RLS_SQL))
    lower = re.sub(r"\s+", " ", sql).lower()
    assert "revoke all on table public.%i from public, anon, authenticated" in lower
    assert not re.search(r"\bgrant\s+[^;]*\bto\s+(anon|authenticated|public)\b", sql, re.I)
    assert "auth.uid()::text = %i::text" in lower
    for command in ("select", "insert", "update", "delete"):
        assert f"create policy %i on public.%i for {command}" in lower
    for forbidden in ("using (true)", "with check (true)", "auth.uid() is null"):
        assert forbidden not in lower
    # Backend-only tables stay policy-free and direct-client grants stay revoked.
    assert "'mock_exams', 'mock_exam_attempts', 'password_reset_tokens'" in lower
