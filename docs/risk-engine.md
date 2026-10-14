# Mathematical Risk Engine & Threat Evaluation Architecture

## 1. Overview

The **Mathematical Risk Engine** provides continuous, multi-factor risk quantification across all candidate and active agents in the Trust-Aware Multi-Agent Orchestration platform. Rather than treating risk as a static boolean flag, the system evaluates dynamic operational risk as a bounded continuous variable $\text{Risk}(A, T) \in [0.0, 1.0]$.

The computed risk score directly feeds into:
1. **Dynamic Agent Selection**: Hard-filtering high-risk agents ($\text{Risk} \ge 0.75$) and applying a calibrated risk deduction penalty to candidate utility scores.
2. **Runtime Security Enforcement**: Pre-execution clearance checks and dynamic execution isolation.
3. **Audit & Explainability**: Transparent, human-readable breakdown of contributing threat factors.

---

## 2. Mathematical Risk Formulation

The multi-factor composite risk score is defined as:

$$\text{Risk}(A, T) = \text{clamp}\Big(w_{\text{trust}} R_{\text{trust}} + w_{\text{sec}} R_{\text{sec}} + w_{\text{fail}} R_{\text{fail}} + w_{\text{behav}} R_{\text{behav}} + w_{\text{task}} R_{\text{task}}, \, 0.0, \, 1.0\Big)$$

Where the weights satisfy $\sum w_i = 1.0$ (default configuration):
- $w_{\text{trust}} = 0.30$: Historical trust profile risk contribution.
- $w_{\text{sec}} = 0.25$: Security status and historical audit violations.
- $w_{\text{fail}} = 0.20$: Historical execution failure rate and retry frequency.
- $w_{\text{behav}} = 0.15$: Real-time telemetry latency SLA compliance.
- $w_{\text{task}} = 0.10$: Contextual task domain sensitivity and complexity tier.

---

## 3. Component Factor Derivations

### 3.1 Trust Risk ($R_{\text{trust}}$)
Derived from the agent's confidence-weighted effective trust score $T_{\text{eff}}$:
$$T_{\text{eff}} = T_{\text{raw}} \cdot C + T_{\text{baseline}} \cdot (1 - C)$$
$$R_{\text{trust}} = \text{clamp}(1.0 - T_{\text{eff}}, \, 0.0, \, 1.0)$$

### 3.2 Security Clearance Risk ($R_{\text{sec}}$)
Derived from current lifecycle security clearance and historical audit events:
$$R_{\text{sec}} = \text{clamp}\Big(\text{Base}(\text{status}) + \sum \text{Penalties}, \, 0.0, \, 1.0\Big)$$

| Security Status | Base Threat Score |
|:---|:---|
| `TRUSTED` | 0.00 |
| `NORMAL` | 0.15 |
| `SUSPICIOUS` | 0.70 |
| `COMPROMISED` | 1.00 |
| `BLOCKED` | 1.00 |

### 3.3 Failure & Retry Risk ($R_{\text{fail}}$)
Combines Laplace-smoothed historical failure rate with observed retry counters:
$$P_{\text{fail}} = \frac{\text{failed\_tasks} + 1.0}{\text{total\_tasks} + 2.0}$$
$$R_{\text{fail}} = \text{clamp}\Big(0.65 \cdot P_{\text{fail}} + 0.35 \cdot \min(1.0, 0.35 \cdot N_{\text{retries}}), \, 0.0, \, 1.0\Big)$$

### 3.4 Runtime Behavior & Latency SLA Risk ($R_{\text{behav}}$)
Evaluates execution latency against SLA thresholds ($\text{Target} = 1000\text{ms}, \text{Max} = 5000\text{ms}$):
$$R_{\text{behav}} = \begin{cases}
0.05 & \text{if } \text{Latency} \le 0 \\
0.10 & \text{if } \text{Latency} \le \text{SLA}_{\text{target}} \\
0.90 & \text{if } \text{Latency} \ge \text{SLA}_{\text{max}} \\
0.10 + 0.80 \cdot \frac{\text{Latency} - \text{SLA}_{\text{target}}}{\text{SLA}_{\text{max}} - \text{SLA}_{\text{target}}} & \text{otherwise}
\end{cases}$$

### 3.5 Task Context Risk ($R_{\text{task}}$)
Quantifies domain sensitivity and operational complexity:
$$R_{\text{task}} = 0.55 \cdot \text{Sensitivity}(\text{Domain}) + 0.45 \cdot \text{Multiplier}(\text{Complexity})$$

---

## 4. Categorical Risk Tiers

The continuous risk score is mapped into explainable tiers:

| Risk Tier | Score Range | Operational Policy |
|:---|:---|:---|
| **LOW** | $[0.00, 0.25)$ | Standard execution without additional monitoring overhead |
| **MEDIUM** | $[0.25, 0.50)$ | Standard execution with audit logging and telemetry monitoring |
| **HIGH** | $[0.50, 0.75)$ | Disqualified from CRITICAL tasks; utility penalty applied |
| **CRITICAL** | $[0.75, 1.00]$ | **Hard-filtered from selection**; execution strictly blocked |

---

## 5. REST API Endpoints

- `POST /api/v1/risk/assess`: Evaluates agent risk for a specific task context and persists audit snapshot.
- `GET /api/v1/risk/agents/{agent_id}`: Retrieves on-demand risk profile for an agent.
- `GET /api/v1/risk/agents/{agent_id}/history`: Retrieves historical time-series of risk assessments.
