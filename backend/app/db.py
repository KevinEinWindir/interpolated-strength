"""The database connection. Every endpoint that touches the database goes through here.

What it does
    Gives each request its own connection to PostgreSQL and runs the whole
    request as one transaction:
      - the endpoint finishes normally   -> everything it did is saved (commit)
      - the endpoint raises an error,
        even a 404                       -> nothing is saved (rollback)
    So a half-finished change, like a workout with only some of its sets, can
    never end up in the database.

Structure
    1. connect()           opens one connection
    2. get_db()            gives a connection to a request and closes it after
    3. DB                  what an endpoint asks for:  def endpoint(conn: DB)
    4. reset_database()    rebuilds every table from schema.sql (deletes all data)

How it connects
    Uses DATABASE_URL from app/config.py. Every endpoint file asks for `DB`.
    reset_database() is used by `make db-reset` (scripts/reset_db.py) and by
    the tests (tests/conftest.py), and it calls app/seed.py to load the
    exercises.

What it returns
    A psycopg connection. Its queries give rows back as dictionaries, like
    {"id": 1, "email": "a@b.com"}.

I open a new connection for every request. Keeping a pool of open connections
would be faster, but this is simpler and fast enough for this project.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import Depends
from psycopg.rows import dict_row

from app import config
from app.seed import seed_exercises

# Seconds to wait for PostgreSQL to accept a connection before giving up.
CONNECT_TIMEOUT_SECONDS = 5

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "schema.sql"


def connect(url: str | None = None) -> psycopg.Connection:
    """Open a connection to PostgreSQL and return it.

    With no `url` it opens the database from the settings (DATABASE_URL).
    row_factory=dict_row makes every query give rows back as dictionaries,
    like {"id": 1, "email": "a@b.com"}, and not as plain tuples.
    """
    return psycopg.connect(
        url or config.DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=CONNECT_TIMEOUT_SECONDS,
    )


def get_db() -> Iterator[psycopg.Connection]:
    """Give the current request a database connection. FastAPI calls this for every `DB`.

    The `with` block is what makes the request one transaction: it commits
    when the block ends normally, rolls back if an error passes through it,
    and closes the connection either way. FastAPI sends any error the
    endpoint raises back into this function at the `yield`, and that is what
    triggers the rollback.
    """
    with connect() as conn:
        yield conn


# The type endpoints use to ask for a connection:  def endpoint(conn: DB): ...
#
# scope="function" makes FastAPI finish get_db, and so commit, BEFORE it
# sends the response. Without it the commit would happen after the app had
# already been told "success", and a commit that failed would go unnoticed.
DB = Annotated[psycopg.Connection, Depends(get_db, scope="function")]


def reset_database(url: str) -> None:
    """Rebuild every table from schema.sql, then load the exercise list. Returns nothing.

    DELETES ALL DATA (accounts, workouts) in the database at `url`. Both
    steps run in one transaction, so if either fails the database is left
    the way it was.
    """
    with connect(url) as conn:
        conn.execute(SCHEMA_FILE.read_text())
        seed_exercises(conn)
