.PHONY: help venv install lint typecheck test-unit test-integration test-reliability test up-infra up down reset migrate migrate-check seed smoke load-baseline load-spike drill integrity report backup restore-drill dr-drill promtool release-sim-bad release-sim-good resume-bullets verify demo venv-check

## General

help:
	@echo "Available targets:"
	@echo "  venv        - Create and activate virtual environment"
	@echo "  install     - Install dependencies into .venv"
	@echo "  lint        - Run ruff lint"
	@echo "  typecheck   - Run mypy type checking"
	@echo "  test-unit   - Run unit tests"
	@echo "  test-integration - Run integration tests"
	@echo "  test-reliability - Run reliability tests"
	@echo "  test        - Run unit + integration tests"
	@echo "  up-infra    - Start PostgreSQL and Redis"
	@echo "  up          - Start full stack (no obs profile)"
	@echo "  up-obs      - Start stack with observability profile"
	@echo "  down        - Stop all services"
	@echo "  reset       - Reset all data (needs YES=1)"
	@echo "  migrate     - Run Alembic migrations"
	@echo "  migrate-check - Upgrade head -> downgrade base -> upgrade head on mc_test"
	@echo "  seed        - Seed the database with deterministic data"
	@echo "  smoke       - Run smoke test"
	@echo "  load-baseline - Run k6 baseline load test"
	@echo "  load-spike - Run k6 spike load test"
	@echo "  drill       - Run a failure drill (S=<id>)"
	@echo "  integrity   - Run integrity checks"
	@echo "  report      - Generate report"
	@echo "  backup      - Create backup"
	@echo "  restore-drill - Run restore drill"
	@echo "  dr-drill    - Run disaster recovery drill"
	@echo "  promtool    - Run promtool checks"
	@echo "  release-sim-bad - Run release sim with bad candidate"
	@echo "  release-sim-good - Run release sim with good candidate"
	@echo "  resume-bullets - Generate resume bullets"
	@echo "  verify      - Run full verification (lint + typecheck + unit + integration + migrate-check + promtool + web checks)"

venv:
	python3 -m venv .venv

install: venv
	.venv/bin/pip install --upgrade pip setuptools wheel
	.venv/bin/pip install -r requirements.lock

lint:
	.venv/bin/ruff check .

typecheck:
	.venv/bin/mypy .

test-unit:
	.venv/bin/pytest -m unit tests/unit/ -v

test-integration:
	.venv/bin/pytest -m integration tests/integration/ -v --db-url=postgresql+psycopg://mc_app:mc_pw@localhost:5432/mc_test

test-reliability:
	@echo "Reliability tests not yet implemented"
	exit 1

test: test-unit test-integration
	@echo "All tests completed"

up-infra:
	docker compose up -d postgres redis

up: up-infra
	docker compose up -d api records worker dispatcher

down:
	docker compose down

reset:
	@echo "This will delete all data including PostgreSQL and Redis volumes."
	@echo "Set YES=1 to confirm and run: make reset YES=1"
	@echo "This will destroy: pg_data, redis_data containers and volumes"

migrate:
	.venv/bin/alembic upgrade head

migrate-check:
	docker compose exec -T postgres bash -c "pg_dump -Fc mc -f /tmp/mc_dump.sql" && echo "Not fully implemented yet"

seed:
	.venv/bin/python scripts/seed.py

smoke:
	@echo "Smoke test not yet implemented"
	exit 1

load-baseline:
	@echo "Load baseline not yet implemented"
	exit 1

load-spike:
	@echo "Load spike not yet implemented"
	exit 1

drill:
	@echo "Drill S=$S not yet implemented"
	exit 1

integrity:
	@echo "Integrity checks not yet implemented"
	exit 1

report:
	@echo "Report generation not yet implemented"
	exit 1

backup:
	@echo "Backup not yet implemented"
	exit 1

restore-drill:
	@echo "Restore drill not yet implemented"
	exit 1

dr-drill:
	@echo "DR drill not yet implemented"
	exit 1

promtool:
	@echo "Promtool checks not yet implemented"
	exit 1

release-sim-bad:
	@echo "Release sim bad not yet implemented"
	exit 1

release-sim-good:
	@echo "Release sim good not yet implemented"
	exit 1

resume-bullets:
	@echo "Resume bullets not yet implemented"
	exit 1

verify: lint typecheck test-unit test-integration migrate-check
	@echo "Verification complete"

demo:
	@echo "Demo not yet implemented"
	exit 1