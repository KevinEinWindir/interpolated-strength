"""Integration tests: complete workflows, from a new account to a recommendation.

Each of the other test files checks one part of the backend. These two follow
a person through the whole system, in the order the contract and the
specification give:

1. The contract's full-system test:
       Create Account → Log In → Select Exercise → Record Workout →
       Save Workout → Retrieve History → Generate Strength Estimate →
       Generate Weight Recommendation
2. The rest of the specification's required workflow (§30, items 10 to 18):
   reusable workouts, a program, a connection, sharing and importing, private
   data staying private, and switching accounts.

Weights are kilograms. 100 kg × 5 gives an Epley estimate that is easy to
check by hand: 100 × (1 + 5/30) = 116.67.
"""

import pytest
from fastapi.testclient import TestClient

from tests.helpers import new_program, new_user, user_id, workout_body

ACCOUNT = {"email": "kevin@example.com", "username": "kevin", "password": "Password123"}


def bearer(response) -> dict[str, str]:
    """The auth header for the token a register or login response returned."""
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_contract_workflow_from_a_new_account_to_a_weight_recommendation(
    client: TestClient,
) -> None:
    """The contract's full-system test, one step after another."""
    # --- Create Account ---
    registered = client.post("/auth/register", json=ACCOUNT)
    assert registered.status_code == 201

    # --- Log In ---
    # Registering also logs in. Log out first, so that what follows depends
    # on the login and on nothing else.
    assert client.post("/auth/logout", headers=bearer(registered)).status_code == 204
    assert client.get("/me", headers=bearer(registered)).status_code == 401
    logged_in = client.post(
        "/auth/login", json={"email": ACCOUNT["email"], "password": ACCOUNT["password"]}
    )
    assert logged_in.status_code == 200
    kevin = bearer(logged_in)
    assert client.get("/me", headers=kevin).json()["username"] == "kevin"

    # --- Select Exercise ---
    catalog = client.get("/exercises", headers=kevin).json()
    bench = next(e["id"] for e in catalog if e["name"] == "Barbell Bench Press")
    row = next(e["id"] for e in catalog if e["name"] == "Barbell Row")
    assert client.get(f"/exercises/{bench}", headers=kevin).json()["name"] == "Barbell Bench Press"
    # Nothing logged yet: no history and no estimate.
    assert client.get(f"/exercises/{bench}/history", headers=kevin).json() == []
    assert client.get(f"/exercises/{bench}/strength", headers=kevin).json()["method"] == "none"

    # --- Record Workout, Save Workout ---
    # Two exercises with several sets each; the first set is a warm-up.
    recorded = workout_body(
        [
            {
                "exercise_id": bench,
                "sets": [
                    {"weight_kg": 60, "reps": 8, "is_warmup": True},
                    {"weight_kg": 100, "reps": 5},
                    {"weight_kg": 95, "reps": 5},
                ],
            },
            {
                "exercise_id": row,
                "sets": [{"weight_kg": 80, "reps": 8}, {"weight_kg": 80, "reps": 7}],
            },
        ],
        name="Upper A",
    )
    saved = client.post("/workouts", json=recorded, headers=kevin)
    assert saved.status_code == 201
    workout_id = saved.json()["id"]

    # --- Retrieve History ---
    # The list of workouts: one, with its totals.
    listed = client.get("/workouts", headers=kevin).json()
    assert [(w["id"], w["name"]) for w in listed] == [(workout_id, "Upper A")]
    assert (listed[0]["exercise_count"], listed[0]["set_count"]) == (2, 5)
    # Volume leaves the warm-up out: 100×5 + 95×5 + 80×8 + 80×7.
    assert listed[0]["total_volume_kg"] == 2175

    # The workout itself: every set as it was recorded, in order.
    detail = client.get(f"/workouts/{workout_id}", headers=kevin).json()
    assert [e["exercise_name"] for e in detail["exercises"]] == ["Barbell Bench Press", "Barbell Row"]
    stored = [(s["weight_kg"], s["reps"], s["is_warmup"]) for s in detail["exercises"][0]["sets"]]
    assert stored == [(60, 8, True), (100, 5, False), (95, 5, False)]

    # Exercise history: the bench press sets of that workout.
    history = client.get(f"/exercises/{bench}/history", headers=kevin).json()
    assert [entry["workout_id"] for entry in history] == [workout_id]
    assert len(history[0]["sets"]) == 3

    # --- Generate Strength Estimate ---
    estimate = client.get(f"/exercises/{bench}/strength?reps=8", headers=kevin).json()
    one_rep_max = 100 * (1 + 5 / 30)  # the best working set, 100 kg × 5
    assert estimate["session_count"] == 1
    assert estimate["method"] == "formula"  # one workout: the formula alone
    assert estimate["estimated_1rm_kg"] == pytest.approx(one_rep_max)
    assert estimate["brzycki_1rm_kg"] == pytest.approx(100 * 36 / 32)

    # --- Generate Weight Recommendation ---
    # For 8 reps: 116.67 / (1 + 8/30) = 92.1 kg.
    assert estimate["target_reps"] == 8
    assert estimate["recommended_weight_kg"] == pytest.approx(one_rep_max / (1 + 8 / 30))


