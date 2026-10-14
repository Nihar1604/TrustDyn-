# Day 11 — Adaptive Learning & Historical Intelligence Engine

## 1. Executive Summary & Research Motivation

In dynamic multi-agent orchestration systems, agents exhibit heterogeneous performance across distinct task domains, operational conditions, and workloads. Prior to Day 11, agent selection was driven by:
- Static capability matches.
- Real-time mathematical trust scores.
- Dynamic risk assessments.

However, an agent that excels at code generation might perform poorly on complex research synthesis or data analysis. Furthermore, agents may suffer performance drift, gradual memory leaks, or behavioral degradation over time.

The **Adaptive Learning & Historical Intelligence Engine** (`app.orchestration.adaptive_engine`, `app.services.adaptive_service`, `app.models.adaptive`) establishes a persistent learning layer that aggregates empirical execution telemetry, maintains domain-specific and capability-specific performance profiles, detects behavioral trajectory trends, applies exponential recency decay weighting, and produces explainable recommendations.

---

## 2. System Architecture & Information Flow

```mermaid
flowchart TD
    A[Runtime Execution Attempt] --> B[TelemetryService.complete / fail]
    B --> C[ExecutionTelemetry Relational Record]
    C --> D[AdaptiveService.update_agent_performance]
    D --> E[HistoricalAdaptiveEngine]
    E --> F[Compute Time-Weighted Multi-Factor Score]
    E --> G[Detect Trajectory Delta & Degradation]
    E --> H[Apply Confidence Scaling & Cold-Start Prior]
    F --> I[AgentPerformanceProfile Database Upsert]
    G --> I
    H --> I
    I --> J[Adaptive Recommendation API /api/v1/adaptive/recommend]
    I --> K[Dynamic Selection Engine Selection Utility]
```

---

## 3. Mathematical Foundations

### 3.1 Time-Weighted Recency Decay
Older executions must not exert equal weight as recent observations. The engine calculates an exponential decay weight for each telemetry observation $i$:

$$w_i = \exp\left(-\frac{\Delta t_i}{\tau}\right)$$

where:
- $\Delta t_i = \text{age of observation } i \text{ in hours}$.
- $\tau = \text{recency\_decay\_tau\_hours} = 24.0\text{ hours}$.

Total effective weight across $N$ observations:

$$W = \sum_{i=1}^N w_i$$

---

### 3.2 Historical Performance Formulation
The raw historical performance score $P_{\text{raw}}$ evaluates 6 normalized component dimensions:

$$P_{\text{raw}} = w_{\text{succ}} \cdot S + w_{\text{rel}} \cdot R + w_{\text{sec}} \cdot C_{\text{sec}} + w_{\text{recov}} \cdot C_{\text{recov}} + w_{\text{lat}} \cdot L + w_{\text{eff}} \cdot E$$

Default configuration weights:
- $w_{\text{succ}} = 0.35$ (Correctness & functional completion)
- $w_{\text{rel}} = 0.20$ (Reliability: absence of failures or timeouts)
- $w_{\text{sec}} = 0.20$ (Security compliance: zero security breaches)
- $w_{\text{recov}} = 0.10$ (Autonomous completion without retries or replacements)
- $w_{\text{lat}} = 0.10$ (Wall-clock execution duration vs SLA targets)
- $w_{\text{eff}} = 0.05$ (Resource & computational efficiency)

$$\sum w_j = 1.0$$

---

### 3.3 Statistical Confidence & Bayesian Cold-Start Adjustment
To prevent cold-start distortion where an agent with 1 single successful execution outranks a battle-tested agent with 100 executions, the engine computes statistical confidence:

$$\text{Confidence}(N) = 1 - \exp\left(-\frac{N}{k}\right)$$

where $k = 10.0$ observations.

The final performance score blends the observed empirical score with a neutral Bayesian prior score ($P_{\text{prior}} = 0.50$):

$$P_{\text{adjusted}} = \text{Confidence}(N) \cdot P_{\text{raw}} + (1 - \text{Confidence}(N)) \cdot P_{\text{prior}}$$

---

### 3.4 Performance Trajectory & Degradation Detection
The engine partitions chronological telemetry into historical baseline observations and the recent execution window:

$$\Delta_{\text{trend}} = P_{\text{recent}} - P_{\text{baseline}}$$

Trajectory classification thresholds:
- $\Delta_{\text{trend}} \ge +0.08 \implies \mathbf{IMPROVING}$
- $-0.10 < \Delta_{\text{trend}} < +0.08 \implies \mathbf{STABLE}$
- $-0.25 \le \Delta_{\text{trend}} \le -0.10 \implies \mathbf{DEGRADING}$
- $\Delta_{\text{trend}} < -0.25 \implies \mathbf{SEVERELY\_DEGRADING}$

---

## 4. Multi-Dimensional Performance Profiles (`AgentPerformanceProfile`)

Profiles are partitioned across two dimensions:
1. `task_category`: `OVERALL`, `RESEARCH`, `CODING`, `DATA_ANALYSIS`, `SECURITY`, `GENERAL`.
2. `capability`: `OVERALL`, or specific normalized capability tags (e.g. `code_generation`, `data_cleaning`).

---

## 5. Security & Risk Precedence Invariant

Adaptive intelligence provides preference rankings but **NEVER** overrides zero-trust security screening:

$$\text{Active \& Available Gateway} \longrightarrow \text{Zero-Trust Security Gate} \longrightarrow \text{Critical Risk Gate} \longrightarrow \text{Capability Match} \longrightarrow \mathbf{\text{Adaptive Recommendation}}$$

A compromised agent ($S_{\text{security}} \in \{\text{SUSPICIOUS}, \text{COMPROMISED}, \text{BLOCKED}\}$) or an agent with critical risk ($\text{Risk} \ge 0.70$) is unconditionally assigned the `DISQUALIFIED` tier regardless of historical performance.

---

## 6. REST API Reference

Mounted under `/api/v1/adaptive`:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/adaptive/agents/{agent_id}/performance` | Retrieve domain-specific historical performance profile |
| `GET` | `/api/v1/adaptive/agents/{agent_id}/history` | Retrieve all category/capability profile breakdowns for an agent |
| `GET` | `/api/v1/adaptive/agents/{agent_id}/trend` | Retrieve trajectory trend, delta, and degradation diagnosis |
| `GET` | `/api/v1/adaptive/agents/{agent_id}/task-performance` | Retrieve performance breakdown across task categories |
| `POST` | `/api/v1/adaptive/recommend` | Generate prioritized, explainable agent recommendations |
| `GET` | `/api/v1/adaptive/leaderboard` | Retrieve domain leaderboard of top-ranked agents |
| `GET` | `/api/v1/adaptive/health` | Adaptive intelligence subsystem health check |
