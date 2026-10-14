# Day 28 Implementation Plan: End-to-End Failure Injection, Multi-Process Integration & Recovery Validation

> **Project**: Trust-Aware Dynamic Multi-Agent Orchestration for Secure, Efficient, and Resilient AI Agent Systems  
> **Milestone**: Day 28 — End-to-End Failure Injection, Multi-Process Integration & Recovery Validation  
> **Date**: October 12, 2026  
> **Baseline Measured Status**: **521 Passed, 1 Skipped, 0 Failed, 519 Warnings** | Flake8 Clean | Black Clean (244 files) | isort Clean (244 files) | Vite Production Build Clean (2.25s)  

---

## 1. Baseline Quality Gate Records & Initial Inspection Findings

Before any code modifications, all existing quality gates and environment probes were executed directly against the workspace checkout:

### Measured Baseline Results
- **Backend Test Suite (`pytest backend/tests/ -q`)**:
  - Total items: 522
  - **Passed**: 521
  - **Skipped**: 1 (`backend/tests/test_day27_distributed_telemetry.py::test_live_redis_pubsub_integration` cleanly skipped as `LIVE_REDIS_URL` not set)
  - **Failed**: 0
  - Execution duration: 62.41s
- **Linter (`flake8`)**: 0 errors, 0 warnings across `backend/app`, `backend/tests`, `research` with `--max-line-length=120 --extend-ignore=E203,W503`.
- **Formatter (`black --check`)**: 244 files clean, 0 reformatted.
- **Import Sorter (`isort --check-only`)**: 244 files clean, 0 misordered.
- **Frontend Production Build (`npm run build`)**: Vite v5.4.21 built production bundle in 2.25s with 0 errors (`dist/` generated).

### Environment & Integration Inspection
- **Docker**: `docker --version` exited with code 1 (`CommandNotFoundException`). Docker is not available in the host execution environment. Mocks will be used for offline validation; live Docker is marked `NOT_TESTED`.
- **Redis**: Local port 6379 closed (`REDIS_PORT_OPEN: False`). Mocks and multi-process subprocess test doubles will validate the transport; live Redis is marked `NOT_TESTED`.
- **PostgreSQL**: Port 5432 is open on the host, but authentication failed for default credentials (`postgres:postgres`). The platform cleanly engaged its SQLite fallback (`trust_orchestrator.db`). Live PostgreSQL integration will be tested offline or marked `NOT_TESTED`.
- **LLM Judge**: Ollama / remote LLM not running locally. Deterministic rules and offline fallbacks will be tested.

### Identified Architecture Gaps
1. **Lifecycle Fault Injection**: Existing `FailureInjector` was limited to post-hoc mutation in synthetic benchmark loops. The platform lacked a lifecycle-aware fault injection mechanism that could intercept workflow execution at precise points:
   - Before agent selection (`BEFORE_SELECTION`)
   - After selection but before execution (`AFTER_SELECTION_BEFORE_EXECUTION`)
   - During agent execution (`DURING_EXECUTION`)
   - During result verification (`DURING_VERIFICATION`)
   - During security/trust evaluation (`DURING_SECURITY_EVALUATION`)
   - During dynamic provisioning (`DURING_PROVISIONING`)
   - During event publication (`DURING_PUBLICATION`)
   - During recovery / finalization (`DURING_RECOVERY`)
2. **Multi-Step DAG Cascading Under Faults**: Ensuring that when Step A fails and its recovery exhausts, dependent Step B transitions to `BLOCKED` and is never prematurely or duplicatedly executed.
3. **Multi-Process Telemetry Validation**: Although single-process Redis mocks existed, cross-process publication, reception, and loopback suppression across separate OS processes need explicit multi-process subprocess tests.
4. **Output Verification Contract**: An agent returning malformed or unverifiable output must be rejected and routed through recovery rather than recorded as a success.
5. **Concurrent Workflows**: Multiple workflows executing concurrently sharing agent pools and the telemetry bus must maintain strict workflow-level attribution without crosstalk.

---

## 2. Intended Subsystems & Changes

### Subsystem A: End-to-End Fault Injection Framework
- **Module**: `backend/app/orchestration/fault_injection/` (or enhanced `backend/app/orchestration/failure_injector.py` + interceptor hooks).
- **Core Abstractions**:
  - `FaultLifecyclePoint` enum: `BEFORE_SELECTION`, `AFTER_SELECTION_BEFORE_EXECUTION`, `DURING_EXECUTION`, `DURING_VERIFICATION`, `DURING_SECURITY_EVALUATION`, `DURING_PROVISIONING`, `DURING_EVENT_PUBLICATION`, `DURING_RECOVERY`.
  - `FaultCategory` enum: `TRANSIENT_TIMEOUT`, `PERMANENT_AGENT_FAILURE`, `MALFORMED_OUTPUT`, `HEALTH_CHECK_FAILURE`, `SECURITY_REJECTION`, `PROVISIONING_TIMEOUT`, `PROVISIONING_QUOTA_EXHAUSTED`, `TELEMETRY_DISCONNECT`, `QUEUE_OVERFLOW`, `DUPLICATE_EVENT`.
  - `LifecycleFaultRule` and `LifecycleFaultInjector`: deterministic, seed-based or rule-based injection that intercepts execution at specified lifecycle points without requiring nondeterministic sleeps.
  - Integration with `RuntimeOrchestrator`: clean, optional interceptor hook in `StepExecutionRequest` or `RuntimeOrchestrator` that preserves 100% backwards compatibility when no fault injector is attached.

