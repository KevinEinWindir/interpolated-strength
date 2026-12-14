-- schema.sql: every table the backend uses, in plain PostgreSQL.
--
-- What it does
--   Builds the 11 tables. WARNING: running this file DELETES ALL DATA in the
--   database it is run against, then makes the tables again, empty.
--
-- Structure (the 11 tables and how they hang together)
--   users                        one row per account
--     sessions                   a user's logins
--     workout_sessions           a user's finished workouts
--       workout_exercises        the exercises of a workout, in order
--         set_entries            the sets of an exercise, in order
--     programs                   a user's programs
--       workout_templates        the days of a program, in order
--         template_exercises     the exercises of a day, with sets × reps
--       program_shares           a program waiting in another user's inbox
--     user_relationships         who follows whom
--   exercises                    the 161 exercises, the same for everyone
--   An indented table belongs to the one above it. Deleting the row above
--   also deletes its rows below (ON DELETE CASCADE).
--
-- How it connects
--   app/db.py runs this file in reset_database():
--     make db-reset    runs it on the development database (strength_dev),
--                      then loads the exercise list (app/seed.py)
--     the tests        run it on the test database (strength_test)
--   The rules written here (UNIQUE, CHECK, REFERENCES) are the last line of
--   defense. They hold even if the Python code above them has a bug.
--
-- To add or change a table, edit this file and reset the database. There is
-- no migration tool. The development database only holds test data, and
-- `make demo` puts the demo accounts back after a reset.

-- 1. Remove the old tables. Children before parents (a table that refers to
--    another must be dropped first).
DROP TABLE IF EXISTS program_shares;
DROP TABLE IF EXISTS user_relationships;
DROP TABLE IF EXISTS template_exercises;
DROP TABLE IF EXISTS workout_templates;
DROP TABLE IF EXISTS programs;
DROP TABLE IF EXISTS set_entries;
DROP TABLE IF EXISTS workout_exercises;
DROP TABLE IF EXISTS workout_sessions;
DROP TABLE IF EXISTS exercises;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS users;

