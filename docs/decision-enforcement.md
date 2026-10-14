# Day 13 — Decision Enforcement & Closed-Loop Runtime Control

## 1. Executive Summary & Research Significance

In autonomous multi-agent systems, intelligent evaluation alone is insufficient. Day 12 answered the question:
> *"What should the system decide about this candidate agent?"*

Day 13 answers:
> *"What does the runtime actually DO with that decision, and how does the execution outcome inform future policy?"*

The **Decision Enforcement & Closed-Loop Runtime Control** layer (`DecisionEnforcer`, `RuntimeAction`, `DecisionService.record_feedback`) bridges intelligence and execution:
1. **Centralized Decision Enforcement**: Converts abstract decision outcomes into typed runtime directives (`EXECUTE`, `EXECUTE_WITH_WARNING`, `DEFER`, `REJECT`, `REPLACE`).
2. **Controlled Re-Evaluation & Replacement Loops**: Ensures that replaced agents are disqualified while candidate replacements pass through the full `UnifiedDecisionEngine` pipeline, protected against infinite loops by `max_replacement_attempts`.
3. **Closed Feedback Control**: Seamlessly links `AgentDecisionRecord` with `ExecutionTelemetry` and real-world outcomes (`SUCCESS`, `FAILURE`, `TIMEOUT`, `SECURITY_VIOLATION`), automatically updating Trust, Risk, and Adaptive Intelligence models so future decisions improve.

---

## 2. System Architecture & Closed-Loop Control Lifecycle

```mermaid
flowchart TD
    A[Workflow Step Ready] --> B[Candidate Discovery]
    B --> C[Unified Intelligent Decision Engine]
    
    C --> D[AgentDecisionRecord Generated]
    D --> E[DecisionEnforcer Layer]
    
    E --> F{Runtime Action}
    
    F -- EXECUTE --> G[Standard Execution]
    F -- EXECUTE_WITH_WARNING --> H[Heightened Monitoring Execution]
    F -- DEFER --> I[Safely Deferred / Escalated]
    F -- REJECT --> J[Execution Blocked]
    F -- REPLACE --> K[Re-evaluate Replacement Candidate]
    
    K --> C
    
    G & H --> L[Runtime Monitoring & Telemetry]
    L --> M[Execution Outcome Observation]
    
    M --> N1[Trust Profile Update]
    M --> N2[Risk Model Update]
    M --> N3[Adaptive Intelligence Update]
    M --> N4[Decision Feedback Ingestion]
    
    N1 & N2 & N3 --> O[Refined Knowledge Base]
    O -. Future Candidate Selection .-> C
```

---

## 3. Decision vs. Enforcement vs. Execution vs. Outcome

| Layer | Component | Responsibility | Examples / States |
|---|---|---|---|
| **Intelligence** | `UnifiedDecisionEngine` | Evaluates multi-factor utility $U(A)$ and policy compliance | `APPROVE`, `APPROVE_WITH_WARNING`, `DEFER`, `REJECT`, `REQUIRE_REPLACEMENT` |
| **Control / Policy** | `DecisionEnforcer` | Converts decision state into runtime control directives | `EXECUTE`, `EXECUTE_WITH_WARNING`, `DEFER`, `REJECT`, `REPLACE` |
| **Execution** | `RuntimeOrchestrator` | Executes security screening, invokes agent, captures attempts | `RUNNING`, `WorkflowStepAttempt` |
| **Outcome / Feedback** | `DecisionService.record_feedback` | Observes empirical result and updates learning feedback | `SUCCESS`, `FAILURE`, `TIMEOUT`, `SECURITY_VIOLATION` |

---

## 4. Enforcement Directives & Control Rules

### 4.1 `EXECUTE` (from `APPROVE`)
- The primary candidate satisfies all hard constraints with high confidence and minimal risk.
- Dispatches agent normally.

### 4.2 `EXECUTE_WITH_WARNING` (from `APPROVE_WITH_WARNING`)
- Authorized execution proceeds, but attaches non-critical operational warnings (e.g. elevated risk $>0.45$, degradation trajectory, low sample confidence).
- Sets `heightened_monitoring = True` in telemetry and execution metadata.

### 4.3 `DEFER` (from `DEFER`)
- The candidate does not have sufficient sample confidence for a critical complexity task.
- Halts execution safely; prevents silent failure. Exposes re-evaluation path bounded by `max_deferral_retries`.

### 4.4 `REJECT` (from `REJECT`)
- No candidates passed hard constraints (missing capabilities, inactive/busy, critical risk $\ge 0.70$, zero-trust violation).
- Execution blocked immediately with categorical reason codes.

### 4.5 `REPLACE` (from `REQUIRE_REPLACEMENT`)
- Candidate is disqualified or failed during runtime execution.
- Disqualifies current candidate, adds to `excluded_agent_ids`, increments `total_replacements`, and re-evaluates remaining candidate pool through `UnifiedDecisionEngine`.
- Bounded by `max_replacement_attempts` (default: 3) to prevent infinite loops.

---

## 5. Mathematical Metrics & Effectiveness Evaluation

### 5.1 Decision Success Rate
$$\text{Decision Success Rate} = \frac{N_{\text{successful executions}}}{N_{\text{total executed approved decisions}}}$$

### 5.2 Decision Accuracy Rating
$$\text{Accuracy}(D) = \begin{cases}
1.0 & \text{if } D \in \{\text{APPROVE}, \text{APPROVE\_WITH\_WARNING}\} \land \text{Outcome} = \text{SUCCESS} \\
1.0 & \text{if } D = \text{REJECT} \land \text{Outcome} = \text{REJECTED} \\
0.0 & \text{otherwise}
\end{cases}$$

---

## 6. Database Schema Additions (`013_add_decision_enforcement_and_feedback.py`)

### `agent_decision_records` Table Additions:
- `enforced_action` (`String(32)`, index=True)
- `execution_outcome` (`String(32)`, index=True)
- `actual_duration_ms` (`Float`)
- `feedback_recorded` (`Boolean`, default=False, index=True)
- `feedback_recorded_at` (`DateTime(timezone=True)`)
- `feedback_metadata` (`JSON`, default={})

### `execution_telemetry` Table Additions:
- `decision_record_id` (`String(36)`, foreign key referencing `agent_decision_records.id`, ondelete="SET NULL")

---

## 7. REST API Reference

Mounted under `/api/v1/decision`:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/decision/effectiveness` | Retrieve aggregate decision effectiveness and success rate metrics |
| `GET` | `/api/v1/decision/feedback/{decision_id}` | Retrieve real-world execution outcome feedback for a decision record |
| `POST` | `/api/v1/decision/feedback/{decision_id}` | Ingest manual or external execution outcome feedback |
| `POST` | `/api/v1/decision/re-evaluate/{record_id}` | Re-evaluate an existing decision record against current live agent profiles |
| `POST` | `/api/v1/decision/evaluate` | Evaluate candidates and persist decision trace |
| `GET` | `/api/v1/decision/records` | Query historical decision records with filters |
| `GET` | `/api/v1/decision/records/{record_id}` | Retrieve individual decision record snapshot |
| `GET` | `/api/v1/decision/health` | Decision engine and enforcement health check |
