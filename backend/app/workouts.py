"""Saving and reading the user's workouts.

What it does
    Endpoints (all need a logged-in user)
        POST   /workouts         save a finished workout with its sets    -> 201
        GET    /workouts         my workouts, newest first (summaries)    -> 200
        GET    /workouts/{id}    one workout with every set               -> 200 / 404
        DELETE /workouts/{id}    delete one workout                       -> 204 / 404

    The app keeps the workout on the phone while I train and sends it once,
    when I tap Finish. The whole save is one transaction (see app/db.py), so
    if any part fails nothing is saved.

Structure
    1. workout_not_found()    the 404 for a workout that doesn't exist or isn't yours
    2. load_workout()         reads one workout with its exercises and sets
    3. the four endpoints

How it connects
    Three tables, one inside the other:
        workout_sessions (the workout)
          -> workout_exercises (its exercises, in order)
            -> set_entries (their sets, in order)
    If the workout was started from a program, create_workout() calls
    advance_program() in app/programs.py to move that program to its next day.
    The workout itself keeps no link to the program.

    Every query that picks a workout by id also has `user_id = %s`. Someone
    else's workout is "not found" (404), the same answer as an id that doesn't
    exist, so nobody can even tell that it exists.

What it returns
    POST and GET /workouts/{id} return the full workout (WorkoutDetail).
    GET /workouts returns summaries: name, times, how many exercises and sets,
    and the total volume in kg. DELETE returns nothing (204).
"""

import psycopg
from fastapi import APIRouter, HTTPException, Query, status

from app.auth import CurrentUser
from app.db import DB
from app.programs import advance_program
from app.schemas import SetOut, WorkoutDetail, WorkoutExerciseOut, WorkoutIn, WorkoutSummary

router = APIRouter(tags=["workouts"])


def workout_not_found() -> HTTPException:
    """The 404 answer for a workout that does not exist *or is not yours*."""
    return HTTPException(status.HTTP_404_NOT_FOUND, "Workout not found.")


def load_workout(conn: psycopg.Connection, workout_id: int, user_id: int) -> WorkoutDetail:
    """Read one of `user_id`'s workouts with all its exercises and sets.

    Returns a WorkoutDetail, or answers 404 if the workout doesn't exist or
    belongs to someone else. Used by POST /workouts and GET /workouts/{id}.
    """
    workout = conn.execute(
        """
        SELECT id, name, started_at, finished_at
        FROM workout_sessions
        WHERE id = %s AND user_id = %s
        """,
        (workout_id, user_id),
    ).fetchone()
    if workout is None:
        raise workout_not_found()

    # Every set of the workout in one query (not one query per exercise).
    # No user_id needed here: the query above already proved the workout is theirs.
    rows = conn.execute(
        """
        SELECT we.position AS exercise_position, we.exercise_id, e.name AS exercise_name,
               s.position, s.weight_kg, s.reps, s.is_warmup
        FROM workout_exercises we
        JOIN exercises e ON e.id = we.exercise_id
        JOIN set_entries s ON s.workout_exercise_id = we.id
        WHERE we.workout_id = %s
        ORDER BY we.position, s.position
        """,
        (workout_id,),
    ).fetchall()

    # One row per set; group the rows by their exercise's position.
    exercises: dict[int, WorkoutExerciseOut] = {}
    for row in rows:
        position = row["exercise_position"]
        if position not in exercises:
            exercises[position] = WorkoutExerciseOut(
                exercise_id=row["exercise_id"],
                exercise_name=row["exercise_name"],
                position=position,
                sets=[],
            )
        exercises[position].sets.append(SetOut(**row))

    return WorkoutDetail(**workout, exercises=list(exercises.values()))


@router.post("/workouts", status_code=status.HTTP_201_CREATED)
def create_workout(body: WorkoutIn, conn: DB, user: CurrentUser) -> WorkoutDetail:
    """Save a finished workout and return it as it was stored.

    Three levels of INSERT: the workout, then each exercise in order, then
    each of its sets in order. If the workout came from a program, that
    program then moves on to its next day.
    """
    workout = conn.execute(
        """
        INSERT INTO workout_sessions (user_id, name, started_at, finished_at)
        VALUES (%s, %s, %s, %s)
        RETURNING id
        """,
        (user["id"], body.name, body.started_at, body.finished_at),
    ).fetchone()

    try:
        for exercise_position, exercise in enumerate(body.exercises):
            workout_exercise = conn.execute(
                """
                INSERT INTO workout_exercises (workout_id, exercise_id, position)
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (workout["id"], exercise.exercise_id, exercise_position),
            ).fetchone()
            for set_position, entry in enumerate(exercise.sets):
                conn.execute(
                    """
                    INSERT INTO set_entries
                        (workout_exercise_id, position, weight_kg, reps, is_warmup)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        workout_exercise["id"],
                        set_position,
                        entry.weight_kg,
                        entry.reps,
                        entry.is_warmup,
                    ),
                )
    except psycopg.errors.ForeignKeyViolation:
        # An exercise_id that is not in the catalog. Raising here makes get_db
        # roll back everything above, so no half-saved workout remains.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The workout contains an unknown exercise."
        ) from None

    # Started from a program: the day after the one just done is next.
    if body.program_id is not None and body.program_day is not None:
        advance_program(conn, body.program_id, body.program_day, user["id"])

    return load_workout(conn, workout["id"], user["id"])


@router.get("/workouts")
def list_workouts(
    conn: DB,
    user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[WorkoutSummary]:
    """The user's `limit` most recent workouts, newest first, with counts and volume.

    One query works out every row's totals. There is no extra query per workout.
    """
    rows = conn.execute(
        """
        SELECT w.id, w.name, w.started_at, w.finished_at,
               COUNT(DISTINCT we.id) AS exercise_count,
               COUNT(s.id) AS set_count,
               -- volume = weight × reps, summed over working sets only
               COALESCE(SUM(s.weight_kg * s.reps) FILTER (WHERE NOT s.is_warmup), 0)
                   AS total_volume_kg
        FROM workout_sessions w
        LEFT JOIN workout_exercises we ON we.workout_id = w.id
        LEFT JOIN set_entries s ON s.workout_exercise_id = we.id
        WHERE w.user_id = %s
        GROUP BY w.id
        ORDER BY w.started_at DESC
        LIMIT %s
        """,
        (user["id"], limit),
    ).fetchall()
    return [WorkoutSummary(**row) for row in rows]


@router.get("/workouts/{workout_id}")
def read_workout(workout_id: int, conn: DB, user: CurrentUser) -> WorkoutDetail:
    """Return one of the user's workouts with every set, or 404."""
    return load_workout(conn, workout_id, user["id"])


@router.delete("/workouts/{workout_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workout(workout_id: int, conn: DB, user: CurrentUser) -> None:
    """Delete one of the user's workouts (its exercises and sets go with it)."""
    deleted = conn.execute(
        "DELETE FROM workout_sessions WHERE id = %s AND user_id = %s",
        (workout_id, user["id"]),
    ).rowcount
    if deleted == 0:
        raise workout_not_found()
