"""Loads the 161 exercises from data/exercises.json into the database.

What it does
    Reads the data file and inserts one row per exercise (muscles, equipment,
    setup text, cues). Running it again is safe: rows are matched by `slug`
    and updated, not added a second time.

Structure
    1. MUSCLE_GROUPS       turns the file's 15 muscles into the app's 6 groups
    2. seed_exercises()    the insert-or-update loop

How it connects
    Called by reset_database() in app/db.py, so it runs on `make db-reset` and
    at the start of the tests. Writes to the `exercises` table.

What it returns
    How many exercises it loaded.
"""

import json
from pathlib import Path

import psycopg

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "exercises.json"

# The data file names 15 muscles; the app filters by 6 broader groups.
# An exercise's group is the group of its first (main) primary muscle.
MUSCLE_GROUPS = {
    "chest": "Chest",
    "lats": "Back",
    "upper_back": "Back",
    "lower_back": "Back",
    "front_delts": "Shoulders",
    "side_delts": "Shoulders",
    "rear_delts": "Shoulders",
    "biceps": "Arms",
    "triceps": "Arms",
    "forearms": "Arms",
    "quads": "Legs",
    "hamstrings": "Legs",
    "glutes": "Legs",
    "calves": "Legs",
    "core": "Core",
}


def seed_exercises(conn: psycopg.Connection) -> int:
    """Insert or update every exercise in the data file. Returns how many there are."""
    exercises = json.loads(DATA_FILE.read_text())["exercises"]
    for exercise in exercises:
        conn.execute(
            """
            INSERT INTO exercises (slug, name, muscle_group, primary_muscles,
                                   secondary_muscles, equipment, mechanics, setup, cues)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (slug) DO UPDATE SET
                name = EXCLUDED.name,
                muscle_group = EXCLUDED.muscle_group,
                primary_muscles = EXCLUDED.primary_muscles,
                secondary_muscles = EXCLUDED.secondary_muscles,
                equipment = EXCLUDED.equipment,
                mechanics = EXCLUDED.mechanics,
                setup = EXCLUDED.setup,
                cues = EXCLUDED.cues
            """,
            (
                exercise["slug"],
                exercise["name"],
                MUSCLE_GROUPS[exercise["primaryMuscles"][0]],
                exercise["primaryMuscles"],  # Python lists become PostgreSQL arrays
                exercise["secondaryMuscles"],
                exercise["equipment"],
                exercise["mechanics"],
                exercise["setup"],
                exercise["cues"],
            ),
        )
    return len(exercises)
