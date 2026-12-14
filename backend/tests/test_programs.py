"""Tests for programs and their workout days (app/programs.py), including authorization."""

import pytest
from fastapi.testclient import TestClient

from app import db
from tests.helpers import exercise_id, new_program, new_user, program_body, workout_body

# The contract's example: "Day 1 — Upper A, Day 2 — Lower A, Day 3 — Upper B,
# Day 4 — Lower B". Day name -> its exercises.
FOUR_DAYS = {
    "Upper A": ["Barbell Bench Press", "Barbell Row"],
    "Lower A": ["High-Bar Back Squat"],
    "Upper B": ["Barbell Overhead Press", "Pull-Up"],
    "Lower B": ["Conventional Deadlift"],
}


@pytest.fixture
def kevin(client: TestClient) -> dict[str, str]:
    """User A's auth header."""
    return new_user(client, "kevin")


def read(client: TestClient, headers: dict, program_id: int) -> dict:
    """One program as `GET /programs/{id}` returns it."""
    response = client.get(f"/programs/{program_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def day_names(client: TestClient, headers: dict, program_id: int) -> list[str]:
    """The names of a program's days, in order."""
    return [day["name"] for day in read(client, headers, program_id)["days"]]


def finish_day(client: TestClient, headers: dict, program_id: int, day: int) -> None:
    """Save a workout that was started from day `day` (0 = Day 1) of a program."""
    bench = exercise_id(client, headers, "Barbell Bench Press")
    body = workout_body([{"exercise_id": bench, "sets": [{"weight_kg": 100, "reps": 5}]}])
    body.update({"program_id": program_id, "program_day": day})
    response = client.post("/workouts", json=body, headers=headers)
    assert response.status_code == 201, response.text


# --- Creating, reading, editing, deleting -----------------------------------------


def test_contract_example_program_keeps_its_days_and_exercises_in_order(
    client: TestClient, kevin: dict
) -> None:
    """The "Four-Day Program" comes back as it was sent: days, exercises, sets × reps."""
    body = program_body(client, kevin, "Four-Day Program", FOUR_DAYS)
    body["days"][1]["exercises"][0].update({"target_sets": 5, "target_reps": 5})

    created = client.post("/programs", json=body, headers=kevin)

    assert created.status_code == 201, created.text
    program = read(client, kevin, created.json()["id"])
    assert program["name"] == "Four-Day Program"
    days = {
        day["name"]: [exercise["exercise_name"] for exercise in day["exercises"]]
        for day in program["days"]
    }
    assert days == FOUR_DAYS
    assert list(days) == ["Upper A", "Lower A", "Upper B", "Lower B"]  # Day 1 to Day 4
    targets = [
        (exercise["target_sets"], exercise["target_reps"])
        for day in program["days"]
        for exercise in day["exercises"]
    ]
    assert targets == [(3, 8), (3, 8), (5, 5), (3, 8), (3, 8), (3, 8)]
    # A new program is not the active one, and starts at Day 1.
    assert (program["is_active"], program["next_day"]) == (False, 0)


def test_an_exercise_may_be_planned_twice(client: TestClient, kevin: dict) -> None:
    """The same exercise on two days, and twice within one day."""
    body = program_body(client, kevin, "Bench Only", {"Heavy": ["Barbell Bench Press"]})
    bench = body["days"][0]["exercises"][0]
    body["days"][0]["exercises"].append(bench)
    body["days"].append({"name": "Light", "exercises": [bench]})

    created = client.post("/programs", json=body, headers=kevin).json()

    assert [len(day["exercises"]) for day in created["days"]] == [2, 1]


def test_list_is_alphabetical_with_day_counts(client: TestClient, kevin: dict) -> None:
    """The list shows each program's name and how many days it has."""
    new_program(client, kevin, "Upper Lower", FOUR_DAYS)
    new_program(client, kevin, "Bench Only", {"Bench": ["Barbell Bench Press"]})

    programs = client.get("/programs", headers=kevin).json()

    assert [(p["name"], p["day_count"], p["is_active"]) for p in programs] == [
        ("Bench Only", 1, False),
        ("Upper Lower", 4, False),
    ]


def test_replace_changes_name_days_and_exercises(client: TestClient, kevin: dict) -> None:
    """PUT replaces the whole program: new name, new days, new plan."""
    program_id = new_program(client, kevin, "Upper Lower", FOUR_DAYS)
    replacement = program_body(
        client, kevin, "Two-Day", {"Pull": ["Pull-Up", "Barbell Row"], "Push": ["Leg Press"]}
    )

    response = client.put(f"/programs/{program_id}", json=replacement, headers=kevin)

    assert response.status_code == 200, response.text
    program = read(client, kevin, program_id)
    assert program == response.json()
    assert program["name"] == "Two-Day"
    assert [
        (day["name"], [exercise["exercise_name"] for exercise in day["exercises"]])
        for day in program["days"]
    ] == [("Pull", ["Pull-Up", "Barbell Row"]), ("Push", ["Leg Press"])]


def test_deleting_a_program_deletes_its_days(client: TestClient, kevin: dict) -> None:
    """Deleting works once (then 404), and no day or planned exercise is left behind."""
    program_id = new_program(client, kevin, "Upper Lower", FOUR_DAYS)

    assert client.delete(f"/programs/{program_id}", headers=kevin).status_code == 204
    assert client.delete(f"/programs/{program_id}", headers=kevin).status_code == 404
    assert client.get(f"/programs/{program_id}", headers=kevin).status_code == 404

    with db.connect() as conn:
        left = conn.execute(
            "SELECT (SELECT count(*) FROM workout_templates) + "
            "(SELECT count(*) FROM template_exercises) AS n"
        ).fetchone()["n"]
    assert left == 0


# --- The active program and its next day -------------------------------------------


def test_a_program_is_active_only_after_the_user_makes_it_so(
    client: TestClient, kevin: dict
) -> None:
    """PUT /programs/{id}/active switches it on, DELETE switches it off again."""
    program_id = new_program(client, kevin, "Upper Lower", FOUR_DAYS)
    assert read(client, kevin, program_id)["is_active"] is False

    assert client.put(f"/programs/{program_id}/active", headers=kevin).status_code == 204
    assert read(client, kevin, program_id)["is_active"] is True
    assert client.get("/programs", headers=kevin).json()[0]["is_active"] is True

    assert client.delete(f"/programs/{program_id}/active", headers=kevin).status_code == 204
    assert read(client, kevin, program_id)["is_active"] is False


def test_only_one_program_is_active_at_a_time(client: TestClient, kevin: dict) -> None:
    """Making a second program active takes the first one's place."""
    first = new_program(client, kevin, "First", FOUR_DAYS)
    second = new_program(client, kevin, "Second", {"Bench": ["Barbell Bench Press"]})

    client.put(f"/programs/{first}/active", headers=kevin)
    assert client.put(f"/programs/{second}/active", headers=kevin).status_code == 204

    active = {p["name"]: p["is_active"] for p in client.get("/programs", headers=kevin).json()}
    assert active == {"First": False, "Second": True}
    # Asking twice changes nothing.
    assert client.put(f"/programs/{second}/active", headers=kevin).status_code == 204
    assert read(client, kevin, second)["is_active"] is True


def test_finishing_a_days_workout_moves_the_program_on_to_the_next_day(
    client: TestClient, kevin: dict
) -> None:
    """Day 1 → Day 2 → Day 3 → Day 4, and after the last day comes Day 1 again."""
    program_id = new_program(client, kevin, "Four-Day Program", FOUR_DAYS)
    client.put(f"/programs/{program_id}/active", headers=kevin)

    seen = []
    for _ in range(5):
        next_day = read(client, kevin, program_id)["next_day"]
        seen.append(next_day)
        finish_day(client, kevin, program_id, next_day)

    assert seen == [0, 1, 2, 3, 0]
    assert read(client, kevin, program_id)["next_day"] == 1


def test_a_workout_that_is_not_from_the_program_leaves_it_where_it_is(
    client: TestClient, kevin: dict
) -> None:
    """Only a workout that names the program moves it on."""
    program_id = new_program(client, kevin, "Four-Day Program", FOUR_DAYS)
    finish_day(client, kevin, program_id, 0)  # now at Day 2

    bench = exercise_id(client, kevin, "Barbell Bench Press")
    body = workout_body([{"exercise_id": bench, "sets": [{"weight_kg": 60, "reps": 10}]}])
    assert client.post("/workouts", json=body, headers=kevin).status_code == 201

    assert read(client, kevin, program_id)["next_day"] == 1


def test_editing_a_program_keeps_its_place_unless_that_day_is_gone(
    client: TestClient, kevin: dict
) -> None:
    """At Day 3 of 4: still Day 3 after an edit with 4 days, Day 1 after one with 2."""
    program_id = new_program(client, kevin, "Four-Day Program", FOUR_DAYS)
    client.put(f"/programs/{program_id}/active", headers=kevin)
    finish_day(client, kevin, program_id, 1)  # now at Day 3 (position 2)

    renamed = program_body(client, kevin, "Renamed", FOUR_DAYS)
    client.put(f"/programs/{program_id}", json=renamed, headers=kevin)
    program = read(client, kevin, program_id)
    assert (program["next_day"], program["is_active"]) == (2, True)

    shorter = program_body(client, kevin, "Shorter", {"A": ["Leg Press"], "B": ["Pull-Up"]})
    client.put(f"/programs/{program_id}", json=shorter, headers=kevin)
    program = read(client, kevin, program_id)
    assert (program["next_day"], program["is_active"]) == (0, True)


def test_logging_a_workout_never_changes_the_program_it_was_started_from(
    client: TestClient, kevin: dict
) -> None:
    """The contract: a completed workout stays separate from its template.

    The app starts a workout by reading the day, then saves what was actually
    done. Here it is one exercise instead of two, with different reps.
    """
    program_id = new_program(client, kevin, "Four-Day Program", FOUR_DAYS)
    before = read(client, kevin, program_id)

    finish_day(client, kevin, program_id, 0)

    # The days and their plans are exactly as they were; only the place moved.
    after = read(client, kevin, program_id)
    assert after["days"] == before["days"]
    assert after["next_day"] == 1
    # Deleting the program leaves the logged workout in the history...
    assert client.delete(f"/programs/{program_id}", headers=kevin).status_code == 204
    assert len(client.get("/workouts", headers=kevin).json()) == 1
    # ...and a workout whose program is gone by the time it is saved still saves.
    finish_day(client, kevin, program_id, 1)
    assert len(client.get("/workouts", headers=kevin).json()) == 2


# --- Validation ------------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"name": "   "},  # blank program name
        {"name": "x" * 61},  # name longer than 60 characters
        {"days": []},  # no days
        {"days": [{"name": "Day"}] * 15},  # more than 14 days
        {"days": [{"name": "Rest", "exercises": []}]},  # a day without exercises
        {"days": [{"name": "   "}]},  # a day without a name
    ],
)
def test_invalid_programs_are_rejected(client: TestClient, kevin: dict, change: dict) -> None:
    """The backend rejects bad programs with 422, whatever the app sends."""
    body = program_body(client, kevin, "Upper Lower", {"Upper A": ["Barbell Bench Press"]})
    exercises = body["days"][0]["exercises"]
    body.update(change)
    # The cases that only give a day's name get valid exercises, so that the
    # name (or the number of days) is the one thing wrong.
    body["days"] = [{"exercises": exercises, **day} for day in body["days"]]

    assert client.post("/programs", json=body, headers=kevin).status_code == 422
    assert client.get("/programs", headers=kevin).json() == []


