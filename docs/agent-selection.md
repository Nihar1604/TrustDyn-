# Dynamic Trust-Aware Agent Selection Engine

This document details the architecture, mathematical utility formulation, eligibility filtering pipeline, policy modifiers, and audit trails for the **Dynamic Trust-Aware Agent Selection Engine** implemented in **Day 6** of the **Trust-Aware Dynamic Multi-Agent Orchestration Platform**.

---

## 1. Core Principle & Architecture

In multi-agent AI systems, assigning subtasks simply to "the first available agent" or "the agent with the highest nominal trust" causes suboptimal performance, vulnerabilities, and bottlenecks. 

The **Dynamic Agent Selection Engine** evaluates candidates through a two-stage process:
1. **Hard Eligibility Filtering**: Enforces strict constraints on capabilities, operational lifecycle state, availability, security clearance, latency SLAs, and minimum trust floors.
2. **Multi-Factor Utility Optimization**: Ranks eligible candidates via a configurable weighted utility function combining effective trust (weighted by sample confidence), capability coverage, historical success rate, security compliance, latency, cost efficiency, and availability.

```mermaid
flowchart TD
    Req([Subtask / Selection Request]) --> Policy["1. Policy & Requirement Resolution"]
    Policy --> Filter["2. Hard Eligibility Filtering"]
    
    subgraph Eligibility_Filters ["Eligibility Gateways"]
        CapFilter["Capability Match Check (>= 1 match)"]
        StatusFilter["Lifecycle Status (Must be ACTIVE)"]
        AvailFilter["Availability (Must be AVAILABLE)"]
        SecFilter["Security Clearance (Reject SUSPICIOUS/COMPROMISED)"]
        LatFilter["Latency SLA Constraint (lat <= max_latency)"]
        TrustFilter["Trust Floor Check (T_eff >= min_trust)"]
        
        Filter --> CapFilter
        Filter --> StatusFilter
        Filter --> AvailFilter
        Filter --> SecFilter
        Filter --> LatFilter
        Filter --> TrustFilter
    end
    
    CapFilter -->|Pass| Eval["3. Multi-Factor Scoring Engine"]
    StatusFilter -->|Pass| Eval
    AvailFilter -->|Pass| Eval
    SecFilter -->|Pass| Eval
    LatFilter -->|Pass| Eval
    TrustFilter -->|Pass| Eval
    
    subgraph MultiFactor_Utility ["Multi-Factor Utility Computation"]
        TrustComp["Effective Trust: T_eff = T * Conf + T_base * (1 - Conf)"]
        CapComp["Capability Ratio: |A ∩ R| / |R|"]
        SuccComp["Smoothed Success Rate: (S + 1) / (N + 2)"]
        SecComp["Security Score: TRUSTED (1.0) / NORMAL (0.85)"]
        LatComp["Normalized Latency SLA Score"]
        CostComp["Resource / Cost Efficiency Score"]
        AvailComp["Availability Status Score"]
        
        Eval --> TrustComp
        Eval --> CapComp
        Eval --> SuccComp
        Eval --> SecComp
        Eval --> LatComp
        Eval --> CostComp
        Eval --> AvailComp
    end
    
    TrustComp --> Rank["4. Deterministic Ranking & Tie-Breaking"]
    CapComp --> Rank
    SuccComp --> Rank
    SecComp --> Rank
    LatComp --> Rank
    CostComp --> Rank
    AvailComp --> Rank
    
    Rank --> Best["5. Optimal Agent Selection & Explanation"]
    Best --> StepAssign[("WorkflowStep.selected_agent_id Assignment")]
    Best --> AuditEvent[("agent_selection_events Audit Log")]
```

---

## 2. Mathematical Utility Formulation

Eligible candidate agents are ranked according to their composite utility score:

$$\text{Utility}(A) = w_{\text{trust}} \cdot T_{\text{eff}}(A) + w_{\text{cap}} \cdot C_{\text{cap}}(A) + w_{\text{succ}} \cdot C_{\text{succ}}(A) + w_{\text{sec}} \cdot C_{\text{sec}}(A) + w_{\text{lat}} \cdot C_{\text{lat}}(A) + w_{\text{cost}} \cdot C_{\text{cost}}(A) + w_{\text{avail}} \cdot C_{\text{avail}}(A)$$

$$\sum_{i} w_i = 1.0$$

### Component Scoring Details:

