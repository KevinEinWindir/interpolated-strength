"""Database tests: what is in PostgreSQL after the API has answered.

The other tests read data back through the API. These open a connection of
their own and read the tables directly with SQL, which is what a restarted
server would find: the app keeps nothing in memory between requests, so
anything that is in these tables has survived.

They also check the last line of defense: the rules written into schema.sql
(CHECK, UNIQUE, REFERENCES) reject bad rows even when the API is bypassed.
"""

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import db
from tests.helpers import exercise_id, new_user, workout_body


@pytest.fixture
def kevin(client: TestClient) -> dict[str, str]:
    """User A's auth header."""
    return new_user(client, "kevin")


def save_bench_and_row(client: TestClient, headers: dict, bench_kg: float) -> int:
    """Save a workout of two exercises (bench: two sets, row: one); return its id."""
    exercises = [
        {
            "exercise_id": exercise_id(client, headers, "Barbell Bench Press"),
            "sets": [{"weight_kg": bench_kg, "reps": 5}, {"weight_kg": bench_kg, "reps": 4}],
        },
        {
            "exercise_id": exercise_id(client, headers, "Barbell Row"),
            "sets": [{"weight_kg": 60, "reps": 10}],
        },
    ]
    response = client.post("/workouts", json=workout_body(exercises), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def count(conn: psycopg.Connection, table: str) -> int:
    """How many rows a table has."""
    return conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]


def test_each_set_is_stored_with_its_exercise_workout_and_owner(
    client: TestClient, kevin: dict
) -> None:
    """Two users save a workout; every stored set points at the right exercise and owner."""
    save_bench_and_row(client, kevin, bench_kg=100)
    save_bench_and_row(client, new_user(client, "alex"), bench_kg=70)

    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT u.username, e.name AS exercise, s.position, s.weight_kg, s.reps
            FROM set_entries s
            JOIN workout_exercises we ON we.id = s.workout_exercise_id
            JOIN exercises e ON e.id = we.exercise_id
            JOIN workout_sessions w ON w.id = we.workout_id
            JOIN users u ON u.id = w.user_id
            ORDER BY u.username, we.position, s.position
            """
        ).fetchall()

    stored = [tuple(row.values()) for row in rows]
    assert stored == [
        ("alex", "Barbell Bench Press", 0, 70, 5),
        ("alex", "Barbell Bench Press", 1, 70, 4),
        ("alex", "Barbell Row", 0, 60, 10),
        ("kevin", "Barbell Bench Press", 0, 100, 5),
        ("kevin", "Barbell Bench Press", 1, 100, 4),
        ("kevin", "Barbell Row", 0, 60, 10),
    ]


def test_deleting_a_workout_deletes_its_rows_and_nothing_else(
    client: TestClient, kevin: dict
) -> None:
    """ON DELETE CASCADE removes the workout's exercises and sets; the rest stays."""
    workout_id = save_bench_and_row(client, kevin, bench_kg=100)
    save_bench_and_row(client, new_user(client, "alex"), bench_kg=70)

    assert client.delete(f"/workouts/{workout_id}", headers=kevin).status_code == 204

    with db.connect() as conn:
        assert count(conn, "workout_sessions") == 1  # Alex's
        assert count(conn, "workout_exercises") == 2
        assert count(conn, "set_entries") == 3
        assert count(conn, "exercises") == 161  # the catalog is never touched
        assert count(conn, "users") == 2


# (what is wrong, an INSERT that tries it, the error PostgreSQL must raise)
BAD_ROWS = [
    (
        "a set of zero reps",
        "INSERT INTO set_entries (workout_exercise_id, position, weight_kg, reps) "
        "SELECT id, 9, 100, 0 FROM workout_exercises LIMIT 1",
        psycopg.errors.CheckViolation,
    ),
    (
        "a negative weight",
        "INSERT INTO set_entries (workout_exercise_id, position, weight_kg, reps) "
        "SELECT id, 9, -5, 5 FROM workout_exercises LIMIT 1",
        psycopg.errors.CheckViolation,
    ),
    (
        "a set that belongs to no workout",
        "INSERT INTO set_entries (workout_exercise_id, position, weight_kg, reps) "
        "VALUES (999999, 0, 100, 5)",
        psycopg.errors.ForeignKeyViolation,
    ),
    (
        "an email with capital letters",
        "INSERT INTO users (email, username, password_hash) VALUES ('A@b.com', 'someone', 'x')",
        psycopg.errors.CheckViolation,
    ),
    (
        "a second account with the same email",
        "INSERT INTO users (email, username, password_hash) "
        "VALUES ('kevin@example.com', 'kevin2', 'x')",
        psycopg.errors.UniqueViolation,
    ),
    (
        "a unit system that is neither pounds nor kilograms",
        "INSERT INTO users (email, username, password_hash, unit_system) "
        "VALUES ('a@b.com', 'someone', 'x', 'stone')",
        psycopg.errors.CheckViolation,
    ),
    (
        "following yourself",
        "INSERT INTO user_relationships (follower_id, followed_id) SELECT id, id FROM users",
        psycopg.errors.CheckViolation,
    ),
    (
        "two active programs for one user",
        "INSERT INTO programs (user_id, name, is_active) "
        "SELECT id, name, true FROM users, (VALUES ('First'), ('Second')) AS two (name)",
        psycopg.errors.UniqueViolation,
    ),
]


@pytest.mark.parametrize("sql,error", [row[1:] for row in BAD_ROWS], ids=[row[0] for row in BAD_ROWS])
def test_the_database_itself_rejects_invalid_rows(
    client: TestClient, kevin: dict, sql: str, error: type[Exception]
) -> None:
    """Each INSERT skips the API and its validation, and PostgreSQL still refuses it."""
    save_bench_and_row(client, kevin, bench_kg=100)

    with pytest.raises(error):
        with db.connect() as conn:
            conn.execute(sql)

    with db.connect() as conn:
        assert count(conn, "set_entries") == 3  # nothing was added
        assert count(conn, "users") == 1