### Subsystem B: End-to-End Workflow Recovery & Security Scenarios (Phase C)
- **Suite**: `backend/tests/test_day28_e2e_fault_injection.py`
  - **Scenario 1**: Agent fails before execution $\rightarrow$ Retry/replacement selected $\rightarrow$ Valid terminal state.
  - **Scenario 2**: Agent fails during execution in multi-step DAG $\rightarrow$ Bounded retries $\rightarrow$ Downstream steps marked BLOCKED $\rightarrow$ Zero duplicate execution of completed steps.
  - **Scenario 3**: Agent returns malformed/unverifiable output $\rightarrow$ Output verification fails $\rightarrow$ Not accepted as success $\rightarrow$ Recovery triggered.
  - **Scenario 4**: Multi-stage split attack $\rightarrow$ Deterministic security guardrail blocks $\rightarrow$ Optional SLM model cannot override block $\rightarrow$ Execution halted.
  - **Scenario 5**: Candidate pool exhaustion triggers provisioning $\rightarrow$ Cold-start trust (0.50) enforced $\rightarrow$ Quota ($\le 2$) enforced $\rightarrow$ Cold-start agent barred from high-clearance task.
  - **Scenario 6**: Dynamic provisioning fails/times out/exceeds quota $\rightarrow$ Explicit terminal failure $\rightarrow$ No infinite loops.
  - **Scenario 7**: Telemetry transport disconnects/fails during workflow execution $\rightarrow$ Degraded in-memory fallback engages $\rightarrow$ Workflow execution uninterrupted $\rightarrow$ Degraded state observable.
  - **Scenario 8**: Multiple concurrent workflows with overlapping agents and telemetry $\rightarrow$ Strict isolation and attribution $\rightarrow$ No cross-workflow contamination.

### Subsystem C: Multi-Process Telemetry & Replay Harness (Phase D)
- **Suite**: `backend/tests/test_day28_multi_process_telemetry.py`
  - Multi-process test harness using Python `multiprocessing` or `subprocess`:
    - Independent worker processes publishing events through simulated/mocked or real Redis.
    - Worker-level loopback suppression (`origin_worker_id`) verified across independent processes.
    - Disconnect and degraded fallback behavior under process crash or network partition.
    - Ring buffer replay (`Last-Event-ID`) and drop-oldest backpressure verification.
    - Real Redis integration marked `NOT_TESTED` if local Redis is absent.

### Subsystem D: Docker Provisioner Security & Lifecycle Contract (Phase E)
- **Suite**: `backend/tests/test_day28_docker_provisioner_security.py`
  - Image allowlist verification (unapproved images rejected).
  - Resource limits (512MB memory cap, 0.5 CPU cap).
  - Non-privileged execution verification.
  - Prohibition of host volume mounts and Docker socket exposure.
  - Startup timeout and container failure handling.
  - Quota enforcement during concurrent requests.
  - Cold-start trust invariance.
  - Real Docker marked `NOT_TESTED` when daemon unavailable.

### Subsystem E: Performance & Reliability Experiments (Phase G)
- **Runner**: `backend/app/orchestration/fault_injection/experiment_runner_day28.py` (or script in `research/run_day28_experiments.py`)
  - Measure workflow completion rate, recovery rate, failure termination rate, retries per task, provisioning attempts, latency percentiles (p50, p95, p99), telemetry delivery, and queue drops.
  - Compare baseline vs. fault-injected runs with fixed seeds.
  - Output machine-readable JSON artifact in `research/data/day28_fault_injection_benchmark.json`.

---

## 3. Documentation & Acceptance Criteria
- Create:
  - `docs/day28_implementation_plan.md` (this file)
  - `docs/day28_validation.md`
  - `docs/fault_injection_testing.md`
  - `docs/multi_process_telemetry_validation.md`
  - `docs/day28_walkthrough.md`
- Append Day 28 section to `docs/journey.md` starting strictly after line 4290 (preserving lines 1–4290 verbatim).
- Maintain 100% pass rate across the full test suite (baseline 521 + new Day 28 tests).
- 100% compliance with Flake8, Black, isort, and Vite production build.
