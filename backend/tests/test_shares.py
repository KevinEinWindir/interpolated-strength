"""Tests for sharing and importing programs (app/shares.py), including authorization.

The people in these tests: Kevin owns a program; Alex follows Kevin, so Kevin
can share with Alex; Sam is a third user who is not involved.
"""

import pytest
from fastapi.testclient import TestClient

from tests.helpers import new_program, new_user, program_body, user_id, workout_body

# Kevin's program: day name -> its exercises.
UPPER_LOWER = {
    "Upper A": ["Barbell Bench Press", "Barbell Row"],
    "Lower A": ["High-Bar Back Squat"],
    "Upper B": ["Barbell Overhead Press"],
}


@pytest.fixture
def kevin(client: TestClient) -> dict[str, str]:
    """The sender's auth header."""
    return new_user(client, "kevin")


@pytest.fixture
def alex(client: TestClient, kevin: dict) -> dict[str, str]:
    """The recipient's auth header. Alex follows Kevin."""
    headers = new_user(client, "alex")
    client.put(f"/following/{user_id(client, kevin)}", headers=headers)
    return headers


@pytest.fixture
def program_id(client: TestClient, kevin: dict) -> int:
    """Kevin's "Upper/Lower" program: three days."""
    return new_program(client, kevin, "Upper/Lower", UPPER_LOWER)


