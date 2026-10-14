# Day 12 — Unified Intelligent Decision & Policy Engine

## 1. Executive Summary & Research Motivation

Multi-agent AI platforms require a deterministic, explainable, and policy-driven orchestration decision layer. Prior to Day 12, intelligent evaluation signals were distributed across separate subsystems:
- Real-time mathematical trust scores (`TrustEngine`).
- Dynamic multi-factor risk assessments (`RiskEngine`).
- Zero-trust security screening and prompt injection detection (`SecurityMonitor`).
- Adaptive historical competence and trajectory degradation tracking (`HistoricalAdaptiveEngine`).
- Operational constraints (capabilities, availability, latency SLA, resource costs).

The **Unified Intelligent Decision & Policy Engine** (`app.orchestration.decision_engine`, `app.services.decision_service`, `app.models.decision`) consolidates these discrete telemetry and intelligence streams into a single closed-loop policy evaluation engine. It produces structured decision outcomes (`APPROVE`, `APPROVE_WITH_WARNING`, `DEFER`, `REJECT`, `REQUIRE_REPLACEMENT`), generates human-readable and categorical reason codes, ranks alternative candidates for resilient fallback, and persists immutable decision audit traces (`AgentDecisionRecord`).

---

## 2. System Architecture & Closed-Loop Decision Flow

```mermaid
flowchart TD
    A[Task / Workflow Step Ready] --> B[Discover Candidate Agents]
    B --> C[Unified Intelligent Decision Engine]
    
    subgraph Signal Synthesis
        C --> D1[Trust Engine T_eff]
        C --> D2[Risk Engine Risk]
        C --> D3[Security Monitor Zero-Trust]
        C --> D4[Adaptive Intelligence P_eff & Trend]
        C --> D5[Operational SLA & Capabilities]
    end

    D1 & D2 & D3 & D4 & D5 --> E[Hard Constraints Gateway]
    
    E -- Ineligible --> F[REJECT with Categorical Reason Codes]
    E -- Eligible --> G[Multi-Factor Utility Optimization]
    
    G --> H[Classify Decision Outcome]
    H --> I1[APPROVE: Fully Compliant]
    H --> I2[APPROVE_WITH_WARNING: Elevated Risk / Degradation]
    H --> I3[DEFER: Critical Complexity + Low Confidence]
    
    I1 & I2 --> J[Execute via Runtime Orchestrator]
    I3 --> K[Re-evaluate / Escalate]
    F --> L[Evaluate Fallback Alternatives / Recovery]
    
    J --> M[Persist AgentDecisionRecord Audit Trace]
```

---

## 3. Mathematical Formulation & Policy Rules

### 3.1 Multi-Signal Composite Utility Function

Eligible candidates are ranked using the composite decision utility formulation:

$$U(A) = w_T \cdot T_{\text{eff}} + w_P \cdot P_{\text{eff}} + w_C \cdot C_{\text{match}} + w_L \cdot L_{\text{score}} + w_R \cdot R_{\text{score}} + w_A \cdot A_{\text{score}} - w_{\text{risk}} \cdot \text{Risk} - w_{\text{deg}} \cdot \text{Deg}_{\text{pen}}$$

where:
- **Trust Component**: $T_{\text{eff}} = T_{\text{raw}} \cdot \text{Conf}_T + T_{\text{prior}} \cdot (1 - \text{Conf}_T)$
- **Adaptive Performance**: $P_{\text{eff}} = P_{\text{category}} \cdot \text{Conf}_P + P_{\text{prior}} \cdot (1 - \text{Conf}_P)$
- **Capability Match Ratio**: $C_{\text{match}} = \frac{|\text{Matched Capabilities}|}{|\text{Required Capabilities}|} \in [0.0, 1.0]$
- **Latency SLA Score**: $L_{\text{score}} = \text{clamp}\left(1.0 - \frac{\text{Latency} - \text{Target}}{\text{Max} - \text{Target}}, 0.0, 1.0\right)$
- **Resource Efficiency**: $R_{\text{score}} \in [0.0, 1.0]$
- **Availability**: $A_{\text{score}} = 1.0 \text{ if AVAILABLE else } 0.0$
- **Dynamic Risk Penalty**: $w_{\text{risk}} \cdot \text{Risk}$
- **Degradation Penalty**: $w_{\text{deg}} \cdot \text{Deg}_{\text{pen}}(\text{TrendStatus})$

