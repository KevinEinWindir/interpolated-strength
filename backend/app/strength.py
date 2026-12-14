"""The strength estimate and the recommended weight for one exercise.

What it does
    Endpoint (needs a logged-in user)
        GET /exercises/{id}/strength?reps=8    -> 200 / 404

    It answers two questions from my own logged sets:
      - What is my one-rep max (1RM) on this exercise right now?
      - What weight should I use for a set of `reps` reps?

Structure
    One endpoint, read_strength(), in four steps:
      1. get every usable set of this exercise from the database
      2. keep the best set of each workout
      3. turn those into (day, estimated 1RM) points
      4. give the points to app/strength_math.py and build the answer

How it connects
    This file only collects the sets. The math is in app/strength_math.py, and
    app/evaluation.py measures how accurate it is. It reads set_entries,
    workout_exercises and workout_sessions with `w.user_id = %s`, so another
    user's sets can never get into my estimate.

    Which sets count: working sets (no warm-ups) with a weight above zero and
    at most MAX_REPS reps. Each workout gives one point: its best set.

What it returns
    A StrengthEstimate: how many workouts it used, which method was used
    ("none", "formula" or "personalized"), the estimated 1RM, the newest
    workout's best set, what Epley and Brzycki say about that set, and the
    recommended weight for the reps asked for. All in kilograms.

Nothing is stored. The estimate is worked out again on every request, so it
always uses the newest workout and today's date.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Query

from app.auth import CurrentUser
from app.db import DB
from app.exercises import exercise_not_found
from app.schemas import StrengthEstimate, StrengthSet
from app.strength_math import MAX_REPS, brzycki, epley, estimate_one_rep_max, weight_for_reps

router = APIRouter(tags=["strength"])


@router.get("/exercises/{exercise_id}/strength")
def read_strength(
    exercise_id: int,
    conn: DB,
    user: CurrentUser,
    reps: int = Query(default=5, ge=1, le=MAX_REPS),
) -> StrengthEstimate:
    """The user's estimated 1RM on this exercise, and a weight for `reps` reps.

    Returns a StrengthEstimate, or 404 for an unknown exercise.
    """
    if conn.execute("SELECT 1 FROM exercises WHERE id = %s", (exercise_id,)).fetchone() is None:
        raise exercise_not_found()

    # Every usable set of this exercise in this user's workouts, oldest first.
    rows = conn.execute(
        """
        SELECT w.id AS workout_id, w.started_at, s.weight_kg, s.reps
        FROM set_entries s
        JOIN workout_exercises we ON we.id = s.workout_exercise_id
        JOIN workout_sessions w ON w.id = we.workout_id
        WHERE w.user_id = %s AND we.exercise_id = %s
          AND NOT s.is_warmup AND s.weight_kg > 0 AND s.reps <= %s
        ORDER BY w.started_at, w.id
        """,
        (user["id"], exercise_id, MAX_REPS),
    ).fetchall()

    # Keep one set per workout: the one with the highest Epley estimate.
    # A dict keeps its keys in the order they were added, so oldest first stays.
    best_sets: dict[int, StrengthSet] = {}
    best_values: dict[int, float] = {}
    for row in rows:
        # weight_kg arrives as an exact Decimal; the math uses ordinary floats.
        value = epley(float(row["weight_kg"]), row["reps"])
        if value > best_values.get(row["workout_id"], 0):
            best_values[row["workout_id"]] = value
            best_sets[row["workout_id"]] = StrengthSet(
                weight_kg=row["weight_kg"], reps=row["reps"], performed_at=row["started_at"]
            )

    # One (day, estimated 1RM) point per workout. Days are taken in UTC so that
    # every date in the calculation is measured the same way.
    points = [
        (best_sets[workout_id].performed_at.astimezone(UTC).date(), value)
        for workout_id, value in best_values.items()
    ]
    today = datetime.now(UTC).date()
    if points:
        # A phone whose clock runs ahead could log a workout "tomorrow".
        today = max(today, points[-1][0])

    estimate, method = estimate_one_rep_max(points, today)
    latest = list(best_sets.values())[-1] if best_sets else None
    return StrengthEstimate(
        session_count=len(points),
        method=method,
        estimated_1rm_kg=estimate,
        latest_set=latest,
        # The two textbook formulas on the newest workout's best set, to compare.
        epley_1rm_kg=None if latest is None else epley(latest.weight_kg, latest.reps),
        brzycki_1rm_kg=None if latest is None else brzycki(latest.weight_kg, latest.reps),
        target_reps=reps,
        recommended_weight_kg=None if estimate is None else weight_for_reps(estimate, reps),
    )
