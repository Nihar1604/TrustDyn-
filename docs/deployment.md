# Deployment & Containerization Guide

**Project:** Trust-Aware Dynamic Multi-Agent Orchestration for Secure, Efficient, and Resilient AI Agent Systems  
**Milestone:** Day 24 Production Hardening, Live Telemetry Dashboard & Containerization  

---

## 1. System Deployment Architecture

The Trust-Aware Multi-Agent Orchestration platform is architected for reproducible containerized deployment, high-throughput telemetry observability, and faculty demonstration. The deployment topology consists of three decoupled components operating within an isolated virtual network (`trust-net`):

```
                                      Browser / Client
                                             │
                                  ┌──────────┴──────────┐
                                  │ HTTP Port 3000      │
                                  ▼                     ▼
                       ┌───────────────────────────────────────┐
                       │   React + Vite Dashboard (Nginx)     │
                       │   Static SPA Assets & API Proxy       │
                       └──────────────────┬────────────────────┘
                                          │ Reverse Proxy (/api/v1/)
                                          ▼
                       ┌───────────────────────────────────────┐
                       │   FastAPI Orchestrator Backend        │
                       │   Uvicorn (0.0.0.0:8000)              │
                       │   Non-root user (appuser, UID 10001)   │
                       └──────────────────┬────────────────────┘
                                          │ Connection Pool (SQLAlchemy + psycopg)
                                          ▼
                       ┌───────────────────────────────────────┐
                       │   PostgreSQL 16 Database Server       │
                       │   Persistent Data (postgres_data)     │
                       └───────────────────────────────────────┘
```

### Decoupled Service Roles

| Component | Technology | Internal Port | Host Port | Role |
| :--- | :--- | :--- | :--- | :--- |
| **Database** | PostgreSQL 16 Alpine | 5432 | 127.0.0.1:5432 (optional) | Persistent relational store for agents, tasks, workflows, traces, and metrics. |
| **Backend** | Python 3.11-slim + FastAPI | 8000 | 8000 | Async REST API, DAG execution planner, trust engine, zero-trust security monitor. |
| **Frontend** | React 18 + Vite + Nginx | 80 | 3000 | Real-time observability dashboard across 6 live research evaluation views. |

> [!NOTE]
> **Redis Dependency Audit:** The codebase was audited in Day 24. No core orchestration, trust calculation, or telemetry component requires Redis. In accordance with architectural principles, Redis is omitted from the default deployment stack to eliminate unnecessary operational overhead. In future distributed enterprise deployments, Redis may optionally be attached for cross-cluster Pub/Sub.

---

## 2. Environment Configuration

All application configurations are driven through environment variables. A safe template is provided in `.env.example`.

### Safe `.env.example` Reference

```bash
# Core Application Settings
APP_NAME=Trust-Aware Multi-Agent Orchestrator
APP_ENV=development
DEBUG=true

# API Routing
API_V1_PREFIX=/api/v1

# Server Bind Configuration
HOST=0.0.0.0
PORT=8000
LOG_LEVEL=INFO

# Database Connection (PostgreSQL 16)
DATABASE_URL=postgresql+psycopg://postgres:postgres@postgres:5432/trust_orchestrator

# PostgreSQL Credentials for Docker Compose
POSTGRES_DB=trust_orchestrator
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_PORT=5432

# CORS Allowed Origins
CORS_ORIGINS=["http://localhost:3000","http://127.0.0.1:3000","http://localhost:5173","http://127.0.0.1:5173"]

# Provider Configuration (Mock by default for zero API key requirements)
REAL_AGENT_ENABLED=false
LLM_PROVIDER=mock
LLM_MODEL=mock-model
```

---

## 3. Containerized Deployment with Docker Compose

### Prerequisites
- Docker Engine $\ge 24.0$ or Docker Desktop
- Docker Compose v2 (`docker compose`)

### Deployment Commands

#### 1. Validate Configuration Statically
```bash
docker compose config
```

#### 2. Build Container Images
```bash
docker compose build
```

#### 3. Start Services in Background
```bash
docker compose up -d
```

#### 4. Monitor Container States and Health
```bash
docker compose ps
```
Expected output:
```
NAME                           IMAGE                         STATUS                   PORTS
trust-orchestrator-postgres    postgres:16-alpine            Up (healthy)             127.0.0.1:5432->5432/tcp
trust-orchestrator-backend     trust-orchestrator-backend    Up (healthy)             0.0.0.0:8000->8000/tcp
trust-orchestrator-frontend    trust-orchestrator-frontend   Up (healthy)             0.0.0.0:3000->80/tcp
```

#### 5. Stream Backend Logs
```bash
docker compose logs -f backend
```

#### 6. Stop Services Safely (Preserving Persistent Database Data)
```bash
docker compose down
```
*Note: This command stops containers and detaches internal networks while safely preserving the `postgres_data` volume.*

#### 7. Intentionally Remove Disposable Test Data (Developers Only)
```bash
docker compose down -v
```

---

## 4. Database Migrations and Bootstrapping

Database migrations are managed using Alembic.

### Running Migrations in Docker
```bash
docker compose exec backend alembic upgrade head
```

### Seeding Baseline Agent Fleet
```bash
docker compose exec backend python -m app.cli agent seed
```

---

## 5. Security & Production Hardening

1. **Non-Root Execution:** The backend container runs under unprivileged system user `appuser` (UID 10001, GID 10001).
2. **Minimal Surface:** Multi-stage builds compile dependencies in a builder stage and copy only pre-compiled wheels into the minimal runtime image.
3. **Secret Hygiene:** `.dockerignore` prevents `.env`, test SQLite databases, `.venv`, Git metadata, and bytecode from being included in container layers.
4. **Health & Readiness Probes:**
   - **Liveness:** `GET /api/v1/health/liveness` returns 200 OK as long as the process event loop is active.
   - **Readiness:** `GET /api/v1/health/readiness` returns 200 OK only when live database connectivity is established, or 503 Service Unavailable when the database is unreachable.
5. **Private Database Networking:** PostgreSQL is attached only to the internal bridge network `trust-net` and is not exposed to public external interfaces by default.

---

## 6. Local Development Setup (Without Containers)

To run the application locally without Docker:

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Start FastAPI server on port 8000
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
# Dashboard opens on http://localhost:5173
```
