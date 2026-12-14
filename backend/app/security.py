"""Password hashing and session tokens. Only calculations: no database and no HTTP.

What it does
    Passwords
        I never store a password, only its Argon2id hash. Argon2id is slow on
        purpose, so someone who steals the users table can't try millions of
        guesses quickly. Each hash has its own random salt, so two users with
        the same password still get different hashes. The hashing comes from
        the argon2-cffi library. I did not write my own cryptography.

    Session tokens
        A long random string the app gets at login and sends back with every
        request ("Authorization: Bearer <token>"). The database only stores its
        SHA-256 hash. A fast hash is fine here because the token is 256 random
        bits, so there is nothing to guess.

Structure
    1. hash_password()         password -> Argon2id hash
    2. verify_password()       does this password match this hash?
    3. new_session_token()     a new random token
    4. hash_session_token()    token -> SHA-256 hash

How it connects
    app/auth.py calls all four (sign-up, login, logout, and the check on every
    request). app/demo.py uses hash_password() for the demo accounts.

What it returns
    Strings (hashes and tokens), and True or False from verify_password().
"""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# One hasher with the library's recommended Argon2id settings.
_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Return the Argon2id hash of `password` (starts with `$argon2id$`)."""
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Return True if `password` matches `password_hash`, else False."""
    try:
        return _password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def new_session_token() -> str:
    """Return a new random session token (32 random bytes, URL-safe text)."""
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """Return the SHA-256 hash of `token`, as stored in `sessions.token_hash`."""
    return hashlib.sha256(token.encode()).hexdigest()
