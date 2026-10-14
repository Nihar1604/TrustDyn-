# Trust-Aware Dynamic Multi-Agent Orchestration

> **Research Platform**: Trust-Aware Dynamic Multi-Agent Orchestration for Secure, Efficient, and Resilient AI Agent Systems

---

## 1. Project Overview

Modern AI systems require decomposing complex user objectives into specialized subtasks and orchestrating them across multiple distributed AI agents. However, static agent assignments are vulnerable to performance degradation, security breaches, hallucinated outputs, and execution failures.

This platform implements an intelligent, research-driven orchestration framework where tasks are dynamically analyzed, decomposed into dependency graphs, scheduled into concurrent execution batches, and assigned to specialized agents based on:
- **Agent Specialization & Capabilities**
- **Dynamic Trust Scores & Sample Confidence**
- **Runtime Availability & Latency SLAs**
- **Computational Cost & Resource Efficiency**
- **Security & Risk Status** (clearance levels, prompt safety)

The orchestrator continuously monitors agent outputs, detects failures or policy violations, dynamically substitutes compromised agents, updates trust ratings, and provides interactive telemetry via a web dashboard.

---

## 2. Current Development Stage

**Status**: `DAY 25 — Real-LLM Provider Evaluation, Live Telemetry Streaming & Research Reproducibility` (25-Day Sprint)

