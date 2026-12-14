"""Settings for the backend. Right now that is one value: the database address.

What it does
    Reads DATABASE_URL so the rest of the backend knows which PostgreSQL
    database to open.

Structure
    1. load_dotenv()    reads backend/.env into the environment
    2. APP_VERSION      the version number GET /health reports
    3. _required()      gets one variable, or stops the app with a clear message
    4. DATABASE_URL     the value itself

How it connects
    app/db.py uses DATABASE_URL to open connections and app/main.py uses
    APP_VERSION. The tests set DATABASE_URL to the test database before this
    file is imported. load_dotenv() does not overwrite a variable that is
    already set, so the tests never touch the development database.

What it returns
    Nothing. Other files import the two values.

backend/.env is a copy of .env.example -- DON'T COMIT.
"""

import os

from dotenv import load_dotenv

load_dotenv()

# Version reported by GET /health.
APP_VERSION = "0.1.0"


def _required(name: str) -> str:
    """Return the environment variable `name`, or stop the app with a clear message."""
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(
            f"{name} is not set. Copy backend/.env.example to backend/.env "
            "(see README.md, 'First-time setup')."
        )
    return value


# PostgreSQL connection URL, e.g.
#   postgresql://strength:strength@localhost:5432/strength_dev
#   (user:password@host:port/database)
DATABASE_URL = _required("DATABASE_URL")
