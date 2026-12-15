.RECIPEPREFIX := >
.DEFAULT_GOAL := help
.PHONY: help lint fmt test testdb fe-install fe-check fe-dev check up down logs ps smoke migrate dbcheck

DC := docker compose -f compose.yml -f compose.dev.yml
TEST_DB_URL := postgresql+asyncpg://chemlab:chemlab@127.0.0.1:55432/chemlab_test

help:
> @echo "Targets: lint fmt test testdb fe-install fe-check fe-dev check up down logs ps smoke migrate dbcheck"

lint:
> cd backend && uv run ruff check .
> cd backend && uv run ruff format --check .
> cd backend && uv run mypy
> cd backend && uv run lint-imports

fmt:
> cd backend && uv run ruff check --fix .
> cd backend && uv run ruff format .
> cd frontend && pnpm exec biome check --write .

testdb:
> $(DC) --profile test up -d --wait postgres-test
> cd backend && DATABASE_URL=$(TEST_DB_URL) uv run alembic downgrade base
> cd backend && DATABASE_URL=$(TEST_DB_URL) uv run alembic upgrade head

test: testdb
> cd backend && TEST_DATABASE_URL=$(TEST_DB_URL) uv run pytest -q

fe-install:
> cd frontend && pnpm install --frozen-lockfile

fe-check: fe-install
> cd frontend && pnpm run check

fe-dev:
> cd frontend && pnpm dev

check:
> @if $(MAKE) --no-print-directory lint && $(MAKE) --no-print-directory test && $(MAKE) --no-print-directory fe-check; then echo "CHECK: PASS"; else echo "CHECK: FAIL"; exit 1; fi

up:
> $(DC) up -d --build --wait

down:
> $(DC) down

logs:
> $(DC) logs -f --tail=100 api

ps:
> $(DC) ps

smoke:
> @curl -sSk https://localhost:8443/api/v1/readyz; echo

migrate:
> $(DC) exec -T api alembic upgrade head

dbcheck:
> $(DC) exec -T api alembic check
