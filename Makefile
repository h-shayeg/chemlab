.RECIPEPREFIX := >
.DEFAULT_GOAL := help
.PHONY: help lint fmt test check up down logs ps smoke migrate dbcheck

DC := docker compose -f compose.yml -f compose.dev.yml

help:
> @echo "Targets: lint fmt test check up down logs ps smoke migrate dbcheck"

lint:
> cd backend && uv run ruff check .
> cd backend && uv run ruff format --check .
> cd backend && uv run mypy
> cd backend && uv run lint-imports

fmt:
> cd backend && uv run ruff check --fix .
> cd backend && uv run ruff format .

test:
> cd backend && uv run pytest -q

check:
> @if $(MAKE) --no-print-directory lint && $(MAKE) --no-print-directory test; then echo "CHECK: PASS"; else echo "CHECK: FAIL"; exit 1; fi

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
