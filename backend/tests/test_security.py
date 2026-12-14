"""Unit tests for app/security.py: password hashing and session tokens."""

from app.security import (
    hash_password,
    hash_session_token,
    new_session_token,
    verify_password,
)


def test_password_hash_is_not_the_password() -> None:
    """The stored value is an Argon2id hash, never the password itself."""
    password_hash = hash_password("correct horse")

    assert password_hash != "correct horse"
    assert "correct horse" not in password_hash
    assert password_hash.startswith("$argon2id$")


def test_correct_password_verifies_and_wrong_one_does_not() -> None:
    """verify_password accepts the right password and rejects any other."""
    password_hash = hash_password("correct horse")

    assert verify_password(password_hash, "correct horse") is True
    assert verify_password(password_hash, "wrong horse") is False


def test_same_password_hashes_differently_each_time() -> None:
    """A random salt makes two hashes of the same password differ."""
    assert hash_password("same password") != hash_password("same password")


def test_session_tokens_are_random_and_hashed_consistently() -> None:
    """Every token is new; hashing the same token always gives the same result."""
    first, second = new_session_token(), new_session_token()

    assert first != second
    assert len(first) >= 40  # 32 random bytes as URL-safe text
    assert hash_session_token(first) == hash_session_token(first)
    assert hash_session_token(first) != first
