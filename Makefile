.DEFAULT_GOAL := help
.PHONY: help lint fmt test check patch

BASE ?= main

help:
	@echo "Targets:"
	@echo "  help   List available targets"
	@echo "  lint   Run ruff, mypy, and import-linter"
	@echo "  fmt    Auto-fix and format backend code"
	@echo "  test   Run backend pytest suite"
	@echo "  check  Run lint and test"
	@echo "  patch  Export patch and check output (usage: make patch T=T01)"

lint:
	cd backend && uv run ruff check .
	cd backend && uv run ruff format --check .
	cd backend && uv run mypy
	cd backend && uv run lint-imports

fmt:
	cd backend && uv run ruff check --fix .
	cd backend && uv run ruff format .

test:
	cd backend && uv run pytest -q

check:
	@if $(MAKE) --no-print-directory lint && $(MAKE) --no-print-directory test; then \
		echo "CHECK: PASS"; \
	else \
		echo "CHECK: FAIL"; \
		exit 1; \
	fi

patch:
	@test -n "$(T)" || { echo "Error: T is required (e.g., make patch T=T01)" >&2; exit 1; }
	mkdir -p patches
	git diff --stat $(BASE)...HEAD > patches/$(T).check.txt
	$(MAKE) -s check 2>&1 | tail -n 30 >> patches/$(T).check.txt
	git diff $(BASE)...HEAD -- . ':(exclude)*.lock' ':(exclude)pnpm-lock.yaml' \
		':(exclude)frontend/src/api/schema.d.ts' > patches/$(T).patch
