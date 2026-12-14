"""Programs and their workout days.

What it does
    A program ("Four-Day Program") is a named list of days. A day is a workout
    template ("Upper A"): a name and the exercises to do, each with a plan
    like 3 sets of 8. Days are always saved together with their program.

    Endpoints (all need a logged-in user)
        POST   /programs                make a program with its days        -> 201
        GET    /programs                my programs, by name                -> 200
        GET    /programs/{id}           one program with its days in order  -> 200 / 404
        PUT    /programs/{id}           replace its name and all its days   -> 200 / 404
        DELETE /programs/{id}           delete it and its days              -> 204 / 404
        PUT    /programs/{id}/active    make it my active program           -> 204 / 404
        DELETE /programs/{id}/active    make it not active                  -> 204 / 404

    The active program is the one the Train tab shows. A user can have only
    one (programs_one_active_idx in schema.sql makes the database enforce
    that). Its `next_day` says which day comes next.

Structure
    1. program_not_found()      the 404 for a program that doesn't exist or isn't yours
    2. require_own_program()    404 unless the program is the user's
    3. load_days()              the days of a program with their exercises
    4. load_program()           one program with its days
    5. insert_days()            writes the days of a program
    6. advance_program()        moves a program to its next day
    7. the seven endpoints

How it connects
    Three tables, one inside the other:
        programs -> workout_templates (the days) -> template_exercises
    app/workouts.py calls advance_program() when a workout that came from a
    program is saved. app/shares.py uses require_own_program(), load_days()
    and load_program() to share and import programs.

    Same rule as workouts: every query that picks a program by id also has
    `user_id = %s`, so someone else's program is "not found" (404). A day has
    no id in the API at all. It can only be reached through its program.

What it returns
    POST, GET one and PUT return the full program (ProgramDetail: id, name,
    is_active, next_day, days). The list returns summaries with a day count.
    The delete and active endpoints return nothing (204).
"""

import psycopg
from fastapi import APIRouter, HTTPException, status

from app.auth import CurrentUser
from app.db import DB
from app.schemas import (
    ProgramDetail,
    ProgramIn,
    ProgramSummary,
    TemplateExerciseOut,
    TemplateIn,
    TemplateOut,
)

router = APIRouter(tags=["programs"])


def program_not_found() -> HTTPException:
    """The 404 answer for a program that does not exist *or is not yours*."""
    return HTTPException(status.HTTP_404_NOT_FOUND, "Program not found.")


def require_own_program(conn: psycopg.Connection, program_id: int, user_id: int) -> None:
    """Answer 404 unless the program exists and belongs to `user_id`. Returns nothing."""
    owned = conn.execute(
        "SELECT 1 FROM programs WHERE id = %s AND user_id = %s", (program_id, user_id)
    ).fetchone()
    if owned is None:
        raise program_not_found()


def load_days(conn: psycopg.Connection, program_id: int) -> list[TemplateOut]:
    """The days of a program in order, each with its exercises in order.

    Returns a list of TemplateOut. There is no user_id in this query. Whoever
    calls it must already have checked that the logged-in user is allowed to
    read this program (it is their own, or it was shared with them).
    """
    # One row per exercise of each day.
    rows = conn.execute(
        """
        SELECT t.position AS day_position, t.name AS day_name,
               te.exercise_id, e.name AS exercise_name, te.target_sets, te.target_reps
        FROM workout_templates t
        JOIN template_exercises te ON te.template_id = t.id
        JOIN exercises e ON e.id = te.exercise_id
        WHERE t.program_id = %s
        ORDER BY t.position, te.position
        """,
        (program_id,),
    ).fetchall()

    # Group the rows by day (dicts keep the order in which keys were added).
    days: dict[int, TemplateOut] = {}
    for row in rows:
        if row["day_position"] not in days:
            days[row["day_position"]] = TemplateOut(name=row["day_name"], exercises=[])
        days[row["day_position"]].exercises.append(
            TemplateExerciseOut(
                exercise_id=row["exercise_id"],
                exercise_name=row["exercise_name"],
                target_sets=row["target_sets"],
                target_reps=row["target_reps"],
            )
        )
    return list(days.values())


def load_program(conn: psycopg.Connection, program_id: int, user_id: int) -> ProgramDetail:
    """Read one of `user_id`'s programs with its days in order.

    Returns a ProgramDetail, or answers 404 if the program doesn't exist or
    belongs to someone else.
    """
    program = conn.execute(
        "SELECT id, name, is_active, next_day FROM programs WHERE id = %s AND user_id = %s",
        (program_id, user_id),
    ).fetchone()
    if program is None:
        raise program_not_found()
    return ProgramDetail(**program, days=load_days(conn, program_id))


def insert_days(conn: psycopg.Connection, program_id: int, days: list[TemplateIn]) -> None:
    """Write the days of a program in order: one template row each, then its exercises.

    Returns nothing. Answers 422 if a day has an exercise id that is not in
    the exercise list.
    """
    try:
        for day_position, day in enumerate(days):
            template = conn.execute(
                """
                INSERT INTO workout_templates (program_id, position, name)
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (program_id, day_position, day.name),
            ).fetchone()
            for position, exercise in enumerate(day.exercises):
                conn.execute(
                    """
                    INSERT INTO template_exercises
                        (template_id, exercise_id, position, target_sets, target_reps)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        template["id"],
                        exercise.exercise_id,
                        position,
                        exercise.target_sets,
                        exercise.target_reps,
                    ),
                )
    except psycopg.errors.ForeignKeyViolation:
        # An exercise_id that is not in the catalog. Raising makes get_db roll
        # back the whole request, so no half-saved program remains.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The program contains an unknown exercise."
        ) from None


