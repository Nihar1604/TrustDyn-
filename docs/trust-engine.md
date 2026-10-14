# Mathematical Trust Engine & Audit System

This document details the architecture, mathematical formulations, component scoring, time-decay mechanics, and auditable history of the **Trust Engine** implemented in **Day 5** of the **Trust-Aware Dynamic Multi-Agent Orchestration Platform**.

---

## 1. Core Principle & Architecture

In decentralized and dynamic multi-agent systems, **agents must not be trusted simply because they are registered**. Instead, trustworthiness is dynamically earned, continuously evaluated, and mathematically updated based on observable task performance, reliability, latency, consistency, resource consumption, and security behavior.

```mermaid
flowchart TD
    TaskExec([Agent Executes Task / Workflow Step]) --> Obs["Trust Observation Ingestion"]
    
    subgraph MultiFactor_Evaluation ["1. Component Metric Evaluation"]
        Success["Task Success Ratio (Laplace Smoothed)"]
        Reliability["Reliability (Failure & Timeout Weighted)"]
        Consistency["Outcome Consistency (Variance Metric)"]
        Latency["Latency SLA Normalization"]
        Security["Security Policy Compliance"]
        Resource["Resource Quota Efficiency"]
        
        Obs --> Success
        Obs --> Reliability
        Obs --> Consistency
        Obs --> Latency
        Obs --> Security
        Obs --> Resource
    end
    
    subgraph Composite_Scoring ["2. Composite Performance & Penalty Engine"]
        PTask["Composite Performance Score P_task = Σ w_i * C_i"]
        Penalties["Penalty Engine (Failures, Timeouts, Security Violations)"]
        TimeDecay["Inactivity Time-Decay δ_time(t)"]
        
        Success --> PTask
        Reliability --> PTask
        Consistency --> PTask
        Latency --> PTask
        Security --> PTask
        Resource --> PTask
        
        Obs --> Penalties
        Obs --> TimeDecay
    end
    
    subgraph Mathematical_Update ["3. Mathematical Trust Update"]
        Formula["T_t = clamp(α * T_{t-1} + (1 - α) * P_task - δ, 0.0, 1.0)"]
        Confidence["Sample Confidence = 1 - exp(-N / k)"]
        Classification["Trust Level Classification (CRITICAL → VERY_HIGH)"]
        
        PTask --> Formula
        Penalties --> Formula
        TimeDecay --> Formula
        Formula --> Confidence
        Formula --> Classification
    end
    
    subgraph Persistence_Audit ["4. Transactional Persistence & Audit Trail"]
        ProfileStore[("agent_trust_profiles Table")]
        EventStore[("agent_trust_events Table")]
        AgentSync[("agents.trust_score Sync")]
        
        Classification --> ProfileStore
        Classification --> EventStore
        Classification --> AgentSync
    end
    
    subgraph Future_Consumer ["5. Future Phase Consumers"]
        AgentSelection["Future Agent Selection Engine (Day 6)"]
        SecurityMonitor["Future Security & Risk Monitor (Day 9)"]
        
        ProfileStore -.-> AgentSelection
        EventStore -.-> SecurityMonitor
    end
```

---

## 2. Mathematical Formulations

### Primary Trust Update Formula
The dynamic trust score $T_t$ is computed using an exponential moving average formulation with explicit penalty and time-decay terms:

$$T_t = \text{clamp}\Big(\alpha \cdot T_{t-1} + (1 - \alpha) \cdot P_{\text{task}} - \big(\delta_{\text{event}} + \delta_{\text{time}}(t)\big), \, 0.0, \, 1.0\Big)$$

where:
- $T_{t-1}$: Previous trust score (initialized to $T_0 = 0.70$ cold-start baseline)
- $\alpha = 0.70$: Memory retention factor balancing historical trust against recent performance
- $P_{\text{task}}$: Composite performance score of the current observation
- $\delta_{\text{event}}$: Event-based penalty (failures, timeouts, security violations)
- $\delta_{\text{time}}(t)$: Time-decay penalty for inactive agents

---

### Multi-Factor Performance Formulation ($P_{\text{task}}$)
The composite performance score aggregates 6 normalized components ($C_i \in [0.0, 1.0]$):

