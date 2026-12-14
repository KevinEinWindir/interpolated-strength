"""Sharing a program with a follower, and importing a shared program.

What it does
    Endpoints (all need a logged-in user)
        POST   /programs/{id}/shares    share one of my programs       -> 201 / 404 / 409 / 422
        GET    /shares                  programs shared with me        -> 200
        GET    /shares/{id}             look at one before importing   -> 200 / 404
        POST   /shares/{id}/import      copy it into my account        -> 201 / 404
        DELETE /shares/{id}             dismiss it without importing   -> 204 / 404

    The rules (the specification says shared things get their own permission rules):
      - Only the owner can share a program, and only with someone who follows them.
      - A share lets the person it was sent to READ the program, and only
        through /shares/{id}. The program keeps its normal protection:
        /programs/{id} still answers 404 to everyone but the owner.
      - Importing makes a copy that belongs to the recipient: a new program
        with new copies of its days. The copy and the original share no rows,
        so neither user can change the other's.
      - Only the recipient can view, import or dismiss a share. For anyone
        else, the sender included, it is "not found".

Structure
    1. load_share()      reads a share that was sent to this user, or 404
    2. copy_program()    copies a program and its days to a new owner
    3. the five endpoints

How it connects
    Table: program_shares (one row = one program waiting in someone's inbox).
    Uses require_own_program(), load_days() and load_program() from
    app/programs.py, and checks user_relationships (app/connections.py) to
    see that the recipient follows the sender.

What it returns
    Sharing returns the new share's id. The inbox returns summaries: program
    name, who sent it, day count. One share returns the program's days.
    Importing returns the new copy as a full program (ProgramDetail).
"""

from typing import Any

import psycopg
from fastapi import APIRouter, HTTPException, status

from app.auth import CurrentUser
from app.db import DB
from app.programs import load_days, load_program, require_own_program
from app.schemas import ProgramDetail, ShareCreated, ShareDetail, ShareIn, ShareSummary

router = APIRouter(tags=["shares"])


def load_share(conn: psycopg.Connection, share_id: int, user_id: int) -> dict[str, Any]:
    """Read a share that was sent TO `user_id`, or answer 404.

    Returns a dict: id, program_id, program_name, sender_username, created_at.
    """
    share = conn.execute(
        """
        SELECT s.id, s.program_id, p.name AS program_name,
               u.username AS sender_username, s.created_at
        FROM program_shares s
        JOIN programs p ON p.id = s.program_id
        JOIN users u ON u.id = p.user_id
        WHERE s.id = %s AND s.recipient_id = %s
        """,
        (share_id, user_id),
    ).fetchone()
    if share is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shared program not found.")
    return share


def copy_program(conn: psycopg.Connection, program_id: int, new_owner_id: int) -> int:
    """Copy a program and its days into `new_owner_id`'s account.

    Returns the new program's id. Every row is new and owned by the new owner;
    nothing points back at the original. The copy is not active and starts at
    Day 1 (the column defaults), whatever the original's state is.
    """
    new_program = conn.execute(
        """
        INSERT INTO programs (user_id, name)
        SELECT %s, name FROM programs WHERE id = %s
        RETURNING id
        """,
        (new_owner_id, program_id),
    ).fetchone()

    days = conn.execute(
        "SELECT id, position, name FROM workout_templates WHERE program_id = %s ORDER BY position",
        (program_id,),
    ).fetchall()
    for day in days:
        copy = conn.execute(
            """
            INSERT INTO workout_templates (program_id, position, name)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (new_program["id"], day["position"], day["name"]),
        ).fetchone()
        # INSERT ... SELECT copies every exercise row of the day at once.
        conn.execute(
            """
            INSERT INTO template_exercises
                (template_id, exercise_id, position, target_sets, target_reps)
            SELECT %s, exercise_id, position, target_sets, target_reps
            FROM template_exercises
            WHERE template_id = %s
            """,
            (copy["id"], day["id"]),
        )
    return new_program["id"]


@router.post("/programs/{program_id}/shares", status_code=status.HTTP_201_CREATED)
def share_program(program_id: int, body: ShareIn, conn: DB, user: CurrentUser) -> ShareCreated:
    """Offer one of the user's programs to one of their followers. Returns the new share's id."""
    # 1. The program must be the sender's own.
    require_own_program(conn, program_id, user["id"])

    # 2. The recipient must follow the sender. This one check also rejects a
    #    recipient who does not exist, and sharing with yourself.
    follows = conn.execute(
        "SELECT 1 FROM user_relationships WHERE follower_id = %s AND followed_id = %s",
        (body.recipient_id, user["id"]),
    ).fetchone()
    if follows is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "You can only share a program with someone who follows you.",
        )

    try:
        share = conn.execute(
            "INSERT INTO program_shares (program_id, recipient_id) VALUES (%s, %s) RETURNING id",
            (program_id, body.recipient_id),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        # UNIQUE (program_id, recipient_id): it is already waiting in their inbox.
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You already shared this program with that user."
        ) from None
    return ShareCreated(id=share["id"])


@router.get("/shares")
def list_shares(conn: DB, user: CurrentUser) -> list[ShareSummary]:
    """Programs shared with the logged-in user and not imported yet, newest first.

    Returns a list of ShareSummary. This is the "Shared with You" list.
    """
    rows = conn.execute(
        """
        SELECT s.id, p.name AS program_name, u.username AS sender_username,
               COUNT(t.id) AS day_count, s.created_at
        FROM program_shares s
        JOIN programs p ON p.id = s.program_id
        JOIN users u ON u.id = p.user_id
        LEFT JOIN workout_templates t ON t.program_id = p.id
        WHERE s.recipient_id = %s
        GROUP BY s.id, p.id, u.id
        ORDER BY s.created_at DESC, s.id DESC
        """,
        (user["id"],),
    ).fetchall()
    return [ShareSummary(**row) for row in rows]


@router.get("/shares/{share_id}")
def read_share(share_id: int, conn: DB, user: CurrentUser) -> ShareDetail:
    """One shared program with its days and exercises (sets × reps), for the person it was sent to.

    Returns a ShareDetail, or 404.
    """
    share = load_share(conn, share_id, user["id"])
    return ShareDetail(
        id=share["id"],
        program_name=share["program_name"],
        sender_username=share["sender_username"],
        created_at=share["created_at"],
        # No user_id needed inside load_days: load_share proved this program
        # was shared with the logged-in user.
        days=load_days(conn, share["program_id"]),
    )


@router.post("/shares/{share_id}/import", status_code=status.HTTP_201_CREATED)
def import_share(share_id: int, conn: DB, user: CurrentUser) -> ProgramDetail:
    """Copy a shared program into the recipient's account and return the copy.

    The copy and removing the share from the inbox happen in the request's one
    transaction (see app/db.py): either both happen or neither does.
    """
    share = load_share(conn, share_id, user["id"])
    new_program_id = copy_program(conn, share["program_id"], user["id"])
    conn.execute("DELETE FROM program_shares WHERE id = %s", (share_id,))
    return load_program(conn, new_program_id, user["id"])


@router.delete("/shares/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_share(share_id: int, conn: DB, user: CurrentUser) -> None:
    """Remove a share from the recipient's inbox without importing it."""
    deleted = conn.execute(
        "DELETE FROM program_shares WHERE id = %s AND recipient_id = %s",
        (share_id, user["id"]),
    ).rowcount
    if deleted == 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shared program not found.")