@pytest.mark.parametrize(
    "target",
    [
        {"target_sets": 0},
        {"target_sets": 11},  # more than 10 sets
        {"target_reps": 0},
        {"target_reps": 101},  # more than 100 reps
    ],
)
def test_invalid_targets_are_rejected(client: TestClient, kevin: dict, target: dict) -> None:
    """Sets must be 1 to 10 and reps 1 to 100."""
    body = program_body(client, kevin, "Upper Lower", {"Upper A": ["Barbell Bench Press"]})
    body["days"][0]["exercises"][0].update(target)

    assert client.post("/programs", json=body, headers=kevin).status_code == 422


def test_unknown_exercise_saves_nothing(client: TestClient, kevin: dict) -> None:
    """A bad exercise on Day 2: Day 1, already inserted, is rolled back with it."""
    body = program_body(client, kevin, "Upper Lower", FOUR_DAYS)
    body["days"][1]["exercises"][0]["exercise_id"] = 999999

    response = client.post("/programs", json=body, headers=kevin)

    assert response.status_code == 422
    assert response.json()["detail"] == "The program contains an unknown exercise."
    assert client.get("/programs", headers=kevin).json() == []


def test_programs_require_login(client: TestClient) -> None:
    """Without a token: 401 for every program endpoint."""
    assert client.get("/programs").status_code == 401
    assert client.post("/programs", json={}).status_code == 401
    assert client.get("/programs/1").status_code == 401
    assert client.put("/programs/1", json={}).status_code == 401
    assert client.delete("/programs/1").status_code == 401
    assert client.put("/programs/1/active").status_code == 401
    assert client.delete("/programs/1/active").status_code == 401


