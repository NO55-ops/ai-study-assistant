#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Wave 3 deployment preflight — read-only, zero-row checks
# ---------------------------------------------------------------------------
# Verifies a deployed (or about-to-be-deployed) environment without reading,
# writing or changing a single user record:
#
#   * PostgREST knows all 24 tables (a primary-key `limit=0` probe per table,
#     which returns zero rows by construction);
#   * the backend's SUPABASE_KEY is the service_role key (the reset RPC answers
#     `false` for blank inputs instead of "permission denied");
#   * the anon key can no longer execute that RPC;
#   * Render rejects unauthenticated API calls with 401 (not 500);
#   * CORS echoes the Vercel origin on preflight;
#   * the CSRF middleware rejects a foreign Origin but lets the configured one
#     through to authentication;
#   * forgot-password stays generic for an unknown address;
#   * the Vercel frontend is reachable.
#
# Nothing here mutates state. The only writes any request could perform are
# avoided: the reset RPC is called with blank arguments (returns false, touches
# no row), login uses a non-existent address (matches zero rows), and
# forgot-password uses a non-existent address (no email is sent).
#
# NEVER prints a key. Values are read from the environment only.
#
# Usage — non-secret URLs are the only required inputs:
#
#   BACKEND_URL=https://<service>.onrender.com \
#   FRONTEND_ORIGIN=https://ai-study-assistant-beryl-alpha.vercel.app \
#     backend/tests/deployment_preflight.sh
#
# Add the database section by exporting the keys in your own shell (never paste
# them into a file, a chat or a commit):
#
#   SUPABASE_URL=https://<project>.supabase.co SUPABASE_KEY=<service-role-key> \
#   ANON_KEY=<anon-key> ... backend/tests/deployment_preflight.sh
#
# Requires: bash, curl. Exit code 0 means every executed check passed.
# ---------------------------------------------------------------------------
set -uo pipefail

BACKEND_URL="${BACKEND_URL:-}"
FRONTEND_ORIGIN="${FRONTEND_ORIGIN:-}"
SUPABASE_URL="${SUPABASE_URL:-}"
SUPABASE_KEY="${SUPABASE_KEY:-}"
ANON_KEY="${ANON_KEY:-}"
FOREIGN_ORIGIN="${FOREIGN_ORIGIN:-https://preflight.invalid}"

if [[ -z "$BACKEND_URL" || -z "$FRONTEND_ORIGIN" ]]; then
  echo "error: set BACKEND_URL (e.g. https://service.onrender.com) and FRONTEND_ORIGIN (the Vercel origin)." >&2
  exit 2
fi
BACKEND_URL="${BACKEND_URL%/}"
FRONTEND_ORIGIN="${FRONTEND_ORIGIN%/}"
SUPABASE_URL="${SUPABASE_URL%/}"

FAILURES=0
CHECKS=0
BODY_FILE="$(mktemp)"
trap 'rm -f "$BODY_FILE"' EXIT

pass() { CHECKS=$((CHECKS + 1)); echo "ok   - $1"; }
skip() { echo "skip - $1"; }
fail() { CHECKS=$((CHECKS + 1)); FAILURES=$((FAILURES + 1)); echo "FAIL - $1" >&2; }

# status_of METHOD URL [curl args...] -> sets STATUS and leaves the body in BODY_FILE
status_of() {
  local method="$1" url="$2"; shift 2
  STATUS=$(curl -sS --max-time 20 -o "$BODY_FILE" -w '%{http_code}' \
    -X "$method" "$url" "$@" 2>/dev/null) || STATUS="000"
}

expect_status() {
  local label="$1" expected="$2" method="$3" url="$4"; shift 4
  status_of "$method" "$url" "$@"
  if [[ "$STATUS" == "$expected" ]]; then
    pass "$label (HTTP $STATUS)"
  else
    fail "$label: expected HTTP $expected, got $STATUS"
  fi
}

echo "# backend: $BACKEND_URL"
echo "# frontend origin: $FRONTEND_ORIGIN"

# ---------------------------------------------------------------------------
# 1. Unauthenticated API calls are rejected, not crashed
# ---------------------------------------------------------------------------
expect_status "GET /api/auth/me is unauthenticated" 401 GET "$BACKEND_URL/api/auth/me"
expect_status "GET /api/progress/summary is unauthenticated" 401 GET "$BACKEND_URL/api/progress/summary"
expect_status "GET /api/revision/overview is unauthenticated" 401 GET "$BACKEND_URL/api/revision/overview"
expect_status "POST /api/quizzes/x/results is unauthenticated" 401 POST \
  "$BACKEND_URL/api/quizzes/x/results" -H 'Content-Type: application/json' -d '{"answers":{}}'

