# FastAPI Template Boilerplate Makefile
# Common development tasks

.PHONY: help install run celery migrate-init migrate-create migrate-run clean

# Default target
help:
	@echo "FastAPI Template Boilerplate - Available Commands:"
	@echo ""
	@echo "Development:"
	@echo "  install      Install Python dependencies"
	@echo "  run          Start FastAPI development server with Uvicorn"
	@echo "  celery       Start Celery worker background process"
	@echo "  clean        Clean Python cache files"
	@echo ""
	@echo "Database (Alembic):"
	@echo "  migrate-init   Initialize Alembic migration config"
	@echo "  migrate-create Description='migration name' Generate database migration script"
	@echo "  migrate-run    Apply database migrations to the target database"

# Development Commands
install:
	@echo "Installing dependencies using Rust-based uv..."
	uv pip install -r requirements.txt
	@echo "✅ Dependencies installed successfully"

run:
	@echo "Starting FastAPI development server..."
	uvicorn main:app --reload --host 0.0.0.0 --port 8000

celery:
	@echo "Starting Celery worker..."
	celery -A app.core.celery_app worker --loglevel=info

clean:
	@echo "Cleaning Python cache files..."
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	@echo "✅ Cleanup completed"

# Migration Commands
migrate-init:
	@echo "Initializing Alembic migrations..."
	alembic init alembic
	@echo "✅ Alembic migrations folder initialized"

migrate-create:
	@echo "Generating database migration..."
	alembic revision --autogenerate -m "$(Description)"
	@echo "✅ Database migration script created"

migrate-run:
	@echo "Applying database migrations..."
	alembic upgrade head
	@echo "✅ Database migrations applied successfully"
