"""Tests for following other users (app/connections.py)."""

import pytest
from fastapi.testclient import TestClient

from tests.helpers import new_user, user_id


@pytest.fixture
def kevin(client: TestClient) -> dict[str, str]:
    """User A's auth header."""
    return new_user(client, "kevin")


@pytest.fixture
def alex(client: TestClient) -> dict[str, str]:
    """User B's auth header."""
    return new_user(client, "alex")


def usernames(client: TestClient, headers: dict, path: str) -> list[str]:
    """The usernames a list endpoint returns, in order."""
    response = client.get(path, headers=headers)
    assert response.status_code == 200, response.text
    return [user["username"] for user in response.json()]


# --- Finding users ----------------------------------------------------------------


def test_search_finds_usernames_that_start_with_the_text(
    client: TestClient, kevin: dict, alex: dict
) -> None:
    """Prefix match, A–Z, any letter case; the searcher is never in their own results."""
    new_user(client, "alice")
    new_user(client, "bob")

    assert usernames(client, kevin, "/users?search=al") == ["alex", "alice"]
    assert usernames(client, kevin, "/users?search=AL") == ["alex", "alice"]
    assert usernames(client, kevin, "/users?search=lex") == []  # not the start
    assert usernames(client, kevin, "/users?search=kev") == []  # that is Kevin


def test_search_shows_the_username_only(client: TestClient, kevin: dict, alex: dict) -> None:
    """Another user's email is never sent: only id, username and is_following."""
    results = client.get("/users?search=alex", headers=kevin).json()

    assert results == [{"id": user_id(client, alex), "username": "alex", "is_following": False}]


def test_underscore_in_a_search_is_an_ordinary_character(client: TestClient, kevin: dict) -> None:
    """With LIKE, "a_" would mean "a, then any character" and match "alex" too."""
    new_user(client, "a_team")
    new_user(client, "alex")

    assert usernames(client, kevin, "/users?search=a_") == ["a_team"]


@pytest.mark.parametrize("search", ["", "al ex", "al%", "a" * 21])
def test_search_text_must_look_like_part_of_a_username(
    client: TestClient, kevin: dict, search: str
) -> None:
    """Empty, too long, or characters no username can contain: 422."""
    response = client.get("/users", params={"search": search}, headers=kevin)

    assert response.status_code == 422


# --- Following ----------------------------------------------------------------------


def test_following_is_one_way(client: TestClient, kevin: dict, alex: dict) -> None:
    """Kevin follows Alex: Alex gains a follower, but does not follow Kevin."""
    response = client.put(f"/following/{user_id(client, alex)}", headers=kevin)

    assert response.status_code == 204
    assert usernames(client, kevin, "/following") == ["alex"]
    assert usernames(client, alex, "/followers") == ["kevin"]
    assert usernames(client, alex, "/following") == []
    assert usernames(client, kevin, "/followers") == []


def test_lists_and_search_say_whether_i_follow_each_user(
    client: TestClient, kevin: dict, alex: dict
) -> None:
    """`is_following` is from the point of view of whoever is asking."""
    client.put(f"/following/{user_id(client, alex)}", headers=kevin)

    # Kevin follows Alex ...
    assert client.get("/users?search=alex", headers=kevin).json()[0]["is_following"] is True
    assert client.get("/following", headers=kevin).json()[0]["is_following"] is True
    # ... and Alex does not follow Kevin back.
    assert client.get("/followers", headers=alex).json()[0]["is_following"] is False
    assert client.get("/users?search=kevin", headers=alex).json()[0]["is_following"] is False

    client.put(f"/following/{user_id(client, kevin)}", headers=alex)
    assert client.get("/followers", headers=alex).json()[0]["is_following"] is True


def test_following_someone_twice_changes_nothing(
    client: TestClient, kevin: dict, alex: dict
) -> None:
    """The second PUT also answers 204, and Alex still has one follower."""
    alex_id = user_id(client, alex)

    assert client.put(f"/following/{alex_id}", headers=kevin).status_code == 204
    assert client.put(f"/following/{alex_id}", headers=kevin).status_code == 204
    assert usernames(client, alex, "/followers") == ["kevin"]


def test_cannot_follow_yourself_or_a_user_who_does_not_exist(
    client: TestClient, kevin: dict
) -> None:
    """422 for yourself, 404 for an unknown id; nothing is stored either way."""
    assert client.put(f"/following/{user_id(client, kevin)}", headers=kevin).status_code == 422
    assert client.put("/following/999999", headers=kevin).status_code == 404
    assert usernames(client, kevin, "/following") == []


def test_unfollow(client: TestClient, kevin: dict, alex: dict) -> None:
    """After unfollowing, both lists are empty; unfollowing again is 404."""
    alex_id = user_id(client, alex)
    client.put(f"/following/{alex_id}", headers=kevin)

    assert client.delete(f"/following/{alex_id}", headers=kevin).status_code == 204
    assert usernames(client, kevin, "/following") == []
    assert usernames(client, alex, "/followers") == []
    assert client.delete(f"/following/{alex_id}", headers=kevin).status_code == 404


def test_unfollowing_only_removes_my_own_follow(
    client: TestClient, kevin: dict, alex: dict
) -> None:
    """Kevin and Alex follow each other; Alex unfollowing leaves Kevin's follow alone.

    There is no endpoint that removes someone else's follow: the follower in
    every query is the logged-in user.
    """
    client.put(f"/following/{user_id(client, alex)}", headers=kevin)
    client.put(f"/following/{user_id(client, kevin)}", headers=alex)

    client.delete(f"/following/{user_id(client, kevin)}", headers=alex)

    assert usernames(client, kevin, "/following") == ["alex"]
    assert usernames(client, alex, "/following") == []


def test_connections_require_login(client: TestClient) -> None:
    """Without a token: 401 for every connection endpoint."""
    assert client.get("/users?search=al").status_code == 401
    assert client.get("/following").status_code == 401
    assert client.get("/followers").status_code == 401
    assert client.put("/following/1").status_code == 401
    assert client.delete("/following/1").status_code == 401
