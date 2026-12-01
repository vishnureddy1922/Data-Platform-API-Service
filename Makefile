.PHONY: help env setup up down logs test cov lint fmt migrate seed helm-lint

help:       ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

env:        ## Create .env from the example
	@test -f .env || cp .env.example .env

setup:      ## Install dev dependencies
	pip install -r requirements-dev.txt

up: env     ## Start API, Postgres, Redis, Prometheus and Grafana
	docker compose up -d --build

down:       ## Stop the stack
	docker compose down

logs:       ## Tail API logs
	docker compose logs -f api

test:       ## Run tests
	pytest

cov:        ## Run tests with coverage
	pytest --cov --cov-report=term-missing

lint:       ## Lint and check formatting
	ruff check . && ruff format --check .

fmt:        ## Auto-format
	ruff check --fix . && ruff format .

migrate:    ## Apply migrations against DATABASE_URL
	alembic upgrade head

seed:       ## Seed demo users and data
	python -m scripts.seed

helm-lint:  ## Lint the Helm chart
	helm lint deploy/helm/data-platform-api