# ---------------------------------------------------------------------------
# 2. CORS preflight echoes the Vercel origin
# ---------------------------------------------------------------------------
status_of OPTIONS "$BACKEND_URL/api/auth/login" \
  -H "Origin: $FRONTEND_ORIGIN" \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
if [[ "$STATUS" == "200" || "$STATUS" == "204" ]]; then
  if curl -sS --max-time 20 -D - -o /dev/null -X OPTIONS "$BACKEND_URL/api/auth/login" \
      -H "Origin: $FRONTEND_ORIGIN" \
      -H 'Access-Control-Request-Method: POST' 2>/dev/null \
      | tr -d '\r' | grep -qi "^access-control-allow-origin: ${FRONTEND_ORIGIN}$"; then
    pass "CORS allows the configured frontend origin"
  else
    fail "CORS preflight did not echo $FRONTEND_ORIGIN (check CORS_ORIGINS on Render)"
  fi
else
  fail "CORS preflight returned HTTP $STATUS for $FRONTEND_ORIGIN"
fi
if curl -sS --max-time 20 -D - -o /dev/null -X OPTIONS "$BACKEND_URL/api/auth/login" \
    -H "Origin: $FOREIGN_ORIGIN" -H 'Access-Control-Request-Method: POST' 2>/dev/null \
    | tr -d '\r' | grep -qi "^access-control-allow-origin: ${FOREIGN_ORIGIN}$"; then
  fail "CORS echoes an unconfigured origin ($FOREIGN_ORIGIN)"
else
  pass "CORS does not echo an unconfigured origin"
fi

# ---------------------------------------------------------------------------
# 3. CSRF: foreign Origin rejected, configured Origin passes to auth
# ---------------------------------------------------------------------------
# A garbage cookie is enough: the middleware decides before any token is
# verified, and the value is not a credential. The quiz-results route is used
# because its JSON body is valid, so a passing middleware request fails at
# authentication (401) rather than at request validation (422).
expect_status "cross-site request with a foreign Origin is rejected" 403 POST \
  "$BACKEND_URL/api/quizzes/preflight-unknown/results" \
  -H "Origin: $FOREIGN_ORIGIN" -H 'Cookie: access_token=preflight-not-a-token' \
  -H 'Content-Type: application/json' -d '{"answers":{}}'

expect_status "request from the configured Origin reaches authentication" 401 POST \
  "$BACKEND_URL/api/quizzes/preflight-unknown/results" \
  -H "Origin: $FRONTEND_ORIGIN" -H 'Cookie: access_token=preflight-not-a-token' \
  -H 'Content-Type: application/json' -d '{"answers":{}}'

# ---------------------------------------------------------------------------
# 4. Generic auth responses (no account enumeration, no 500)
# ---------------------------------------------------------------------------
expect_status "login with an unknown address is a generic 401" 401 POST \
  "$BACKEND_URL/api/auth/login" -H 'Content-Type: application/json' \
  -d '{"email":"preflight-nobody@example.com","password":"not-a-real-password"}'

expect_status "forgot-password stays generic" 200 POST \
  "$BACKEND_URL/api/auth/forgot-password" -H 'Content-Type: application/json' \
  -d '{"email":"preflight-nobody@example.com"}'

# ---------------------------------------------------------------------------
# 5. Frontend is up
# ---------------------------------------------------------------------------
expect_status "frontend origin responds" 200 GET "$FRONTEND_ORIGIN/"

# ---------------------------------------------------------------------------
# 6. Database: 24 tables visible, zero rows read
# ---------------------------------------------------------------------------
TABLES=(
  users documents summaries quizzes flashcard_sets study_plans streaks notes
  question_sets question_set_questions study_sessions study_plan_sessions concept_maps
  mock_exams mock_exam_attempts
  quiz_results revision_sessions revision_recommendations
  library_qualifications library_subjects library_topics library_resources
  password_reset_tokens rate_limit_buckets
)

if [[ -z "$SUPABASE_URL" || -z "$SUPABASE_KEY" ]]; then
  skip "PostgREST table probes (set SUPABASE_URL and SUPABASE_KEY as the backend's service-role key)"
  skip "service_role reset-RPC probe"
