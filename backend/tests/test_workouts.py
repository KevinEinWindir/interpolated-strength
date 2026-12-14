"""Tests for saving and reading workouts (app/workouts.py), including authorization."""

import pytest
from fastapi.testclient import TestClient

from tests.helpers import exercise_id, new_user, workout_body

POUND_IN_KG = 0.45359237


@pytest.fixture
def kevin(client: TestClient) -> dict[str, str]:
    """User A's auth header."""
    return new_user(client, "kevin")


@pytest.fixture
def bench_and_row(client: TestClient, kevin: dict) -> tuple[int, int]:
    """Catalog ids of Barbell Bench Press and Barbell Row."""
    return (
        exercise_id(client, kevin, "Barbell Bench Press"),
        exercise_id(client, kevin, "Barbell Row"),
    )


def lb(pounds: float) -> float:
    """Pounds to kilograms, rounded to 3 decimals (how the app sends weights)."""
    return round(pounds * POUND_IN_KG, 3)


def spec_example(bench: int, row: int) -> list[dict]:
    """The example workout from specification §5: Bench Press and Barbell Row, in lb."""
    return [
        {"exercise_id": bench, "sets": [
            {"weight_kg": lb(225), "reps": 8},
            {"weight_kg": lb(245), "reps": 6},
            {"weight_kg": lb(255), "reps": 5},
        ]},
        {"exercise_id": row, "sets": [
            {"weight_kg": lb(185), "reps": 10},
            {"weight_kg": lb(195), "reps": 9},
            {"weight_kg": lb(195), "reps": 8},
        ]},
    ]


# --- Saving and reading -----------------------------------------------------------


def test_spec_example_workout_round_trips_exactly(
    client: TestClient, kevin: dict, bench_and_row: tuple[int, int]
) -> None:
    """Every exercise and set comes back in order with the same numbers."""
    bench, row = bench_and_row
    body = workout_body(spec_example(bench, row))

    created = client.post("/workouts", json=body, headers=kevin)
    assert created.status_code == 201, created.text
    fetched = client.get(f"/workouts/{created.json()['id']}", headers=kevin).json()

    assert [e["exercise_name"] for e in fetched["exercises"]] == [
        "Barbell Bench Press",
        "Barbell Row",
    ]
    sent = [(s["weight_kg"], s["reps"]) for e in body["exercises"] for s in e["sets"]]
    stored = [(s["weight_kg"], s["reps"]) for e in fetched["exercises"] for s in e["sets"]]
    assert stored == sent
    # 225 lb -> 102.058 kg -> shown again as 225 lb (to one decimal place)
    assert round(fetched["exercises"][0]["sets"][0]["weight_kg"] / POUND_IN_KG, 1) == 225.0


def test_list_is_newest_first_with_totals(
    client: TestClient, kevin: dict, bench_and_row: tuple[int, int]
) -> None:
    """Summaries are newest first; volume = weight × reps over working sets only."""
    bench, _ = bench_and_row
    client.post("/workouts", json=workout_body(
        [{"exercise_id": bench, "sets": [{"weight_kg": 50, "reps": 10}]}], name="Older", days_ago=3,
    ), headers=kevin)
    client.post("/workouts", json=workout_body(
        [{"exercise_id": bench, "sets": [
            {"weight_kg": 40, "reps": 10, "is_warmup": True},  # not counted in volume
            {"weight_kg": 100, "reps": 5},
            {"weight_kg": 100, "reps": 5},
        ]}], name="Newer", days_ago=1,
    ), headers=kevin)

    workouts = client.get("/workouts", headers=kevin).json()

    assert [w["name"] for w in workouts] == ["Newer", "Older"]
    assert workouts[0]["exercise_count"] == 1
    assert workouts[0]["set_count"] == 3
    assert workouts[0]["total_volume_kg"] == 1000  # 100×5 + 100×5


def test_list_limit_returns_the_most_recent(
    client: TestClient, kevin: dict, bench_and_row: tuple[int, int]
) -> None:
    """limit=2 returns only the two newest workouts (the Train tab uses limit=5)."""
    bench, _ = bench_and_row
    for days_ago in range(3):
        client.post("/workouts", json=workout_body(
            [{"exercise_id": bench, "sets": [{"weight_kg": 60, "reps": 5}]}],
            name=f"Day {days_ago}", days_ago=days_ago,
        ), headers=kevin)

    recent = client.get("/workouts", params={"limit": 2}, headers=kevin).json()

    assert [w["name"] for w in recent] == ["Day 0", "Day 1"]


