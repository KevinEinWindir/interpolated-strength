-- create_local_databases.sql: one-time PostgreSQL setup for this project.
--
-- Creates the application's login role and its two databases:
--   strength       login role the backend connects as (not a superuser)
--   strength_dev   database the running API uses
--   strength_test  database the test suite uses; its name must end in "_test"
--
-- Run it as a PostgreSQL superuser, connected to the built-in "postgres"
-- database (`make db-setup` does this):
--   psql -d postgres -f backend/scripts/create_local_databases.sql
--
-- Safe to run more than once: every step checks whether its object already
-- exists. It never drops anything and touches no other role or database.
--
-- The password is for local development only. Homebrew's PostgreSQL trusts
-- connections from this computer without checking it.

-- Stop at the first error instead of carrying on with later statements.
\set ON_ERROR_STOP on

-- 1. The login role. CREATE ROLE has no IF NOT EXISTS, so a DO block checks
--    the catalog of roles (pg_roles) first.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'strength') THEN
        CREATE ROLE strength LOGIN PASSWORD 'strength';
    END IF;
END
$$;

-- 2. The databases. CREATE DATABASE has no IF NOT EXISTS either, and it cannot
--    run inside a DO block (it is not allowed inside a transaction). Instead,
--    each SELECT produces the CREATE statement as text only when the database
--    is missing, and psql's \gexec executes whatever text the query returned.
--    The role owns both databases, so it can create tables in them.
SELECT 'CREATE DATABASE strength_dev OWNER strength'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'strength_dev')\gexec

SELECT 'CREATE DATABASE strength_test OWNER strength'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'strength_test')\gexec