### Implemented Capabilities (Days 1–25):
- **Real-LLM Provider Evaluation, Live Telemetry Streaming & Research Reproducibility (Day 25)**: Configurable, opt-in evaluation framework for Mock, Groq, OpenAI, Ollama, and Anthropic providers with cost estimation modeling (`estimate_provider_cost`), timeout/retry bounds, budget ceilings (`max_cost_budget_usd`), and graceful unconfigured skipping; Live Telemetry Streaming via `GET /api/v1/telemetry/stream` with `TelemetryStreamEvent` W3C SSE standard schema and in-memory, thread-safe, bounded `TelemetryEventBus` (150-event ring buffer, drop-oldest backpressure, 15s keep-alive heartbeats); frontend live SSE pill and activity tables; programmatic LaTeX table generator (`research/generate_tables.py`) producing 4 academic tables; full IEEE-style LaTeX manuscript draft (`research/paper/main.tex`) with BibTeX citations (`references.bib`); 4 research guides (`docs/research_reproducibility.md`, `docs/provider_evaluation.md`, `docs/telemetry_streaming.md`, `docs/faculty_demo.md`); automated test suite expanded to **456/456 passing tests (100%)**.
- **Deployment Readiness, Live Telemetry Dashboard & CI/CD Automation (Day 24)**: Complete deployment hardening, reproducible containerization, live observation interface, and CI/CD quality gates. Features a multi-stage backend `Dockerfile` (Python 3.11-slim, unprivileged non-root user `appuser`, liveness healthcheck), `frontend/Dockerfile` (Node 20 build stage, Nginx alpine runner, `/api/` reverse proxy), hardened `docker-compose.yml` (PostgreSQL 16, backend, frontend, isolated `trust-net` bridge network, persistent volume `postgres_data`), React 18 + Vite live telemetry dashboard across 6 research views (Overview, Agent Registry, Workflow Monitor, Security & Trust, Telemetry & Observability, Research Evaluation) with 15s auto-refresh and interactive demonstration runner, dedicated Kubernetes/Docker probes (`GET /api/v1/health/liveness`, `GET /api/v1/health/readiness`, `GET /api/v1/health/status`), asynchronous background sustained load stress testing (`POST /api/v1/experiments/stress/jobs`), GitHub Actions CI/CD workflows (`backend-ci.yml`, `frontend-ci.yml`, `docker-ci.yml`), and comprehensive guides (`docs/deployment.md`, `docs/dashboard.md`, `docs/ci-cd.md`). Automated test suite expanded to **439/439 passing tests (100%)**.
- **Final System Integration, Production Hardening & Research Validation (Day 23)**: Complete 15-stage request execution lifecycle integration audit across 14 failure and edge-case scenarios (single-domain, DAG workflow, clearance check, capability filter, quarantined exclusion, timeout recovery, failure replacement, dependency failure, Byzantine consensus, prompt injection, ML sovereign non-override, trace audit, DB transaction rollback, bounded retry exhaustion). Sustained load stress testing (`StressTestRunner`) across 5 workload tiers (10, 25, 50, 100, 250 tasks) with configurable concurrency, `tracemalloc` peak heap profiling, and latency percentiles. New CLI command `python -m app.cli experiment stress --tasks 100 --concurrency 10 --trials 3 --seed 42`. Zero secret leakage masking (`mask_api_key`), statistical integrity guardrails (Wilson score intervals, Fisher exact tests, zero-variance Cohen's d), and 4 comprehensive research documents (`docs/integration-validation.md`, `docs/production-hardening.md`, `docs/stress-testing.md`, `docs/final-research-synthesis.md`). Automated test suite expanded to **418/418 passing tests (100%)**.
- **Comparative Experimental Evaluation & Research Validation Engine (Day 22)**: Rigorous empirical evaluation framework with 6 dispatch strategies (`RANDOM`, `ROUND_ROBIN`, `CAPABILITY_ONLY`, `TRUST_AWARE`, `PROPOSED`, `ML_ASSISTED`), 18 scenarios, 20 primary metrics, statistical testing (two-proportion pooled Z-test, Fisher exact test, Cohen's d effect size, non-parametric bootstrap intervals), formal evaluation of hypotheses H1–H8, automated markdown and JSON research report generation, and CLI subcommands (`experiment compare/security/recovery/consensus/scalability/report`).
- **ML-Ready Predictive Intelligence & Baseline Learning Engine (Day 21)**: First machine learning layer operating strictly as an advisory predictive intelligence engine without overriding authoritative deterministic trust, risk, security, or capability constraints. Features a 21-dimension pre-execution feature vector (`AgentFeatureVector`) with strict zero-leakage guarantees (no post-execution targets in features), three lightweight baseline algorithms (`LogisticRegression` failure predictor, `IsolationForest` anomaly detector, `RandomForestRegressor` performance quality estimator), versioned model registry (`models/manifest.json`), safe prediction service with in-memory caching and fail-safe fallbacks, non-causal explainability narratives, `ML_ASSISTED` experimental orchestration strategy, database batch pre-fetching optimization reducing decision engine latency by 88.7% (153.39ms to 17.28ms), isolated warm-up performance profiler (`PerformanceProfiler`), and 6 new CLI subcommands (`python -m app.cli ml status/dataset/train/evaluate/predict/models`).
- **Real-Agent Integration & Evaluation Readiness (Day 20)**: Provider-independent real agent interface (`backend/app/agents/providers/`), universal adapter (`RealAgentAdapter`) inheriting from `BaseAgent`, normalized structured responses (`AgentExecutionResponse`, `TokenUsage`), zero-secret-leakage environment configuration with API key masking, full pass-through of real agents via the 10-stage zero-trust orchestration pipeline (Dirichlet trust, multi-factor risk, security monitor, decision enforcer, telemetry, recovery), 10 controlled deterministic evaluation benchmarks (`EvaluationScenarioRunner`), computational overhead analyzer (`OverheadAnalyzer`) measuring direct baseline vs proposed orchestration trade-offs, extended experiment metrics aggregation (recovery attempts, replacement count, decision outcomes, security violations), and comprehensive CLI extensions (`providers list/status/test`, `experiment overhead/scenarios/export`, `execute real-agent`).
- **CLI v1.2 Production Readiness, Demonstration & Operational Completion (Day 19)**: Enterprise-ready, fully scriptable CLI runtime (`backend/app/cli/`) supporting universal machine-readable `--json` output across all subsystems with strict ANSI suppression and structured error envelopes, safe automated platform bootstrap (`python -m app.cli system setup` with Python version validation, database ping, migration check, and idempotent 5-agent fleet seeding), dedicated non-interactive research demonstrations (`python -m app.cli demo list` and `python -m app.cli demo run <1..6>`), file exports (`--output`) for execution traces and benchmark comparison reports, flexible entity resolution by human-readable name or UUID prefix, and a comprehensive test suite (`tests/test_cli_v1_readiness.py`) raising verified tests to 322/322 passing (100%).
- **CLI-First System Hardening & True End-to-End Execution (Day 18)**: Hardened, production-grade terminal interface (`backend/app/cli/`) transitioning the CLI into a fully verified, non-interactive scriptable runtime. Features dynamic diagnostic health probes across all 11 core research engines and active database configurations, scriptable zero-prompt end-to-end execution (`python -m app.cli execute run --description "..." --priority HIGH`) taking natural language inputs through DAG decomposition, workflow batch creation, sandboxed agent dispatch, closed-loop telemetry updates, and trace persistence, dynamic candidate list extraction from runtime snapshots, live consensus evaluation display, and 6 upgraded scientific demonstration scenarios with dedicated integration tests (`tests/test_cli_end_to_end.py`).
- **Version 1 Complete CLI Interface & Interactive Runtime (Day 17)**: Full-featured terminal interface connecting directly to all 16 platform subsystems and 11 research engines. Features 15 scriptable subcommands, 12-item master interactive menu (`python -m app.cli interactive`), 10-stage progressive pipeline visualizer, ASCII topological DAG viewer, closed-loop summary cards, resilient SQLite fallback (`trust_orchestrator.db`), defensive exception handling, and test isolation via session factory inversion (`set_cli_session_factory`).
- **Multi-Agent Consensus, Cross-Verification & Byzantine Fault Tolerance Engine (Day 16)**: Trust-weighted agreement protocol ($w_i = \frac{T_i + \epsilon}{\sum (T_j + \epsilon)}$), $N \times N$ pairwise agreement matrix combining discrete verdict and semantic payload similarity, Byzantine dissenter detection ($\text{Dev}_i = 1.0 - \text{PeerAgreement}_i \ge \tau_{\text{byzantine}}$), 4 consensus protocols (`MAJORITY_VOTE`, `TRUST_WEIGHTED`, `UNANIMOUS`, `BYZANTINE_FAULT_TOLERANT`), closed-loop trust adjustments ($\Delta T$), verified output artifact synthesis, and **autonomous end-to-end topological DAG workflow execution** (`RuntimeOrchestrator.execute_workflow`) via REST APIs under `/api/v1/consensus`.
- **Experimental Evaluation, Benchmarking & Research Validation Engine (Day 15)**: Scientific benchmarking testbed evaluating the proposed trust-aware architecture against 4 baseline selection strategies (`RANDOM`, `ROUND_ROBIN`, `CAPABILITY_ONLY`, `TRUST_AWARE`, `PROPOSED`). Features mathematical 95% Wilson score confidence intervals, linear interpolation latency percentiles (P50/P95/P99), composite resilience/security scores, controlled experiment-only fault/threat injection, formal empirical testing of hypotheses H1–H7, Markdown/JSON research reports, and REST APIs under `/api/v1/experiments`.
- **Unified Observability & Explainability Engine (Day 14)**: End-to-end auditability linking orchestration lifecycles to unified `ExecutionTrace` and `ExecutionTraceEvent` records across 27 distinct lifecycle events. `ExplainabilityEngine` synthesizes human-readable selection and rejection narratives, quantitative factor breakdowns, state-transition timelines, and answers all 16 faculty/research questions via REST APIs under `/api/v1/observability`.
- **Decision Enforcement & Closed-Loop Runtime Control (Day 13)**: Centralized `DecisionEnforcer` mapping decision states to typed runtime actions (`EXECUTE`, `EXECUTE_WITH_WARNING`, `DEFER`, `REJECT`, `REPLACE`), runtime orchestrator closed-loop feedback ingestion (`DecisionService.record_feedback`), decision accuracy metrics, telemetry foreign key linking, and REST APIs under `/api/v1/decision`.
- **Unified Intelligent Decision & Policy Engine (Day 12)**: `AgentDecisionRecord` ORM model, multi-signal utility synthesis (Trust + Risk + Adaptive Intelligence + SLA), deterministic decision outcomes (`APPROVE`, `APPROVE_WITH_WARNING`, `DEFER`, `REJECT`, `REQUIRE_REPLACEMENT`), structured reason codes, ranked alternatives, and REST APIs under `/api/v1/decision`.
- **Adaptive Learning & Historical Intelligence (Day 11)**: `AgentPerformanceProfile` ORM model, category/capability breakdowns, time-weighted recency decay ($\tau = 24.0\text{h}$), statistical confidence scaling ($k=10$), degradation trajectory diagnosis, and recommendation APIs under `/api/v1/adaptive`.
- **Observability & Execution Telemetry (Day 10)**: `ExecutionTelemetry` ORM model, historical state snapshots, SQL aggregated system metrics, agent performance metrics, time-window queries, and REST APIs under `/api/v1/telemetry`.
- **Recovery Manager & Resilient Replacement (Day 9)**: 10-category failure taxonomy, deterministic recovery strategies (`RETRY_SAME_AGENT`, `REPLACE_AGENT`, `FAIL_WORKFLOW`), persistent `RecoveryEvent` audit records, zero-trust security isolation.
- **Risk Engine & Runtime Security Monitor (Day 8)**: Multi-factor dynamic risk formulation, prompt injection scanning, unauthorized tool blocking, clearance gateways, and `SecurityEvent` audit logging.
- **Runtime Orchestrator & Execution Attempts (Day 7)**: Dynamic selection execution loop, attempt telemetry logging (`WorkflowStepAttempt`), real-time trust updates, dynamic replacement retry.
- **Dynamic Agent Selection Engine (Day 6)**: Multi-factor utility formulation ($U(A) = \sum w_i C_i$), dynamic selection policies, eligibility filtering, and deterministic tie-breaking.
- **Mathematical Trust Engine (Day 5)**: Bayesian Laplace success score, dynamic time-decay ($\delta_{\text{time}} = \lambda \cdot (1 - e^{-\Delta t / \tau})$), sample confidence scaling, row-locking concurrency control, and audit trail.
- **Workflow Planner (Day 4)**: Topological DAG batching, state machines, context/artifact propagation, and transitive cascade failure blocking.
- **Task Analyzer & Decomposer (Day 3)**: Natural language intent parsing, capability heuristics, and Kahn's DAG cycle detection.
- **Agent Registry & BaseAgent Fleet (Day 2)**: Centralized registry, availability tracking, heartbeat monitor, and mock agents.
- **Backend Foundation (Day 1)**: FastAPI, PostgreSQL, SQLAlchemy 2.x, Alembic, versioned routing, and unified error envelopes.
- **Automated Test Suite**: **456 unit, integration, contract, CLI, and real-LLM evaluation tests with 100% pass rate**.

---

## 3. Technology Stack

- **Language & Runtime**: Python 3.10+
- **API Framework**: FastAPI, Starlette, Uvicorn
- **Data Validation & Settings**: Pydantic v2, Pydantic Settings
- **Machine Learning & Predictive Intelligence**: Scikit-Learn, Joblib, NumPy, SciPy
- **ORM & Database**: SQLAlchemy 2.x, PostgreSQL, Psycopg (v3) / Psycopg2, SQLite fallback
- **Schema Migrations**: Alembic
- **Testing & Code Quality**: Pytest, Pytest-Asyncio, HTTPX, Black, isort, Flake8
- **Containerization**: Docker, Docker Compose

---

## 4. Repository Structure

```text
trust-aware-orchestrator/
│
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI application entry point & lifespans
│   │   ├── core/                    # Core configuration, database, logging, exceptions
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── logging.py
│   │   │   └── exceptions.py
│   │   ├── api/                     # Versioned API routes
│   │   │   ├── router.py
│   │   │   └── v1/
│   │   │       ├── health.py        # /health and /health/db endpoints
│   │   │       ├── agents.py        # /agents Registry and lifecycle endpoints
│   │   │       ├── tasks.py         # /tasks Analysis and decomposition endpoints
│   │   │       ├── workflows.py     # /workflows Execution planning and step state endpoints
│   │   │       ├── trust.py         # /trust Trust profiles, observations, and audit events
│   │   │       └── selection.py     # /selection Dynamic agent selection, ranking, and explainability
│   │   ├── models/                  # SQLAlchemy ORM models
│   │   │   ├── base.py
│   │   │   ├── agent.py             # Agent registry model & enums
│   │   │   ├── task.py              # Task and SubTask ORM models
│   │   │   ├── workflow.py          # Workflow and WorkflowStep ORM models
│   │   │   ├── trust.py             # AgentTrustProfile and AgentTrustEvent ORM models
│   │   │   └── selection.py         # AgentSelectionEvent audit log model
│   │   ├── schemas/                 # Pydantic validation schemas
│   │   │   ├── agent.py
│   │   │   ├── task.py
│   │   │   ├── workflow.py          # Workflow execution plan and step schemas
│   │   │   ├── trust.py             # Trust profile, observation, and event schemas
│   │   │   └── selection.py         # Agent selection requests, evaluations, and ranking schemas
│   │   ├── services/                # Business logic layer
│   │   │   ├── agent_service.py     # Agent Registry CRUD, lifecycle, discovery
│   │   │   ├── task_service.py      # Task analysis, decomposition, persistence
│   │   │   ├── workflow_service.py  # Workflow planning, step transitions, propagation
│   │   │   ├── trust_service.py     # Trust profile updates, audit logging, recalculation
│   │   │   └── agent_selection_service.py # Dynamic agent selection and assignment service
│   │   ├── orchestration/           # Task analysis, planning, trust, and selection engines
│   │   │   ├── task_analyzer.py     # Rule-based task analyzer
│   │   │   ├── task_decomposer.py   # Subtask DAG generator & cycle validator
│   │   │   ├── workflow_planner.py  # Topological batch DAG planner
│   │   │   ├── workflow_state.py    # State machines for workflows and steps
│   │   │   ├── context_propagation.py # Context & artifact aggregator
│   │   │   ├── trust_config.py      # TrustConfig weights, decay, and penalties
│   │   │   ├── trust_engine.py      # Mathematical trust calculations & explanations
│   │   │   ├── selection_config.py  # SelectionConfig utility weights, policies, and thresholds
│   │   │   ├── agent_selector.py    # Dynamic multi-factor agent selector and tie-breaker
│   │   │   └── exceptions.py        # Orchestration, trust, and selection exceptions
│   │   ├── agents/                  # Decoupled agent execution layer
│   │   │   ├── base.py              # BaseAgent abstract interface
│   │   │   ├── response.py          # AgentExecutionResponse & TokenUsage normalized schemas
│   │   │   ├── real_agent_adapter.py# Universal RealAgentAdapter (Timeout, Latency, Error Sanitization)
│   │   │   ├── providers/           # Provider-independent LLM subsystem
│   │   │   │   ├── base.py          # BaseLLMProvider & ProviderResponse abstractions
│   │   │   │   ├── mock_provider.py # Deterministic mock provider double
│   │   │   │   ├── openai_provider.py # OpenAI-compatible REST adapter (Groq/Ollama/OpenAI)
│   │   │   │   ├── anthropic_provider.py # Anthropic Messages API REST adapter
│   │   │   │   └── registry.py      # ProviderRegistry factory with fallback
│   │   │   ├── research_agent.py    # ResearchAgent implementation
│   │   │   ├── coding_agent.py      # CodingAgent implementation
│   │   │   ├── data_agent.py        # DataAgent implementation
│   │   │   ├── verifier_agent.py    # VerifierAgent implementation
│   │   │   ├── security_agent.py    # SecurityAgent implementation
│   │   │   └── factory.py           # AgentFactory & AgentResolver
│   │   ├── orchestration/           # Core scientific research engines
│   │   │   ├── evaluation_scenarios.py # 10 Controlled evaluation benchmarks
│   │   │   ├── overhead_analyzer.py # Computational overhead measurement engine
│   │   │   └── ...                  # Trust, Risk, Decision, Consensus, Observability
│   │   └── cli/                     # CLI interface with 16 command groups
│   │
│   ├── tests/                       # Automated test suite (393 tests, 100% passing)
│   │   ├── test_real_agent_integration.py # Real-agent provider, adapter & evaluation tests
│   │   ├── test_ml_intelligence.py  # Day 21 ML predictive intelligence tests
│   │   ├── test_evaluation_research_engine.py # Day 22 Comparative evaluation & validation tests
│   │   └── ...                      # Comprehensive subsystem test coverage
│   │
│   ├── alembic/                     # Database migrations
│   │   ├── env.py
│   │   └── versions/
│   │       ├── 001_create_agents_table.py
│   │       ├── 002_extend_agent_registry.py
│   │       ├── 003_create_tasks_and_subtasks_tables.py
│   │       ├── 004_create_workflows_and_workflow_steps_tables.py
│   │       ├── 005_create_agent_trust_tables.py
│   │       └── 006_create_agent_selection_events.py
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── .env.example
│
├── frontend/                        # [Future: React dashboard]
├── agents/                          # [Future: Standalone agent scripts]
├── database/
│   └── README.md                    # PostgreSQL guide & instructions
├── docs/
│   ├── architecture.md              # System architecture documentation
│   ├── agent-registry.md            # Agent Registry developer guide
│   ├── task-processing.md           # Task analysis & decomposition guide
│   ├── workflow-orchestration.md    # Workflow planning & state machine guide
│   ├── trust-engine.md              # Mathematical Trust Engine developer guide
│   └── agent-selection.md           # Dynamic Agent Selection developer guide
├── scripts/
│   └── seed_agents.py               # Idempotent benchmark agent seed utility
├── docker-compose.yml               # PostgreSQL container definition
├── pyproject.toml                   # Black and isort configurations
├── .gitignore
└── README.md
```

---

## 5. Getting Started & Setup

### Step 1: Virtual Environment Setup
```bash
# Windows
python -m venv backend\.venv
backend\.venv\Scripts\activate

# Linux / macOS
python3 -m venv backend/.venv
source backend/.venv/bin/activate
```

### Step 2: Install Dependencies
```bash
python -m pip install --upgrade pip
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
```

### Step 3: Apply Database Migrations & Seed Benchmark Agents
```bash
# Run migrations
cd backend
alembic upgrade head
cd ..

# Seed benchmark agents (idempotent)
python scripts/seed_agents.py
```

---

## 6. Running the Backend Server

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- **Interactive Swagger Documentation**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc UI**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

---

## 7. API Reference

### Real-Time Live Telemetry Streaming (Day 25):
- `GET /api/v1/telemetry/stream` — Real-time Server-Sent Events (SSE) telemetry stream with reconnect replay (`Last-Event-ID`) and 15s heartbeats
- `GET /api/v1/telemetry/stream/status` — Operational status and subscriber count of the telemetry event bus
- `POST /api/v1/telemetry/stream/publish` — Publish a custom telemetry event to all active SSE subscribers

### Real-LLM Provider Evaluation & Benchmarking (Day 25):
- `POST /api/v1/experiments/eval/provider` — Execute standardized 5-prompt evaluation battery on a configured LLM provider
- `GET /api/v1/experiments/eval/provider/results` — Retrieve historical provider evaluation runs and cost metrics
- `GET /api/v1/experiments/eval/providers` — List supported LLM providers with configuration status and masked API keys

### Multi-Agent Consensus & Autonomous Workflow Execution (Day 16):
- `GET /api/v1/consensus/health` — Check consensus engine operational status and supported protocols
- `POST /api/v1/consensus/evaluate` — Evaluate multi-agent consensus across candidate outputs and apply trust updates
- `GET /api/v1/consensus/sessions` — List historical consensus verification sessions with pagination
- `GET /api/v1/consensus/sessions/{session_id}` — Retrieve detailed session breakdown, pairwise agreement matrix, and Byzantine dissenters
- `GET /api/v1/consensus/sessions/{session_id}/votes` — Retrieve individual agent votes, trust weights, and confidence scores
- `POST /api/v1/consensus/workflows/{workflow_id}/execute` — Autonomously execute an entire multi-step DAG workflow to completion

### Experimental Evaluation, Benchmarking & Research Validation (Day 15):
- `GET /api/v1/experiments/health` — Check experimental engine operational status
- `POST /api/v1/experiments` — Define a new benchmark experiment scenario with strategies and trials
- `GET /api/v1/experiments` — List all defined benchmark experiments with pagination
- `GET /api/v1/experiments/{id}` — Retrieve full experiment details, status, and summary
- `POST /api/v1/experiments/{id}/run` — Execute benchmark trials across configured strategies
- `GET /api/v1/experiments/{id}/results` — Retrieve aggregated strategy-level benchmark metrics with 95% Wilson CIs
- `GET /api/v1/experiments/{id}/runs` — Retrieve individual trial execution runs and failure injection logs
- `GET /api/v1/experiments/{id}/report` — Generate publication-ready research evaluation report in Markdown and JSON
- `GET /api/v1/experiments/compare` — Compare strategies across success rate, security, resilience, and latency

### Unified Observability & Explainability (Day 14):
- `GET /api/v1/observability/health` — Check engine operational status
- `GET /api/v1/observability/traces` — Query execution traces with multi-factor filters
- `GET /api/v1/observability/traces/{trace_id}` — Fetch complete raw execution trace by UUID
- `GET /api/v1/observability/traces/{trace_id}/events` — Retrieve ordered chronological event timeline
- `GET /api/v1/observability/traces/{trace_id}/summary` — Retrieve UI-ready explainable summary with event timeline
- `GET /api/v1/observability/agents/{agent_id}/history` — Get execution history and aggregated performance for an agent
- `GET /api/v1/observability/statistics` — Retrieve system-wide execution, success, and latency statistics

### Decision Enforcement & Closed-Loop Control (Day 13):
- `GET /api/v1/decision/effectiveness` — Retrieve empirical accuracy ratings and success ratios of decision policies
- `GET /api/v1/decision/feedback/{decision_id}` — Inspect execution outcome feedback for a decision record
- `POST /api/v1/decision/feedback/{decision_id}` — Ingest execution outcome feedback into closed-loop control
- `POST /api/v1/decision/re-evaluate/{record_id}` — Re-evaluate a historical decision against updated trust/risk state

### Unified Intelligent Decision & Policy (Day 12):
- `POST /api/v1/decision/evaluate` — Synthesize trust, risk, adaptive intelligence, capabilities, and SLAs into policy decisions
- `GET /api/v1/decision/records/{record_id}` — Retrieve persisted audit record for a past decision

### Adaptive Learning & Historical Intelligence (Day 11):
- `GET /api/v1/adaptive/profiles/{agent_id}` — Retrieve multidimensional historical performance profile
- `GET /api/v1/adaptive/profiles/{agent_id}/trends` — Retrieve historical latency, error rate, and degradation trends
- `POST /api/v1/adaptive/recommendations` — Compute domain-specialized agent recommendations with confidence scaling

### Dynamic Agent Selection (Day 6):
- `POST /api/v1/selection/select` — Evaluate candidates, select best agent, assign `WorkflowStep.selected_agent_id`, and log audit event
- `POST /api/v1/selection/rank` — Rank candidate agents without mutating state
- `POST /api/v1/selection/workflows/{workflow_id}/steps/{step_id}` — Direct selection and assignment for a workflow step
- `GET /api/v1/selection/workflows/{workflow_id}/steps/{step_id}` — Retrieve selection decision snapshot for a workflow step
- `GET /api/v1/selection/agents/{agent_id}/score` — Retrieve current multi-factor metrics and effective trust for an agent
- `POST /api/v1/selection/agents/{agent_id}/explain` — Explain why an agent would/would not be selected for given requirements
- `GET /api/v1/selection/metrics` — Retrieve aggregate research metrics across selection decisions

### Trust Engine (Day 5):
- `GET /api/v1/trust/agents` — List trust profiles, scores, components, and confidence for all agents
- `GET /api/v1/trust/agents/{agent_id}` — Retrieve specific agent trust profile
- `GET /api/v1/trust/agents/{agent_id}/history` — Retrieve chronologically-ordered trust audit log
- `POST /api/v1/trust/agents/{agent_id}/update` — Submit task execution observation & update trust
- `POST /api/v1/trust/agents/{agent_id}/recalculate` — Recalculate trust applying inactivity time-decay

### Workflow Execution (Day 4):
- `POST /api/v1/workflows` — Create workflow execution plan for a decomposed task
- `GET /api/v1/workflows/{workflow_id}` — Retrieve workflow state, current batch, and step details
- `POST /api/v1/workflows/{workflow_id}/start` — Start workflow execution, marking root subtasks `READY`
- `POST /api/v1/workflows/{workflow_id}/advance` — Evaluate completed steps and advance newly eligible steps to `READY`
- `POST /api/v1/workflows/{workflow_id}/pause` — Pause active workflow
- `POST /api/v1/workflows/{workflow_id}/resume` — Resume paused workflow
- `POST /api/v1/workflows/{workflow_id}/cancel` — Cancel workflow and mark active steps `SKIPPED`
- `POST /api/v1/workflows/{workflow_id}/steps/{step_id}/start` — Mark an eligible `READY` step as `RUNNING`
- `POST /api/v1/workflows/{workflow_id}/steps/{step_id}/complete` — Mark step `COMPLETED` with output context and artifacts
- `POST /api/v1/workflows/{workflow_id}/steps/{step_id}/fail` — Mark step `FAILED` and cascade `BLOCKED` status

### Task Orchestration (Day 3):
- `POST /api/v1/tasks/analyze` — Analyze natural language task for category, capabilities, complexity
- `POST /api/v1/tasks/decompose` — Generate subtask DAG with dependencies (in-memory)
- `POST /api/v1/tasks` — Create, decompose, and persist task with subtasks in PostgreSQL
- `GET /api/v1/tasks` — List tasks with status/type filters & pagination
- `GET /api/v1/tasks/{task_id}` — Retrieve task with nested subtask DAG

### Agent Registry (Day 2):
- `POST /api/v1/agents` — Register agent in registry
- `GET /api/v1/agents` — List registered agents
- `GET /api/v1/agents/available` — Find active, available, non-compromised candidate agents
- `GET /api/v1/agents/capability/{capability}` — Search agents by capability (normalized)
- `GET /api/v1/agents/{agent_id}` — Get agent details
- `PATCH /api/v1/agents/{agent_id}` — Update metadata (`trust_score`/`security_status` protected)
- `GET /api/v1/agents/{agent_id}/health` — Get agent health diagnostic evaluation
- `POST /api/v1/agents/{agent_id}/heartbeat` — Record agent heartbeat timestamp
- `POST /api/v1/agents/{agent_id}/activate` — Transition agent to `ACTIVE`
- `POST /api/v1/agents/{agent_id}/deactivate` — Transition agent to `INACTIVE`
- `POST /api/v1/agents/{agent_id}/suspend` — Transition agent to `SUSPENDED` (`UNAVAILABLE`)
- `POST /api/v1/agents/{agent_id}/restore` — Restore failed/blocked agent to `ACTIVE` (`NORMAL`)

---

## 8. Command Line Interface (CLI)

The platform includes a complete, production-grade Command Line Interface under `backend/app/cli/` allowing direct inspection and control of all 16 subsystems. See [docs/cli.md](docs/cli.md) and [docs/cli-guide.md](docs/cli-guide.md) for full operator documentation and academic evaluation scripts.

```bash
# Launch the full 12-item interactive terminal control interface
python -m app.cli interactive

# Diagnostic health check across database and all 11 research engines
python -m app.cli system status

# List registered agents with live Bayesian trust & risk scores
python -m app.cli agents list

# Analyze and decompose a task into a DAG
python -m app.cli tasks analyze --description "Analyze cryptographic ledger and verify hash blocks"

# Render graphical ASCII DAG representation
python -m app.cli workflows dag <workflow_id>

# Execute an autonomous workflow through all DAG batches
python -m app.cli execute workflow <workflow_id>

# Run benchmark experiments across 6 strategies and generate hypothesis reports (H1–H8)
python -m app.cli experiment compare --tasks 10 --trials 2 --seed 42
python -m app.cli experiment report <experiment_id>

# Run specialized research benchmark suites (Security, Recovery, Consensus, Ablation, Scalability)
python -m app.cli experiment security --trials 3
python -m app.cli experiment recovery --trials 3
python -m app.cli experiment consensus --trials 3
python -m app.cli experiment ablation --tasks 10 --trials 2
python -m app.cli experiment scalability --tasks 10,25,50

# Train and inspect Machine Learning models
python -m app.cli ml status
python -m app.cli ml train --synthetic
python -m app.cli ml predict --agent <agent_id>
```

---

## 9. Running Automated Tests & Quality Checks

```bash
# Run all 456 unit, integration, contract, CLI, and real-LLM evaluation tests
pytest backend/tests -v

# Run code style, formatting, and lint checks
flake8 backend/app backend/tests --max-line-length=120
black --check backend/app backend/tests
isort --check backend/app backend/tests
```

---

## 10. Sprint Roadmap

- [x] **Day 1: Backend Foundation** (FastAPI, PostgreSQL, SQLAlchemy 2.0, Alembic, Health APIs, Initial Tests)
- [x] **Day 2: Agent Registry & BaseAgent Fleet** (Registry metadata, capability matching, lifecycle state machine, BaseAgent interface, mock agents, seeding)
- [x] **Day 3: Task Decomposition Engine** (Task Analyzer, subtask DAG generation, dependency resolution, cycle validation, Task APIs)
- [x] **Day 4: Workflow Planning & State Machine** (Workflow Planner, DAG batch scheduling, state machines, context/artifact propagation, failure boundaries, Workflow APIs)
- [x] **Day 5: Mathematical Trust Engine** (Trust score calculations, dynamic time-decay functions, multi-factor components, audit logging, Trust APIs)
- [x] **Day 6: Dynamic Agent Selection Engine** (Multi-factor utility ranking, selection policies, eligibility filtering, deterministic tie-breaking, Selection APIs)
- [x] **Day 7: Runtime Orchestrator & Execution Attempts** (Execution attempt records, real-time trust updates, dynamic replacement retry)
- [x] **Day 8: Risk Engine & Security Monitor** (Multi-factor risk evaluation, prompt injection filtering, tool permission auditing, security events)
- [x] **Day 9: Recovery Manager & Resilient Replacement** (Failure classification, deterministic recovery strategies, agent replacement, recovery events)
- [x] **Day 10: Observability & Execution Telemetry** (Execution telemetry ORM, state snapshots, SQL aggregated system & agent metrics, monitoring APIs)
- [x] **Day 11: Adaptive Learning & Historical Intelligence** (Multidimensional performance profiles, recency decay, degradation detection, recommendation APIs)
- [x] **Day 12: Unified Intelligent Decision & Policy Engine** (Multi-signal synthesis, policy outcomes, reason codes, decision trace audit — **199/199 tests passing**)
- [x] **Day 13: Decision Enforcement & Closed-Loop Runtime Control** (DecisionEnforcer, typed runtime actions, closed-loop feedback, decision effectiveness — **210/210 tests passing**)
- [x] **Day 14: Unified Observability, Explainability & Runtime Monitoring Engine** (Unified execution traces, 27-event lifecycle timeline, explainability engine, REST APIs — **229/229 tests passing**)
- [x] **Day 15: Experimental Evaluation, Benchmarking & Research Validation Engine** (5 baseline strategies, Wilson score CIs, composite resilience/security scores, fault injection, H1–H7 empirical verification, Markdown/JSON research reports, REST APIs — **248/248 tests passing**)
- [x] **Day 16: Multi-Agent Consensus, Cross-Verification & Byzantine Fault Tolerance Engine** (Trust-weighted agreement, pairwise agreement matrix, BFT outlier detection, closed-loop trust updates, autonomous DAG execution — **262/262 tests passing**)
- [x] **Day 17: Version 1 Complete CLI & Interactive Runtime** (16 Subsystems, 10-Stage Pipeline Visualizer, ASCII DAG Visualizer, 12-Item Interactive Terminal Menu, 6 Research Demonstration Scenarios, Resilient Local SQLite Fallback — **291/291 tests passing**)
- [x] **Day 18: CLI-First System Hardening & True End-to-End Execution** (Engine health diagnostics, zero-prompt execution, dynamic candidate snapshots, live consensus display, upgraded demo scenarios — **299/299 tests passing**)
- [x] **Day 19: CLI v1.2 Production Readiness & Operational Completion** (Scriptable `--json` output, system bootstrap `system setup`, non-interactive `demo run <1..6>`, trace/report export `--output`, 100% test coverage — **322/322 tests passing**)
- [x] **Day 20: Real-Agent Integration & Evaluation Readiness** (Provider abstraction, `MockProvider`/`OpenAICompatibleProvider`/`AnthropicProvider`, `RealAgentAdapter`, normalized `AgentExecutionResponse`, zero-secret config, 10 deterministic evaluation benchmarks, computational overhead analyzer, CLI provider commands — **338/338 tests passing**)
- [x] **Day 21: Machine Learning Predictive Intelligence Engine** (21-feature zero-leakage vectorization, LogisticRegression failure predictor, IsolationForest anomaly detector, RandomForest performance regressor, versioned model registry, non-causal explainability, database batch pre-fetching latency optimization reducing decision latency from 153ms to 17ms, ML_ASSISTED experiment strategy — **365/365 tests passing**)
- [x] **Day 22: Comparative Experimental Evaluation & Research Validation Engine** (6 formal dispatch strategies, 18 standardized benchmark scenarios A–R, 20 primary research metrics, statistical rigor with Wilson/bootstrap CIs, Mann-Whitney U, Cohen's d, formal hypothesis evaluation H1–H8, dedicated benchmark runners for Security, Recovery, Consensus, Ablation, Scalability, and 18-section academic evaluation report generator in Markdown/JSON/CSV — **393/393 tests passing**)
- [x] **Day 23: Production Hardening, System Integration & Final Research Synthesis** (15-stage lifecycle audit across 14 failure scenarios, sustained load stress testing, zero-secret masking, statistical integrity — **418/418 tests passing**)
- [x] **Day 24: Deployment Readiness, Live Telemetry Dashboard & CI/CD Automation** (Multi-stage Dockerfiles, Docker Compose, React 18 + Vite live telemetry dashboard across 6 views, health probes, background stress testing, GitHub Actions CI/CD — **439/439 tests passing**)
- [x] **Day 25: Real-LLM Provider Evaluation, Live Telemetry Streaming & Research Reproducibility** (Configurable opt-in evaluation for Mock/Groq/OpenAI/Ollama/Anthropic with cost modeling, live SSE telemetry streaming endpoint, LaTeX academic manuscript and reproducibility table generator, frontend live stream integration — **456/456 tests passing**)