else
  MISSING_TABLES=()
  for table in "${TABLES[@]}"; do
    # rate_limit_buckets uses bucket_key as its primary key; all other tables use id.
    if [[ "$table" == "rate_limit_buckets" ]]; then
      status_of GET "$SUPABASE_URL/rest/v1/${table}?select=bucket_key&limit=0" \
        -H "apikey: $SUPABASE_KEY" -H "Authorization: Bearer $SUPABASE_KEY"
    else
      status_of GET "$SUPABASE_URL/rest/v1/${table}?select=id&limit=0" \
        -H "apikey: $SUPABASE_KEY" -H "Authorization: Bearer $SUPABASE_KEY"
    fi
    body="$(tr -d '[:space:]' < "$BODY_FILE")"
    if [[ "$STATUS" != "200" || "$body" != "[]" ]]; then
      MISSING_TABLES+=("$table(HTTP $STATUS)")
    fi
  done
  if [[ ${#MISSING_TABLES[@]} -eq 0 ]]; then
    pass "all 24 tables are exposed by PostgREST (zero rows read)"
  else
    fail "table probe failed for: ${MISSING_TABLES[*]} (missing table, stale PostgREST schema cache, or wrong key)"
  fi

  # Blank arguments make the RPC return false without touching a row. A
  # permission error means the key is still anon/authenticated.
  status_of POST "$SUPABASE_URL/rest/v1/rpc/reset_user_password" \
    -H "apikey: $SUPABASE_KEY" -H "Authorization: Bearer $SUPABASE_KEY" \
    -H 'Content-Type: application/json' \
    -d '{"p_token_hash":"","p_new_password_hash":""}'
  body="$(tr -d '[:space:]' < "$BODY_FILE")"
  if [[ "$STATUS" == "200" && "$body" == "false" ]]; then
    pass "SUPABASE_KEY executes reset_user_password as service_role (no row touched)"
  else
    fail "SUPABASE_KEY cannot execute reset_user_password (HTTP $STATUS): it is not the service_role key, or migration 001 is not applied"
  fi

  # An empty bucket key makes consume_rate_limit raise before it writes, so this
  # probe creates no counter row. HTTP 400 proves the function exists and this
  # key may execute it; 404 means migration 005 is missing, 403 means the key is
  # not service_role.
  status_of POST "$SUPABASE_URL/rest/v1/rpc/consume_rate_limit" \
    -H "apikey: $SUPABASE_KEY" -H "Authorization: Bearer $SUPABASE_KEY" \
    -H 'Content-Type: application/json' \
    -d '{"p_bucket_key":"","p_limit":1,"p_window_seconds":60}'
  if [[ "$STATUS" == "400" ]]; then
    pass "SUPABASE_KEY executes consume_rate_limit (invalid input rejected, no row written)"
  else
    fail "consume_rate_limit probe returned HTTP $STATUS (404 = migration 005 not applied, 403 = wrong key)"
  fi
fi

if [[ -z "$SUPABASE_URL" || -z "$ANON_KEY" ]]; then
  skip "anon reset-RPC refusal (set SUPABASE_URL and ANON_KEY)"
else
  status_of POST "$SUPABASE_URL/rest/v1/rpc/reset_user_password" \
    -H "apikey: $ANON_KEY" -H "Authorization: Bearer $ANON_KEY" \
    -H 'Content-Type: application/json' \
    -d '{"p_token_hash":"","p_new_password_hash":""}'
  if [[ "$STATUS" == "401" || "$STATUS" == "403" || "$STATUS" == "404" ]]; then
    pass "anon key cannot execute reset_user_password (HTTP $STATUS)"
  else
    fail "anon key reached reset_user_password (HTTP $STATUS); revoke EXECUTE again"
  fi

  status_of POST "$SUPABASE_URL/rest/v1/rpc/consume_rate_limit" \
    -H "apikey: $ANON_KEY" -H "Authorization: Bearer $ANON_KEY" \
    -H 'Content-Type: application/json' \
    -d '{"p_bucket_key":"","p_limit":1,"p_window_seconds":60}'
  if [[ "$STATUS" == "401" || "$STATUS" == "403" || "$STATUS" == "404" ]]; then
    pass "anon key cannot execute consume_rate_limit (HTTP $STATUS)"
  else
    fail "anon key reached consume_rate_limit (HTTP $STATUS); re-run migration 005"
  fi
fi

# ---------------------------------------------------------------------------
# 7. Checks that need a dashboard, printed rather than guessed
# ---------------------------------------------------------------------------
cat <<'NOTE'

# Manual checks (no HTTP equivalent):
#   Render  -> service log: no "Supabase client unavailable or credentials not configured",
#             no "skipping admin seeding" if you intended to seed, no secrets logged.
#   Render  -> the service booted, which proves JWT_SECRET is set, >= 32 chars and
#             not the development default (otherwise startup raises and the deploy fails).
#   Supabase -> SQL editor: select version();  expect PostgreSQL 15 or 17.
NOTE

echo
if [[ "$FAILURES" -eq 0 ]]; then
  echo "# PREFLIGHT PASSED (${CHECKS} checks)"
  exit 0
fi
echo "# PREFLIGHT FAILED: ${FAILURES} of ${CHECKS} checks" >&2
exit 1
