"""Tests for the demo accounts (app/demo.py).

The demo data is read back through the API, the way the app will read it: if
these pass, a person can log in as @demo and see what the demo script promises.
"""

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import db
from app.demo import ACCOUNTS, DEMO_EMAIL, DEMO_PASSWORD, KG_PER_LB, WEEKS, seed_demo
from app.schemas import RegisterRequest
from app.strength_math import DECAY_PER_DAY
from tests.helpers import exercise_id, new_user, workout_body


def run_seed() -> None:
    """Create the demo accounts in the test database, as `make demo` does."""
    with db.connect() as conn:
        seed_demo(conn)


def log_in(client: TestClient, username: str) -> dict[str, str]:
    """Log in as a demo account with its email and the demo password."""
    response = client.post(
        "/auth/login",
        json={"email": DEMO_EMAIL.format(username), "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_demo_accounts_could_have_been_created_with_the_sign_up_form() -> None:
    """Their emails, usernames and password pass the same rules as a real sign-up.

    (The script inserts the accounts with SQL, which skips those rules.)
    """
    for username, _ in ACCOUNTS:
        RegisterRequest(
            email=DEMO_EMAIL.format(username), username=username, password=DEMO_PASSWORD
        )  # raises a ValidationError if any field breaks a rule


def test_demo_has_a_program_and_eight_weeks_of_workouts(client: TestClient) -> None:
    """Two workouts a week for WEEKS weeks, newest first, and the program they follow."""
    run_seed()
    demo = log_in(client, "demo")

    workouts = client.get("/workouts", headers=demo).json()
    assert len(workouts) == 2 * WEEKS
    assert [w["name"] for w in workouts[:2]] == ["Lower A", "Upper A"]  # yesterday, 3 days ago
    # It is the active program, and Day 1 (Upper A) is next: Lower A, Day 2,
    # was the last one done.
    programs = client.get("/programs", headers=demo).json()
    assert [(p["name"], p["day_count"], p["is_active"]) for p in programs] == [("Upper/Lower", 2, True)]
    program = client.get(f"/programs/{programs[0]['id']}", headers=demo).json()
    assert [day["name"] for day in program["days"]] == ["Upper A", "Lower A"]
    assert program["days"][program["next_day"]]["name"] == "Upper A"

    # Each workout: three exercises; the first starts with a warm-up set.
    newest = client.get(f"/workouts/{workouts[0]['id']}", headers=demo).json()
    assert len(newest["exercises"]) == 3
    assert [s["is_warmup"] for s in newest["exercises"][0]["sets"]] == [True, False, False, False]
    assert [s["is_warmup"] for s in newest["exercises"][1]["sets"]] == [False, False, False]


def test_demo_bench_estimate_comes_from_the_best_week_not_the_last(client: TestClient) -> None:
    """The newest bench workout was a light one (175 lb × 8, three days ago).

    The estimate still comes from the best one (195 lb × 8, ten days ago),
    faded by ten days, so it is higher than Epley's formula on the last workout.
    """
    run_seed()
    demo = log_in(client, "demo")
    bench = exercise_id(client, demo, "Barbell Bench Press")

    result = client.get(f"/exercises/{bench}/strength?reps=8", headers=demo).json()

    best = 195 * KG_PER_LB * (1 + 8 / 30)  # 247.0 lb, in kilograms
    last = 175 * KG_PER_LB * (1 + 8 / 30)  # 221.7 lb
    assert result["method"] == "personalized"
    assert result["session_count"] == WEEKS
    # Half a percent of tolerance: see the note at the top of test_strength.py.
    assert result["estimated_1rm_kg"] == pytest.approx(best * (1 - 10 * DECAY_PER_DAY), rel=0.005)
    assert result["epley_1rm_kg"] == pytest.approx(last, rel=1e-4)
    assert result["latest_set"]["reps"] == 8  # the working set, not the warm-up
    # About 192 lb for 8 reps, which the app shows as 190 lb.
    assert result["recommended_weight_kg"] / KG_PER_LB == pytest.approx(192.2, abs=1.0)


def test_coach_uses_kilograms_and_has_shared_a_program_with_demo(client: TestClient) -> None:
    """The second account: metric units, mutual follows, one share in @demo's inbox."""
    run_seed()
    demo, coach = log_in(client, "demo"), log_in(client, "coach")

    assert client.get("/me", headers=demo).json()["unit_system"] == "imperial"
    assert client.get("/me", headers=coach).json()["unit_system"] == "metric"

    following = client.get("/following", headers=demo).json()
    followers = client.get("/followers", headers=demo).json()
    assert [user["username"] for user in following] == ["coach"]
    assert [user["username"] for user in followers] == ["coach"]

    inbox = client.get("/shares", headers=demo).json()
    assert [(share["program_name"], share["sender_username"]) for share in inbox] == [
        ("Full Body Strength", "coach")
    ]

    # @coach has squatted twice: too little history, so Epley's formula alone
    # on the newest workout (102.5 kg × 5).
    squat = exercise_id(client, coach, "High-Bar Back Squat")
    result = client.get(f"/exercises/{squat}/strength", headers=coach).json()
    assert result["method"] == "formula"
    assert result["estimated_1rm_kg"] == pytest.approx(102.5 * (1 + 5 / 30))


def test_seeding_again_replaces_the_demo_accounts_and_nobody_elses_data(
    client: TestClient,
) -> None:
    """Run twice: still one @demo with 16 workouts, and Kevin's workout is untouched."""
    kevin = new_user(client, "kevin")
    bench = exercise_id(client, kevin, "Barbell Bench Press")
    body = workout_body([{"exercise_id": bench, "sets": [{"weight_kg": 100, "reps": 5}]}])
    client.post("/workouts", json=body, headers=kevin)

    run_seed()
    run_seed()

    demo = log_in(client, "demo")
    assert len(client.get("/workouts", headers=demo).json()) == 2 * WEEKS  # not doubled
    assert len(client.get("/shares", headers=demo).json()) == 1
    # Kevin is still logged in (his session survived) and still has his workout.
    assert len(client.get("/workouts", headers=kevin).json()) == 1
    with db.connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"] == 3


@pytest.mark.parametrize(
    "email,username",
    [("someone@example.com", "coach"), ("coach@strength.test", "someone")],
    ids=["username taken", "email taken"],
)
def test_an_account_someone_else_made_is_never_replaced(
    client: TestClient, email: str, username: str
) -> None:
    """Another person already has a demo username, or a demo email: nothing changes.

    Their account is not deleted (only an account with both the demo's email
    and its username is), so creating @coach fails. @demo was created just
    before; because everything is one transaction, it is gone again.
    """
    theirs = {"email": email, "username": username, "password": "Password123"}
    registered = client.post("/auth/register", json=theirs)
    assert registered.status_code == 201
    headers = {"Authorization": f"Bearer {registered.json()['token']}"}

    with pytest.raises(psycopg.errors.UniqueViolation):
        run_seed()

    assert client.get("/me", headers=headers).json()["username"] == username  # still there
    login = {"email": DEMO_EMAIL.format("demo"), "password": DEMO_PASSWORD}
    assert client.post("/auth/login", json=login).status_code == 401  # @demo was rolled back
    with db.connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"] == 1