# --- Authorization: another user's program -----------------------------------------


def test_user_b_cannot_read_change_delete_or_activate_user_as_program(
    client: TestClient, kevin: dict
) -> None:
    """Changing the id in the URL never reaches someone else's program (404)."""
    program_id = new_program(client, kevin, "Upper Lower", FOUR_DAYS)
    client.put(f"/programs/{program_id}/active", headers=kevin)
    before = read(client, kevin, program_id)
    alex = new_user(client, "alex")
    replacement = program_body(client, alex, "Taken Over", {"Mine": ["Leg Press"]})

    assert client.get(f"/programs/{program_id}", headers=alex).status_code == 404
    assert client.put(f"/programs/{program_id}", json=replacement, headers=alex).status_code == 404
    assert client.delete(f"/programs/{program_id}", headers=alex).status_code == 404
    assert client.put(f"/programs/{program_id}/active", headers=alex).status_code == 404
    assert client.delete(f"/programs/{program_id}/active", headers=alex).status_code == 404
    assert client.get("/programs", headers=alex).json() == []
    # ...and user A's program is untouched, and still their active one.
    assert read(client, kevin, program_id) == before


def test_user_b_cannot_move_user_as_program_on(client: TestClient, kevin: dict) -> None:
    """A workout that names someone else's program is saved, and moves nothing."""
    program_id = new_program(client, kevin, "Upper Lower", FOUR_DAYS)
    alex = new_user(client, "alex")

    finish_day(client, alex, program_id, 2)

    assert read(client, kevin, program_id)["next_day"] == 0
    assert len(client.get("/workouts", headers=alex).json()) == 1


def test_each_user_has_their_own_active_program(client: TestClient, kevin: dict) -> None:
    """User B choosing an active program does not switch user A's off."""
    kevins = new_program(client, kevin, "Kevin's", FOUR_DAYS)
    client.put(f"/programs/{kevins}/active", headers=kevin)
    alex = new_user(client, "alex")
    alexs = new_program(client, alex, "Alex's", {"Bench": ["Barbell Bench Press"]})

    assert client.put(f"/programs/{alexs}/active", headers=alex).status_code == 204

    assert read(client, kevin, kevins)["is_active"] is True
    assert read(client, alex, alexs)["is_active"] is True
