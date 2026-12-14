"""Following other users.

What it does
    Endpoints (all need a logged-in user)
        GET    /users?search=al         users whose username starts with "al"  -> 200
        GET    /following               the users I follow                     -> 200
        GET    /followers               the users who follow me                -> 200
        PUT    /following/{user_id}     follow a user                          -> 204 / 404 / 422
        DELETE /following/{user_id}     stop following a user                  -> 204 / 404

    Following is one-way and needs no approval. It does exactly one thing: a
    user can share a program with their followers (app/shares.py). So
    following someone means "you can send me programs", and unfollowing takes
    that back. There are no feeds, messages, likes or comments. The contract
    rules them out.

Structure
    Just the five endpoints. Each one is a single query.

How it connects
    Reads `users`, and reads and writes `user_relationships` (one row = one
    user following another). app/shares.py checks that table before it lets a
    program be shared.

What it returns
    Lists of PublicUser: id, username and is_following (do I follow them?).
    Other users are only ever shown by username. Nothing here returns another
    user's email, workouts or programs. Follow and unfollow return nothing (204).
"""

import psycopg
from fastapi import APIRouter, HTTPException, Query, status

from app.auth import CurrentUser
from app.db import DB
from app.schemas import PublicUser

router = APIRouter(tags=["connections"])


@router.get("/users")
def search_users(
    conn: DB,
    user: CurrentUser,
    # The same characters a username may contain (see RegisterRequest), so
    # anything else is rejected with 422 before the query runs.
    search: str = Query(pattern=r"^[A-Za-z0-9_]{1,20}$"),
) -> list[PublicUser]:
    """Up to 20 other users whose username starts with `search`, A to Z.

    Returns a list of PublicUser. I use starts_with() and not LIKE 'al%'
    because `_` is allowed in usernames and LIKE would read it as "any
    character".
    """
    rows = conn.execute(
        """
        SELECT u.id, u.username,
               EXISTS (SELECT 1 FROM user_relationships r
                       WHERE r.follower_id = %s AND r.followed_id = u.id) AS is_following
        FROM users u
        WHERE starts_with(u.username, %s) AND u.id <> %s
        ORDER BY u.username
        LIMIT 20
        """,
        (user["id"], search.lower(), user["id"]),
    ).fetchall()
    return [PublicUser(**row) for row in rows]


@router.get("/following")
def list_following(conn: DB, user: CurrentUser) -> list[PublicUser]:
    """The users the logged-in user follows, A to Z. Returns a list of PublicUser."""
    rows = conn.execute(
        """
        SELECT u.id, u.username, true AS is_following
        FROM user_relationships r
        JOIN users u ON u.id = r.followed_id
        WHERE r.follower_id = %s
        ORDER BY u.username
        """,
        (user["id"],),
    ).fetchall()
    return [PublicUser(**row) for row in rows]


@router.get("/followers")
def list_followers(conn: DB, user: CurrentUser) -> list[PublicUser]:
    """The users who follow the logged-in user, A to Z. These are the people they can share with.

    Returns a list of PublicUser. `is_following` says if the logged-in user
    follows each one back.
    """
    rows = conn.execute(
        """
        SELECT u.id, u.username,
               EXISTS (SELECT 1 FROM user_relationships back
                       WHERE back.follower_id = %s AND back.followed_id = u.id) AS is_following
        FROM user_relationships r
        JOIN users u ON u.id = r.follower_id
        WHERE r.followed_id = %s
        ORDER BY u.username
        """,
        (user["id"], user["id"]),
    ).fetchall()
    return [PublicUser(**row) for row in rows]


@router.put("/following/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def follow(user_id: int, conn: DB, user: CurrentUser) -> None:
    """Start following `user_id`. Returns nothing. Following someone twice is not an error."""
    if user_id == user["id"]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "You cannot follow yourself.")
    try:
        # The follower is always the logged-in user, never an id from the
        # request, so nobody can make someone else follow a user.
        # ON CONFLICT DO NOTHING: if the row already exists, leave it.
        conn.execute(
            """
            INSERT INTO user_relationships (follower_id, followed_id)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
            """,
            (user["id"], user_id),
        )
    except psycopg.errors.ForeignKeyViolation:
        # followed_id must be an existing user (REFERENCES users in schema.sql).
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.") from None


@router.delete("/following/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def unfollow(user_id: int, conn: DB, user: CurrentUser) -> None:
    """Stop following `user_id`. They can no longer share programs with you. Returns nothing.

    Programs they already shared stay in the inbox until imported or dismissed.
    """
    deleted = conn.execute(
        "DELETE FROM user_relationships WHERE follower_id = %s AND followed_id = %s",
        (user["id"], user_id),
    ).rowcount
    if deleted == 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You are not following that user.")
