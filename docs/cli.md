# Trust-Aware Dynamic Multi-Agent Orchestration — Command-Line Interface (CLI)

> **Research Milestone**: Day 23 — Final System Integration, Production Hardening & Research Validation  
> **Platform**: Trust-Aware Dynamic Multi-Agent Orchestration for Secure, Efficient, and Resilient AI Agent Systems  
> **Package**: `backend/app/cli/`  
> **Entry Point**: `python -m app.cli` or `python -m app.cli interactive`  
> **Verified Tests**: 418/418 tests passing (100%)  

---

## 1. Executive Summary & Faculty Overview

The Command-Line Interface (CLI) serves as the primary human-facing operational and demonstrative entry point for the multi-agent orchestration platform. It exposes the full research lifecycle without altering, duplicating, or bypassing any of the underlying scientific algorithms or domain services.

```
       [ Human Operator / Researcher / Faculty Evaluator ]
                                ↓
                      Command-Line Interface
                  (Interactive Menu or Subcommands)
                                ↓
                     Application Service Layer
           (AgentService, TaskService, WorkflowService, etc.)
                                ↓
                   Scientific Research Engines
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
  Trust Engine             Risk Engine           Security Monitor
  (Laplace / Decay)      (Multi-Factor Fmla)    (Regex / Tool / Boundary)
        │                       │                       │
        └───────────────────────┼───────────────────────┘
                                ▼
                     Unified Decision Engine
                 (Utility / Policy / Enforcement)
                                ↓
                      Runtime Orchestrator
             (Candidate Selection → Execution → Recovery)
                                ↓
                   Closed-Loop Feedback Loop
         (Telemetry → Observability Trace → Adaptive Intelligence)
                                ↓
                     CLI Result / Explanation
```

---

## 2. Installation & Quick Start

### Prerequisites
* Python 3.10+ (tested on Python 3.14)
* SQLite (built-in) or PostgreSQL 15+

### Launch Commands
From the `backend/` directory:

```powershell
# 1. Activate virtual environment
.\.venv\Scripts\activate

# 2. Launch the Full Interactive Terminal Control Interface
python -m app.cli interactive

# Or launch directly with subcommands
python -m app.cli system status
python -m app.cli agents list
python -m app.cli tasks analyze --description "Verify cryptographic data blocks"
```

---

## 3. Main Interactive Menu

When launched via `python -m app.cli interactive` (or `python -m app.cli`), the user is presented with the numbered operational menu:

```text
============================================================
 Trust-Aware Multi-Agent Orchestration System
============================================================

Secure • Trust-Aware • Risk-Aware • Adaptive • Resilient

   1. Agents
   2. Create Task
   3. Execute Task
   4. Execute Workflow
   5. Trust & Risk
   6. Security
   7. Consensus
   8. Observability
   9. Experiments
  10. System Status
  11. Research Demonstrations (Failure / Attack / Recovery)
   0. Exit

Select an option [0-11]:
```

---

## 4. Subsystem Capabilities & Commands

### 1. Agents Management (`Option 1` or `app.cli agents`)
* **List Agents**: Displays fleet table with ID, Name, Status, Bayesian Trust score, Risk assessment, and registered capabilities.
* **View Agent**: Detailed profile including latency, task success rate, security status, and capability bounds.
* **Register Agent**: Dynamic registration with validation against Pydantic schemas.
* **Capabilities**: System-wide capability index and agent assignments.

### 2. Task Creation & Analysis (`Option 2` or `app.cli tasks`)
* **Create Task**: Prompts for Title, Description, Required Capabilities, Priority (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), Complexity, and SLA Deadline.
* **Domain Analysis**: Decomposes natural language prompts into required capability sets and DAG structures using the underlying `TaskService`.

### 3. Single Task Execution Pipeline (`Option 3`, `app.cli execute task`, or `app.cli execute run`)
Executes an end-to-end task through the complete 10-stage orchestration pipeline:
```text
[01/10] Task Analysis & Intent Classification
[02/10] Kahn's Topological Task Decomposition
[03/10] Topological Workflow Plan Generation
[04/10] Candidate Discovery & Filtering
[05/10] Bayesian Trust & Multi-Factor Risk Assessment
[06/10] Runtime Security Pre-Screening
[07/10] Unified Policy Decision & Enforcement
[08/10] Sandboxed Agent Dispatch
[09/10] Closed-Loop Feedback Ingestion
[10/10] Observability Trace Commit
```

