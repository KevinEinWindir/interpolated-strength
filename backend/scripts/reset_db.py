"""Rebuild the development database from schema.sql and load the exercise list.

DELETES ALL DATA (accounts and workouts).

Run `make db-reset` from the project root (ProjectV1/), or
`uv run python -m scripts.reset_db` from inside backend/.
"""

from app import config, db

if __name__ == "__main__":
    db.reset_database(config.DATABASE_URL)
    print(f"Rebuilt all tables from {db.SCHEMA_FILE.name} and loaded the exercise list.")
