#!/usr/bin/env bash
set -e

echo "[Entrypoint] Initializing Trust-Aware Multi-Agent Orchestrator backend..."

# Wait for database readiness if DATABASE_URL is configured
if [ -n "$DATABASE_URL" ] && [[ "$DATABASE_URL" =~ ^postgresql ]]; then
    echo "[Entrypoint] Waiting for PostgreSQL database to be reachable..."
    python -c "
import os, sys, time, psycopg
url = os.environ.get('DATABASE_URL')
max_retries = int(os.environ.get('DB_WAIT_RETRIES', '30'))
retry_interval = float(os.environ.get('DB_WAIT_INTERVAL', '1.0'))
for attempt in range(1, max_retries + 1):
    try:
        conn = psycopg.connect(url, connect_timeout=3)
        conn.close()
        print(f'[Entrypoint] Database connection verified on attempt {attempt}.')
        sys.exit(0)
    except Exception as exc:
        print(f'[Entrypoint] Attempt {attempt}/{max_retries}: Database not ready ({exc}). Retrying in {retry_interval}s...')
        time.sleep(retry_interval)
print('[Entrypoint] ERROR: Database failed to become ready within timeout period.', file=sys.stderr)
sys.exit(1)
"
fi

# Run database migrations to ensure schema is at head
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "[Entrypoint] Running database migrations (alembic upgrade head)..."
    python -m alembic upgrade head
    echo "[Entrypoint] Migrations successfully applied."
fi

# Idempotently seed benchmark agents if enabled
if [ "${AUTO_SEED:-false}" = "true" ]; then
    echo "[Entrypoint] Seeding default benchmark agents..."
    python scripts/seed_agents.py
fi

echo "[Entrypoint] Starting application process: $@"
exec "$@"
