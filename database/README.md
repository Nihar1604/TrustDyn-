# Database Guide & PostgreSQL Configuration

This document outlines the setup, configuration, migration management, and verification procedures for the PostgreSQL database powering the **Trust-Aware Dynamic Multi-Agent Orchestration Platform**.

---

## 1. Prerequisites

You will need a running instance of **PostgreSQL (v14+)**. You can run PostgreSQL locally or via Docker.

- **Default Database Name**: `trust_orchestrator`
- **Default Username**: `postgres`
- **Default Password**: `postgres`
- **Default Port**: `5432`

---

## 2. Starting PostgreSQL

### Option A: Using Docker Compose (Recommended)

A `docker-compose.yml` is provided at the repository root with persistent volume storage.

To start the database:
```bash
docker compose up -d postgres
```

To stop the database:
```bash
docker compose down
```

To view logs:
```bash
docker compose logs -f postgres
```

### Option B: Local PostgreSQL Installation

If using a native PostgreSQL service installed on Windows/Linux/macOS:

1. Ensure the PostgreSQL service is running:
   - **Windows**: Check `Services.msc` -> `postgresql-x64-XX` is `Running`.
   - **Linux**: `sudo systemctl status postgresql`
   - **macOS**: `brew services status postgresql`

2. Connect via `psql` and create the development database:
   ```sql
   CREATE DATABASE trust_orchestrator;
   ```

---

## 3. Environment Configuration

Configure the database connection in `backend/.env` (copy from `backend/.env.example`):

```env
# Modern psycopg 3 driver (recommended for Python 3.10+)
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/trust_orchestrator

# Or psycopg2 driver (if using legacy psycopg2-binary)
# DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/trust_orchestrator
```

> **Note**: The application automatically normalizes connection strings to match installed PostgreSQL drivers.

---

## 4. Running Database Migrations with Alembic

We use **Alembic** for all schema versioning and migrations. Never manually execute DDL in production.

From the `backend/` directory:

### Apply All Pending Migrations (Upgrade to Head)
```bash
# Windows
.venv\Scripts\alembic upgrade head

# Linux/macOS
alembic upgrade head
```

### Generate a New Migration after modifying models
```bash
alembic revision --autogenerate -m "describe schema change"
```

### Rollback the Latest Migration
```bash
alembic downgrade -1
```

---

## 5. Verifying Database Connectivity

### Via FastAPI Health Probe
Once the backend is running, verify database health:
```bash
curl http://127.0.0.1:8000/api/v1/health/db
```
**Expected Response:**
```json
{
  "status": "healthy",
  "database": "connected"
}
```

### Via Python Interactive Session
```bash
python -c "from app.core.database import SessionLocal, check_database_connection; db = SessionLocal(); print('Connected:', check_database_connection(db)); db.close()"
```

---

## 6. Initial Schema Overview (Day 1)

### `agents` Table
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `VARCHAR(36)` | PRIMARY KEY | Unique agent UUID |
| `name` | `VARCHAR(255)` | NOT NULL, INDEX | Agent human-readable identifier |
| `description` | `TEXT` | NULLABLE | Detailed description of agent responsibilities |
| `agent_type` | `VARCHAR(100)` | NOT NULL, INDEX | Specialization category (research, coding, security, data, verifier) |
| `status` | `VARCHAR(50)` | NOT NULL, INDEX, DEFAULT 'ACTIVE' | Lifecycle state (`ACTIVE`, `INACTIVE`, `WARNING`, `FAILED`, `SUSPENDED`) |
| `capabilities`| `JSON` | NOT NULL, DEFAULT '[]' | List or dictionary of supported tools and tasks |
| `trust_score` | `FLOAT` | NOT NULL, DEFAULT 0.5, CHECK `0.0 <= trust_score <= 1.0` | Dynamically adjusted trust rating |
| `created_at` | `TIMESTAMPTZ`| NOT NULL, DEFAULT `NOW()` | Registration timestamp |
| `updated_at` | `TIMESTAMPTZ`| NOT NULL, DEFAULT `NOW()` | Last update timestamp |
