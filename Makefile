.DEFAULT_GOAL := help

.PHONY: help env up down build restart logs ps test lint format clean shell-backend shell-frontend eval-extraction eval-retrieval eval-sweep eval-compare

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

env: ## Create .env from .env.example if it doesn't exist yet
	@test -f .env || cp .env.example .env

up: env ## Build and start the full stack (postgres, backend, frontend)
	docker compose up -d --build

down: ## Stop the stack
	docker compose down

build: ## Rebuild images without starting them
	docker compose build

restart: ## Rebuild and restart the backend only (after a code change)
	docker compose up -d --build backend

logs: ## Follow logs for all services
	docker compose logs -f

ps: ## Show running services
	docker compose ps

test: ## Run backend + frontend test suites (backend: uv on the host, targets the containerized Postgres on localhost:5432; frontend: vitest, in its container)
	cd backend && uv sync --quiet && uv run pytest
	docker compose exec frontend npm test

lint: ## Lint + type-check backend (ruff, mypy --strict) and lint frontend (eslint, in its container)
	cd backend && uv sync --quiet && uv run ruff check . && uv run mypy src scripts tests evals
	docker compose exec frontend npm run lint

format: ## Auto-format the backend with ruff
	cd backend && uv sync --quiet && uv run ruff format .

eval-extraction: ## LLM extraction eval (needs the provider's API key; ARGS="--provider replicate --repeats 5")
	cd backend && uv sync --quiet && uv run python -m evals.run_extraction $(ARGS)

eval-retrieval: ## Retrieval eval on gold filters (needs `make up`: seeded Postgres)
	cd backend && uv sync --quiet && uv run python -m evals.run_retrieval $(ARGS)

eval-sweep: ## Retrieval eval at several similarity thresholds, side by side
	cd backend && uv sync --quiet && uv run python -m evals.run_retrieval --thresholds 0.4 0.45 0.5 0.55 0.6

eval-compare: ## Diff a run against a baseline, exits 1 on regressions (BASE=... NEW=...)
	cd backend && uv run python -m evals.compare $(BASE) $(NEW)

clean: ## Stop the stack and delete volumes (drops the seeded DB)
	docker compose down -v

shell-backend: ## Open a shell in the backend container
	docker compose exec backend bash

shell-frontend: ## Open a shell in the frontend container
	docker compose exec frontend sh