-- 2. Accounts. One row per user.
CREATE TABLE users (
    -- Number assigned automatically by PostgreSQL: 1, 2, 3, ...
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    -- Stored lowercase, so "Kevin@Example.com" and "kevin@example.com" are the
    -- same account. UNIQUE makes the database itself reject a duplicate, even if
    -- two sign-ups arrive at the same moment.
    email         TEXT NOT NULL UNIQUE CHECK (email = lower(email)),

    -- Public name other users search for (connections and program sharing).
    -- Lowercase letters, digits and underscores, 3 to 20 characters.
    username      TEXT NOT NULL UNIQUE CHECK (username ~ '^[a-z0-9_]{3,20}$'),

    -- Argon2id hash of the password (see app/security.py). Never the password.
    password_hash TEXT NOT NULL,

    -- How the app shows weights: pounds ('imperial') or kilograms ('metric').
    unit_system   TEXT NOT NULL DEFAULT 'imperial'
                  CHECK (unit_system IN ('imperial', 'metric')),

    -- TIMESTAMPTZ stores an exact moment in time (kept in UTC).
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. Login sessions. Logging in creates a row; logging out deletes it.
CREATE TABLE sessions (
    -- SHA-256 hash of the session token the app holds. The token itself is
    -- never stored, so a leaked copy of this table cannot be used to log in.
    token_hash  TEXT PRIMARY KEY,

    -- Whose session this is. ON DELETE CASCADE: deleting a user also deletes
    -- all of their sessions.
    user_id     BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,

    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- After this moment the token no longer works and the user must log in again.
    expires_at  TIMESTAMPTZ NOT NULL
);

-- 4. The exercise catalog: the same for every user, loaded from
--    backend/data/exercises.json by app/seed.py (161 exercises).
CREATE TABLE exercises (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Stable text key from the data file, e.g. 'barbell-bench-press'. Loading
    -- the file again updates rows by slug instead of duplicating them.
    slug              TEXT NOT NULL UNIQUE,
    name              TEXT NOT NULL,
    -- One of six groups, used for the filter chips in the app.
    muscle_group      TEXT NOT NULL
                      CHECK (muscle_group IN ('Chest', 'Back', 'Shoulders', 'Arms', 'Legs', 'Core')),
    primary_muscles   TEXT[] NOT NULL,
    secondary_muscles TEXT[] NOT NULL DEFAULT '{}',
    equipment         TEXT NOT NULL,   -- e.g. 'barbell', 'dumbbell', 'bodyweight'
    mechanics         TEXT NOT NULL CHECK (mechanics IN ('compound', 'isolation')),
    setup             TEXT NOT NULL,   -- how to do it, one paragraph
    cues              TEXT[] NOT NULL DEFAULT '{}'  -- short coaching cues
);

-- 5. One completed workout. Owned by a user: every query on it is scoped by
--    user_id (see the authorization rule in app/auth.py).
CREATE TABLE workout_sessions (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name         TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
    started_at   TIMESTAMPTZ NOT NULL,
    finished_at  TIMESTAMPTZ NOT NULL CHECK (finished_at >= started_at),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- History lists show a user's workouts newest first; this index lets
-- PostgreSQL find them without reading every user's workouts.
CREATE INDEX workout_sessions_user_started_idx ON workout_sessions (user_id, started_at DESC);

-- 6. An exercise performed in a workout, in order (position 0, 1, 2, ...).
CREATE TABLE workout_exercises (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Deleting a workout deletes its exercises (and, below, their sets).
    workout_id   BIGINT NOT NULL REFERENCES workout_sessions (id) ON DELETE CASCADE,
    -- RESTRICT: an exercise that appears in someone's history cannot be
    -- deleted from the catalog.
    exercise_id  BIGINT NOT NULL REFERENCES exercises (id) ON DELETE RESTRICT,
    position     INTEGER NOT NULL CHECK (position >= 0),
    UNIQUE (workout_id, position)
);

-- 7. One set: weight and reps, in order within its exercise.
CREATE TABLE set_entries (
    id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workout_exercise_id  BIGINT NOT NULL REFERENCES workout_exercises (id) ON DELETE CASCADE,
    position             INTEGER NOT NULL CHECK (position >= 0),
    -- Always kilograms; the app converts for display.
    -- NUMERIC stores decimals exactly (102.058 stays 102.058), unlike floats.
    -- 0 means bodyweight only.
    weight_kg            NUMERIC(7, 3) NOT NULL CHECK (weight_kg BETWEEN 0 AND 1000),
    reps                 INTEGER NOT NULL CHECK (reps BETWEEN 1 AND 100),
    -- Warm-up sets are left out of volume and of strength estimates.
    is_warmup            BOOLEAN NOT NULL DEFAULT false,
    UNIQUE (workout_exercise_id, position)
);

-- 8. A training program, e.g. "Four-Day Program": a named list of workout
--    days (the rows of workout_templates below). Owned by a user.
--      is_active  the one program the user is following now. The Train tab
--                 shows only this program.
--      next_day   the position of the day to do next: 0 is "Day 1". Finishing
--                 a workout started from the program moves it on by one, and
--                 after the last day it goes back to 0.
CREATE TABLE programs (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name        TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
    is_active   BOOLEAN NOT NULL DEFAULT false,
    next_day    INTEGER NOT NULL DEFAULT 0 CHECK (next_day >= 0),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX programs_user_idx ON programs (user_id);

-- A user has at most one active program. This index only contains the rows
-- "WHERE is_active", and it is UNIQUE on user_id, so a second active program
-- for the same user is rejected by the database itself.
CREATE UNIQUE INDEX programs_one_active_idx ON programs (user_id) WHERE is_active;

-- 9. A reusable workout ("template"), e.g. "Upper A": one day of a program.
--    position 0 is "Day 1", position 1 is "Day 2", ... It is a named list of
--    exercises to do, not a record of anything done. It has no user_id of its
--    own: it belongs to its program, and the program belongs to a user.
--    Completed workouts (workout_sessions) never refer to a template, so
--    logging a workout can never change the template it was started from.
CREATE TABLE workout_templates (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    program_id  BIGINT NOT NULL REFERENCES programs (id) ON DELETE CASCADE,
    position    INTEGER NOT NULL CHECK (position >= 0),
    name        TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
    -- Also makes "the days of this program, in order" fast to find.
    UNIQUE (program_id, position)
);

-- 10. One exercise of a template, in order, with the plan for it: how many
--     sets and how many reps per set (e.g. 3 sets of 8).
CREATE TABLE template_exercises (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    template_id  BIGINT NOT NULL REFERENCES workout_templates (id) ON DELETE CASCADE,
    exercise_id  BIGINT NOT NULL REFERENCES exercises (id) ON DELETE RESTRICT,
    position     INTEGER NOT NULL CHECK (position >= 0),
    target_sets  INTEGER NOT NULL CHECK (target_sets BETWEEN 1 AND 10),
    target_reps  INTEGER NOT NULL CHECK (target_reps BETWEEN 1 AND 100),
    UNIQUE (template_id, position)
);

-- 11. Who follows whom. Following is one-way and needs no approval. Its one
--     effect: a user can share a program with their followers, so following
--     someone means agreeing to receive programs from them.
CREATE TABLE user_relationships (
    follower_id  BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    followed_id  BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- The pair is the key: the database itself rejects following someone twice.
    PRIMARY KEY (follower_id, followed_id),
    CHECK (follower_id <> followed_id)  -- nobody follows themselves
);

-- The primary key already makes "whom do I follow?" fast (it starts with
-- follower_id); this index does the same for "who follows me?".
CREATE INDEX user_relationships_followed_idx ON user_relationships (followed_id);

-- 12. A program offered to another user: one row of the recipient's inbox.
--     The sender is the program's owner (programs.user_id), so it is not stored
--     again. Importing or dismissing the share deletes the row, and so does
--     deleting the program.
CREATE TABLE program_shares (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    program_id    BIGINT NOT NULL REFERENCES programs (id) ON DELETE CASCADE,
    recipient_id  BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- The same program cannot be waiting in one person's inbox twice.
    UNIQUE (program_id, recipient_id)
);

-- Lets PostgreSQL find one user's inbox without reading everyone's.
CREATE INDEX program_shares_recipient_idx ON program_shares (recipient_id);
