"""Tests for the strength endpoint (app/strength.py), including authorization.

Weights here are kilograms. 100 kg × 5 is used throughout because its Epley
estimate is easy to check: 100 × (1 + 5/30) = 116.67.

Estimates that depend on "days ago" are compared with a tolerance of half a
percent: a workout is dated by its start, an hour before it is saved, so a test
that runs just after midnight (UTC) sees every workout as one day older.
"""

import pytest
from fastapi.testclient import TestClient

from tests.helpers import exercise_id, new_user, workout_body

E1RM_100x5 = 100 * (1 + 5 / 30)  # 116.67


@pytest.fixture
def kevin(client: TestClient) -> dict[str, str]:
    """User A's auth header."""
    return new_user(client, "kevin")


@pytest.fixture
def bench(client: TestClient, kevin: dict) -> int:
    """The Barbell Bench Press's id."""
    return exercise_id(client, kevin, "Barbell Bench Press")


def log(client: TestClient, headers: dict, exercise: int, sets: list[dict], days_ago: int = 0) -> None:
    """Save a workout of one exercise that ended `days_ago` days ago."""
    body = workout_body([{"exercise_id": exercise, "sets": sets}], days_ago=days_ago)
    assert client.post("/workouts", json=body, headers=headers).status_code == 201


