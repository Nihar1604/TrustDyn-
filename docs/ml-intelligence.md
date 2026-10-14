# Day 21 — ML-Ready Predictive Intelligence & Baseline Learning Engine

## 1. Executive Summary & Research Motivation

As multi-agent systems scale in autonomous enterprise and research environments, deterministic heuristic policies—while essential for safety boundaries—become challenged by nuanced, non-linear degradation patterns across heterogeneous agents. 

In **Day 21**, we introduce the first Machine Learning intelligence layer to the **Trust-Aware Dynamic Multi-Agent Orchestration Platform**:
> **ML-Ready Predictive Intelligence & Baseline Learning Engine**

### Core Architectural Principle: Non-Authoritative Advisory Governance
Machine learning operates **strictly as an advisory predictive intelligence layer**.
- **Deterministic Hard Constraints Remain Sovereign**: Mathematical trust bounds (Dirichlet-Laplace conjugate updating), multi-factor risk policies, runtime security monitors, capability filtering, availability checks, and decision enforcers retain absolute authority.
- **Zero Policy Bypass**: An agent flagged as ineligible, untrusted, or revoked by deterministic policy can **never** be rehabilitated or selected by an ML recommendation.
- **Continuous Calibration**: ML models evaluate candidate failure probabilities, execution quality scores, and behavioral anomaly deviations to modulate candidate utility scores within safe mathematical envelopes.

---

## 2. Three Specialized Baseline ML Tasks

To maintain low latency, reproducible benchmarks, and zero dependency bloat, lightweight, battle-tested algorithms from `scikit-learn` are utilized:

| Task | Target | Algorithm | Output | Primary Metrics |
| :--- | :--- | :--- | :--- | :--- |
| **Task A: Failure Prediction** | Binary failure ($y \in \{0, 1\}$) | `LogisticRegression(class_weight="balanced")` with `StandardScaler` | Calibrated $P(\text{failure} \mid \mathbf{x}) \in [0.0, 1.0]$ | Accuracy, Precision, Recall, F1, ROC-AUC, Confusion Matrix |
| **Task B: Anomaly Detection** | Execution profile outlier ($y \in \{0, 1\}$) | `IsolationForest(contamination=0.1)` with `StandardScaler` | Anomaly flag & decision score | Anomaly ratio, score distribution, mean anomaly score |
| **Task C: Performance Prediction** | Execution quality ($y \in [0.0, 1.0]$) | `RandomForestRegressor(n_estimators=50, max_depth=6)` | Expected performance score | MAE, RMSE, $R^2$ Score |

---

## 3. Strict Pre-Execution Feature Vector & Zero-Leakage Guarantee

A foundational flaw in naive multi-agent ML implementations is **data leakage**—allowing post-execution runtime characteristics (such as actual execution duration, final success status, or post-hoc recovery outcome) into the model's input feature space.

The system strictly enforces a **21-dimension pre-execution feature vector** (`AgentFeatureVector`):

```
Vector Dimension: 21 Features (all float64, zero data leakage)
├── Trust Engine Snapshots (Pre-execution)
│   ├── 1. trust_score: float (Laplace expectation)
│   └── 2. trust_confidence: float (Beta sample confidence)
├── Risk Engine Snapshots (Pre-execution)
│   └── 3. risk_score: float (Multi-factor risk evaluation)
├── Historical Adaptive Intelligence (Historical Profile)
│   ├── 4. historical_success_rate: float
│   ├── 5. historical_failure_rate: float
│   ├── 6. recent_success_rate: float
│   ├── 7. average_latency_ms: float (Historical rolling average)
│   ├── 8. latency_variance: float
│   ├── 9. security_violation_rate: float
│   ├── 10. replacement_rate: float
│   ├── 11. recovery_rate: float
│   ├── 12. resource_efficiency: float
│   ├── 13. token_efficiency: float
│   └── 14. trend_score: float (Performance degradation trajectory)
├── Task Context & Alignment (Pre-execution Specification)
│   ├── 15. task_complexity: float (LOW=0.25, MEDIUM=0.50, HIGH=0.75, CRITICAL=1.00)
│   └── 16. capability_match: float (1.0 = exact, fractional if partial)
├── Agent Operational Availability
│   └── 17. availability: float (AVAILABLE=1.0, BUSY=0.5, UNAVAILABLE=0.0)
└── Orchestration Context
    ├── 18. attempt_number: float
    ├── 19. was_retry: float (1.0 if retry attempt, else 0.0)
    ├── 20. was_replacement: float (1.0 if replacement execution, else 0.0)
    └── 21. selection_utility: float (Deterministic composite utility score)
```

### Categorical Exclusions (Zero-Leakage Invariance):
- Runtime execution duration of current task $\times$
- Output token length or completion status of current task $\times$
- Post-execution trust updates $\times$
- Recovery success/failure of current task $\times$
- Error logs or exception traces of current task $\times$

---

## 4. Dataset Pipeline & Synthetic Bootstrapping

The `DatasetBuilder` pipeline constructs training datasets directly from database `ExecutionTelemetry` tables:
- Joins `ExecutionTelemetry`, `Agent`, `Task`, and `AgentPerformanceProfile`.
- Validates minimum training sample thresholds (`ml_min_training_samples`, default: 10).
- Encapsulates target labels: `y_failure` (binary), `y_anomaly` (binary), and `y_performance` (continuous $[0.0, 1.0]$).
- Computes comprehensive dataset quality profiles via `DatasetStatistics`.

### Synthetic Bootstrap Engine (`generate_synthetic_dataset`)
When bootstrapping a new installation or conducting controlled academic benchmarking without historical telemetry:
- Generates statistically correlated synthetic datasets with reproducible pseudo-random seeds (`random_seed=42`).
- Preserves realistic statistical relationships (e.g., high risk + low trust $\rightarrow$ elevated failure probability; high latency variance $\rightarrow$ anomaly).

