# Day 9 — Recovery Manager & Resilient Agent Replacement

## 1. Overview & Architectural Motivation

In high-stakes, multi-agent systems, agent failures are inevitable. Agents may experience transient network timeouts, compute faults, rate limits, internal exceptions, or malicious output/prompt injection compromise.

The **Recovery Manager** (`app.orchestration.recovery_manager`) transforms the platform from a system that merely *detects* failures into an intelligent, autonomous resilience loop:
$$\text{Detect} \longrightarrow \text{Classify} \longrightarrow \text{Decide Strategy} \longrightarrow \text{Recover / Replace} \longrightarrow \text{Resume Workflow} \longrightarrow \text{Record Audit Outcome}$$

---

## 2. Recovery Pipeline Architecture

```mermaid
flowchart TD
    A[Runtime Execution Intercepted] --> B{Outcome Status}
    B -->|Success| C[Step COMPLETED & Audit Finalized]
    B -->|Failure / Security Breach| D[RecoveryManager.classify_failure]
    D --> E[Telemetry Update to Trust Engine]
    E --> F[RecoveryManager.decide_strategy]
    F -->|RETRY_SAME_AGENT| G[Re-invoke Agent with Context Preservation]
    F -->|REPLACE_AGENT| H[Quarantine & Exclude Failed Agent]
    H --> I[DynamicAgentSelector Evaluates Alternative Candidates]
    I -->|Eligible Replacement Found| J[Resume Step with Replacement Agent]
    I -->|No Replacement Available| K[Safe Workflow Failure & Cascade Block]
    F -->|FAIL_WORKFLOW| K
    G --> B
    J --> B
```

---

## 3. Failure Taxonomy (`FailureType`)

The Recovery Manager categorizes all runtime failures into 10 structured domains:

| `FailureType` | Description | Classification Trigger |
| :--- | :--- | :--- |
| `SECURITY_VIOLATION` | Prompt injection, unauthorized tool call, blacklist breach, compromised state | Pre/post security monitor threat detected or agent blocked |
| `TIMEOUT` | Agent execution exceeded configured latency threshold ($\ge 10000\text{ms}$) | Observed duration $\ge \text{timeout\_threshold\_ms}$ |
| `AGENT_UNAVAILABLE` | Agent transitioned to `INACTIVE` or `SUSPENDED` lifecycle state | Agent lifecycle status filter |
| `HIGH_RISK` | Dynamic risk score elevated beyond critical boundary ($\ge 0.75$) | Real-time risk assessment threshold |
| `HEALTH_FAILURE` | Agent heartbeat stopped or health score degraded | Heartbeat monitor expiration |
| `TOOL_FAILURE` | Restricted/external tool invocation exception or API unreachable | Tool execution error parsing |
| `RESOURCE_EXHAUSTION` | Out of memory (OOM), rate limits (429), or computational quotas | Quota and memory exceptions |
| `INFRASTRUCTURE_FAILURE` | Network disconnection, socket reset, compute cluster failure | Network layer exception |
| `AGENT_FAILURE` | General unhandled runtime exception within agent code | Uncaught Python/agent exception |
| `UNKNOWN` | Uncategorized failure condition | Fallback |

---

## 4. Deterministic Recovery Strategy Taxonomy (`RecoveryStrategy`)

The Recovery Manager applies deterministic decision rules based on failure classification, attempt counts, and replacement budgets:

1. **`RETRY_SAME_AGENT`**:
   - Triggered when the failure is transient (`AGENT_FAILURE`, `TOOL_FAILURE`, `INFRASTRUCTURE_FAILURE`, `TIMEOUT`), the agent's individual attempt count $\le \text{max\_retries\_per\_agent}$, and **no security violation occurred**.
2. **`REPLACE_AGENT`**:
   - Triggered when an agent exceeds its retry limit, is unavailable, has critical risk ($\ge 0.75$), or committed a **security violation**.
   - The offending agent is appended to `excluded_agent_ids`, and `DynamicAgentSelector` selects the highest-utility eligible alternative.
3. **`SKIP_STEP`**:
   - Available exclusively for optional DAG subtasks when all replacement avenues are exhausted.
4. **`FAIL_WORKFLOW`**:
   - Terminal strategy invoked when all allowed replacements ($\text{max\_replacements\_per\_step}$) and retries are exhausted without success.

---

## 5. Security Invariant

> [!IMPORTANT]
> **Strict Security Isolation**: An agent that triggers a security violation is **NEVER** retried. The offending agent is immediately quarantined, recorded in `security_events`, penalized in the Trust Engine, excluded from selection, and dynamically replaced with a verified trusted candidate.

---

## 6. Persistent Audit Model (`RecoveryEvent`)

Every recovery operation is permanently recorded in the PostgreSQL `recovery_events` table (Migration `009`):

- `id`: UUID primary key.
- `workflow_id`: Associated workflow.
- `workflow_step_id`: Step requiring recovery.
- `failed_agent_id`: Agent that triggered recovery.
- `replacement_agent_id`: Newly selected replacement agent (or `NULL` if retrying/exhausted).
- `failure_type`: Categorical `FailureType`.
- `recovery_strategy`: Selected `RecoveryStrategy`.
- `attempt_number`: Step attempt index.
- `status`: `PENDING`, `IN_PROGRESS`, `SUCCESS`, `FAILED`, `EXHAUSTED`.
- `reason`: Human-readable explanation and resolution justification.
- `context_snapshot`: Preserved input payload given to the replacement.
- `recovery_metadata`: Diagnostic metadata (excluded agents, trust scores, risk penalties).

---

## 7. REST API Endpoints

- `POST /api/v1/recovery/workflows/{workflow_id}/steps/{step_id}/recover`: Manually or programmatically trigger step recovery with optional forced replacement.
- `GET /api/v1/recovery/workflows/{workflow_id}`: Retrieve chronological recovery audit logs for a workflow.
- `GET /api/v1/recovery/steps/{step_id}/history`: Retrieve full recovery history and resolution events for a specific step.
- `GET /api/v1/recovery/agents/{agent_id}/history`: Query all recovery events where an agent was either the failed entity or the chosen replacement.
