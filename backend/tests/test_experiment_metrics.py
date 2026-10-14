"""Unit tests for Wilson score confidence intervals, percentile calculations, and research metrics."""

from types import SimpleNamespace

from app.orchestration.experiment_metrics import (
    ExperimentMetricsEngine,
    calculate_decision_quality_score,
    calculate_percentile,
    calculate_resilience_score,
    calculate_security_score,
    calculate_wilson_ci,
)


def test_wilson_confidence_interval():
    """Verify Wilson score confidence interval mathematical bounds and properties."""
    # Zero trials
    low, high = calculate_wilson_ci(0, 0)
    assert low == 0.0 and high == 0.0

    # 10 out of 10 successes (100%)
    low_10, high_10 = calculate_wilson_ci(10, 10)
    assert low_10 > 0.65
    assert high_10 == 1.0

    # 0 out of 10 successes (0%)
    low_0, high_0 = calculate_wilson_ci(0, 10)
    assert low_0 == 0.0
    assert high_0 < 0.35

    # 50 out of 100 successes (50%)
    low_50, high_50 = calculate_wilson_ci(50, 100)
    assert 0.39 <= low_50 <= 0.42
    assert 0.58 <= high_50 <= 0.61


def test_percentile_calculation():
    """Verify linear interpolation percentile calculations for latencies."""
    data = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]

    assert calculate_percentile(data, 50.0) == 55.0  # Median
    assert calculate_percentile(data, 90.0) == 91.0
    assert calculate_percentile(data, 95.0) == 95.5
    assert calculate_percentile(data, 99.0) == 99.1


def test_composite_scores():
    """Verify resilience, security, and decision quality composite scoring formulas."""
    # Resilience
    res = calculate_resilience_score(success_rate=0.90, recovery_success_rate=0.80, failure_rate=0.10)
    assert 0.80 <= res <= 0.95

    # Security
    sec_clean = calculate_security_score(security_violation_rate=0.0, high_risk_selection_rate=0.0)
    assert sec_clean == 1.0
    sec_tainted = calculate_security_score(security_violation_rate=0.20, high_risk_selection_rate=0.10)
    assert sec_tainted < 1.0

    # Decision Quality
    qual = calculate_decision_quality_score(
        success_rate=0.95,
        security_score=1.0,
        avg_trust=0.85,
        avg_latency_ms=120.0,
    )
    assert 0.85 <= qual <= 1.0


def test_aggregate_runs():
    """Verify ExperimentMetricsEngine.aggregate_runs correctly computes summary statistics."""
    mock_runs = [
        SimpleNamespace(
            status="SUCCESS",
            total_replacements=0,
            security_violations=0,
            duration_ms=45.0,
            trust_after=0.88,
            risk_score=0.1,
            metrics={"decision_overhead_ms": 3.2},
        ),
        SimpleNamespace(
            status="SUCCESS",
            total_replacements=1,
            security_violations=0,
            duration_ms=75.0,
            trust_after=0.86,
            risk_score=0.1,
            metrics={"decision_overhead_ms": 4.1},
        ),
        SimpleNamespace(
            status="FAILED",
            total_replacements=0,
            security_violations=1,
            duration_ms=110.0,
            trust_after=0.60,
            risk_score=0.7,
            metrics={"decision_overhead_ms": 3.8},
        ),
    ]

    agg = ExperimentMetricsEngine.aggregate_runs(strategy_name="TEST_STRAT", runs=mock_runs)
    assert agg["total_trials"] == 3
    assert agg["successful_trials"] == 2
    assert agg["failed_trials"] == 1
    assert agg["success_rate"] == round(2 / 3, 4)
    assert agg["security_violation_rate"] == round(1 / 3, 4)
    assert agg["wilson_ci_lower"] < agg["success_rate"] < agg["wilson_ci_upper"]


def test_evaluate_hypotheses():
    """Verify hypothesis evaluation testing H1–H7."""
    strategy_summaries = {
        "PROPOSED": {
            "success_rate": 0.95,
            "security_violation_rate": 0.0,
            "recovery_success_rate": 0.90,
            "decision_quality_score": 0.92,
            "resilience_score": 0.91,
            "explanation_coverage": 1.0,
            "decision_overhead_ms": 4.5,
        },
        "CAPABILITY_ONLY": {
            "success_rate": 0.70,
            "security_violation_rate": 0.15,
            "recovery_success_rate": 0.40,
            "decision_quality_score": 0.65,
            "resilience_score": 0.62,
            "explanation_coverage": 1.0,
            "decision_overhead_ms": 1.2,
        },
        "RANDOM": {
            "success_rate": 0.50,
            "security_violation_rate": 0.30,
            "recovery_success_rate": 0.20,
            "decision_quality_score": 0.45,
            "resilience_score": 0.40,
            "explanation_coverage": 1.0,
            "decision_overhead_ms": 0.8,
        },
    }

    hypotheses = ExperimentMetricsEngine.evaluate_hypotheses(strategy_summaries)
    assert hypotheses["H1_Reliability"]["supported"] is True
    assert hypotheses["H2_Security"]["supported"] is True
    assert hypotheses["H3_Recovery"]["supported"] is True
    assert hypotheses["H4_Adaptability"]["supported"] is True
    assert hypotheses["H5_Resilience"]["supported"] is True
    assert hypotheses["H6_Explainability"]["supported"] is True
    assert hypotheses["H7_BoundedOverhead"]["supported"] is True