---

## 5. Model Registry & Artifact Versioning

The `MLModelRegistry` manages model persistence and lifecycle state in `models/`:
- **Serialized Artifacts**: Persisted via `joblib` (`agent_failure_predictor_1.0.0.joblib`, etc.).
- **Registry Manifest**: Tracked in `models/manifest.json`.
- **Model Metadata**: Records model type, version, sample count, feature count, training timestamp, evaluation metrics, and active/archived status.

---

## 6. Prediction Service & Fail-Safe Architecture

The `MLPredictionService` exposes high-level inference methods with strict resilience guarantees:
```python
predict_failure(agent_id, task_context, db, precomputed_features) -> MLPredictionResponse
predict_anomaly(execution_context, db, precomputed_features) -> MLPredictionResponse
predict_performance(agent_id, task_context, db, precomputed_features) -> MLPredictionResponse
```

### Safety & Resilience Guarantees:
1. **In-Memory Caching (`_model_cache`)**: Once loaded from disk, models reside in RAM, eliminating repeated file I/O during high-frequency orchestration loops.
2. **Disabled Fallback**: If `ml_enabled: False` in settings, returns structured `status="FALLBACK"` with neutral defaults without invoking any ML code.
3. **Missing Model Fallback**: If an artifact is absent, returns safe advisory fallbacks.
4. **Zero-Crash Exception Guard**: Uncaught exceptions during inference are caught and logged as warnings; the orchestrator **never crashes** due to an ML inference error.

---

## 7. Explainability Engine: Non-Causal Attribution

Academic ethics and safety compliance mandate that ML models never claim unsupported causality. The `MLExplainabilityEngine`:
- Extracts logistic regression feature weights ($w_i \cdot x_i$) and random forest Gini importances.
- Synthesizes human-readable narratives using **strictly non-causal language**:
  - *Compliant*: "Observed risk score of 0.85 contributed positively to elevated failure prediction."
  - *Non-compliant (Forbidden)*: "High risk score caused the agent to fail."

---

## 8. Overhead Investigation & Optimization

### Root Cause Analysis of Day 20 Latency Benchmark
During Day 20 benchmarking, the decision engine latency was measured at **153.39 ms**. Rigorous micro-profiling revealed two root causes:
1. **SQLite Sequential N+1 Disk Roundtrips**: For every candidate agent, `DecisionService` sequentially queried `agents`, `agent_trust_profiles`, and `agent_performance_profiles` (up to 25 queries per single evaluation).
2. **Windows C-Extension Cold Start**: Dynamically loading C-extensions (`scikit-learn`, `numpy`, `scipy`) on Windows caused a one-time cold start delay (~3.9s).

### Implementation of Optimizations:
1. **Batch Profile Pre-Fetching**: Pre-fetched trust profiles and performance profiles using SQL `IN` clauses (`agent_id.in_(candidate_ids)`), reducing database roundtrips from 25 to 3.
2. **Decoupled Warm Benchmarking**: Integrated `PerformanceProfiler` to warm up C-extensions and database pools, isolating steady-state runtime performance.

### Empirical Benchmark Results:
| Metric | Day 20 Baseline | Day 21 Optimized | Improvement |
| :--- | :--- | :--- | :--- |
| **Decision Engine Latency** | 153.39 ms | **17.28 ms** | **-88.7% (-136.11 ms)** |
| **Pure Decision Computation** | ~150 ms | **0.95 ms** | **-99.4%** |
| **Total Pipeline Overhead** | +154.01 ms (533.1%) | **+19.05 ms (63.6%)** | **-87.6%** |
| **Net Warm Overhead** | 154 ms | **3.29 ms** | **97.9% reduction** |

---

## 9. Experimental Strategy: `ML_ASSISTED`

The platform provides the `MLAssistedOrchestrationStrategy` (`ExperimentStrategyType.ML_ASSISTED`):
1. Runs full deterministic policy and safety evaluation.
2. If eligible, requests advisory failure and performance predictions.
3. Modulates candidate utility within bounded advisory guardrails:
   - Penalizes candidates with $P(\text{failure}) > 0.60$ by up to $-0.20$.
   - Rewards candidates with high expected performance ($S > 0.70$) by up to $+0.10$.
4. Deterministic rejection reasons and hard constraints are strictly preserved.

---

## 10. CLI Reference: `ml` Subsystem

The platform provides a comprehensive suite of CLI commands for training, inspection, and inference:

### 1. Subsystem Status
```bash
python -m app.cli ml status [--json]
```
Displays ML engine status, registered active models, model directory, and training data sufficiency.

### 2. Dataset Inspection
```bash
python -m app.cli ml dataset [--json]
```
Displays historical telemetry row counts, class balance (success/failure), anomaly rows, unique agents, and feature dimensions.

### 3. Model Training
```bash
python -m app.cli ml train [--synthetic] [--version 1.0.0] [--json]
```
Trains all three models (Logistic Regression, Isolation Forest, Random Forest) and registers artifacts in `models/manifest.json`.

### 4. Model Evaluation
```bash
python -m app.cli ml evaluate [--json]
```
Evaluates active model performance metrics (Accuracy, Precision, Recall, F1, ROC-AUC, Confusion Matrix, MAE, RMSE, $R^2$).

### 5. Candidate Prediction
```bash
python -m app.cli ml predict --agent <AGENT_ID_OR_NAME> [--task "Task spec"] [--complexity MEDIUM] [--json]
```
Performs live advisory inference and generates non-causal explainability narratives.

### 6. Model Registry Listing
```bash
python -m app.cli ml models [--json]
```
Lists all tracked models, types, versions, active states, and artifact paths.
