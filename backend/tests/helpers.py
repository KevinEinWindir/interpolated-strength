"""Small helpers shared by the tests: creating users, programs and workouts."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient


def new_user(client: TestClient, username: str) -> dict[str, str]:
    """Register a user and return the header that authenticates as them."""
    response = client.post(
        "/auth/register",
        json={
            "email": f"{username}@example.com",
            "username": username,
            "password": "Password123",
        },
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def exercise_id(client: TestClient, headers: dict[str, str], name: str) -> int:
    """Look up a catalog exercise's id by its exact name."""
    exercises = client.get("/exercises", headers=headers).json()
    return next(exercise["id"] for exercise in exercises if exercise["name"] == name)


def program_body(
    client: TestClient, headers: dict[str, str], name: str, days: dict[str, list[str]]
) -> dict:
    """A valid POST /programs body from `{day name: [exercise names]}`.

    The days keep the order they are written in, and every exercise gets the
    plan "3 sets of 8".
    """
    return {
        "name": name,
        "days": [
            {
                "name": day_name,
                "exercises": [
                    {
                        "exercise_id": exercise_id(client, headers, exercise),
                        "target_sets": 3,
                        "target_reps": 8,
                    }
                    for exercise in exercise_names
                ],
            }
            for day_name, exercise_names in days.items()
        ],
    }


def new_program(
    client: TestClient, headers: dict[str, str], name: str, days: dict[str, list[str]]
) -> int:
    """Create a program from `{day name: [exercise names]}` and return its id."""
    body = program_body(client, headers, name, days)
    response = client.post("/programs", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def user_id(client: TestClient, headers: dict[str, str]) -> int:
    """The id of the user these headers log in as."""
    return client.get("/me", headers=headers).json()["id"]


def workout_body(
    exercises: list[dict], name: str = "Evening Workout", days_ago: int = 0
) -> dict:
    """A valid POST /workouts body: a one-hour workout ending `days_ago` days ago."""
    finished = datetime.now(UTC) - timedelta(days=days_ago)
    started = finished - timedelta(hours=1)
    return {
        "name": name,
        "started_at": started.isoformat(),
        "finished_at": finished.isoformat(),
        "exercises": exercises,
    }