def test_delete_own_workout(client: TestClient, kevin: dict, bench_and_row: tuple[int, int]) -> None:
    """Deleting works once; afterwards the workout is gone (404)."""
    bench, _ = bench_and_row
    workout_id = client.post("/workouts", json=workout_body(
        [{"exercise_id": bench, "sets": [{"weight_kg": 60, "reps": 5}]}]
    ), headers=kevin).json()["id"]

    assert client.delete(f"/workouts/{workout_id}", headers=kevin).status_code == 204
    assert client.get(f"/workouts/{workout_id}", headers=kevin).status_code == 404


def test_changing_units_changes_no_stored_weight(
    client: TestClient, kevin: dict, bench_and_row: tuple[int, int]
) -> None:
    """Pounds or kilograms is only how the app shows weights: the API always answers in kg."""
    bench, row = bench_and_row
    created = client.post("/workouts", json=workout_body(spec_example(bench, row)), headers=kevin)
    workout_url = f"/workouts/{created.json()['id']}"
    strength_url = f"/exercises/{bench}/strength"
    workout_before = client.get(workout_url, headers=kevin).json()
    strength_before = client.get(strength_url, headers=kevin).json()

    changed = client.patch("/me", json={"unit_system": "metric"}, headers=kevin)
    assert changed.status_code == 200, changed.text

    assert client.get(workout_url, headers=kevin).json() == workout_before
    assert client.get(strength_url, headers=kevin).json() == strength_before
    assert workout_before["exercises"][0]["sets"][0]["weight_kg"] == lb(225)


# --- Validation ------------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"exercises": []},  # nothing logged
        {"name": "   "},  # blank name
        {"finished_at": "2000-01-01T00:00:00Z"},  # ends before it starts
        {"program_id": 1, "program_day": -1},  # a program day before Day 1
    ],
)
def test_invalid_workouts_are_rejected(
    client: TestClient, kevin: dict, bench_and_row: tuple[int, int], change: dict
) -> None:
    """The backend rejects bad workouts with 422, whatever the app sends."""
    bench, _ = bench_and_row
    body = workout_body([{"exercise_id": bench, "sets": [{"weight_kg": 60, "reps": 5}]}])
    body.update(change)

    assert client.post("/workouts", json=body, headers=kevin).status_code == 422


@pytest.mark.parametrize(
    "bad_set",
    [
        {"weight_kg": 60, "reps": 0},  # no reps
        {"weight_kg": -5, "reps": 5},  # negative weight
        {"weight_kg": 2000, "reps": 5},  # impossibly heavy (over 1000 kg)
    ],
)
def test_invalid_sets_are_rejected(
    client: TestClient, kevin: dict, bench_and_row: tuple[int, int], bad_set: dict
) -> None:
    """Impossible set values get 422."""
    bench, _ = bench_and_row
    body = workout_body([{"exercise_id": bench, "sets": [bad_set]}])

    assert client.post("/workouts", json=body, headers=kevin).status_code == 422


def test_unknown_exercise_saves_nothing(
    client: TestClient, kevin: dict, bench_and_row: tuple[int, int]
) -> None:
    """One bad exercise id rejects the whole workout: nothing is half-saved."""
    bench, _ = bench_and_row
    body = workout_body([
        {"exercise_id": bench, "sets": [{"weight_kg": 60, "reps": 5}]},
        {"exercise_id": 999999, "sets": [{"weight_kg": 60, "reps": 5}]},
    ])

    assert client.post("/workouts", json=body, headers=kevin).status_code == 422
    assert client.get("/workouts", headers=kevin).json() == []


def test_workouts_require_login(client: TestClient) -> None:
    """Without a token: 401 for listing, saving, reading and deleting."""
    assert client.get("/workouts").status_code == 401
    assert client.post("/workouts", json={}).status_code == 401
    assert client.get("/workouts/1").status_code == 401
    assert client.delete("/workouts/1").status_code == 401


# --- Authorization: another user's workout ----------------------------------------


def test_user_b_cannot_read_list_or_delete_user_as_workout(
    client: TestClient, kevin: dict, bench_and_row: tuple[int, int]
) -> None:
    """Changing the id in the URL never reaches someone else's workout (404).

    This is the contract's example: User A owns a workout; User B requests it
    directly by id and is refused. The answer is 404, the same as for an id
    that does not exist, so B cannot even tell the workout exists.
    """
    bench, _ = bench_and_row
    workout_id = client.post("/workouts", json=workout_body(
        [{"exercise_id": bench, "sets": [{"weight_kg": 100, "reps": 5}]}]
    ), headers=kevin).json()["id"]
    alex = new_user(client, "alex")

    assert client.get(f"/workouts/{workout_id}", headers=alex).status_code == 404
    assert client.delete(f"/workouts/{workout_id}", headers=alex).status_code == 404
    assert client.get("/workouts", headers=alex).json() == []
    # ...and user A's workout is untouched.
    assert client.get(f"/workouts/{workout_id}", headers=kevin).status_code == 200