### 3.2 Weight Configuration (`DecisionConfig`)
$$\sum w_{\text{positive}} = w_T (0.25) + w_P (0.25) + w_C (0.15) + w_L (0.10) + w_R (0.05) + w_A (0.05) + w_{\text{risk}} (0.15) = 1.00$$
$$w_{\text{degradation}} = 0.15$$

Degradation penalty map $\text{Deg}_{\text{pen}}$:
- $\text{IMPROVING} \implies 0.0$
- $\text{STABLE} \implies 0.0$
- $\text{DEGRADING} \implies 0.15$
- $\text{SEVERELY\_DEGRADING} \implies 0.35$

---

## 4. Hard Constraints vs. Soft Preferences

### Hard Constraints (Disqualification Gate)
A candidate is immediately assigned state `REJECT` if:
1. Missing any required capability ($C_{\text{match}} < 1.0 \implies \text{MISSING\_CAPABILITY}$).
2. Agent is `INACTIVE` ($\implies \text{AGENT\_INACTIVE}$).
3. Agent is `BUSY` / `UNAVAILABLE` ($\implies \text{AGENT\_UNAVAILABLE}$).
4. Agent is `SUSPICIOUS`, `COMPROMISED`, or `BLOCKED` ($\implies \text{SECURITY\_POLICY\_VIOLATION}$).
5. Dynamic risk score $\ge 0.70$ ($\implies \text{HIGH\_RISK}$).
6. Effective trust $< \text{Trust Floor}$ ($\implies \text{TRUST\_FLOOR\_VIOLATION}$).
7. Agent average latency exceeds maximum SLA ceiling ($\implies \text{LATENCY\_SLA\_VIOLATION}$).
8. Agent is explicitly excluded during retry/replacement ($\implies \text{EXCLUDED\_AGENT}$).

### Soft Preferences (Optimization & Ranking)
Eligible candidates are ranked by:
1. Multi-factor utility score $U(A)$ (descending).
2. Effective trust score $T_{\text{eff}}$ (descending).
3. Effective domain performance $P_{\text{eff}}$ (descending).
4. Deterministic Agent UUID tie-breaker (ascending).

---

## 5. Decision Outcomes & Explainability

### 5.1 Outcome States (`DecisionState`)
- **`APPROVE`**: Candidate satisfies all hard constraints and has zero operational warnings.
- **`APPROVE_WITH_WARNING`**: Candidate is eligible, but has non-critical warnings (e.g. moderate risk $>0.45$, degrading trend trajectory, low sample confidence $<0.25$, or latency near SLA ceiling).
- **`DEFER`**: Critical task complexity combined with near-zero sample confidence ($<0.15$).
- **`REJECT`**: No candidates passed hard constraints.
- **`REQUIRE_REPLACEMENT`**: The primary candidate failed or triggered security breaches; a fallback candidate is selected.

### 5.2 Structured Reason Codes (`ReasonCode`)
`HIGH_TRUST`, `LOW_RISK`, `CAPABILITY_MATCH`, `HIGH_HISTORICAL_PERFORMANCE`, `LOW_CONFIDENCE`, `HIGH_RISK`, `SECURITY_POLICY_VIOLATION`, `AGENT_UNAVAILABLE`, `AGENT_INACTIVE`, `SEVERE_DEGRADATION`, `LATENCY_SLA_VIOLATION`, `TRUST_FLOOR_VIOLATION`, `MISSING_CAPABILITY`, `EXCLUDED_AGENT`.

---

## 6. Auditability & Decision Traces (`AgentDecisionRecord`)

Each policy evaluation generates an immutable audit record containing:
- `task_id`, `workflow_id`, `workflow_step_id`, `selected_agent_id`.
- `decision`, `policy_status`, `decision_score`, `confidence`.
- `candidate_count`, `eligible_count`.
- `candidate_snapshot`, `rejected_snapshot`, `alternatives_snapshot`.
- `reason_codes`, `component_scores`, `policy_snapshot`, `warnings`, `explanation`.

---

## 7. REST API Reference

Mounted under `/api/v1/decision`:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/decision/evaluate` | Evaluate candidates against unified policy, produce explainable decision and ranked alternatives |
| `GET` | `/api/v1/decision/records` | Query historical decision trace audit records with filters |
| `GET` | `/api/v1/decision/records/{record_id}` | Retrieve individual decision audit record snapshot |
| `GET` | `/api/v1/decision/health` | Decision engine subsystem health check |
