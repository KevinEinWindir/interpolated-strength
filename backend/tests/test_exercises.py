"""Tests for the exercise catalog and exercise history (app/exercises.py)."""

import pytest
from fastapi.testclient import TestClient

from tests.helpers import exercise_id, new_user, workout_body


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    """A logged-in user's auth header (every exercise endpoint requires login)."""
    return new_user(client, "kevin")


def test_exercises_require_login(client: TestClient) -> None:
    """Without a token, the catalog answers 401."""
    assert client.get("/exercises").status_code == 401


def test_list_returns_whole_catalog_alphabetically(client: TestClient, headers: dict) -> None:
    """All 161 seeded exercises, sorted by name, each in one of the six groups."""
    exercises = client.get("/exercises", headers=headers).json()

    names = [exercise["name"] for exercise in exercises]
    assert len(names) == 161
    assert names == sorted(names)
    assert "Barbell Bench Press" in names
    assert {e["muscle_group"] for e in exercises} == {
        "Chest", "Back", "Shoulders", "Arms", "Legs", "Core",
    }


def test_exercise_detail(client: TestClient, headers: dict) -> None:
    """The detail includes muscles, instructions and coaching cues."""
    bench_id = exercise_id(client, headers, "Barbell Bench Press")

    detail = client.get(f"/exercises/{bench_id}", headers=headers).json()

    assert detail["muscle_group"] == "Chest"
    assert detail["equipment"] == "barbell"
    assert detail["mechanics"] == "compound"
    assert detail["setup"]
    assert len(detail["cues"]) > 0


def test_unknown_exercise_is_404(client: TestClient, headers: dict) -> None:
    """An exercise id that does not exist gets 404, for detail and history."""
    assert client.get("/exercises/999999", headers=headers).status_code == 404
    assert client.get("/exercises/999999/history", headers=headers).status_code == 404


def test_history_lists_own_sets_newest_first(client: TestClient, headers: dict) -> None:
    """History groups sets by workout, newest workout first; limit=1 gives "last time"."""
    bench_id = exercise_id(client, headers, "Barbell Bench Press")
    older = workout_body([{"exercise_id": bench_id, "sets": [{"weight_kg": 90, "reps": 5}]}], days_ago=7)
    newer = workout_body(
        [{"exercise_id": bench_id, "sets": [{"weight_kg": 100, "reps": 5}, {"weight_kg": 100, "reps": 4}]}],
        days_ago=1,
    )
    client.post("/workouts", json=older, headers=headers)
    client.post("/workouts", json=newer, headers=headers)

    history = client.get(f"/exercises/{bench_id}/history", headers=headers).json()
    last_time = client.get(
        f"/exercises/{bench_id}/history", params={"limit": 1}, headers=headers
    ).json()

    assert [len(entry["sets"]) for entry in history] == [2, 1]  # newest first
    assert [s["weight_kg"] for s in history[0]["sets"]] == [100, 100]
    assert len(last_time) == 1 and last_time[0]["sets"][0]["weight_kg"] == 100


def test_history_never_shows_another_users_sets(client: TestClient, headers: dict) -> None:
    """Authorization: user B's history of an exercise excludes user A's sets."""
    bench_id = exercise_id(client, headers, "Barbell Bench Press")
    client.post(
        "/workouts",
        json=workout_body([{"exercise_id": bench_id, "sets": [{"weight_kg": 100, "reps": 5}]}]),
        headers=headers,  # user A ("kevin") logs bench press
    )
    user_b = new_user(client, "alex")

    assert client.get(f"/exercises/{bench_id}/history", headers=user_b).json() == []
    assert len(client.get(f"/exercises/{bench_id}/history", headers=headers).json()) == 1