def test_programs_sharing_private_data_and_switching_accounts(client: TestClient) -> None:
    """Specification §30, items 10 to 18, with two users."""
    kevin = new_user(client, "kevin")
    alex = new_user(client, "alex")

    # --- 10, 11: reusable workouts, organized into a program ---
    days = {"Upper A": ["Barbell Bench Press", "Barbell Row"], "Lower A": ["High-Bar Back Squat"]}
    program = new_program(client, kevin, "Upper/Lower", days)

    # Kevin follows it: it is his active program, and Day 1 (Upper A) is next.
    assert client.put(f"/programs/{program}/active", headers=kevin).status_code == 204
    upper = client.get(f"/programs/{program}", headers=kevin).json()["days"][0]
    bench = upper["exercises"][0]["exercise_id"]
    # He does Day 1 and saves the workout: his private data, and the program
    # moves on to Day 2.
    body = workout_body([{"exercise_id": bench, "sets": [{"weight_kg": 100, "reps": 5}]}])
    body.update({"name": upper["name"], "program_id": program, "program_day": 0})
    logged = client.post("/workouts", json=body, headers=kevin)
    workout_id = logged.json()["id"]
    assert client.get(f"/programs/{program}", headers=kevin).json()["next_day"] == 1

    # --- 14: a relationship with another user ---
    # Alex finds Kevin by the start of his username and follows him.
    found = client.get("/users?search=kev", headers=alex).json()
    assert [user["username"] for user in found] == ["kevin"]
    assert client.put(f"/following/{found[0]['id']}", headers=alex).status_code == 204

    # --- 15: a program is shared with another user ---
    shared = client.post(
        f"/programs/{program}/shares",
        json={"recipient_id": user_id(client, alex)},
        headers=kevin,
    )
    assert shared.status_code == 201

    # --- 16: the receiving user imports it ---
    inbox = client.get("/shares", headers=alex).json()
    assert [(s["program_name"], s["sender_username"]) for s in inbox] == [("Upper/Lower", "kevin")]
    imported = client.post(f"/shares/{inbox[0]['id']}/import", headers=alex)
    assert imported.status_code == 201
    copy = imported.json()
    assert [day["name"] for day in copy["days"]] == ["Upper A", "Lower A"]
    # A separate copy: a new id, not active, at Day 1. Kevin's is still at Day 2.
    assert copy["id"] != program
    assert (copy["is_active"], copy["next_day"]) == (False, 0)
    assert client.get(f"/programs/{program}", headers=kevin).json()["next_day"] == 1

    # --- 17: private resources stay private ---
    # Alex asks for Kevin's rows by their ids: each one is "not found".
    for path in (f"/workouts/{workout_id}", f"/programs/{program}"):
        assert client.get(path, headers=alex).status_code == 404, path
        assert client.get(path, headers=kevin).status_code == 200, path
    # And Kevin's sets do not show up in Alex's history or strength estimate.
    assert client.get(f"/exercises/{bench}/history", headers=alex).json() == []
    assert client.get(f"/exercises/{bench}/strength", headers=alex).json()["method"] == "none"

    # --- 18: logging out and into another account changes what is visible ---
    def visible(headers: dict) -> tuple[str, int, list[str]]:
        """What an account sees: its username, how many workouts, its active programs."""
        return (
            client.get("/me", headers=headers).json()["username"],
            len(client.get("/workouts", headers=headers).json()),
            [p["name"] for p in client.get("/programs", headers=headers).json() if p["is_active"]],
        )

    assert visible(kevin) == ("kevin", 1, ["Upper/Lower"])
    assert client.post("/auth/logout", headers=kevin).status_code == 204
    assert client.get("/workouts", headers=kevin).status_code == 401  # the old token is dead

    login = {"email": "alex@example.com", "password": "Password123"}
    alex_again = bearer(client.post("/auth/login", json=login))
    # Alex has no workouts, and the imported copy is not active: importing a
    # program copies its days, not the sender's progress through it.
    assert visible(alex_again) == ("alex", 0, [])
    assert [p["name"] for p in client.get("/programs", headers=alex_again).json()] == ["Upper/Lower"]
