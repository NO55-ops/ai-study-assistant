"""Registration password policy.

Registration used to accept any string -- including "a" -- while password reset
already enforced 8 characters and 72 bytes. Both paths now share one policy, so
a password that reset refuses can no longer be created at sign-up (and vice
versa), and an over-long password can never reach bcrypt and raise a 500.
"""
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backend_server_password_policy", ROOT / "server.py")
backend_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend_server)


@pytest.fixture
def client(monkeypatch):
    backend_server.MEMORY_STORE.clear()
    monkeypatch.setattr(backend_server, "COOKIE_SECURE", False)
    return TestClient(
        backend_server.app,
        headers={"Origin": "http://testserver"},
        raise_server_exceptions=False,
    )


def register(client, password, email="student@example.com", name="Student"):
    return client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )


# ---------------------------------------------------------------------------
# Registration: byte-length boundaries
# ---------------------------------------------------------------------------
def test_a_one_character_password_is_rejected(client):
    response = register(client, "a")

    assert response.status_code == 400, response.text
    assert "at least 8 characters" in response.json()["detail"]
    assert backend_server.MEMORY_STORE.get("users", []) == []


def test_a_seven_byte_password_is_rejected(client):
    response = register(client, "1234567")

    assert response.status_code == 400, response.text
    assert "at least 8 characters" in response.json()["detail"]


def test_an_eight_byte_password_is_accepted_and_hashed(client):
    response = register(client, "12345678")

    assert response.status_code == 200, response.text
    assert "password" not in response.text.lower().replace("password_hash", "")

    stored = backend_server.MEMORY_STORE["users"][0]
    assert len(stored["password_hash"]) == 60
    assert stored["password_hash"].startswith("$2b$")


def test_a_seventy_two_byte_password_is_accepted(client):
    response = register(client, "a" * 72)

    assert response.status_code == 200, response.text


def test_a_seventy_three_byte_password_is_rejected_before_hashing(client):
    response = register(client, "a" * 73)

    assert response.status_code == 400, response.text
    assert "72 characters" in response.json()["detail"]
    assert backend_server.MEMORY_STORE.get("users", []) == []


def test_a_multibyte_password_within_both_limits_is_accepted(client):
    # 5 katakana (3 bytes each) + 5 ASCII digits = 10 characters, 20 bytes.
    response = register(client, "パスワード12345")

    assert response.status_code == 200, response.text


def test_exactly_seventy_two_multibyte_bytes_are_accepted(client):
    # 24 characters, 3 bytes each.
    response = register(client, "あ" * 24)

    assert response.status_code == 200, response.text


def test_multibyte_characters_cannot_smuggle_past_the_byte_cap(client):
    # 25 characters (passes the character check) but 75 bytes (fails the byte
    # check). This is the case the character limit alone would miss.
    response = register(client, "あ" * 25)

    assert response.status_code == 400, response.text
    assert "72 bytes" in response.json()["detail"]
    assert backend_server.MEMORY_STORE.get("users", []) == []


def test_the_rejection_never_echoes_the_password(client):
    password = "あ" * 25
    response = register(client, password)

    assert password not in response.text


# ---------------------------------------------------------------------------
# The reset policy must not be weakened by sharing the validator
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("password", ["", None, "1234567", "a" * 73, "あ" * 25])
def test_reset_still_rejects_unacceptable_passwords(password):
    assert backend_server._validate_new_password(password) is not None


@pytest.mark.parametrize("password", ["12345678", "a" * 72, "パスワード12345", "あ" * 24])
def test_reset_still_accepts_acceptable_passwords(password):
    assert backend_server._validate_new_password(password) is None


def test_the_empty_password_keeps_its_reset_specific_wording():
    assert "new password" in backend_server._validate_new_password("")


# ---------------------------------------------------------------------------
# Oversized input must not become a bcrypt 500
# ---------------------------------------------------------------------------
def test_login_with_an_oversized_password_is_401_not_500(client):
    assert register(client, "12345678").status_code == 200

    response = client.post(
        "/api/auth/login",
        json={"email": "student@example.com", "password": "a" * 100},
    )

    assert response.status_code == 401, response.text
    assert response.json()["detail"] == "Invalid email or password"


def test_verify_password_treats_an_unusable_hash_as_a_failure():
    assert backend_server.verify_password("12345678", "not-a-bcrypt-hash") is False
    assert backend_server.verify_password("12345678", "") is False
    assert backend_server.verify_password("", "$2b$12$" + "x" * 53) is False