#### Scriptable Non-Interactive Execution (`execute run`):
Run prompt directly without manual menu navigation:
```powershell
python -m app.cli execute run --description "Analyze server security telemetry and identify anomalies" --priority HIGH
```
Displays an **EXECUTION RESULT** card with:
* Task ID, Workflow ID, Step Executed, Selected Agent, Decision State
* Trust Score Evolution ($T_{\text{before}} \to T_{\text{after}}$, $\Delta T$), Risk Score, Outcome, Latency (ms)
* Replacement Count (Failovers) and Trace ID
* Natural Language Explainability Narrative generated dynamically by `ExplainabilityEngine`.

#### Real-Agent Execution (`execute real-agent`):
Executes a task through a real/LLM-backed agent adapter via the **identical 10-stage zero-trust pipeline** (trust evaluation, risk scoring, runtime security monitor, decision enforcement, sandboxed dispatch, telemetry):
```powershell
python -m app.cli execute real-agent --description "Implement reverse integer in Java" --provider mock --priority HIGH
```

### 4. Workflow DAG Execution (`Option 4` or `app.cli execute workflow`)
* Autonomous multi-step topological execution across sequential DAG batches.
* Displays live DAG progression, step dependencies, topological batch resolution, completion state, and replacement logs.

### 5. Trust & Risk Intelligence View (`Option 5` or `app.cli trust` / `app.cli risk`)
* **Current Trust vs. Effective Trust**: Displays historical Dirichlet-Laplace smoothed trust vs. recency-decayed trust score.
* **Multi-Factor Risk Breakdown**: Evaluates capability risk, historical error rate, anomaly score, and environment factor.
* **Adaptive Trend**: Displays performance trend status (`IMPROVING`, `STABLE`, `DEGRADING`) and sample estimation confidence.

### 6. Security Inspection (`Option 6` or `app.cli security`)
* **Prompt Injection Checker**: Runs input prompts through `RuntimeSecurityMonitor` regex engines to detect jailbreaks, system prompt overrides, and credential dumping attempts.
* **Tool Authorization Boundary**: Validates tool invocation against least-privilege boundary and critical tool blacklists (`system_shell`, `eval_code_root`, etc.).
* **Security Audit Events**: Inspects persistent security audit logs.

### 7. Multi-Agent Consensus (`Option 7` or `app.cli consensus`)
* Evaluates collective decision making across 4 BFT protocols:
  1. `MAJORITY_VOTE`
  2. `TRUST_WEIGHTED`
  3. `UNANIMOUS`
  4. `BYZANTINE_FAULT_TOLERANT` (Pairwise Agreement Matrix & Outlier Deviation Penalties)
* Displays committee vote table, agreement score, dissenter flags, and closed-loop trust adjustments.

### 8. Observability & Explainability (`Option 8` or `app.cli observe`)
* Lists traces with millisecond durations, outcomes, and agent allocations.
* **27-Event Chronological Timeline**: Shows nanosecond-precise transitions from `TASK_ANALYZED` to `TRACE_CLOSED`.
* **Explainability Breakdown**: Generates transparent rationale for agent selection and policy enforcement.

### 9. Empirical Experiments & Benchmarking (`Option 9` or `app.cli experiment`)
* Executes synthetic or empirical benchmark trials across **6 formal strategies**:
  1. `RANDOM`: Uninformed random agent dispatch.
  2. `ROUND_ROBIN`: Cyclic capability-agnostic allocation.
  3. `CAPABILITY_ONLY`: Filters by capability match without trust or risk awareness.
  4. `TRUST_AWARE`: Prioritizes Bayesian Dirichlet-Laplace trust without risk penalty.
  5. `PROPOSED`: Unified sovereign composite utility ($U = w_t T - w_r R - \text{Pen}$).
  6. `ML_ASSISTED`: Proposed orchestration augmented with 20% advisory ML intelligence.
