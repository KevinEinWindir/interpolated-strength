"""Where the backend starts.

What it does
    Creates the FastAPI app and plugs in the endpoints from every other file.
    It also has one endpoint of its own, GET /health.

Structure
    1. app            the FastAPI app that the server (uvicorn) runs
    2. the routers    one per file: auth, exercises, workouts, programs,
                      connections, shares, strength
    3. GET /health    says if the API is up and if it can reach the database

How it connects
    `make dev` runs this file (uvicorn app.main:app). Every request the phone
    sends comes in here first, and FastAPI passes it to the matching endpoint
    in one of the other files.

What it returns
    /health gives 200 {"status": "ok", ...}, or 503 {"status": "unavailable", ...}
    when the database can't be reached.

To try every endpoint by hand, open http://localhost:8000/docs while it runs.
"""

import psycopg
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app import auth, config, connections, db, exercises, programs, shares, strength, workouts

app = FastAPI(title="Interpolated Strength API", version=config.APP_VERSION)

# Plug in the endpoints of each file. Every one of them has a `router`.
for module in (auth, exercises, workouts, programs, connections, shares, strength):
    app.include_router(module.router)


@app.get("/health", tags=["health"])
def health() -> JSONResponse:
    """Say if the API is running and if it can reach the database.

    Returns 200 {"status": "ok", ...} or 503 {"status": "unavailable", ...}.
    It opens its own connection and does not use `DB`. If it used `DB`, a
    database that is down would cause an error before this function even
    runs, and it could never answer 503.
    """
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1")
    except psycopg.OperationalError:
        return JSONResponse(
            {"status": "unavailable", "database": "unreachable", "version": config.APP_VERSION},
            status_code=503,
        )
    return JSONResponse({"status": "ok", "database": "ok", "version": config.APP_VERSION})
