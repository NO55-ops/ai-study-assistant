#!/usr/bin/env python3
"""Create the production administrator account exactly once.

Run from the repository root, after the Supabase schema and RLS are in place:

    SUPABASE_URL=https://<project>.supabase.co \
    SUPABASE_KEY=<service-role-key> \
    ADMIN_EMAIL=owner@example.com \
    python backend/create_admin.py

The password is read from the ``ADMIN_PASSWORD`` environment variable, or typed
twice at a hidden prompt when that variable is absent. It is never accepted as a
command-line argument (arguments are visible in shell history and ``ps``), never
printed, and only its bcrypt hash is written to the database.

Guarantees:

* **Create-only.** The script has no update path at all: if the email already
  exists it exits with status 3 and changes nothing. It cannot accidentally reset
  a production administrator's password, and there is no ``--force`` override.
* **No defaults.** There are no built-in email or password values. The historical
  development default (``admin@studyai.com`` / ``admin123``) is rejected outright.
* **No secrets on disk.** Nothing is written locally; only the bcrypt hash reaches
  Supabase, and the only output is the email, the new id and the role.
* **Explicit.** Nothing is written unless ``--apply`` is passed; the default run
  validates the configuration and prints the plan only.

Exit codes: 0 success (or a clean dry run), 2 invalid configuration,
3 account already exists, 4 database write failed.
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent

MIN_PASSWORD_LENGTH = 16
REJECTED_PASSWORDS = {"admin123", "password", "changeme", "admin"}
DEFAULT_ADMIN_EMAIL = "admin@studyai.com"


def _load_local_env() -> None:
    """Use backend/.env if python-dotenv is available; never required."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover - dotenv is in requirements.txt
        return
    load_dotenv(ROOT_DIR / ".env")


def _fail(message: str, code: int = 2) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(code)


def _parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create the production administrator account (create-only, never resets a password).",
    )
    parser.add_argument("--email", help="administrator email; defaults to $ADMIN_EMAIL")
    parser.add_argument("--name", default="Admin", help='display name (default: "Admin")')
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write the account; without this flag the script only validates and prints the plan",
    )
    return parser.parse_args(argv)


def _resolve_email(args: argparse.Namespace) -> str:
    email = (args.email or os.environ.get("ADMIN_EMAIL") or "").strip()
    if not email:
        _fail("no administrator email given; pass --email or set ADMIN_EMAIL.")
    if "@" not in email or email.endswith("@"):
        _fail(f"{email!r} does not look like an email address.")
    if email.lower() == DEFAULT_ADMIN_EMAIL:
        _fail("refusing to create the well-known development default admin in production.")
    return email


def _resolve_password() -> str:
    password = os.environ.get("ADMIN_PASSWORD")
    if password is None:
        if not sys.stdin.isatty():
            _fail(
                "ADMIN_PASSWORD is not set and stdin is not a terminal; "
                "set ADMIN_PASSWORD in the environment instead of piping it."
            )
        password = getpass.getpass("Administrator password: ")
        confirm = getpass.getpass("Repeat administrator password: ")
        if password != confirm:
            _fail("the two passwords do not match.")

    if password.strip() != password:
        _fail("the password must not start or end with whitespace.")
    if len(password) < MIN_PASSWORD_LENGTH:
        _fail(f"the password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    if password.lower() in REJECTED_PASSWORDS:
        _fail("that password is a known default; choose a different one.")
    if not (any(c.isalpha() for c in password) and any(c.isdigit() for c in password)):
        _fail("the password must contain at least one letter and one digit.")
    return password


def _hash_password(password: str) -> str:
    import bcrypt

    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _resolve_client():
    url = (os.environ.get("SUPABASE_URL") or "").strip()
    key = (os.environ.get("SUPABASE_KEY") or "").strip()
    if not url or not key:
        _fail("SUPABASE_URL and SUPABASE_KEY must be set to reach the production database.")
    try:
        from supabase import create_client
    except ImportError:
        _fail("the 'supabase' package is not installed; run pip install -r backend/requirements.txt.")
    return create_client(url, key)


def _find_existing_user(client, email: str):
    result = client.table("users").select("id,email,role").eq("email", email).limit(1).execute()
    rows = result.data or []
    return rows[0] if rows else None


def _is_duplicate_error(exc: Exception) -> bool:
    message = str(exc).lower()
    return any(
        marker in message
        for marker in ("duplicate key", "unique constraint", "unique violation", "23505")
    )


def main(argv=None) -> int:
    _load_local_env()
    args = _parse_args(argv)

    email = _resolve_email(args)
    password = _resolve_password()

    if not args.apply:
        print(f"dry run: would create administrator email={email} role=admin name={args.name!r}")
        print("nothing was written; re-run with --apply to create the account.")
        return 0

    client = _resolve_client()

    try:
        existing = _find_existing_user(client, email)
    except Exception as exc:  # pragma: no cover - depends on live Supabase
        _fail(f"could not read from Supabase ({type(exc).__name__}: {exc}).", 4)

    if existing:
        _fail(
            f"an account for {email} already exists (role={existing.get('role')!r}). "
            "This script never modifies an existing account, so nothing was changed. "
            "Rotate the password through the Supabase dashboard or a reviewed migration.",
            3,
        )

    account = {
        "id": str(uuid.uuid4()),
        "email": email,
        "password_hash": _hash_password(password),
        "name": args.name,
        "role": "admin",
        "onboarded": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        client.table("users").insert(account).execute()
    except Exception as exc:  # pragma: no cover - depends on live Supabase
        if _is_duplicate_error(exc):
            _fail(f"an account for {email} already exists; nothing was changed.", 3)
        _fail(f"creating the administrator failed ({type(exc).__name__}: {exc}).", 4)

    print(f"created administrator email={email} id={account['id']} role=admin")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