def advance_program(
    conn: psycopg.Connection, program_id: int, finished_day: int, user_id: int
) -> None:
    """Move a program on to the day after `finished_day` (0 = Day 1). Returns nothing.

    Called by create_workout() in app/workouts.py when a workout that was
    started from the program is saved. After the last day comes Day 1 again.

    If the program was deleted while the user was training, or the id is
    someone else's program, nothing happens. The workout is saved either way.
    """
    day_count = conn.execute(
        """
        SELECT COUNT(t.id) AS day_count
        FROM programs p
        JOIN workout_templates t ON t.program_id = p.id
        WHERE p.id = %s AND p.user_id = %s
        """,
        (program_id, user_id),
    ).fetchone()["day_count"]
    if day_count == 0:
        return

    # "%" is the remainder: with 4 days, after day 3 (the last) comes 4 % 4 = 0.
    next_day = (finished_day + 1) % day_count
    conn.execute(
        "UPDATE programs SET next_day = %s WHERE id = %s AND user_id = %s",
        (next_day, program_id, user_id),
    )


@router.post("/programs", status_code=status.HTTP_201_CREATED)
def create_program(body: ProgramIn, conn: DB, user: CurrentUser) -> ProgramDetail:
    """Save a new program and its days. Returns it as a ProgramDetail.

    A new program is not active. The user has to make it active.
    """
    program = conn.execute(
        "INSERT INTO programs (user_id, name) VALUES (%s, %s) RETURNING id",
        (user["id"], body.name),
    ).fetchone()
    insert_days(conn, program["id"], body.days)
    return load_program(conn, program["id"], user["id"])


@router.get("/programs")
def list_programs(conn: DB, user: CurrentUser) -> list[ProgramSummary]:
    """The logged-in user's programs by name. Returns a list of ProgramSummary (with day counts)."""
    rows = conn.execute(
        """
        SELECT p.id, p.name, p.is_active, COUNT(t.id) AS day_count
        FROM programs p
        LEFT JOIN workout_templates t ON t.program_id = p.id
        WHERE p.user_id = %s
        GROUP BY p.id
        ORDER BY p.name, p.id
        """,
        (user["id"],),
    ).fetchall()
    return [ProgramSummary(**row) for row in rows]


@router.get("/programs/{program_id}")
def read_program(program_id: int, conn: DB, user: CurrentUser) -> ProgramDetail:
    """One of the user's programs with its days in order. Returns a ProgramDetail, or 404."""
    return load_program(conn, program_id, user["id"])


@router.put("/programs/{program_id}")
def replace_program(
    program_id: int, body: ProgramIn, conn: DB, user: CurrentUser
) -> ProgramDetail:
    """Replace a program's name and all its days with the ones sent. Returns the new version."""
    # The program keeps its place (next_day) unless it now has too few days
    # for that; then it starts again from Day 1.
    updated = conn.execute(
        """
        UPDATE programs
        SET name = %s,
            next_day = CASE WHEN next_day < %s THEN next_day ELSE 0 END
        WHERE id = %s AND user_id = %s
        """,
        (body.name, len(body.days), program_id, user["id"]),
    ).rowcount
    if updated == 0:
        raise program_not_found()

    # The simplest edit that is always right: delete every old day and insert
    # the new list. ON DELETE CASCADE removes the old days' exercises too.
    conn.execute("DELETE FROM workout_templates WHERE program_id = %s", (program_id,))
    insert_days(conn, program_id, body.days)
    return load_program(conn, program_id, user["id"])


@router.delete("/programs/{program_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_program(program_id: int, conn: DB, user: CurrentUser) -> None:
    """Delete one of the user's programs and its days. Logged workouts are kept."""
    deleted = conn.execute(
        "DELETE FROM programs WHERE id = %s AND user_id = %s", (program_id, user["id"])
    ).rowcount
    if deleted == 0:
        raise program_not_found()


@router.put("/programs/{program_id}/active", status_code=status.HTTP_204_NO_CONTENT)
def activate_program(program_id: int, conn: DB, user: CurrentUser) -> None:
    """Make this the user's active program, in place of any other."""
    require_own_program(conn, program_id, user["id"])
    # Two steps, in this order. The database only allows one active program
    # per user at any moment, so the old one has to stop being active first.
    conn.execute(
        "UPDATE programs SET is_active = false WHERE user_id = %s AND is_active", (user["id"],)
    )
    conn.execute(
        "UPDATE programs SET is_active = true WHERE id = %s AND user_id = %s",
        (program_id, user["id"]),
    )


@router.delete("/programs/{program_id}/active", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_program(program_id: int, conn: DB, user: CurrentUser) -> None:
    """Make this program not active. The user then has no active program."""
    updated = conn.execute(
        "UPDATE programs SET is_active = false WHERE id = %s AND user_id = %s",
        (program_id, user["id"]),
    ).rowcount
    if updated == 0:
        raise program_not_found()
