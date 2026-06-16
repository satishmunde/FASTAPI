#!/bin/bash
# run.sh - DineFlow Dev Server Runner

# Ensure scripts fail on errors
set -e

echo "Starting DineFlow servers..."

echo "Starting Infrastructure (NATS & Valkey)..."
if ! docker ps | grep -q "nats-server"; then
    echo "Starting NATS JetStream..."
    docker run -d --name nats-server -p 4222:4222 -p 8222:8222 nats:latest -js || docker start nats-server
fi

if ! docker ps | grep -q "valkey-server"; then
    echo "Starting Valkey..."
    docker run -d --name valkey-server -p 6379:6379 valkey/valkey:latest || docker start valkey-server
fi

# Sync dependencies using Makefile
echo "Syncing dependencies..."
make sync

# Run migrations
echo "Running migrations..."
make migrate

echo "Starting FastAPI Server..."
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000 --loop uvloop --http httptools &
PID_APP=$!

echo "Starting Celery Worker..."
uv run celery -A app.core.celery_app worker --loglevel=info &
PID_CELERY=$!

echo "Starting Celery Beat..."
uv run celery -A app.core.celery_app beat --loglevel=info &
PID_BEAT=$!

# Trap SIGINT and SIGTERM to clean up background processes
cleanup() {
    echo ""
    echo "Shutting down DineFlow servers..."
    kill $PID_APP $PID_CELERY $PID_BEAT 2>/dev/null || true
    echo "Done."
    exit 0
}

trap cleanup SIGINT SIGTERM

echo "All servers running. Press Ctrl+C to stop."
wait
