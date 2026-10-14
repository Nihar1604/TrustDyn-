# CI/CD Automation & Research Quality Gates

**Project:** Trust-Aware Dynamic Multi-Agent Orchestration for Secure, Efficient, and Resilient AI Agent Systems  
**Milestone:** Day 24 Continuous Integration & Automated Verification  

---

## 1. Overview of CI/CD Architecture

To ensure reproducible research outcomes and software reliability across multi-agent workflows, continuous integration quality gates are automated using **GitHub Actions**. Workflows are decoupled by domain and enforce strict formatting, linting, regression testing, and container integrity checks on pull requests and pushes to `main` and `develop`.

```
                        Git Push / Pull Request
                                  │
         ┌────────────────────────┼────────────────────────┐
         ▼                        ▼                        ▼
 ┌───────────────┐        ┌───────────────┐        ┌───────────────┐
 │ backend-ci    │        │ frontend-ci   │        │ docker-ci     │
 │ Python 3.11   │        │ Node.js 20    │        │ Dockerfile &  │
 │ Postgres 16   │        │ Vite Build    │        │ Compose Build │
 │ Black, isort  │        │ Asset Audit   │        │ Lint & Syntax │
 │ Flake8, pytest│        └───────────────┘        └───────────────┘
 │ Smoke Bench   │
 └───────────────┘
```

---

## 2. GitHub Actions Workflows

### 1. Backend CI & Quality Gate (`.github/workflows/backend-ci.yml`)
- **Triggers:** Changes to `backend/**` or workflow definition.
- **Environment:** Ubuntu Latest with ephemeral **PostgreSQL 16 Alpine** service container.
- **Quality Gates:**
  1. **Black Formatting Check:** `black app tests --check` (fails if code deviates from formatting standards).
  2. **isort Import Order:** `isort app tests --check-only` (verifies PEP 8 import grouping).
  3. **Flake8 Linter:** `flake8 app tests --max-line-length=120` (enforces strict syntax and unused import rules).
  4. **Pytest Suite:** `pytest -q` (executes all 439 unit, integration, and contract tests).
  5. **PostgreSQL 16 Connectivity Probe:** Validates database connection against the ephemeral service container using SQLAlchemy and psycopg.
  6. **Deterministic Smoke Benchmark:** Executes CLI stress test (`10 tasks, 2 concurrency, seed 42`) to verify the experiment runner and metrics collection.

### 2. Frontend CI & Production Verification (`.github/workflows/frontend-ci.yml`)
- **Triggers:** Changes to `frontend/**` or workflow definition.
- **Environment:** Ubuntu Latest with **Node.js 20**.
- **Quality Gates:**
  1. **Dependency Installation:** `npm install` using committed manifests.
  2. **Production Compilation:** `npm run build` compiles Vite assets into `dist/`.
  3. **Artifact Integrity Check:** Asserts that `dist/index.html` and bundled CSS/JS are present and non-empty.

### 3. Docker & Container Validation (`.github/workflows/docker-ci.yml`)
- **Triggers:** Changes to `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, or Nginx configs.
- **Environment:** Ubuntu Latest with Docker Engine.
- **Quality Gates:**
  1. **Compose Syntax Validation:** `docker compose config` (verifies services, networks, volumes, and healthcheck definitions).
  2. **Backend Image Build:** `docker build -t trust-orchestrator-backend:ci ./backend` (tests multi-stage builder and runner stages).
  3. **Frontend Image Build:** `docker build -t trust-orchestrator-frontend:ci ./frontend` (tests Node build stage and Nginx configuration).

---

## 3. Local Verification Commands

Developers can replicate all CI/CD quality gates locally:

```bash
# Backend Quality Checks
cd backend
python -m black app tests --check
python -m isort app tests --check-only
python -m flake8 app tests --max-line-length=120
python -m pytest -q
python -m app.cli experiment stress --tasks 10 --concurrency 2 --trials 1 --seed 42 --json

# Frontend Quality Checks
cd ../frontend
npm run build

# Docker Compose Syntax Validation (when Docker is installed)
cd ..
docker compose config
```
