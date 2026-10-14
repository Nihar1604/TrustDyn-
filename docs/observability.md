# Day 10 — Observability, Execution Telemetry & System Monitoring

## 1. Overview & Research Motivation

In autonomous, trust-aware multi-agent orchestration architectures, runtime execution involves continuous stochastic decisions:
- Task decomposition into directed acyclic graphs (DAGs).
- Multi-factor utility ranking and dynamic agent selection.
- Zero-trust security screening (pre-execution and post-execution).
- Mathematical trust and dynamic risk scoring updates.
- Autonomous failure classification, retries, and agent replacements.

Without a granular observability layer, system performance cannot be empirically validated, debugged, or benchmarked. 

The **Observability & Execution Telemetry Subsystem** (`app.services.telemetry_service`, `app.services.metrics_service`, `app.models.telemetry`) establishes an immutable, structured measurement pipeline that records every attempt and enables rigorous academic evaluation.

---

## 2. Telemetry Flow Architecture

```mermaid
flowchart TD
    A[Runtime Step Invocation] --> B[Capture Initial Trust & Risk Snapshot]
    B --> C[TelemetryService.start_execution]
    C --> D{Pre-Execution Security Check}
    D -->|Violation| E[TelemetryService.fail_execution SECURITY_VIOLATION]
    D -->|Passed| F[Agent Instance Execution]
    F -->|Exception / Error| G[TelemetryService.fail_execution FAILED]
    F -->|Execution Success| H{Post-Execution Security Check}
    H -->|Violation| I[TelemetryService.fail_execution SECURITY_VIOLATION]
    H -->|Passed| J[TelemetryService.complete_execution SUCCESS]
    E --> K[RecoveryManager Decides Strategy]
    G --> K
    I --> K
    K --> L[TelemetryService.record_recovery]
    J --> M[Step Finalized & System Metrics Aggregated]
    L --> M
```

---

## 3. Difference Between Logs, Audit Events, and Execution Telemetry

| Dimension | Application Logs | Audit Events (`SecurityEvent`, `RecoveryEvent`) | Execution Telemetry (`ExecutionTelemetry`) |
| :--- | :--- | :--- | :--- |
| **Purpose** | Real-time debugging and console tracing | High-stakes security infractions and recovery actions | Holistic, multi-dimensional execution attempt data |
| **Structure** | Unstructured or semi-structured text | Categorical event-specific relational models | Comprehensive relational metrics record per attempt |
| **Queryability** | Text search (grep, log aggregators) | Relational SQL by workflow/step/agent | Relational SQL aggregation with time-window filtering |
| **Research Value** | Low (non-quantifiable) | Medium (incident audit) | High (empirical benchmarking & statistical analysis) |

---

## 4. Execution Telemetry Entity (`ExecutionTelemetry`)

Every execution attempt produces a row in the `execution_telemetry` table (Migration `010`):

- **Foreign Keys**: `workflow_id`, `workflow_step_id`, `task_id`, `subtask_id`, `agent_id`, `replacement_agent_id`, `security_event_id`, `recovery_event_id`.
- **Lifecycle & Outcome**: `attempt_number`, `status` (`RUNNING`, `SUCCESS`, `FAILED`, `TIMEOUT`, `SECURITY_VIOLATION`), `outcome` (`SUCCESS`, `FAILURE`, `SECURITY_VIOLATION`, `TIMEOUT`), `started_at`, `completed_at`, `duration_ms`.
- **Execution-Time Snapshots**:
  - `trust_score_at_execution`: Effective trust score snapshot when assigned.
  - `trust_confidence_at_execution`: Statistical confidence score snapshot.
  - `risk_score_at_execution`: Multi-factor dynamic risk score snapshot.
  - `risk_level_at_execution`: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
- **Candidate Selection Rationale**: `selected_agent_reason`, `selection_utility`, `selection_snapshot` (full ranking breakdown JSON).
- **Resilience Tracking**: `was_retry`, `was_replacement`, `replacement_count`, `failure_type`, `recovery_strategy`, `recovery_status`.
- **Security Observations**: `security_checked`, `security_violation_detected`.
- **Diagnostic Metrics**: `cpu_usage`, `memory_usage`, `token_usage`, `input_size`, `output_size`, `error_type`, `error_message`, `telemetry_metadata` (JSON).

---

## 5. System-Wide Observability Metrics & Mathematical Formulas

The `MetricsService` computes core performance and resilience indicators via SQL aggregations:

### 1. Success Rate
$$\text{Success Rate} = \frac{N_{\text{successful}}}{N_{\text{total}}}$$

### 2. Failure Rate
$$\text{Failure Rate} = \frac{N_{\text{failed}}}{N_{\text{total}}}$$

### 3. Average Latency
$$\mu_{\text{latency}} = \frac{1}{N_{\text{total}}} \sum_{i=1}^{N_{\text{total}}} \text{duration\_ms}_i$$

### 4. Retry Rate
$$\text{Retry Rate} = \frac{N_{\text{retried}}}{N_{\text{total}}}$$

### 5. Replacement Rate
$$\text{Replacement Rate} = \frac{N_{\text{replaced}}}{N_{\text{total}}}$$

### 6. Security Violation Rate
$$\text{Security Violation Rate} = \frac{N_{\text{security\_violations}}}{N_{\text{total}}}$$

### 7. Recovery Success Rate
$$\text{Recovery Success Rate} = \frac{N_{\text{successful\_recoveries}}}{N_{\text{recovery\_attempts}}}$$

---

## 6. REST API Reference

The Observability API router is mounted under `/api/v1/telemetry`:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/telemetry/executions` | Paginated telemetry records with filtering (`agent_id`, `workflow_id`, `status`, `outcome`, `was_retry`, `was_replacement`, `start_time`, `end_time`) |
| `GET` | `/api/v1/telemetry/executions/{execution_id}` | Detailed execution telemetry record |
| `GET` | `/api/v1/telemetry/workflows/{workflow_id}` | Chronological execution telemetry for a specific workflow |
| `GET` | `/api/v1/telemetry/agents/{agent_id}` | Execution telemetry history for a specific agent |
| `GET` | `/api/v1/telemetry/metrics` | System-wide aggregate execution, latency, resilience, and security metrics with optional time filters |
| `GET` | `/api/v1/telemetry/agents/{agent_id}/metrics` | Granular performance, reliability, trust, and risk metrics for an individual agent |
| `GET` | `/api/v1/telemetry/health` | Observability subsystem operational health check |

---

## 7. Research Significance & Empirical Hypotheses

The telemetry foundation directly enables the empirical validation of core research hypotheses:

1. **Trust-Performance Correlation**: Does higher mathematical trust correlate with lower empirical failure rates?
2. **Resilience Optimization**: How much does autonomous dynamic replacement improve end-to-end workflow completion rates compared to static assignment?
3. **Security-Performance Trade-off**: Does zero-trust pre/post security screening introduce measurable latency overhead?
4. **Agent Degradation Modeling**: Can time-series execution telemetry detect gradual model drift or resource exhaustion before catastrophic failure occurs?