* Standardized across **18 benchmark workloads (Scenarios A through R)**.
* Measures **20 primary research metrics** with Wilson 95% CIs, bootstrap CIs, Mann-Whitney U, and Cohen's d.
* **`experiment compare [--tasks N] [--trials T] [--seed S] [--scenario ID] [--strategy S] [--json]`**: Executes comparative evaluation across strategies, calculates confidence intervals, and outputs formal hypothesis test decisions (H1–H8).
* **`experiment report [--experiment ID] [--format markdown|json|csv] [--output PATH] [--json]`**: Generates an 18-section academic evaluation report formatted for publications and audits.
* **`experiment ablation [--tasks N] [--trials T] [--seed S] [--json]`**: Evaluates component contribution across Configurations A through F (Capability $\to$ Trust $\to$ Risk $\to$ Recovery $\to$ Proposed $\to$ Proposed+ML).
* **`experiment security [--trials T] [--json]`**: Stress-tests 8 attack vectors (injections, jailbreaks, data exfiltration, privilege escalation) confirming 100% block rate and 0.00% unsafe dispatch rate.
* **`experiment recovery [--trials T] [--json]`**: Probes 8 fault conditions (crashes, timeouts, intermittent failures) confirming bounded retries ($\le 3$) and self-healing replacement.
* **`experiment consensus [--trials T] [--json]`**: Evaluates 5 consensus scenarios under Byzantine fault injection, validating 100% outlier detection and isolation.
* **`experiment scalability [--tasks 10,25,50] [--trials T] [--json]`**: Profiles throughput and latency across scaling workload steps.
* **`experiment overhead [--tasks N] [--json]`**: Measures direct agent execution vs proposed orchestration overhead (+17.28 ms optimized vs +153.39 ms baseline).
* **`experiment scenarios [--scenario ID] [--suite all_18|legacy_10] [--json]`**: Executes all 18 standardized benchmarks (or legacy 10).
* **`experiment export [--format json|csv] [--output PATH] [--json]`**: Exports comparative experiment results in structured JSON or CSV format.

### 10. System Status, Health & Bootstrap (`app.cli system`)
* **`system status [--json]`**: Live diagnostic telemetry across the active database and all 11 scientific research engines with verified test baselines.
* **`system health [--json]`**: Focused operational health diagnostic probing all 11 domain research engines.
* **`system setup [--seed-agents] [--force-seed] [--apply-migrations] [--json]`**: Automated bootstrap wizard validating Python 3.10+, verifying database connectivity, inspecting schema migrations, and idempotently seeding the 5-agent benchmark fleet.

### 11. Dedicated Demonstration Mode (`app.cli demo`)
Non-interactive, scriptable execution of the 6 core research demonstration scenarios:
* **`demo list [--json]`**: Lists all available scenarios with their targeted engines.
* **`demo run <id_or_key> [--json]`**: Runs a specific scenario programmatically:
  1. `1` / `baseline`: Normal Multi-Agent Execution Baseline
  2. `2` / `failure`: Agent Failure & Self-Healing Recovery (`RecoveryManager`)
  3. `3` / `injection`: Prompt Injection Attack Interception (`RuntimeSecurityMonitor`)
  4. `4` / `exclusion`: High-Risk Agent Hard Exclusion Filter (`DynamicAgentSelector`)
  5. `5` / `degradation`: Historical Agent Degradation & Recency Decay (`HistoricalAdaptiveEngine`)
  6. `6` / `byzantine`: Byzantine Fault Tolerant Consensus & Pruning (`ConsensusService`)

### 12. LLM Providers Management (`app.cli providers`)
* **`providers list [--json]`**: Lists supported LLM providers (`mock`, `openai`, `anthropic`, `groq`, `ollama`) and their operational status.
* **`providers status [--json]`**: Inspects runtime configuration, active provider, base URL, model, timeout, and masked API key (e.g. `sk-ab***wxyz`).
* **`providers test [--provider P] [--prompt "..."] [--json]`**: Sends a direct isolated probe request to verify provider connectivity and structured response parsing.

