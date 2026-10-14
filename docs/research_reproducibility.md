# Research Reproducibility Guide

## Empirical Evaluation of Trust-Aware Multi-Agent Orchestration

This guide provides end-to-end instructions for reproducing all benchmark figures, statistical tests, and LaTeX tables presented in the research paper.

---

## 1. Experimental Integrity & Design Principles

1. **Deterministic Mock Baselines**: Standard evaluations run entirely against local mock agents without requiring paid API keys or external network calls.
2. **Fixed Random Seeds**: Experiments use fixed pseudo-random seeds ($seed = 42$ by default) to generate identical sequence vectors.
3. **Hypotheses Guardrails (H1–H8)**: Hypotheses are defined *a priori* and evaluated using Wilson 95% confidence intervals and standard effect sizes.
4. **Separation of Populations**: Mock-provider results and external LLM results are strictly partitioned and never aggregated into combined distributions.

---

## 2. Benchmark Reproduction Commands

### 2.1 Strategy Comparison ($N=600$ trials)
To execute the head-to-head 6-strategy benchmark:
```bash
# From workspace root
python -m pytest backend/tests/test_comparative_evaluation.py -v
```

### 2.2 End-to-End Orchestrator & Recovery Benchmark
```bash
python -m pytest backend/tests/test_runtime_orchestrator.py -v
```

### 2.3 Concurrency & Scalability Stress Benchmark
To run the automated stress testing suite:
```bash
python -m pytest backend/tests/test_day24_deployment_and_dashboard_api.py -k "stress" -v
```

### 2.4 Regenerating LaTeX Tables Programmatically
To regenerate all LaTeX tables in `research/paper/tables/` directly from benchmark data:
```bash
python research/generate_tables.py
```
Generated tables:
- `research/paper/tables/strategy_comparison.tex`
- `research/paper/tables/security_ablation.tex`
- `research/paper/tables/stress_scalability.tex`
- `research/paper/tables/provider_benchmark.tex`

---

## 3. Statistical Methodology

### Wilson Score Interval for Proportions
For proportion metrics (Success Rate $\hat{p}$, Security Block Rate), the 95% confidence interval is computed via:
$$CI_{95\%} = \frac{\hat{p} + \frac{z^2}{2n} \pm z \sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}$$
where $z = 1.95996$ for $\alpha = 0.05$.

### Latency Distribution Statistics
Latency metrics record:
- Mean ($\mu$)
- Median ($Q_2$)
- 95th Percentile ($P_{95}$)
- Standard Deviation ($\sigma$)

---

## 4. Software Environment Specifications

- **Python**: 3.14.2 (Windows 64-bit / Linux x86_64)
- **FastAPI**: 0.115+
- **SQLAlchemy**: 2.0+
- **Node.js**: v20.20+
- **React**: 18.3+ with Vite 5.4+
