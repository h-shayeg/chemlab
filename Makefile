.RECIPEPREFIX := >
.DEFAULT_GOAL := help
.PHONY: help lint fmt test testdb fe-install fe-check fe-dev gen-api api-check dev-init-data check up down logs ps smoke migrate dbcheck

DC := docker compose -f compose.yml -f compose.dev.yml
TEST_DB_URL := postgresql+asyncpg://chemlab:chemlab@127.0.0.1:55432/chemlab_test

help:
> @echo "Targets: lint fmt test testdb fe-install fe-check fe-dev gen-api api-check dev-init-data check up down logs ps smoke migrate dbcheck"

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

gen-api:
> cd backend && PYTHONPATH=. uv run python scripts/export_openapi.py ../frontend/openapi.json
> cd frontend && pnpm gen:api

api-check: gen-api
> @git diff --exit-code -- frontend/openapi.json frontend/src/api/schema.d.ts || { echo "API types are stale: run make gen-api and commit"; exit 1; }

dev-init-data:
> @set -e; set -a; . ./.env; set +a; DATA=$$(cd backend && uv run python scripts/make_init_data.py --first-name Hadi); printf "VITE_DEV_INIT_DATA='%s'\n" "$$DATA" > frontend/.env.development.local

check:
> @if $(MAKE) --no-print-directory lint && $(MAKE) --no-print-directory test && $(MAKE) --no-print-directory api-check && $(MAKE) --no-print-directory fe-check; then echo "CHECK: PASS"; else echo "CHECK: FAIL"; exit 1; fi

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
