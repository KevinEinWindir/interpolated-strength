# Interpolated Strength

*Strength Training and Workout Management Application*

Senior project, Ramapo College, Fall 2026 — Kevin Butler.

A multi-user strength-training app: accounts, workout logging, training history,
reusable workouts and programs, program sharing, and exercise-specific strength
estimates with working-weight recommendations. It is built in the stack the
contract requires: an Expo app, a FastAPI backend and a PostgreSQL database.

**Status:** all seven phases are built, with two additions since (a pounds /
kilograms switch, and programs you follow day by day). The plan is in
[`docs/ROADMAP.md`](docs/ROADMAP.md); what was done in each phase, and why, is
in [`docs/progress/LOG.md`](docs/progress/LOG.md).

| To | Read |
|---|---|
| Show the app in ten minutes | [`docs/DEMO.md`](docs/DEMO.md) |
| See what is tested and how | [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) |
| See the requirements | [`docs/spec/contract.md`](docs/spec/contract.md), [`docs/spec/specification.md`](docs/spec/specification.md) |

## What it does

- **Accounts.** Create an account, log in, stay logged in, log out. Each
  person sees only their own data, in pounds or kilograms (a switch on the
  Profile tab).
- **Workout logging.** Pick exercises from a catalog of 161, record sets
  (weight × reps, warm-ups marked), finish. The workout is saved to the
  database.
- **History.** Past workouts, and every past set of one exercise.
- **Programs.** A program ("Upper/Lower") is a list of workout days. Each day
  is a reusable workout template ("Upper A"): exercises with planned sets and
  reps. One program is the active one. The Train tab shows its next day, and
  finishing that workout moves the program on to the following day.
- **Connections and sharing.** Follow people by username. Share a program
  with a follower; they import their own copy.
- **Strength.** An estimated one-rep max for each exercise from the person's
  own history, and a recommended weight for a chosen number of reps.

## Stack

| Part | Technology |
|---|---|
| Phone app | TypeScript, React Native, Expo (SDK 57, Expo Router) |
| Backend | Python 3.14, FastAPI, plain SQL through psycopg |
| Database | PostgreSQL 17 |

## How it fits together

```
 Phone app (mobile/)             Backend (backend/app/)            Database
 screens ── src/api.ts ──HTTP──▶ FastAPI endpoint ──── SQL ──────▶ PostgreSQL
            JSON + token         checks the token,                  11 tables
                                 validates the input,               (schema.sql)
                                 runs the calculations
```

The app never touches the database. Every screen calls a function in
`mobile/src/api.ts`, which sends an HTTP request with the session token. The
backend turns the token into a user, validates the JSON, runs plain SQL in one
transaction per request, and answers with JSON.

One example, opening an exercise's screen:

1. `exercise/[id].tsx` calls `fetchStrength(token, id, 8)`.
2. `api.ts` sends `GET /exercises/13/strength?reps=8` with the token.
3. `app/auth.py` finds the session for that token: this is user 4.
4. `app/strength.py` selects user 4's sets of exercise 13 and keeps the best
   set of each workout.
5. `app/strength_math.py` turns them into an estimate and a weight for 8 reps.
6. The app shows the numbers in the user's unit (`src/units.ts`).

## Repository layout

```
/
├── README.md, Makefile
├── docs/
│   ├── ROADMAP.md            phases and plan
│   ├── DEMO.md               the demo, step by step
│   ├── TEST_PLAN.md          what is tested, and where
│   ├── spec/                 contract.md, specification.md (requirements)
│   └── progress/LOG.md       what was done in each phase, and why
├── backend/
│   ├── pyproject.toml        Python version and libraries (uv.lock: exact versions)
│   ├── .env.example          settings template (copy to .env)
│   ├── schema.sql            every database table
│   ├── data/exercises.json   the exercise catalog (161 exercises)
│   ├── app/
│   │   ├── main.py           creates the app; GET /health
│   │   ├── config.py         reads settings (DATABASE_URL)
│   │   ├── db.py             a database connection per request
│   │   ├── security.py       password hashing, session tokens
│   │   ├── schemas.py        shapes of request/response JSON
│   │   ├── auth.py           register, login, logout, /me
│   │   ├── exercises.py      the catalog, your history with an exercise
│   │   ├── workouts.py       save, list, read, delete workouts
│   │   ├── programs.py       programs, their workout days, the active program
│   │   ├── connections.py    find users by username; follow and unfollow
│   │   ├── shares.py         share a program with a follower; import a copy
│   │   ├── strength.py       estimated one-rep max and recommended weight
│   │   ├── strength_math.py  the formulas and models behind it (no database)
│   │   ├── evaluation.py     compares the models on simulated lifters
│   │   ├── demo.py           demo accounts with training history
│   │   └── seed.py           loads data/exercises.json into the database
│   ├── scripts/              database setup and reset
│   └── tests/                pytest tests (see docs/TEST_PLAN.md)
└── mobile/
    ├── package.json          app libraries (package-lock.json: exact versions)
    ├── app.config.ts         app name, icon, splash screen, plugins
    ├── app/                  one file per screen: sign-in, sign-up, and (app)/ —
    │                         the tabs, active-workout, exercise/[id], workout/[id], history,
    │                         program/[id], program-editor, connections, share-program,
    │                         shared/[id]
    └── src/
        ├── api.ts            every call to the backend
        ├── auth.tsx          who is logged in (shared with all screens)
        ├── activeWorkout.tsx the workout being logged, until Finish
        ├── units.ts          pounds ↔ kilograms
        ├── format.ts         dates, durations, labels as text
        ├── config.ts         app name, backend address
        ├── theme.ts          colors, spacing, text styles
        └── components/       Screen, AppButton, TextField, ExerciseBrowser, ExercisePicker,
                              DayEditor, SetRow, ListRow, UserRow, StrengthCard, ...
```

