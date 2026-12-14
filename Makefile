# Makefile — short commands for everyday tasks. Run `make` to list them.
#
# Each target is a name, a "##" description (shown by `make help`), and the
# shell commands it runs. Make requires those command lines to start with a TAB.

# psql (PostgreSQL's command-line client): the one on the PATH if there is one,
# otherwise Homebrew's PostgreSQL 17, which Homebrew keeps off the PATH.
PSQL ?= $(shell command -v psql 2>/dev/null || echo /opt/homebrew/opt/postgresql@17/bin/psql)

# `make` with no target shows the help.
.DEFAULT_GOAL := help

# These names are commands, not files.
.PHONY: help install db-setup db-reset demo dev app test evaluate

help: ## List the available commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  make %-9s %s\n", $$1, $$2}'

install: ## Install everything: backend (backend/.venv) and phone app (mobile/node_modules)
	cd backend && uv sync
	cd mobile && npm install

db-setup: ## One time: create the database user and databases (safe to re-run)
	$(PSQL) -d postgres -f backend/scripts/create_local_databases.sql

db-reset: ## Rebuild the dev database's tables from schema.sql (DELETES ALL DATA)
	cd backend && uv run python -m scripts.reset_db

demo: ## Add two demo accounts with training history (replaces them if they exist)
	cd backend && uv run python -m app.demo

# --host 0.0.0.0 accepts connections from other devices on this Wi-Fi (an iPhone
# running Expo Go), not only from this Mac. Anyone on the same network could
# reach this development API, so stop it when not in use on public Wi-Fi.
dev: ## Start the API on port 8000 (restarts when code changes)
	cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0

app: ## Start the phone app in the iPhone simulator (run `make dev` first)
	cd mobile && npx expo start --ios

test: ## Run the backend tests, then type-check the phone app
	cd backend && uv run pytest
	cd mobile && npx tsc --noEmit && echo "Phone app: TypeScript OK"

evaluate: ## Compare the strength models on simulated lifters (prints a table)
	cd backend && uv run python -m app.evaluation
