# Unified Observability, Explainability & Runtime Monitoring Engine

## 1. Architectural Blueprint & Overview

The **Unified Observability, Explainability & Runtime Monitoring Engine** provides comprehensive, research-grade visibility into multi-agent decision-making, policy enforcement, dynamic selection, zero-trust security inspections, execution telemetry, and adaptive feedback loops.

Rather than fragmenting system logs across distinct silos, this engine binds every orchestration lifecycle to a unified correlation entity: **`ExecutionTrace`** and its chronological timeline of **`ExecutionTraceEvent`** records.

```text
+--------------------------------------------------------------------------------------------------+
|                  DAY 14 UNIFIED OBSERVABILITY & EXPLAINABILITY ARCHITECTURE                      |
+--------------------------------------------------------------------------------------------------+
|                                                                                                  |
|   1. TASK / WORKFLOW STEP INITIATION                                                             |
|      +---------------------------------------------------------------------------------------+   |
|      | ObservabilityService.create_trace(trace_id, workflow_id, step_id, task_id)            |   |
|      | Event: TraceEventType.TASK_ANALYZED                                                    |   |
|      +---------------------------------------------------------------------------------------+   |
|                                                  |                                               |
|                                                  v                                               |
|   2. AGENT CANDIDATE DISCOVERY & RANKING                                                         |
|      +---------------------------------------------------------------------------------------+   |
|      | Discovered N candidates; M eligible based on capabilities & constraints              |   |
|      | Event: TraceEventType.AGENT_CANDIDATES_IDENTIFIED                                      |   |
|      +---------------------------------------------------------------------------------------+   |
|                                                  |                                               |
|                                                  v                                               |
|   3. UNIFIED DECISION EVALUATION & ENFORCEMENT                                                   |
|      +---------------------------------------------------------------------------------------+   |
|      | DecisionService -> DecisionState (APPROVE, DEFER, REJECT, REQUIRE_REPLACEMENT)        |   |
|      | DecisionEnforcer -> RuntimeAction (EXECUTE, EXECUTE_WITH_WARNING, DEFER, REPLACE)      |   |
|      | Event: TraceEventType.DECISION_MADE                                                   |   |
|      | Event: TraceEventType.DECISION_ENFORCED                                                |   |
|      +---------------------------------------------------------------------------------------+   |
|                                                  |                                               |
|               +----------------------------------+----------------------------------+            |
|               | (If REPLACE)                                                        | (If EXEC)  |
|               v                                                                     v            |
|   4a. RESILIENT REPLACEMENT                                             4b. SECURITY INSPECTION |
|      Event: REPLACEMENT_TRIGGERED                                          Event: SECURITY_CHK   |
|      Enforce candidate exclusion                                           Threat detected?      |
|      Re-evaluate remaining agents                                          Event: SEC_VIOLATION  |
|               |                                                                     |            |
|               +----------------------------------+----------------------------------+            |
|                                                  |                                               |
|                                                  v                                               |
|   5. AGENT EXECUTION DISPATCH                                                                    |
|      +---------------------------------------------------------------------------------------+   |
|      | Event: TraceEventType.AGENT_EXECUTION_STARTED                                          |   |
|      | Capture execution duration, status, and payload                                       |   |
|      | Event: TraceEventType.AGENT_EXECUTION_COMPLETED / FAILED / TIMEOUT                     |   |
|      +---------------------------------------------------------------------------------------+   |
|                                                  |                                               |
|                                                  v                                               |
|   6. CLOSED-LOOP FEEDBACK & MULTI-MODEL SYNCHRONIZATION                                          |
|      +---------------------------------------------------------------------------------------+   |
|      | Telemetry linked via FK to AgentDecisionRecord                                        |   |
|      | Event: TraceEventType.FEEDBACK_RECORDED                                                |   |
|      | Event: TraceEventType.TRUST_UPDATED (Laplace Bayesian + Exponential Decay)             |   |
|      | Event: TraceEventType.ADAPTIVE_PROFILE_UPDATED (Historical Domain Performance)         |   |
|      +---------------------------------------------------------------------------------------+   |
|                                                  |                                               |
|                                                  v                                               |
|   7. TRACE FINALIZATION & MULTI-FACTOR EXPLAINABILITY                                            |
|      +---------------------------------------------------------------------------------------+   |
|      | ExplainabilityEngine generates human-readable selection and rejection narratives      |   |
|      | Event: TraceEventType.WORKFLOW_COMPLETED / WORKFLOW_FAILED                             |   |
|      | ExecutionTrace completed with total duration, outcome, and delta shifts               |   |
|      +---------------------------------------------------------------------------------------+   |
+--------------------------------------------------------------------------------------------------+
```

---

## 2. Answers to the 16 Research & Faculty Questions

