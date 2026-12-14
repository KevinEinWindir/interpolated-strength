"""The exercise list, and the user's own history with one exercise.

What it does
    Endpoints (all need a logged-in user)
        GET /exercises                 all 161 exercises, A to Z        -> 200
        GET /exercises/{id}            one exercise with its details    -> 200 / 404
        GET /exercises/{id}/history    my past sets of that exercise    -> 200 / 404

Structure
    1. exercise_not_found()    the 404 for an exercise id that doesn't exist
    2. the three endpoints

How it connects
    Reads the `exercises` table, which app/seed.py fills from
    data/exercises.json. History also reads workout_sessions,
    workout_exercises and set_entries. app/strength.py uses
    exercise_not_found() too.

    The list is the same for everyone. History belongs to a user, so its query
    has `w.user_id = %s` (the rule explained in app/auth.py) and a user only
    ever gets their own sets.

What it returns
    The list returns id, name, muscle_group and equipment for each exercise.
    The app loads it once and searches and filters it on the phone, which is
    why there is no search here. One exercise adds its muscles, setup text and
    cues. History returns past workouts, newest first, each with its sets.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import CurrentUser, get_current_user
from app.db import DB
from app.schemas import ExerciseDetail, ExerciseHistoryEntry, ExerciseSummary, SetOut

# dependencies=[...] makes every endpoint in this file require a logged-in user.
router = APIRouter(tags=["exercises"], dependencies=[Depends(get_current_user)])


def exercise_not_found() -> HTTPException:
    """The 404 answer for an exercise id that does not exist."""
    return HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found.")


@router.get("/exercises")
def list_exercises(conn: DB) -> list[ExerciseSummary]:
    """Every exercise, sorted by name. Returns a list of ExerciseSummary."""
    rows = conn.execute(
        "SELECT id, name, muscle_group, equipment FROM exercises ORDER BY name"
    ).fetchall()
    return [ExerciseSummary(**row) for row in rows]


@router.get("/exercises/{exercise_id}")
def read_exercise(exercise_id: int, conn: DB) -> ExerciseDetail:
    """Everything about one exercise. Returns an ExerciseDetail, or 404."""
    row = conn.execute(
        """
        SELECT id, name, muscle_group, equipment, primary_muscles,
               secondary_muscles, mechanics, setup, cues
        FROM exercises
        WHERE id = %s
        """,
        (exercise_id,),
    ).fetchone()
    if row is None:
        raise exercise_not_found()
    return ExerciseDetail(**row)


@router.get("/exercises/{exercise_id}/history")
def read_exercise_history(
    exercise_id: int,
    conn: DB,
    user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[ExerciseHistoryEntry]:
    """The logged-in user's sets of this exercise, grouped by workout, newest first.

    Returns a list with one entry per workout (ExerciseHistoryEntry), or 404
    for an unknown exercise. `limit` counts workouts, not sets. The app asks
    for 1 to show "last time" while logging, and for 20 on the exercise's
    detail screen.
    """
    if conn.execute("SELECT 1 FROM exercises WHERE id = %s", (exercise_id,)).fetchone() is None:
        raise exercise_not_found()

    # Every set of this exercise in this user's workouts, newest workout first.
    rows = conn.execute(
        """
        SELECT w.id AS workout_id, w.name AS workout_name, w.started_at,
               s.position, s.weight_kg, s.reps, s.is_warmup
        FROM set_entries s
        JOIN workout_exercises we ON we.id = s.workout_exercise_id
        JOIN workout_sessions w ON w.id = we.workout_id
        WHERE w.user_id = %s AND we.exercise_id = %s
        ORDER BY w.started_at DESC, we.position, s.position
        """,
        (user["id"], exercise_id),
    ).fetchall()

    # The query gives one row per set, so group the rows by workout. A dict
    # keeps its keys in the order they were added, so newest first stays.
    entries: dict[int, ExerciseHistoryEntry] = {}
    for row in rows:
        if row["workout_id"] not in entries:
            entries[row["workout_id"]] = ExerciseHistoryEntry(
                workout_id=row["workout_id"],
                workout_name=row["workout_name"],
                started_at=row["started_at"],
                sets=[],
            )
        entries[row["workout_id"]].sets.append(SetOut(**row))
    return list(entries.values())[:limit]