$$P_{\text{task}} = w_1 \cdot C_{\text{success}} + w_2 \cdot C_{\text{rel}} + w_3 \cdot C_{\text{cons}} + w_4 \cdot C_{\text{lat}} + w_5 \cdot C_{\text{sec}} + w_6 \cdot C_{\text{res}}$$

| Component | Default Weight | Formula / Evaluation |
| :--- | :--- | :--- |
| **Task Success ($C_{\text{success}}$)** | $0.30$ | Ratio of successful completions over total attempts: $\frac{N_{\text{success}}}{N_{\text{total}}}$ |
| **Reliability ($C_{\text{rel}}$)** | $0.20$ | Weighted completion ratio with $1.5\times$ penalty for timeouts: $\frac{N_{\text{success}}}{N_{\text{success}} + N_{\text{fail}} + 1.5 \cdot N_{\text{timeout}}}$ |
| **Consistency ($C_{\text{cons}}$)** | $0.15$ | Outcome stability across recent executions: $1.0 - \sigma(\text{outcomes})$ |
| **Latency ($C_{\text{lat}}$)** | $0.10$ | Normalized SLA compliance: $\text{clamp}\Big(1.0 - \frac{\text{lat} - \text{lat}_{\text{target}}}{\text{lat}_{\text{max}} - \text{lat}_{\text{target}}}, 0.0, 1.0\Big)$ |
| **Security Compliance ($C_{\text{sec}}$)** | $0.20$ | $1.0$ (Clean), $0.85$ (Warning), $0.40$ (Violation/Breach) |
| **Resource Efficiency ($C_{\text{res}}$)** | $0.05$ | Evaluates CPU %, Memory MB, and Token budget bounds |

$$\sum_{i=1}^6 w_i = 1.0$$

---

### Inactivity Time-Decay ($\delta_{\text{time}}(t)$)
Agents that remain idle experience bounded exponential trust decay:

$$\delta_{\text{time}}(t) = \lambda \cdot \Big(1 - e^{-\frac{\Delta t}{\tau}}\Big)$$

- $\Delta t$: Elapsed seconds since last update
- $\lambda = 0.05$: Maximum time-decay contribution factor
- $\tau = 86400\,\text{s}$ ($24\,\text{hours}$): Decay half-life parameter

---

### Sample-Count Estimation Confidence
Confidence quantifies statistical certainty in the agent's trust rating:

$$\text{Confidence}(N) = 1 - e^{-\frac{N}{k}}$$

- $N$: Sample observation count
- $k = 20.0$: Scaling factor (at $N=0$, $\text{conf}=0.0$; at $N=20$, $\text{conf}\approx 0.63$; at $N=100$, $\text{conf}>0.99$)

---

### Categorical Trust Tiers
| Range | Trust Level | Operational Meaning |
| :--- | :--- | :--- |
| $0.85 \le T \le 1.00$ | `VERY_HIGH` | Highly trusted agent with strong verified historical track record |
| $0.70 \le T < 0.85$ | `HIGH` | Reliable agent eligible for production workflows and standard tasks |
| $0.50 \le T < 0.70$ | `MODERATE` | Moderate confidence; may require secondary verification |
| $0.30 \le T < 0.50$ | `LOW` | High failure rate or elevated latency; candidate for demotion |
| $0.00 \le T < 0.30$ | `CRITICAL` | Severe security violation or unreliability; restricted from routing |

---

## 3. REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/trust/agents` | List trust profiles, scores, component ratings, and confidence across all agents |
| `GET` | `/api/v1/trust/agents/{agent_id}` | Retrieve specific agent's persistent trust profile |
| `GET` | `/api/v1/trust/agents/{agent_id}/history` | Retrieve chronologically ordered audit log of trust transitions |
| `POST` | `/api/v1/trust/agents/{agent_id}/update` | Ingest task execution observation, update trust profile, and log audit event |
| `POST` | `/api/v1/trust/agents/{agent_id}/recalculate`| Evaluate inactivity time-decay and recalculate score |

---

## 4. Integration with Future Day 6 Agent Selection Engine

The Trust Engine provides a clean programmatic interface for the upcoming **Agent Selection Engine**:
```python
# Query candidate agents with trust profiles
profiles = trust_service.list_trust_profiles(db)
# Day 6 Selection Engine ranks by: f(Capability Match, Trust Score, Confidence, Cost, Latency)
```
