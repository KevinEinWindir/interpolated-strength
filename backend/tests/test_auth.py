"""Tests for registering, logging in, logging out, and GET /me (app/auth.py).

During tests the configured database is strength_test (see conftest.py), so
`db.connect()` here opens the test database.
"""

import pytest
from fastapi.testclient import TestClient

from app import db

PASSWORD = "Password123"  # meets all four password rules


def register(
    client: TestClient, email: str = "kevin@example.com", username: str = "kevin"
) -> dict:
    """Register a user through the API and return the JSON response."""
    response = client.post(
        "/auth/register",
        json={"email": email, "username": username, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth_header(token: str) -> dict[str, str]:
    """The header that proves who is making a request."""
    return {"Authorization": f"Bearer {token}"}


# --- Registering ------------------------------------------------------------


def test_register_creates_account_and_logs_in(client: TestClient) -> None:
    """A new account gets a working token straight away."""
    body = register(client)

    assert body["user"]["email"] == "kevin@example.com"
    assert body["user"]["username"] == "kevin"
    assert body["user"]["unit_system"] == "imperial"  # the default
    me = client.get("/me", headers=auth_header(body["token"]))
    assert me.status_code == 200
    assert me.json()["id"] == body["user"]["id"]


def test_register_stores_email_and_username_in_lowercase(client: TestClient) -> None:
    """Capital letters are not part of an account's identity."""
    body = register(client, email="Kevin@Example.COM", username="Kevin_B")

    assert body["user"]["email"] == "kevin@example.com"
    assert body["user"]["username"] == "kevin_b"


def test_duplicate_email_is_rejected_regardless_of_case(client: TestClient) -> None:
    """A second account with the same email (any capitalization) gets 409."""
    register(client, email="kevin@example.com", username="kevin")

    response = client.post(
        "/auth/register",
        json={"email": "KEVIN@example.com", "username": "other", "password": PASSWORD},
    )

    assert response.status_code == 409
    assert "email" in response.json()["detail"]


def test_duplicate_username_is_rejected(client: TestClient) -> None:
    """A second account with the same username gets 409."""
    register(client, email="kevin@example.com", username="kevin")

    response = client.post(
        "/auth/register",
        json={"email": "other@example.com", "username": "KEVIN", "password": PASSWORD},
    )

    assert response.status_code == 409
    assert "username" in response.json()["detail"]


@pytest.mark.parametrize(
    "field, bad_value",
    [
        ("email", "not-an-email"),
        ("password", "Short1"),  # fewer than 8 characters
        ("password", "password123"),  # no uppercase letter
        ("password", "PASSWORD123"),  # no lowercase letter
        ("password", "PasswordOnly"),  # no number
        ("username", "a"),  # fewer than 3 characters
        ("username", "has space"),  # not letters/digits/underscore
    ],
)
def test_register_rejects_invalid_input(
    client: TestClient, field: str, bad_value: str
) -> None:
    """The backend validates input itself (422), whatever the app sends.

    `parametrize` runs this test once per (field, bad_value) pair above.
    """
    payload = {"email": "kevin@example.com", "username": "kevin", "password": PASSWORD}
    payload[field] = bad_value

    response = client.post("/auth/register", json=payload)

    assert response.status_code == 422


def test_password_is_stored_only_as_a_hash(client: TestClient) -> None:
    """The database holds an Argon2id hash; the password appears nowhere."""
    register(client)

    with db.connect() as conn:
        row = conn.execute("SELECT password_hash FROM users").fetchone()

    assert row["password_hash"].startswith("$argon2id$")
    assert PASSWORD not in row["password_hash"]


def test_responses_never_include_the_password_hash(client: TestClient) -> None:
    """Only the fields in UserResponse are ever sent back."""
    body = register(client)

    assert set(body["user"]) == {"id", "email", "username", "unit_system", "created_at"}


# --- Logging in -------------------------------------------------------------


def test_login_with_correct_password(client: TestClient) -> None:
    """Logging in returns a new token that works."""
    register(client)

    response = client.post(
        "/auth/login", json={"email": "kevin@example.com", "password": PASSWORD}
    )

    assert response.status_code == 200
    me = client.get("/me", headers=auth_header(response.json()["token"]))
    assert me.json()["username"] == "kevin"


def test_wrong_password_and_unknown_email_get_the_same_answer(
    client: TestClient,
) -> None:
    """Both fail with the identical 401, revealing nothing about which emails exist."""
    register(client)

    wrong_password = client.post(
        "/auth/login", json={"email": "kevin@example.com", "password": "wrong-pass"}
    )
    unknown_email = client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


# --- Who am I? (authentication on later requests) ---------------------------


def test_me_requires_a_valid_token(client: TestClient) -> None:
    """No token, or a made-up token, gets 401."""
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers=auth_header("made-up-token")).status_code == 401


def test_each_token_belongs_to_exactly_one_user(client: TestClient) -> None:
    """Two users logged in at once each see only their own account."""
    kevin = register(client, email="kevin@example.com", username="kevin")
    alex = register(client, email="alex@example.com", username="alex")

    kevin_me = client.get("/me", headers=auth_header(kevin["token"])).json()
    alex_me = client.get("/me", headers=auth_header(alex["token"])).json()

    assert kevin_me["username"] == "kevin"
    assert alex_me["username"] == "alex"


def test_expired_session_is_rejected(client: TestClient) -> None:
    """Once a session's expiry time has passed, its token stops working."""
    body = register(client)
    with db.connect() as conn:
        conn.execute("UPDATE sessions SET expires_at = now() - interval '1 second'")

    assert client.get("/me", headers=auth_header(body["token"])).status_code == 401


# --- Changing units (PATCH /me) -----------------------------------------------


def test_user_can_switch_between_pounds_and_kilograms(client: TestClient) -> None:
    """The setting is saved with the account: GET /me and the next login return it."""
    token = register(client)["token"]

    changed = client.patch("/me", json={"unit_system": "metric"}, headers=auth_header(token))
    assert changed.status_code == 200, changed.text
    assert changed.json()["unit_system"] == "metric"
    assert client.get("/me", headers=auth_header(token)).json()["unit_system"] == "metric"

    # Logging in again (as on another phone) starts in the saved unit.
    login = client.post(
        "/auth/login", json={"email": "kevin@example.com", "password": PASSWORD}
    ).json()
    assert login["user"]["unit_system"] == "metric"

    back = client.patch("/me", json={"unit_system": "imperial"}, headers=auth_header(token))
    assert back.json()["unit_system"] == "imperial"
    assert client.get("/me", headers=auth_header(token)).json()["unit_system"] == "imperial"


@pytest.mark.parametrize(
    "body",
    [{"unit_system": "stone"}, {"unit_system": "Metric"}, {"unit_system": None}, {}],
    ids=["an unknown unit", "wrong capital letter", "null", "nothing"],
)
def test_unit_system_must_be_imperial_or_metric(client: TestClient, body: dict) -> None:
    """Any other value gets 422, and the setting stays as it was."""
    token = register(client)["token"]

    assert client.patch("/me", json=body, headers=auth_header(token)).status_code == 422
    assert client.get("/me", headers=auth_header(token)).json()["unit_system"] == "imperial"


def test_changing_units_changes_only_that_setting_of_my_own_account(client: TestClient) -> None:
    """Without a token: 401. Extra fields are ignored. Another user's setting stays."""
    kevin = register(client, email="kevin@example.com", username="kevin")
    alex = register(client, email="alex@example.com", username="alex")

    assert client.patch("/me", json={"unit_system": "metric"}).status_code == 401

    # Kevin tries to aim the change at Alex's account and to rename himself.
    body = {
        "unit_system": "metric",
        "id": alex["user"]["id"],
        "email": "someone@example.com",
        "username": "admin",
    }
    changed = client.patch("/me", json=body, headers=auth_header(kevin["token"]))

    assert changed.json() == {**kevin["user"], "unit_system": "metric"}
    assert client.get("/me", headers=auth_header(alex["token"])).json() == alex["user"]


# --- Logging out --------------------------------------------------------------


def test_logout_ends_the_session(client: TestClient) -> None:
    """After logout the token is dead, and logging out again gets 401."""
    token = register(client)["token"]

    assert client.post("/auth/logout", headers=auth_header(token)).status_code == 204
    assert client.get("/me", headers=auth_header(token)).status_code == 401
    assert client.post("/auth/logout", headers=auth_header(token)).status_code == 401


def test_logout_only_ends_that_one_session(client: TestClient) -> None:
    """Logging out on one device leaves the user's other sessions working."""
    phone = register(client)["token"]
    laptop = client.post(
        "/auth/login", json={"email": "kevin@example.com", "password": PASSWORD}
    ).json()["token"]

    client.post("/auth/logout", headers=auth_header(phone))

    assert client.get("/me", headers=auth_header(phone)).status_code == 401
    assert client.get("/me", headers=auth_header(laptop)).status_code == 200
