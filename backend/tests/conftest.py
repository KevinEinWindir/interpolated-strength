"""Shared test setup, loaded automatically by pytest before any test runs.

1. Points the app at the TEST database (strength_test), never the
   development one, and refuses to run against any database not named *_test.
2. Once per test run: rebuilds the test database's tables from schema.sql.
3. Before every test: empties all tables, so no test sees another's data.
4. Provides `client`: a fake HTTP client that calls the app directly,
   without starting a server.
"""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://strength:strength@localhost:5432/strength_test",
)

# Safety check: the tests delete data, so they must never touch a real database.
_dbname = psycopg.conninfo.conninfo_to_dict(TEST_DATABASE_URL).get("dbname", "")
if not str(_dbname).endswith("_test"):
    raise RuntimeError(f"Refusing to run tests against {_dbname!r}: not a *_test database.")

# This must happen BEFORE the app is imported: app/config.py reads DATABASE_URL
# when it is first imported, and load_dotenv() never overwrites a variable that
# is already set. So backend/.env's development URL is ignored during tests.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

# (Imported here, after the line above, on purpose.)
from app import db
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    """Rebuild the test database's tables once at the start of the test run.

    `autouse=True`: applies to every test without being named.
    `scope="session"`: runs once per `pytest` run, not once per test.
    """
    try:
        db.reset_database(TEST_DATABASE_URL)
    except psycopg.OperationalError as error:
        pytest.exit(
            f"Cannot connect to the test database ({error}).\n"
            "Is PostgreSQL running, and has `make db-setup` been run?",
            returncode=1,
        )


@pytest.fixture(autouse=True)
def empty_tables(test_database: None) -> None:
    """Delete every row before each test.

    TRUNCATE ... CASCADE also empties every table that references users
    (sessions, workouts, templates, programs, follows, shares) and the tables
    below those. The exercise catalog stays. RESTART IDENTITY makes the first
    user created in each test get id 1 again.
    """
    with db.connect(TEST_DATABASE_URL) as conn:
        conn.execute("TRUNCATE users RESTART IDENTITY CASCADE")


@pytest.fixture
def client() -> TestClient:
    """An HTTP client for the app: `client.get("/me")` calls the real endpoint."""
    return TestClient(app)
