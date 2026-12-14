"""Accounts and logins: sign up, log in, log out, and "who is this?".

What it does
    Endpoints
        POST  /auth/register    make an account and log in       -> 201 + token
        POST  /auth/login       log in with email and password   -> 200 + token
        POST  /auth/logout      end the current login            -> 204
        GET   /me               my own account                   -> 200
        PATCH /me               switch between lb and kg         -> 200

    It also has the check that runs on almost every request in the backend:
    get_current_user() turns the token in the "Authorization: Bearer <token>"
    header into a user, or answers 401.

Structure
    1. unauthorized()        the one 401 answer used for every login failure
    2. get_current_user()    token -> user, or 401
    3. CurrentUser           what an endpoint asks for when it needs a logged-in
                             user:  def endpoint(user: CurrentUser)
    4. start_session()       makes a session row and returns the token
    5. the five endpoints

How it connects
    Uses app/security.py for hashing, app/db.py for the connection, and the
    `users` and `sessions` tables. Every other endpoint file imports
    CurrentUser from here.

    There are two different questions:
      - Authentication ("who is making this request?") is answered here.
      - Authorization ("can this user see this?") is a rule every other file
        follows: any query on data a user owns has `user_id = %s` with the
        logged-in user's id. Someone else's row is then just not found, and
        the endpoint answers 404, the same as for a row that doesn't exist.

What it returns
    Sign-up and login return {token, user}. /me returns the user: id, email,
    username, unit_system, created_at. The password hash is never returned.
"""

from datetime import timedelta
from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db import DB
from app.schemas import LoginRequest, RegisterRequest, SessionResponse, UpdateMeRequest, UserResponse
from app.security import hash_password, hash_session_token, new_session_token, verify_password

router = APIRouter(tags=["auth"])

# How long a login lasts before the user has to log in again.
SESSION_LIFETIME = timedelta(days=30)

# Reads the "Authorization: Bearer <token>" header. With auto_error=False a
# missing header gives None and not FastAPI's own error, so every failure gets
# the same 401 below. It also adds the "Authorize" button to /docs.
bearer_scheme = HTTPBearer(auto_error=False)
BearerToken = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]


def unauthorized() -> HTTPException:
    """The one 401 response used for every authentication failure."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not logged in, or the session has expired.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(conn: DB, credentials: BearerToken) -> dict[str, Any]:
    """Find out who is making this request. Runs before any endpoint that asks for CurrentUser.

    Returns the logged-in user as a dict (id, email, username, unit_system,
    created_at), or answers 401. No header, an unknown token, a logged-out
    token and an expired token all get the same 401, so the answer gives away
    nothing about which one it was.
    """
    if credentials is None:
        raise unauthorized()

    # Find the session by the token's hash, and its user, in one query. An
    # expired session is treated exactly like a missing one.
    user = conn.execute(
        """
        SELECT users.id, users.email, users.username, users.unit_system,
               users.created_at
        FROM sessions
        JOIN users ON users.id = sessions.user_id
        WHERE sessions.token_hash = %s
          AND sessions.expires_at > now()
        """,
        (hash_session_token(credentials.credentials),),
    ).fetchone()

    if user is None:
        raise unauthorized()
    return user


# What an endpoint declares to require a logged-in user:  def f(user: CurrentUser)
CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]


def start_session(conn: psycopg.Connection, user: dict[str, Any]) -> SessionResponse:
    """Log `user` in: save a new session row and return {token, user}.

    This is the only time the token itself exists on the server. Only its
    hash is stored, so it can't be shown again later.
    """
    token = new_session_token()
    conn.execute(
        """
        INSERT INTO sessions (token_hash, user_id, expires_at)
        VALUES (%s, %s, now() + %s)
        """,
        (hash_session_token(token), user["id"], SESSION_LIFETIME),
    )
    return SessionResponse(token=token, user=UserResponse(**user))


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, conn: DB) -> SessionResponse:
    """Make an account and log the new user in. Returns {token, user}.

    There is no confirmation email. The account works right away.
    Answers 409 if the email or username is already taken.
    """
    try:
        user = conn.execute(
            """
            INSERT INTO users (email, username, password_hash)
            VALUES (%s, %s, %s)
            RETURNING id, email, username, unit_system, created_at
            """,
            (body.email.lower(), body.username.lower(), hash_password(body.password)),
        ).fetchone()
    except psycopg.errors.UniqueViolation as error:
        # The UNIQUE rules in schema.sql rejected a duplicate. Letting the
        # database do this is safer than checking with a SELECT first: two
        # identical sign-ups arriving together could both pass a SELECT check.
        taken = "email" if "email" in (error.diag.constraint_name or "") else "username"
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"That {taken} is already taken."
        ) from None

    return start_session(conn, user)


@router.post("/auth/login")
def login(body: LoginRequest, conn: DB) -> SessionResponse:
    """Log in with email and password. Returns {token, user}, or 401 if either is wrong."""
    user = conn.execute(
        """
        SELECT id, email, username, unit_system, created_at, password_hash
        FROM users
        WHERE email = %s
        """,
        (body.email.strip().lower(),),
    ).fetchone()

    # Same answer whether the email is unknown or the password is wrong, so the
    # login form cannot be used to discover which emails have accounts.
    wrong_login = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Incorrect email or password."
    )
    if user is None:
        raise wrong_login

    # Take the hash out of the dict, so it can never end up in the response.
    password_hash = user.pop("password_hash")
    if not verify_password(password_hash, body.password):
        raise wrong_login

    return start_session(conn, user)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(conn: DB, credentials: BearerToken) -> None:
    """Log out: delete the session row, so the token stops working right away."""
    if credentials is None:
        raise unauthorized()

    deleted = conn.execute(
        "DELETE FROM sessions WHERE token_hash = %s",
        (hash_session_token(credentials.credentials),),
    ).rowcount

    if deleted == 0:
        raise unauthorized()


@router.get("/me")
def read_me(user: CurrentUser) -> UserResponse:
    """Return the logged-in user's own account."""
    return UserResponse(**user)


@router.patch("/me")
def update_me(body: UpdateMeRequest, conn: DB, user: CurrentUser) -> UserResponse:
    """Switch the logged-in user between pounds and kilograms. Returns the updated user.

    This only changes how the app SHOWS weights. Every weight in the database
    is in kilograms no matter what the setting is, so no workout is touched.
    The app converts when it shows a number or reads one that was typed in.

    The row to change is picked by the token (user["id"]), never by anything
    in the request body, so a user can only change their own setting.
    """
    updated = conn.execute(
        """
        UPDATE users
        SET unit_system = %s
        WHERE id = %s
        RETURNING id, email, username, unit_system, created_at
        """,
        (body.unit_system, user["id"]),
    ).fetchone()
    return UserResponse(**updated)