| # | Question | Observability Implementation |
|---|---|---|
| 1 | **What happened during execution?** | The `ExecutionTraceEvent` table records an immutable, chronologically ordered sequence of 27 distinct lifecycle events with nanosecond precision. |
| 2 | **Which agent was selected?** | `ExecutionTrace.selected_agent_id` identifies the final executing agent; `ExecutionTrace.initial_agent_id` preserves the originally selected agent if dynamic replacement occurred. |
| 3 | **Why was this agent selected?** | `ExplainabilityEngine.explain_selection` synthesizes multi-factor mathematical scores ($T_{\text{eff}}$, Risk, $P_{\text{eff}}$, Capability, SLA) into human-readable narratives and structured factor dictionaries. |
| 4 | **Which agents were rejected and why?** | `ExecutionTrace.explanation_details` and `rejection_count` record every disqualified agent and the exact constraint failure (Risk $\ge 0.70$, missing capability, busy, or degraded performance). |
| 5 | **What were the trust scores before and after?** | `ExecutionTrace.trust_score_before`, `trust_score_after`, and `trust_delta` explicitly quantify the Bayesian Laplace and decay impact of the execution outcome. |
| 6 | **What was the assessed risk score and level?** | `ExecutionTrace.risk_score` and `risk_level` (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) capture the evaluated threat potential. |
| 7 | **What was the historical adaptive domain score?** | `ExecutionTrace.adaptive_performance_score` captures the agent's proven domain competency. |
| 8 | **What policy decision was made?** | `ExecutionTrace.decision_record_id` links directly to `AgentDecisionRecord` containing composite utility, confidence rating, and categorical `ReasonCode`s. |
| 9 | **What runtime action was enforced?** | `ExecutionTrace.enforced_action` captures the `RuntimeAction` (`EXECUTE`, `EXECUTE_WITH_WARNING`, `DEFER`, `REJECT`, `REPLACE`). |
| 10 | **How long did execution take?** | `ExecutionTrace.total_duration_ms` measures end-to-end orchestration latency; `execution_duration_ms` measures raw agent computation time. |
| 11 | **What was the final outcome?** | `ExecutionTrace.final_outcome` records `SUCCESS`, `FAILURE`, `TIMEOUT`, `SECURITY_VIOLATION`, `DEFERRED`, or `REJECTED`. |
| 12 | **Were there any replacement attempts?** | `ExecutionTrace.replacement_count` and `recovery_event_id` track how many fallback agents were dispatched before success or terminal exhaustion. |
| 13 | **Were security threats intercepted?** | `ExecutionTrace.security_event_id` and events with `TraceEventType.SECURITY_VIOLATION` capture blocked prompt injections, jailbreaks, or exfiltration attempts. |
| 14 | **How did execution feedback update trust?** | `TraceEventType.TRUST_UPDATED` records the positive reinforcement or failure penalty applied to the agent's trust profile. |
| 15 | **How did execution feedback update adaptive intelligence?** | `TraceEventType.ADAPTIVE_PROFILE_UPDATED` records rolling domain success rates and EWMA latency updates. |
| 16 | **Can a faculty member or researcher inspect a single trace end-to-end?** | Yes. `GET /api/v1/observability/traces/{trace_id}/summary` returns the complete unified narrative, decision factor breakdown, candidate counts, and chronological event timeline in a single API call. |

---

## 3. Data Models (`backend/app/models/observability.py`)

### `ExecutionTrace`
- Root audit entity capturing one end-to-end orchestration step.
- Relational foreign keys to `Task`, `SubTask`, `Workflow`, `WorkflowStep`, `Agent`, `AgentDecisionRecord`, `ExecutionTelemetry`, `RecoveryEvent`, and `SecurityEvent`.
- Indexed by `task_id`, `workflow_id`, `workflow_step_id`, `selected_agent_id`, `status`, `final_outcome`, and `started_at`.

### `ExecutionTraceEvent`
- Chronological time-series entries with:
  - `trace_id` (foreign key with cascade delete)
  - `event_type` (`TraceEventType`)
  - `severity` (`INFO`, `WARNING`, `ERROR`, `CRITICAL`)
  - `timestamp` (UTC)
  - `agent_id`, `workflow_step_id`, `decision_record_id`
  - `event_message` (human-readable narrative)
  - `duration_ms` (elapsed time for timed steps)
  - `event_metadata` (structured JSON payload)

---

## 4. REST API Reference (`/api/v1/observability`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/observability/health` | Verifies engine operational status. |
| `GET` | `/api/v1/observability/traces` | Queries execution traces with multi-factor filters (`agent_id`, `workflow_id`, `status`, `final_outcome`). |
| `GET` | `/api/v1/observability/traces/{trace_id}` | Retrieves full raw trace entity. |
| `GET` | `/api/v1/observability/traces/{trace_id}/events` | Retrieves ordered chronological time-series events for the trace. |
| `GET` | `/api/v1/observability/traces/{trace_id}/summary` | Returns comprehensive, UI-optimized explainable summary and event timeline. |
| `GET` | `/api/v1/observability/agents/{agent_id}/history` | Aggregates execution history and statistics for a specific agent. |
| `GET` | `/api/v1/observability/statistics` | Returns system-wide execution success rates, replacement frequency, approval rates, and latency averages. |