| Component | Default Weight | Formula / Description |
| :--- | :--- | :--- |
| **Effective Trust ($T_{\text{eff}}$)** | $0.45$ | Confidence-weighted trust: $T(A) \cdot \text{Conf}(A) + T_{\text{base}} \cdot (1 - \text{Conf}(A))$ |
| **Capability Coverage ($C_{\text{cap}}$)** | $0.20$ | Normalized match ratio: $\frac{|\text{agent.capabilities} \cap \text{required}|}{|\text{required}|}$ |
| **Historical Success ($C_{\text{succ}}$)** | $0.10$ | Laplace-smoothed historical success rate: $\frac{N_{\text{success}} + 1}{N_{\text{total}} + 2}$ |
| **Security Score ($C_{\text{sec}}$)** | $0.10$ | `TRUSTED` $\rightarrow 1.0$, `NORMAL` $\rightarrow 0.85$, `SUSPICIOUS` $\rightarrow 0.30$, `COMPROMISED` $\rightarrow 0.0$ |
| **Latency SLA ($C_{\text{lat}}$)** | $0.10$ | Normalized score: $\text{clamp}\Big(1.0 - \frac{\text{lat} - \text{lat}_{\text{target}}}{\text{lat}_{\text{max}} - \text{lat}_{\text{target}}}, 0.0, 1.0\Big)$ |
| **Cost Efficiency ($C_{\text{cost}}$)** | $0.03$ | Normalized resource and token budget efficiency |
| **Availability Rating ($C_{\text{avail}}$)** | $0.02$ | `AVAILABLE` $\rightarrow 1.0$, `BUSY` $\rightarrow 0.2$, `OFFLINE` $\rightarrow 0.0$ |

---

## 3. Dynamic Selection Policies

The engine includes configurable execution policies that dynamically adapt utility weights based on task characteristics:

| Policy | Target Scenario | Key Weight Adjustments |
| :--- | :--- | :--- |
| `BALANCED` | Standard production workflows | Base weights ($w_{\text{trust}}=0.45, w_{\text{cap}}=0.20, \dots$) |
| `CRITICAL_SECURITY` | Critical complexity & security tasks | Elevated $w_{\text{trust}}=0.45, w_{\text{sec}}=0.20$, min trust floor $0.70$ |
| `LATENCY_SENSITIVE` | Real-time & urgent subtasks | Elevated $w_{\text{lat}}=0.25, w_{\text{avail}}=0.05$ |
| `COST_SENSITIVE` | Background & batch workloads | Elevated $w_{\text{cost}}=0.25$ |
| `RESEARCH_SPECIALIZED` | Multi-capability research tasks | Elevated $w_{\text{cap}}=0.30, w_{\text{trust}}=0.40$ |

---

## 4. Deterministic Tie-Breaking Rules

If multiple candidates yield near-identical utility scores, selection resolves deterministically through prioritized tiers:
1. **Eligibility status** (`eligible == True` precedes `False`)
2. **Utility score** (higher is better)
3. **Security score** (higher is better)
4. **Effective trust** (higher is better)
5. **Trust estimation confidence** (higher is better)
6. **Historical success rate** (higher is better)
7. **Latency score** (higher is better)
8. **Agent UUID** (lexicographic tie-breaker)

---

## 5. REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/selection/select` | Evaluate candidates, select best agent, assign `WorkflowStep.selected_agent_id`, and log audit event |
| `POST` | `/api/v1/selection/rank` | Rank candidates against requirements without mutating workflow or step state |
| `POST` | `/api/v1/selection/workflows/{wf_id}/steps/{step_id}` | Direct endpoint to select and assign best agent to a workflow step |
| `GET` | `/api/v1/selection/workflows/{wf_id}/steps/{step_id}` | Retrieve selection decision snapshot and ranking breakdown for a step |
| `GET` | `/api/v1/selection/agents/{agent_id}/score` | Retrieve current normalized selection metrics and effective trust for an agent |
| `POST` | `/api/v1/selection/agents/{agent_id}/explain` | Evaluate an individual agent against requirements and provide explainability rationale |
| `GET` | `/api/v1/selection/metrics` | Retrieve aggregate research evaluation metrics across all selections |

---

## 6. Selection Audit Events

Every selection decision is logged in PostgreSQL in the `agent_selection_events` table:
```json
{
  "workflow_id": "wf-001",
  "workflow_step_id": "step-001",
  "selected_agent_id": "agent-001",
  "selected_agent_name": "ResearchAgent",
  "utility_score": 0.913,
  "selection_reason": "Selected 'ResearchAgent' with highest multi-factor utility score (0.913)...",
  "candidate_count": 5,
  "ranking_snapshot": [...]
}
```
