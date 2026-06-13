.PHONY: help install sync run celery migrate test lint typecheck coverage clean

help:
	@echo "FastAPI Core Services"
	@echo "  install    Create venv and install dependencies with uv"
	@echo "  sync       Sync dependencies from pyproject.toml"
	@echo "  run        Start development server"
	@echo "  celery     Start Celery worker"
	@echo "  migrate    Apply Alembic migrations"
	@echo "  revision   Create Alembic migration (MSG=description)"
	@echo "  test       Run pytest"
	@echo "  lint       Run ruff"
	@echo "  typecheck  Run mypy"
	@echo "  coverage   Run pytest with coverage report"

install:
	uv sync --all-extras

sync:
	uv sync --all-extras

run:
	uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000

celery:
	uv run celery -A app.core.celery_app worker --loglevel=info

migrate:
	uv run alembic upgrade head

revision:
	uv run alembic revision --autogenerate -m "$(MSG)"

test:
	uv run pytest -q

lint:
	uv run ruff check .

typecheck:
	uv run mypy app main.py

coverage:
	uv run pytest --cov=app --cov=main --cov-report=term-missing -q

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -f test.db sql_app.db
