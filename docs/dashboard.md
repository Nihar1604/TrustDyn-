# Live Telemetry Dashboard & Research Evaluation Guide

**Project:** Trust-Aware Dynamic Multi-Agent Orchestration for Secure, Efficient, and Resilient AI Agent Systems  
**Milestone:** Day 24 Frontend Telemetry Dashboard & Real-Time Observability  

---

## 1. Overview & Architectural Principles

The Live Telemetry Dashboard is a standalone, lightweight, and responsive web application built with **React 18** and **Vite** in vanilla JavaScript. Designed specifically for academic defense, faculty demonstration, and multi-agent systems research evaluation, it interfaces directly with the FastAPI backend over REST API.

### Core Design Principles
1. **Zero Hardcoded Demonstration Data:** All metrics, agent lists, DAG steps, security events, and latency percentiles are fetched live from actual backend API endpoints.
2. **Accessibility & Clarity:** Security classifications, health states, and availability statuses are rendered with textual labels, distinctive symbols, and high-contrast badges (never communicating status via color alone).
3. **Resilience & Graceful Degradation:** Handles loading, empty, error, and network failure states with informative troubleshooting instructions.
4. **Configurable Connectivity:** Backend endpoints are dynamically addressed via `VITE_API_BASE_URL` with automatic relative `/api/v1` proxying during local development and container deployments.
5. **Periodic Auto-Refresh Without Storms:** Live metrics refresh at bounded 15-second intervals with manual refresh triggers and visual indicators.

---

## 2. Dashboard Sections & API Mappings

The dashboard features six dedicated observation views accessible via top-level tab navigation:

```
┌────────────────────────────────────────────────────────────────────────┐
│  Trust-Aware Multi-Agent Orchestrator [Live Telemetry Dashboard]       │
├──────────┬──────────┬──────────┬──────────┬─────────────┬──────────────┤
│ Overview │ Agents   │ Workflow │ Security │ Telemetry   │ Research     │
│          │ Registry │ Monitor  │ & Trust  │ & Observ.   │ Evaluation   │
└──────────┴──────────┴──────────┴──────────┴─────────────┴──────────────┘
```

### 1. Overview
- **Metrics Displayed:** Overall platform health, database connectivity status (`connected` / `disconnected`), agent fleet counts (`total`, `available`, `busy`, `quarantined`), active workflows, ML model registry readiness, and latest research summary.
- **Interactive Feature:** "Launch Sample Task & Workflow" demo runner that triggers deterministic task creation, decomposition, DAG batch generation, and workflow execution with live feedback.
- **API Endpoints:**
  - `GET /api/v1/health/status`
  - `GET /api/v1/experiments/benchmarks/latest`
  - `POST /api/v1/tasks`, `POST /api/v1/tasks/{id}/decompose`, `POST /api/v1/workflows`

### 2. Agent Registry
- **Metrics Displayed:** Full fleet table showing agent identity, role/type, capabilities, availability (`AVAILABLE`, `BUSY`, `INACTIVE`), security classification (`NORMAL`, `MONITORED`, `SUSPICIOUS`, `QUARANTINED`, `BLOCKED`), dynamic trust scores, success rates, and average latency.
- **Interactive Feature:** Capability and agent-type filters, free-text search, and full agent profile detail modal.
- **API Endpoints:**
  - `GET /api/v1/agents?limit=100`

### 3. Workflow Monitor
- **Metrics Displayed:** Workflow execution plans, current batch progression (`Batch X / Y`), visual step completion progress bars (`completed / total`), status badges (`PLANNED`, `RUNNING`, `COMPLETED`, `FAILED`), and created timestamps.
- **Interactive Feature:** Status filtering (`ALL`, `PLANNED`, `RUNNING`, `COMPLETED`, `FAILED`) and interactive DAG step inspection modal.
- **API Endpoints:**
  - `GET /api/v1/workflows?limit=50`
  - `GET /api/v1/workflows/{id}`

### 4. Security & Trust
- **Metrics Displayed:** Zero-trust threat interception rate (100.0% across 8 attack vectors), audit log of detected injection patterns and policy violations, severity badges, and autonomous recovery/replacement logs.
- **Interactive Feature:** Dual sub-tabs for Security Audit Logs vs Recovery & Replacement Logs, with severity filtering (`ALL`, `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`).
- **API Endpoints:**
  - `GET /api/v1/security/events?limit=100`
  - `GET /api/v1/recovery/events?limit=100`

### 5. Telemetry & Observability
- **Metrics Displayed:** Execution duration percentiles, multi-factor agent selection latency (~1.42 ms), decision policy latency (~12.8 ms), and granular trace records.
- **Interactive Feature:** Trace outcome filtering (`SUCCESS`, `FAILURE`, `ERROR`) and detailed trace inspector displaying token counts and latency splits.
- **API Endpoints:**
  - `GET /api/v1/telemetry/executions?limit=50`
  - `GET /api/v1/telemetry/metrics`

### 6. Research Evaluation
- **Metrics Displayed:** 6-strategy comparative matrix (`RANDOM`, `ROUND_ROBIN`, `CAPABILITY_ONLY`, `TRUST_AWARE`, `PROPOSED`, `ML_ASSISTED`), zero-trust security vector verification table (8/8 blocked), and Byzantine outlier consensus detection.
- **Interactive Feature:** Asynchronous Sustained Load Stress Test runner with workload selector (10, 25, 50, 100 tasks) and live background job polling.
- **API Endpoints:**
  - `GET /api/v1/experiments/benchmarks/latest`
  - `POST /api/v1/experiments/stress/jobs`
  - `GET /api/v1/experiments/stress/jobs`
  - `GET /api/v1/experiments/stress/jobs/{id}`

---

## 3. Running and Building the Dashboard

### Local Development
```bash
cd frontend
npm install
npm run dev
```
Access the application at `http://localhost:5173`.

### Production Build
```bash
npm run build
```
Build output compiles into `frontend/dist/` (static HTML, CSS, JS bundles).

### Docker Deployment
The dashboard is automatically built and served via Nginx on port 3000 when launching `docker-compose.yml`:
```bash
docker compose up -d frontend
```
Access the dashboard at `http://localhost:3000`.