def share(client: TestClient, sender: dict, program_id: int, recipient: dict) -> int:
    """Share a program with a user and return the share's id."""
    response = client.post(
        f"/programs/{program_id}/shares",
        json={"recipient_id": user_id(client, recipient)},
        headers=sender,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


# --- Sharing ------------------------------------------------------------------------


def test_shared_program_appears_in_the_recipients_inbox(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """The inbox row names the program, who sent it, and how many days it has."""
    share_id = share(client, kevin, program_id, alex)

    inbox = client.get("/shares", headers=alex).json()

    assert len(inbox) == 1
    assert inbox[0]["id"] == share_id
    assert inbox[0]["program_name"] == "Upper/Lower"
    assert inbox[0]["sender_username"] == "kevin"
    assert inbox[0]["day_count"] == 3
    # Sharing puts nothing in the sender's own inbox.
    assert client.get("/shares", headers=kevin).json() == []


def test_recipient_can_view_the_days_and_exercises_before_importing(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """`GET /shares/{id}` lists each day with its exercises and their sets × reps."""
    share_id = share(client, kevin, program_id, alex)

    shared = client.get(f"/shares/{share_id}", headers=alex).json()

    assert shared["program_name"] == "Upper/Lower"
    assert shared["sender_username"] == "kevin"
    days = {
        day["name"]: [exercise["exercise_name"] for exercise in day["exercises"]]
        for day in shared["days"]
    }
    assert days == UPPER_LOWER
    assert list(days) == ["Upper A", "Lower A", "Upper B"]  # in order
    bench = shared["days"][0]["exercises"][0]
    assert (bench["target_sets"], bench["target_reps"]) == (3, 8)


def test_can_only_share_with_someone_who_follows_you(
    client: TestClient, kevin: dict, program_id: int
) -> None:
    """Following is the recipient's consent. Kevin following Sam is not enough."""
    sam = new_user(client, "sam")
    client.put(f"/following/{user_id(client, sam)}", headers=kevin)  # the wrong direction

    for recipient_id in (user_id(client, sam), user_id(client, kevin), 999999):
        response = client.post(
            f"/programs/{program_id}/shares", json={"recipient_id": recipient_id}, headers=kevin
        )
        assert response.status_code == 422

    assert client.get("/shares", headers=sam).json() == []


def test_sharing_stops_working_when_the_recipient_unfollows(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """Unfollowing blocks new shares; one already in the inbox stays there."""
    share(client, kevin, program_id, alex)
    other = new_program(client, kevin, "Lower Only", {"Lower B": ["Barbell Row"]})

    client.delete(f"/following/{user_id(client, kevin)}", headers=alex)

    response = client.post(
        f"/programs/{other}/shares", json={"recipient_id": user_id(client, alex)}, headers=kevin
    )
    assert response.status_code == 422
    assert len(client.get("/shares", headers=alex).json()) == 1


def test_sharing_the_same_program_with_the_same_user_twice_is_rejected(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """409 while the first share is still waiting; the inbox keeps one row."""
    share(client, kevin, program_id, alex)

    again = client.post(
        f"/programs/{program_id}/shares",
        json={"recipient_id": user_id(client, alex)},
        headers=kevin,
    )

    assert again.status_code == 409
    assert len(client.get("/shares", headers=alex).json()) == 1


# --- Importing ----------------------------------------------------------------------


def test_import_copies_the_program_into_the_recipients_account(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """Alex gets a program with the same name, days, exercises, sets and reps."""
    share_id = share(client, kevin, program_id, alex)

    response = client.post(f"/shares/{share_id}/import", headers=alex)

    assert response.status_code == 201
    copy = response.json()
    assert copy["id"] != program_id
    assert copy["name"] == "Upper/Lower"
    # Its days are full copies: the same as what Kevin has.
    assert copy["days"] == client.get(f"/programs/{program_id}", headers=kevin).json()["days"]
    upper = copy["days"][0]
    assert [e["exercise_name"] for e in upper["exercises"]] == ["Barbell Bench Press", "Barbell Row"]
    assert [(e["target_sets"], e["target_reps"]) for e in upper["exercises"]] == [(3, 8), (3, 8)]
    # It is in Alex's own list.
    assert [p["name"] for p in client.get("/programs", headers=alex).json()] == ["Upper/Lower"]


def test_the_copy_is_not_active_and_starts_at_day_one(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """Kevin's is his active program and already at Day 2; Alex's copy is neither."""
    client.put(f"/programs/{program_id}/active", headers=kevin)
    bench = client.get(f"/programs/{program_id}", headers=kevin).json()["days"][0]["exercises"][0]
    workout = workout_body(
        [{"exercise_id": bench["exercise_id"], "sets": [{"weight_kg": 100, "reps": 5}]}]
    )
    workout.update({"program_id": program_id, "program_day": 0})
    client.post("/workouts", json=workout, headers=kevin)
    original = client.get(f"/programs/{program_id}", headers=kevin).json()
    assert (original["is_active"], original["next_day"]) == (True, 1)

    copy = client.post(
        f"/shares/{share(client, kevin, program_id, alex)}/import", headers=alex
    ).json()

    assert (copy["is_active"], copy["next_day"]) == (False, 0)


def test_importing_takes_the_share_out_of_the_inbox(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """A share can be imported once; afterwards it is gone (404)."""
    share_id = share(client, kevin, program_id, alex)

    client.post(f"/shares/{share_id}/import", headers=alex)

    assert client.get("/shares", headers=alex).json() == []
    assert client.post(f"/shares/{share_id}/import", headers=alex).status_code == 404
    assert len(client.get("/programs", headers=alex).json()) == 1


def test_changing_the_copy_does_not_change_the_original(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """The contract's rule: the receiving user cannot modify the original program."""
    original = client.get(f"/programs/{program_id}", headers=kevin).json()
    copy = client.post(
        f"/shares/{share(client, kevin, program_id, alex)}/import", headers=alex
    ).json()

    # Alex replaces every day of the copy, makes it active, then deletes it.
    replacement = program_body(client, alex, "Alex's Program", {"Alex's Day": ["Leg Press"]})
    assert client.put(f"/programs/{copy['id']}", json=replacement, headers=alex).status_code == 200
    client.put(f"/programs/{copy['id']}/active", headers=alex)
    client.delete(f"/programs/{copy['id']}", headers=alex)

    assert client.get(f"/programs/{program_id}", headers=kevin).json() == original


def test_changing_the_original_does_not_change_the_copy(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """After importing, Alex's copy no longer depends on Kevin's program at all."""
    copy = client.post(
        f"/shares/{share(client, kevin, program_id, alex)}/import", headers=alex
    ).json()

    # Kevin changes every day of his program, then deletes it.
    replacement = program_body(client, kevin, "Changed", {"Only Day": ["Leg Press"]})
    client.put(f"/programs/{program_id}", json=replacement, headers=kevin)
    client.delete(f"/programs/{program_id}", headers=kevin)

    assert client.get(f"/programs/{copy['id']}", headers=alex).json() == copy


# --- Dismissing, and what happens when the program is deleted ---------------------------


def test_dismissing_removes_the_share_and_copies_nothing(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """Alex's inbox and programs are both empty afterwards."""
    share_id = share(client, kevin, program_id, alex)

    assert client.delete(f"/shares/{share_id}", headers=alex).status_code == 204

    assert client.get("/shares", headers=alex).json() == []
    assert client.get("/programs", headers=alex).json() == []
    # Kevin can share it again later.
    share(client, kevin, program_id, alex)


def test_deleting_a_program_withdraws_its_shares(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """ON DELETE CASCADE: a share of a program that no longer exists disappears."""
    share_id = share(client, kevin, program_id, alex)

    client.delete(f"/programs/{program_id}", headers=kevin)

    assert client.get("/shares", headers=alex).json() == []
    assert client.get(f"/shares/{share_id}", headers=alex).status_code == 404


# --- Authorization --------------------------------------------------------------------


def test_cannot_share_a_program_that_is_not_yours(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """Alex tries to pass Kevin's program on to Sam (who follows Alex): 404."""
    sam = new_user(client, "sam")
    client.put(f"/following/{user_id(client, alex)}", headers=sam)

    response = client.post(
        f"/programs/{program_id}/shares", json={"recipient_id": user_id(client, sam)}, headers=alex
    )

    assert response.status_code == 404
    assert client.get("/shares", headers=sam).json() == []


def test_a_share_gives_no_access_to_the_original_program(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """Alex can read the share, but Kevin's program itself stays "not found"."""
    share(client, kevin, program_id, alex)

    assert client.get(f"/programs/{program_id}", headers=alex).status_code == 404
    assert client.delete(f"/programs/{program_id}", headers=alex).status_code == 404
    assert client.put(f"/programs/{program_id}/active", headers=alex).status_code == 404
    assert client.get("/programs", headers=alex).json() == []


def test_only_the_recipient_can_view_import_or_dismiss_a_share(
    client: TestClient, kevin: dict, alex: dict, program_id: int
) -> None:
    """For a third user, and for the sender, the share is "not found"."""
    share_id = share(client, kevin, program_id, alex)
    sam = new_user(client, "sam")

    for other in (sam, kevin):
        assert client.get(f"/shares/{share_id}", headers=other).status_code == 404
        assert client.post(f"/shares/{share_id}/import", headers=other).status_code == 404
        assert client.delete(f"/shares/{share_id}", headers=other).status_code == 404

    # Nothing was copied to Sam, and the share is still waiting for Alex.
    assert client.get("/programs", headers=sam).json() == []
    assert len(client.get("/shares", headers=alex).json()) == 1


def test_shares_require_login(client: TestClient) -> None:
    """Without a token: 401 for every share endpoint."""
    assert client.post("/programs/1/shares", json={"recipient_id": 2}).status_code == 401
    assert client.get("/shares").status_code == 401
    assert client.get("/shares/1").status_code == 401
    assert client.post("/shares/1/import").status_code == 401
    assert client.delete("/shares/1").status_code == 401
