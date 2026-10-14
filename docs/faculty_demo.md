# Faculty & Evaluator Live Demonstration Script

## Trust-Aware Dynamic Multi-Agent Orchestration System

This repeatable script guides instructors, faculty evaluators, and research peers through a complete, verifiable demonstration of all core architectural subsystems.

---

## Pre-requisites & Verification

Ensure both backend virtual environment and frontend dependencies are available.

```bash
# 1. Start the Backend API (FastAPI)
cd backend
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 2. In a separate terminal, start the Frontend Dashboard (React + Vite)
cd frontend
npm run dev
```

Open your browser to:
- **Interactive Dashboard**: `http://localhost:5173`
- **Interactive OpenAPI Docs**: `http://localhost:8000/docs`

---

## 10-Step Demonstration Sequence

### Step 1: Health Probes & SSE Connection State
- Point out the **Header Status Bar** on the dashboard.
- Verify `DB: Connected`, `Engine: Healthy`, and `SSE: Live Stream` (green indicator).
- Explain that the dashboard connects to `GET /api/v1/telemetry/stream` using Server-Sent Events with automatic REST polling fallback.

### Step 2: Agent Registry & Multi-Factor Profiles
- Navigate to the **Agents** tab.
- Inspect the agent profiles. Point out:
  - Diverse capabilities (`research`, `analysis`, `code`, `security`).
  - Empirical trust scores ($\alpha, \beta$ Beta distribution reputation).
  - Risk classification levels (`LOW`, `MEDIUM`, `HIGH`).

### Step 3: Interactive Task Submission & Natural Language Analysis
- Return to the **Overview** tab.
- Locate the **Quick Interactive Task Runner**.
- Select a preset task: *"Autonomous Competitive Market Analysis & Risk Audit"* (Complexity: `HIGH`, Priority: `HIGH`).
- Click **"1. Create & Decompose Task"**.
- Point out the returned Task ID and the dynamic subtask decomposition into discrete steps.

### Step 4: Topological DAG Planning & Batch Assembly
- Click **"2. Generate Workflow Plan & Launch DAG"**.
- Notice how the planner automatically compiles the subtasks into topological execution batches.
- Independent steps are batched together for concurrency, while dependent steps wait for upstream context outputs.

### Step 5: Live DAG Monitoring & Real-Time Transitions
- Navigate to the **Workflows** tab.
- Observe the active workflow progress bar advancing through batches in real-time.
- Point out the **Live SSE Telemetry Stream Feed** ticker above the table:
  - Live events (`workflow.started`, `task.started`, `agent.selected`, `task.completed`) stream in with sub-second timestamps without manual page reloads!

### Step 6: Trust Telemetry & Bayesian Score Updates
- Navigate to the **Telemetry** tab.
- Review the granular execution records:
  - Average execution durations ($\sim 170$~ms).
  - Agent selection latency ($< 2$~ms).
  - Decision enforcer policy latency ($< 15$~ms).
- Show the Live SSE Telemetry Event Stream table displaying the exact JSON payloads emitted by the backend event bus.

### Step 7: Security Policy Interception & Threat Containment
- Navigate to the **Security** tab.
- Demonstrate that adversarial prompt injection vectors, unapproved tool calls, and high-risk candidates are intercepted deterministically by the Zero-Trust Security Monitor before execution can compromise downstream nodes.

### Step 8: Closed-Loop Self-Healing & Agent Replacement
- Point out the **Recovery Audit Trail** in the Security tab.
- Demonstrate that if a candidate agent experiences a simulated fault or timeout:
  1. The orchestrator classifies the fault category.
  2. The recovery manager triggers an automated replacement strategy.
  3. The failing agent's Bayesian trust score is decremented.
  4. The workflow successfully finishes with an alternative qualified agent.

### Step 9: Running Deterministic 6-Strategy Benchmark
- Navigate to the **Research** tab.
- Review the 6-Strategy Comparative Benchmark Matrix:
  - `RANDOM` (70.0% success) vs. `CAPABILITY_ONLY` (85.0% success) vs. `PROPOSED` (100.0% success).
- Show the empirical 95% Wilson confidence intervals.
- Trigger an asynchronous stress test job (e.g. 25 tasks @ 5 workers) to demonstrate throughput under load.

### Step 10: Optional Real-LLM Provider Evaluation
- In the **Research** tab, scroll to the **LLM Provider Evaluation & Cost Benchmarking** card.
- Select `mock` provider, set 3 calls, and click **"Run Provider Evaluation"**.
- Point out:
  - Deterministic mock execution runs locally in $\sim 12$~ms at $\$0.00$ cost.
  - Show that selecting `openai` or `groq` without configured API keys gracefully reports `Unconfigured / Skipped` without crashing or making unauthorized network requests.
  - Explain that real LLM evaluations respect the configurable budget ceiling (`max_cost_budget_usd`).

---

## Terminal Verification Commands for Evaluators

```bash
# Verify backend test suite (100% pass rate)
python -m pytest backend/tests/ -q

# Verify code formatting and linting
black backend/app backend/tests --check
isort backend/app backend/tests --check-only
flake8 backend/app backend/tests --max-line-length=120

# Verify frontend production build
cd frontend && npm run build
```