def strength(client: TestClient, headers: dict, exercise: int, reps: int | None = None) -> dict:
    """GET the strength estimate, optionally for a number of target reps."""
    params = {} if reps is None else {"reps": reps}
    response = client.get(f"/exercises/{exercise}/strength", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


# --- How much history there is ------------------------------------------------------


def test_no_sets_logged_gives_no_estimate(client: TestClient, kevin: dict, bench: int) -> None:
    """A new user: method "none" and no numbers, but still a 200."""
    result = strength(client, kevin, bench)

    assert result == {
        "session_count": 0,
        "method": "none",
        "estimated_1rm_kg": None,
        "latest_set": None,
        "epley_1rm_kg": None,
        "brzycki_1rm_kg": None,
        "target_reps": 5,
        "recommended_weight_kg": None,
    }


def test_one_workout_uses_the_formula(client: TestClient, kevin: dict, bench: int) -> None:
    """Too little history to personalize: the estimate is Epley's, both baselines shown."""
    log(client, kevin, bench, [{"weight_kg": 100, "reps": 5}])

    result = strength(client, kevin, bench)

    assert result["session_count"] == 1
    assert result["method"] == "formula"
    assert result["estimated_1rm_kg"] == pytest.approx(E1RM_100x5)
    assert result["epley_1rm_kg"] == pytest.approx(E1RM_100x5)
    assert result["brzycki_1rm_kg"] == pytest.approx(112.5)
    assert (result["latest_set"]["weight_kg"], result["latest_set"]["reps"]) == (100, 5)


def test_three_workouts_use_the_personalized_model(
    client: TestClient, kevin: dict, bench: int
) -> None:
    """The best day two weeks ago still counts, faded 2%; two weaker days since do not lower it."""
    log(client, kevin, bench, [{"weight_kg": 100, "reps": 5}], days_ago=14)  # 116.67
    log(client, kevin, bench, [{"weight_kg": 90, "reps": 5}], days_ago=7)  # 105.00
    log(client, kevin, bench, [{"weight_kg": 95, "reps": 5}], days_ago=0)  # 110.83

    result = strength(client, kevin, bench)

    assert result["session_count"] == 3
    assert result["method"] == "personalized"
    assert result["estimated_1rm_kg"] == pytest.approx(E1RM_100x5 * 0.98, rel=0.005)  # 114.33
    # The formula alone, on the newest workout, would say 110.83.
    assert result["epley_1rm_kg"] == pytest.approx(95 * (1 + 5 / 30))


def test_the_same_performance_counts_for_less_when_it_is_old(
    client: TestClient, kevin: dict, bench: int
) -> None:
    """Three workouts at 100 kg × 5, the newest ten weeks ago: 116.67 faded by 10%."""
    for days_ago in (84, 77, 70):
        log(client, kevin, bench, [{"weight_kg": 100, "reps": 5}], days_ago=days_ago)

    result = strength(client, kevin, bench)

    assert result["estimated_1rm_kg"] == pytest.approx(E1RM_100x5 * 0.90, rel=0.005)  # 105.0
    assert result["estimated_1rm_kg"] < result["epley_1rm_kg"]


# --- Which sets count -----------------------------------------------------------------


def test_the_best_set_of_a_workout_is_the_one_used(
    client: TestClient, kevin: dict, bench: int
) -> None:
    """110 × 3 (121.0) beats 100 × 5 (116.67) and 80 × 10 (106.67)."""
    log(
        client,
        kevin,
        bench,
        [{"weight_kg": 100, "reps": 5}, {"weight_kg": 110, "reps": 3}, {"weight_kg": 80, "reps": 10}],
    )

    result = strength(client, kevin, bench)

    assert result["session_count"] == 1  # three sets, one workout
    assert (result["latest_set"]["weight_kg"], result["latest_set"]["reps"]) == (110, 3)
    assert result["estimated_1rm_kg"] == pytest.approx(121.0)


def test_warm_ups_bodyweight_sets_and_long_sets_are_ignored(
    client: TestClient, kevin: dict, bench: int
) -> None:
    """Only the 100 × 5 counts; a workout with no usable set is not a session."""
    log(
        client,
        kevin,
        bench,
        [
            {"weight_kg": 200, "reps": 5, "is_warmup": True},  # marked as a warm-up
            {"weight_kg": 0, "reps": 10},  # bodyweight only: nothing to estimate from
            {"weight_kg": 150, "reps": 13},  # more than 12 reps
            {"weight_kg": 100, "reps": 5},
        ],
        days_ago=1,
    )
    log(client, kevin, bench, [{"weight_kg": 0, "reps": 10}], days_ago=0)

    result = strength(client, kevin, bench)

    assert result["session_count"] == 1
    assert result["estimated_1rm_kg"] == pytest.approx(E1RM_100x5)


def test_estimates_are_separate_for_each_exercise(
    client: TestClient, kevin: dict, bench: int
) -> None:
    """Bench press sets say nothing about the squat."""
    squat = exercise_id(client, kevin, "High-Bar Back Squat")
    log(client, kevin, bench, [{"weight_kg": 100, "reps": 5}])

    assert strength(client, kevin, squat)["method"] == "none"


# --- The recommendation ---------------------------------------------------------------


def test_recommended_weight_for_the_requested_reps(
    client: TestClient, kevin: dict, bench: int
) -> None:
    """From a 116.67 kg 1RM: 100 kg for 5 reps, 92.1 kg for 8, the 1RM itself for 1."""
    log(client, kevin, bench, [{"weight_kg": 100, "reps": 5}])

    assert strength(client, kevin, bench, reps=5)["recommended_weight_kg"] == pytest.approx(100)
    eight = strength(client, kevin, bench, reps=8)
    assert eight["target_reps"] == 8
    assert eight["recommended_weight_kg"] == pytest.approx(E1RM_100x5 / (1 + 8 / 30))  # 92.1
    assert strength(client, kevin, bench, reps=1)["recommended_weight_kg"] == pytest.approx(E1RM_100x5)


@pytest.mark.parametrize("reps", [0, 13, -1])
def test_target_reps_must_be_between_1_and_12(
    client: TestClient, kevin: dict, bench: int, reps: int
) -> None:
    """The formulas are for sets of 1 to 12 reps; anything else is a 422."""
    response = client.get(f"/exercises/{bench}/strength", params={"reps": reps}, headers=kevin)

    assert response.status_code == 422


# --- Authorization ---------------------------------------------------------------------


def test_another_users_sets_never_enter_my_estimate(
    client: TestClient, kevin: dict, bench: int
) -> None:
    """Alex lifts far more than Kevin; each sees only an estimate from their own sets."""
    alex = new_user(client, "alex")
    log(client, kevin, bench, [{"weight_kg": 100, "reps": 5}])
    log(client, alex, bench, [{"weight_kg": 200, "reps": 5}])
    sam = new_user(client, "sam")  # has logged nothing

    assert strength(client, kevin, bench)["estimated_1rm_kg"] == pytest.approx(E1RM_100x5)
    assert strength(client, alex, bench)["estimated_1rm_kg"] == pytest.approx(2 * E1RM_100x5)
    assert strength(client, sam, bench)["method"] == "none"


def test_unknown_exercise_and_missing_login(client: TestClient, kevin: dict, bench: int) -> None:
    """404 for an exercise that does not exist; 401 without a token."""
    assert client.get("/exercises/999999/strength", headers=kevin).status_code == 404
    assert client.get(f"/exercises/{bench}/strength").status_code == 401
