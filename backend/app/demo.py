"""Makes two demo accounts that already have weeks of training history.

What it does
    Run it with `make demo` from the project root
    (or inside backend/: uv run python -m app.demo).

    A strength estimate needs history, and a demonstration can't wait eight
    weeks for it. This script adds two accounts to the development database:

        email                  username   units       what it has
        demo@strength.test     @demo      pounds      8 weeks of an Upper/Lower program,
                                                      which is its active program
        coach@strength.test    @coach     kilograms   3 workouts, and a program shared
                                                      with @demo that is waiting in
                                                      @demo's "Shared with You"

    Both passwords are DEMO_PASSWORD. The two follow each other, so either one
    can share a program with the other.

    Running it again replaces these two accounts, and everything they own,
    with a fresh copy dated from today. No other account is touched: an
    account is only replaced if BOTH its email and its username are the
    demo's. If someone else already has one of the two, the script stops and
    changes nothing.

Structure
    1. the constants     the two accounts and what each one lifts
    2. demo_week()       @demo's weights for one week
    3. save_program()    saves a program
    4. save_workout()    saves one workout
    5. seed_demo()       does everything, in one transaction
    6. the part at the bottom runs seed_demo() and prints the logins

How it connects
    It calls the same functions the endpoints run: create_program() and
    activate_program() in app/programs.py, create_workout() in
    app/workouts.py, follow() in app/connections.py and share_program() in
    app/shares.py. So the demo data passes the same checks and is stored
    exactly as if it had been typed into the app. Only the two user rows are
    inserted with SQL directly.

What it returns
    Nothing. It prints the two logins when it is done.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg

from app import db
from app.connections import follow
from app.programs import activate_program, create_program
from app.schemas import (
    ProgramDetail,
    ProgramIn,
    SetIn,
    ShareIn,
    TemplateExerciseIn,
    TemplateIn,
    WorkoutExerciseIn,
    WorkoutIn,
)
from app.security import hash_password
from app.shares import share_program
from app.workouts import create_workout

# It follows the sign-up rules (8+ characters, upper and lower case, a number).
DEMO_PASSWORD = "Strength1"

# (username, unit system) of the two accounts.
ACCOUNTS = [("demo", "imperial"), ("coach", "metric")]
# Their emails: demo@strength.test and coach@strength.test. ".test" is reserved
# for testing, so no real address ends in it.
DEMO_EMAIL = "{}@strength.test"

KG_PER_LB = 0.45359237
WEEKS = 8

# One exercise of a workout: (exercise name, sets, reps, weight in kg).
Lift = tuple[str, int, int, float]

# The two days of @demo's program, in pounds. Each exercise is
# (name, sets, reps, weight in the first week, weight added every week).
DEMO_TEMPLATES = {
    "Upper A": [
        ("Barbell Bench Press", 3, 8, 165, 5),
        ("Barbell Row", 3, 8, 135, 5),
        ("Barbell Overhead Press", 3, 8, 80, 5),
    ],
    "Lower A": [
        ("High-Bar Back Squat", 3, 5, 210, 10),
        ("Barbell Romanian Deadlift", 3, 8, 185, 10),
        ("Leg Press", 3, 10, 270, 10),
    ],
}
# How many days before today each of them was last done. Lower A (Day 2) is
# the newer one, so the program's next day is Day 1 again: Upper A.
DEMO_LAST_DONE = {"Upper A": 3, "Lower A": 1}

# The two days of @coach's program, in kilograms: (name, sets, reps, weight).
COACH_TEMPLATES: dict[str, list[Lift]] = {
    "Full Body A": [
        ("High-Bar Back Squat", 3, 5, 100),
        ("Barbell Bench Press", 3, 5, 80),
        ("Barbell Row", 3, 5, 70),
    ],
    "Full Body B": [
        ("Conventional Deadlift", 3, 5, 120),
        ("Barbell Overhead Press", 3, 5, 50),
        ("Lat Pulldown", 3, 8, 55),
    ],
}


def demo_week(exercises: list[tuple], week: int) -> list[Lift]:
    """@demo's lifts in one week (0 = the first), converted to kilograms.

    The weight goes up by the same step every week. The last week is a lighter
    one: 90% of the week before, to the nearest 5 lb. The newest workout is
    then not the best one, which is what makes the strength estimate
    interesting: "the formula on the last workout" and the estimate from the
    whole history give different answers.
    """
    lifts = []
    for name, sets, reps, start, step in exercises:
        pounds = start + step * week
        if week == WEEKS - 1:
            pounds = round(0.9 * (start + step * (week - 1)) / 5) * 5
        lifts.append((name, sets, reps, pounds * KG_PER_LB))
    return lifts


def save_program(
    conn: psycopg.Connection,
    user: dict[str, Any],
    exercise_ids: dict[str, int],
    name: str,
    days: dict[str, list[tuple]],
) -> ProgramDetail:
    """Save a program with the API's own function. `days` is {day name: exercises}.

    Only the name, sets and reps of each exercise are used (`*_` skips the
    weights): a day is a plan, and the weight is chosen when training.
    """
    body = ProgramIn(
        name=name,
        days=[
            TemplateIn(
                name=day_name,
                exercises=[
                    TemplateExerciseIn(
                        exercise_id=exercise_ids[exercise], target_sets=sets, target_reps=reps
                    )
                    for exercise, sets, reps, *_ in exercises
                ],
            )
            for day_name, exercises in days.items()
        ],
    )
    return create_program(body, conn, user)


def save_workout(
    conn: psycopg.Connection,
    user: dict[str, Any],
    exercise_ids: dict[str, int],
    name: str,
    days_ago: int,
    lifts: list[Lift],
    warmup_kg: float,
) -> None:
    """Save a one-hour workout that ended `days_ago` days ago.

    The first exercise starts with a warm-up set at `warmup_kg`. Weights are
    rounded to 3 decimals, as the app does before it sends them.
    """
    exercises = []
    for exercise, sets, reps, kg in lifts:
        entries = [SetIn(weight_kg=round(kg, 3), reps=reps) for _ in range(sets)]
        if not exercises:
            entries.insert(0, SetIn(weight_kg=round(warmup_kg, 3), reps=reps, is_warmup=True))
        exercises.append(WorkoutExerciseIn(exercise_id=exercise_ids[exercise], sets=entries))

    finished = datetime.now(UTC) - timedelta(days=days_ago)
    body = WorkoutIn(
        name=name,
        started_at=finished - timedelta(hours=1),
        finished_at=finished,
        exercises=exercises,
    )
    create_workout(body, conn, user)


def seed_demo(conn: psycopg.Connection) -> None:
    """Replace the demo accounts and everything they own.

    Everything happens in the caller's transaction: if any step fails, the
    database is left exactly as it was.
    """
    # Remove the previous copies. Both the email and the username must match,
    # so an account a person made by hand is never deleted, even if it uses
    # one of the two. (The INSERT below then fails on a UNIQUE rule.)
    # ON DELETE CASCADE (schema.sql) also removes everything the accounts own:
    # sessions, workouts, programs and their days, follows and shares.
    for username, _ in ACCOUNTS:
        conn.execute(
            "DELETE FROM users WHERE email = %s AND username = %s",
            (DEMO_EMAIL.format(username), username),
        )

    # The endpoint functions only need to know the user's id: {"id": ...}.
    users: dict[str, dict[str, Any]] = {}
    for username, unit_system in ACCOUNTS:
        users[username] = conn.execute(
            """
            INSERT INTO users (email, username, password_hash, unit_system)
            VALUES (%s, %s, %s, %s)
            RETURNING id
            """,
            (DEMO_EMAIL.format(username), username, hash_password(DEMO_PASSWORD), unit_system),
        ).fetchone()
    demo, coach = users["demo"], users["coach"]

    exercise_ids = {
        row["name"]: row["id"] for row in conn.execute("SELECT id, name FROM exercises")
    }

    # --- @demo: an Upper/Lower program, done every week for WEEKS weeks ---------
    upper_lower = save_program(conn, demo, exercise_ids, "Upper/Lower", DEMO_TEMPLATES)
    # It is the program @demo is following: the Train tab shows its next day.
    activate_program(upper_lower.id, conn, demo)
    for week in range(WEEKS):
        weeks_ago = WEEKS - 1 - week
        for name, exercises in DEMO_TEMPLATES.items():
            days_ago = 7 * weeks_ago + DEMO_LAST_DONE[name]
            lifts = demo_week(exercises, week)
            save_workout(conn, demo, exercise_ids, name, days_ago, lifts, 135 * KG_PER_LB)

    # --- @coach: a Full Body program in kilograms, three workouts so far --------
    full_body = save_program(conn, coach, exercise_ids, "Full Body Strength", COACH_TEMPLATES)
    day_a, day_b = COACH_TEMPLATES["Full Body A"], COACH_TEMPLATES["Full Body B"]
    heavier_a = [(name, sets, reps, kg + 2.5) for name, sets, reps, kg in day_a]
    save_workout(conn, coach, exercise_ids, "Full Body A", 6, day_a, 60)
    save_workout(conn, coach, exercise_ids, "Full Body B", 4, day_b, 60)
    save_workout(conn, coach, exercise_ids, "Full Body A", 2, heavier_a, 60)

    # --- They follow each other, and one program is waiting to be imported -----
    follow(coach["id"], conn, demo)  # @demo follows @coach ...
    follow(demo["id"], conn, coach)  # ... and @coach follows @demo.
    # A program can only be shared with a follower. @demo follows @coach, so
    # @coach may share with @demo.
    share_program(full_body.id, ShareIn(recipient_id=demo["id"]), conn, coach)


if __name__ == "__main__":
    try:
        # Leaving the `with` block commits; an error inside it rolls back.
        with db.connect() as conn:
            seed_demo(conn)
    except psycopg.errors.UniqueViolation:
        # users.email and users.username are UNIQUE: another account already
        # has one of the demo accounts' emails or usernames.
        raise SystemExit(
            "No changes made: another account already uses a demo email or username "
            "(demo, coach)."
        ) from None

    print(f"Demo accounts are ready. Password for both: {DEMO_PASSWORD}")
    for username, unit_system in ACCOUNTS:
        units = "pounds" if unit_system == "imperial" else "kilograms"
        print(f"  {DEMO_EMAIL.format(username):<22}@{username:<8}{units}")