### 13. Machine Learning Predictive Intelligence (`app.cli ml`)
* **`ml status [--json]`**: Displays ML subsystem status, active models, model storage directory, and training dataset sufficiency.
* **`ml dataset [--json]`**: Inspects training telemetry dataset dimensions, class balance, unique agents, and quality metrics.
* **`ml train [--synthetic] [--version V] [--json]`**: Trains all three baseline models (Logistic Regression, Isolation Forest, Random Forest) and registers artifacts.
* **`ml evaluate [--json]`**: Evaluates active model metrics (Accuracy, Precision, Recall, F1, ROC-AUC, Confusion Matrix, MAE, RMSE, $R^2$).
* **`ml predict --agent ID [--task "..."] [--complexity C] [--json]`**: Executes live advisory inference with non-causal explainability narratives.
* **`ml models [--json]`**: Lists all registered model versions, types, statuses, sample sizes, and disk artifact paths.

### 14. Experiments & Sustained Load Stress Testing (`app.cli experiment` / `experiments`)
* **`experiment compare [--tasks N] [--trials T] [--seed S] [--json]`**: Executes 6-strategy comparative evaluation across identical randomized workloads with H1–H8 hypothesis testing and winner attribution.
* **`experiment security [--trials T] [--json]`**: Evaluates runtime security monitor against 8 adversarial attack vectors, reporting block rates and unsafe dispatch rates (0.00%).
* **`experiment recovery [--trials T] [--json]`**: Benchmarks dynamic fault recovery and candidate agent replacement under bounded retry limits ($\le 3$).
* **`experiment consensus [--trials T] [--json]`**: Evaluates multi-agent quorum voting, pairwise agreement matrices, and Byzantine outlier isolation.
* **`experiment scalability [--tasks 10,25,50] [--json]`**: Evaluates throughput scaling, batch database pre-fetching, and decision engine latency across workload tiers.
* **`experiment stress [--tasks N] [--concurrency C] [--trials T] [--seed S] [--json]`**: Executes sustained concurrent stress tests (10, 25, 50, 100, 250 tasks) with `tracemalloc` peak heap memory profiling, latency percentiles ($P_{50}, P_{95}, P_{99}$), and zero state corruption validation.

---

## 5. Universal Scriptable Output Mode (`--json`) & File Exports

Every primary CLI command supports `--json` for integration into automated scripts and CI pipelines:
* **Pure JSON to stdout**: All ANSI escape codes, box-drawing characters, and progress banners are suppressed.
* **Structured Error Envelopes**: Non-zero exit codes return valid JSON errors:
  ```json
  {
    "status": "error",
    "error_type": "NoEligibleAgentException",
    "message": "Execution could not proceed: No eligible agent satisfied constraints.",
    "details": {}
  }
  ```
* **Disk Export**:
  - `python -m app.cli observability summary <trace_id> --output trace_summary.json`
  - `python -m app.cli experiments report <exp_id> --output benchmark_report.md`

---

## 6. Architectural Non-Duplication Principle

A strict requirement of this project is that **no mathematical or domain logic is duplicated inside the CLI layer**:
* Bayesian Laplace smoothing formulas remain in `TrustEngine`.
* Multi-factor risk calculations remain in `RiskEngine`.
* Security pattern matching remains in `RuntimeSecurityMonitor`.
* Agent utility optimization remains in `AgentSelectionService`.
* Consensus agreement matrices remain in `ConsensusEngine`.
* Database operations utilize standard SQLAlchemy models through `app.cli.context.get_cli_db()`.
* Human-friendly agent resolution matches on `(Agent.id == x) | (Agent.id.startswith(x)) | (Agent.name == x)` across all commands.

---

## 7. Error Handling & Safety
* Gracefully catches domain exceptions (`AgentNotFoundException`, `NoEligibleAgentException`, `OperationalError`).
* Suppresses raw Python tracebacks unless `--debug` is explicitly supplied.
* Provides colorized, human-readable error messages in human mode, and structured JSON payloads in `--json` mode.
* Clean return to the main menu with option `0` or `Ctrl+C`.
