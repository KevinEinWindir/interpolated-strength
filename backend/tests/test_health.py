"""Tests for GET /health."""

import pytest
from fastapi.testclient import TestClient

from app import config


def test_health_ok_when_database_is_reachable(client: TestClient) -> None:
    """With PostgreSQL up, /health answers 200."""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "version": config.APP_VERSION,
    }


def test_health_503_when_database_is_unreachable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the database URL pointing where nothing listens, /health answers 503.

    `monkeypatch` changes the setting for this test only and restores it after.
    Port 1 on this machine has no PostgreSQL, so the connection is refused.
    """
    monkeypatch.setattr(
        config, "DATABASE_URL", "postgresql://strength:strength@127.0.0.1:1/strength_test"
    )

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