About 10,100 lines of Python, TypeScript and SQL: 2,350 in the backend, 2,600
of tests, 5,000 in the phone app, 200 of SQL.

## Getting started (macOS)

**Prerequisites**
- [uv](https://docs.astral.sh/uv/) (installs Python 3.14 by itself)
- PostgreSQL 17: `brew install postgresql@17` then `brew services start postgresql@17`
- Node.js 20 or newer, and Xcode (for the iPhone simulator)

**First-time setup** (from the repository root)

```sh
make install                           # backend (backend/.venv) + app (mobile/node_modules)
make db-setup                          # create the database user and databases
cp backend/.env.example backend/.env   # local settings (never committed)
make db-reset                          # create the tables and load the exercise list
make demo                              # optional: two demo accounts with history
```

**Everyday commands**

```sh
make dev       # terminal 1: start the API at http://localhost:8000
make app       # terminal 2: open the phone app in the iPhone simulator
make test      # backend tests + phone app type check
make demo      # add or refresh the demo accounts
make evaluate  # compare the strength models on simulated lifters
make           # list every command
```

`make app` installs Expo Go in the simulator the first time. While it runs,
press `r` in its terminal to reload the app. To use a real iPhone instead,
install Expo Go from the App Store, keep the phone on the same Wi-Fi as the Mac,
and scan the QR code `make app` prints. The app finds the backend on this Mac
automatically (see `mobile/src/config.ts`); `make dev` accepts connections from
the local network for this reason.

With `make dev` running, open <http://localhost:8000/docs> to try every endpoint
in the browser. To call a logged-in endpoint there: register or log in, copy the
`token` from the response, click **Authorize**, and paste it.

**Demo accounts** (`make demo`; password for both: `Strength1`)

| Email | Username | Units | What it has |
|---|---|---|---|
| `demo@strength.test` | @demo | pounds | 8 weeks of an Upper/Lower program, set as its active program |
| `coach@strength.test` | @coach | kilograms | 3 workouts; a program shared with @demo |

Running `make demo` again replaces these two accounts with a fresh copy dated
from today. It never changes another account.

## The API

31 endpoints. All but register, login and `/health` need a session token
(`Authorization: Bearer <token>`); without one the answer is 401.

| File | Endpoints |
|---|---|
| `auth.py` | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /me`, `PATCH /me` (pounds or kilograms) |
| `exercises.py` | `GET /exercises`, `GET /exercises/{id}`, `GET /exercises/{id}/history` |
| `workouts.py` | `POST /workouts`, `GET /workouts`, `GET /workouts/{id}`, `DELETE /workouts/{id}` |
| `programs.py` | `GET`, `POST /programs`; `GET`, `PUT`, `DELETE /programs/{id}`; `PUT`, `DELETE /programs/{id}/active` |
| `connections.py` | `GET /users?search=`, `GET /following`, `GET /followers`, `PUT`, `DELETE /following/{user_id}` |
| `shares.py` | `POST /programs/{id}/shares`, `GET /shares`, `GET`, `DELETE /shares/{id}`, `POST /shares/{id}/import` |
| `strength.py` | `GET /exercises/{id}/strength?reps=` |
| `main.py` | `GET /health` |

## The database

11 tables, all in `backend/schema.sql`, with a comment on every rule.

| Tables | Hold |
|---|---|
| `users`, `sessions` | accounts (password as an Argon2id hash) and logins (token as a SHA-256 hash) |
| `exercises` | the catalog, the same for everyone |
| `workout_sessions`, `workout_exercises`, `set_entries` | a finished workout, its exercises in order, their sets |
| `programs` | a program, whether it is the user's active one, and which day is next |
| `workout_templates`, `template_exercises` | a program's days in order (each a reusable workout) and their planned sets × reps |
| `user_relationships` | who follows whom |
| `program_shares` | programs waiting to be imported |

Every weight is stored in kilograms. An account's unit system
(`users.unit_system`) only decides how the app shows and reads weights, so
switching it changes no stored number. Deleting a row deletes what belongs to
it (`ON DELETE CASCADE`), and nothing else.

A user has at most one active program. That is a rule of the table itself (a
unique index over the active rows of `programs`), not only of the app. A
finished workout keeps no link to the program day it was started from: saving
it only moves the program's `next_day` on by one.

## Security

| Rule | Where |
|---|---|
| Passwords are stored only as Argon2id hashes (the argon2-cffi library) | `app/security.py` |
| A session token is 32 random bytes; the database keeps only its hash; it expires after 30 days | `app/security.py`, `app/auth.py` |
| Every query on user-owned data includes the logged-in user's id. Another user's row is answered with 404, the same as a row that does not exist | every endpoint file; one test per resource |
| Input is validated by the backend (Pydantic), and again by the tables' own rules | `app/schemas.py`, `schema.sql` |
| SQL always passes values as parameters (`%s`), never by building strings | every endpoint file |
| A share lets its recipient read one program and nothing else | `app/shares.py` |
| The app keeps the token in the phone's keychain | `mobile/src/auth.tsx` |

## The strength estimate

- **Baselines:** Epley (`weight × (1 + reps/30)`) and Brzycki
  (`weight × 36/(37 − reps)`) on the best set of the newest workout.
- **Personalized:** the *decaying peak*. The best performance so far, losing
  about 1% per week; a workout that matches or beats the faded value becomes
  the new peak. Used from the third workout of an
  exercise on; before that, Epley's formula alone.
- **Recommendation:** Epley solved for the weight, for 1 to 12 reps.
- **Why this model:** `make evaluate` runs four models on 300 simulated lifters
  whose true one-rep max is known. Under typical training the decaying peak has
  the smallest average error (2.4%, against 4.4% for a weighted regression and
  5.0% for Epley on the last workout). The table and its limits are at the top
  of `backend/app/evaluation.py`.

## Testing

`make test` runs 176 backend tests against a separate test database, then
type-checks the phone app. They cover calculations, every endpoint with valid
and invalid requests, what is stored in the database, authorization with a
second user for every kind of data, two complete workflows, and the strength
models. [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) lists them by category, with
what is checked by hand and what is not tested.

## Development setup and a real deployment

The project runs on one laptop. This is what is used now and what would have
to change before strangers could use it.

| | Now (development) | A real deployment |
|---|---|---|
| Server | `uvicorn --reload` on the Mac, one process | several worker processes on a host, restarted automatically |
| Network | plain HTTP on the local Wi-Fi | HTTPS only, behind a reverse proxy or a hosting platform |
| Database | PostgreSQL on the same Mac, password `strength` | a managed PostgreSQL with a strong secret and backups |
| Schema changes | edit `schema.sql`, `make db-reset` (deletes all data) | migrations that change tables and keep the data |
| Connections | a new database connection for each request | a pool of open connections |
| Settings | `backend/.env` on the laptop | environment variables from the host's secret store |
| The app | runs inside Expo Go; its code comes from the Mac; the backend's address is worked out from that | a built app (EAS Build) with a fixed HTTPS address, installed through TestFlight or the App Store |
| Accounts | no email confirmation, no password reset, no limit on login attempts | all three |
| Tests | `make test` by hand | run automatically on every push |
| Watching it run | the terminal | logs and error reports collected somewhere |

What would stay the same: the client-server split, the table design, password
and token hashing, the authorization rule in every query, and the tests.

## Not included

Left out on purpose (the contract's "out of scope" and optional lists): Sign
in with Apple, password reset, email confirmation, charts, personal-record
detection, RPE/RIR, Kalman filtering, notifications, custom exercises. The app
was only run on iOS.

Profile editing is left out too, except for the pounds / kilograms switch: an
email, username or password cannot be changed in the app.

## Version control and AI assistance

Private repository, as the course requires. The code was written with Claude
Code under Kevin's direction, one phase at a time; each phase's entry in
`docs/progress/LOG.md` says what was built and how it was checked. Commits
containing AI-assisted work carry an `Assisted-by: Claude` trailer.
