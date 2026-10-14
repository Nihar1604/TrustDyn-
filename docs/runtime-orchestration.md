# Trust-Aware Runtime Orchestration & Dynamic Recovery

This document details the runtime orchestration engine developed in **Day 7** of the *Trust-Aware Dynamic Multi-Agent Orchestration* platform.

---

## 1. Architectural Overview

The **Runtime Orchestrator** is the execution backbone connecting task decomposition, mathematical trust evaluation, multi-factor agent selection, asynchronous agent invocation, and telemetry ingestion.

```
[User / Client]
       │
       ▼ (Task Creation)
[Task Analyzer & Decomposer] ──► Subtask DAG
       │
       ▼ (Workflow Planning)
[Workflow Planner] ──► Workflow & Steps
       │
       ▼ (Step Execution Request)
┌────────────────────────────────────────────────────────────┐
│                    RUNTIME ORCHESTRATOR                    │
│                                                            │
│  1. Check Step Status (Must be READY or PENDING)           │
│  2. Dynamic Selection Engine (with Excluded Agents)        │
│  3. Pre-Execution Trust Snapshot                           │
│  4. Resolve Agent Class & Instantiate via AgentFactory     │
│  5. Asynchronous Agent Execution + Latency Stopwatch       │
│  6. Telemetry Ingestion into Mathematical Trust Engine     │
│  7. Immutable Database Audit (WorkflowStepAttempt)         │
│                                                            │
│  [Execution Success?]                                      │
│    ├── YES: Mark Step COMPLETED, update context outputs.   │
│    └── NO:                                                 │
│         ├── Attempts remaining (<= MAX_RETRIES)?           │
│         │     ├── Add failed agent to excluded_agent_ids   │
│         │     └── Loop to Step 2 (Dynamic Replacement)     │
│         └── Exhausted: Mark Step FAILED.                   │
└────────────────────────────────────────────────────────────┘
```

---

## 2. Dynamic Replacement & Resilient Retry Mechanism

When an agent fails to fulfill a subtask (due to timeout, internal exception, or task failure):
1. **Immediate Trust Penalty**: The runtime orchestrator immediately reports a `TrustObservationRequest(task_failure=True, latency_ms=...)` to the **Trust Engine**, adjusting the agent's persistent trust score downwards.
2. **Agent Exclusion**: The failed agent's UUID is appended to `excluded_agent_ids`.
3. **Dynamic Re-Selection**: The selection engine evaluates the remaining registered candidates, ensuring the failed agent cannot be reselected for the same attempt sequence.
4. **Boundary Limit**: The orchestrator enforces `max_retries` (default: 2, configurable per execution request) to strictly prevent runaway retry loops.

---

## 3. Database Schema: `WorkflowStepAttempt`

Every execution attempt generates an immutable record in PostgreSQL:

| Column | Type | Description |
|---|---|---|
| `id` | `VARCHAR(36)` (PK) | Unique UUID for the execution attempt. |
| `workflow_id` | `VARCHAR(36)` (FK) | Foreign key to parent workflow. |
| `workflow_step_id` | `VARCHAR(36)` (FK) | Foreign key to target workflow step. |
| `agent_id` | `VARCHAR(36)` (FK) | Foreign key to assigned agent. |
| `attempt_number` | `INTEGER` | 1-based chronological attempt index. |
| `status` | `VARCHAR(32)` | `SUCCESS`, `FAILED`, `TIMEOUT`, `SECURITY_VIOLATION`. |
| `started_at` | `TIMESTAMP WITH TIME ZONE` | Execution start timestamp. |
| `completed_at` | `TIMESTAMP WITH TIME ZONE` | Execution completion timestamp. |
| `execution_time_ms`| `FLOAT` | Wall-clock execution duration in milliseconds. |
| `trust_score_before`| `FLOAT` | Agent trust score immediately prior to attempt. |
| `trust_score_after` | `FLOAT` | Agent trust score immediately after telemetry ingestion. |
| `error` | `TEXT` | Exception trace or error message if attempt failed. |
| `output` | `JSON` | Structured result dictionary returned by the agent. |
| `selection_snapshot`| `JSON` | Detailed scoring breakdown and utility rationale. |

---

## 4. REST API Reference

### 4.1 Execute Workflow Step
- **Endpoint**: `POST /api/v1/runtime/workflows/{workflow_id}/steps/{step_id}/execute`
- **Request Body**:
  ```json
  {
    "max_retries": 2,
    "timeout_seconds": 60.0,
    "security_required": false,
    "input_context_override": {}
  }
  ```
- **Response** (`200 OK`):
  ```json
  {
    "workflow_id": "wf-12345",
    "workflow_step_id": "step-67890",
    "status": "COMPLETED",
    "selected_agent_id": "agent-abcde",
    "selected_agent_name": "ResearchAgent",
    "total_attempts": 1,
    "recovered": false,
    "failed_agents": [],
    "execution_time_ms": 12.4,
    "trust_before": 0.700,
    "trust_after": 0.742,
    "output": {
      "findings": "Empirical analysis..."
    },
    "error": null,
    "attempts": [...]
  }
  ```

### 4.2 Retrieve Step Attempt Audit History
- **Endpoint**: `GET /api/v1/runtime/workflows/{workflow_id}/steps/{step_id}/attempts`
- **Response** (`200 OK`): List of `StepExecutionAttemptResponse` records in ascending chronological order.
