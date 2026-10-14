"""Unit tests for the Mathematical Trust Engine algorithms, formulas, and explainability generator."""

from datetime import datetime, timedelta, timezone

import pytest
from app.models.trust import TrustLevel
from app.orchestration.trust_config import TrustConfig
from app.orchestration.trust_engine import (
    MathematicalTrustEngine,
    clamp,
)


def test_trust_clamping():
    """Verify that clamp strictly confines values to [0.0, 1.0]."""
    assert clamp(1.45) == 1.0
    assert clamp(-0.25) == 0.0
    assert clamp(0.75) == 0.75
    assert clamp(0.0) == 0.0
    assert clamp(1.0) == 1.0


def test_trust_config_validation():
    """Verify that TrustConfig validates that component weights sum to 1.0."""
    valid_cfg = TrustConfig(
        task_success_weight=0.30,
        reliability_weight=0.20,
        consistency_weight=0.15,
        latency_weight=0.10,
        security_weight=0.20,
        resource_weight=0.05,
    )
    assert valid_cfg is not None

    with pytest.raises(ValueError, match="Trust component weights must sum to 1.0"):
        TrustConfig(
            task_success_weight=0.50,
            reliability_weight=0.50,
            consistency_weight=0.50,
        )


def test_task_success_score():
    """Verify historical task success ratio calculation."""
    engine = MathematicalTrustEngine()
    # 0 tasks -> cold-start neutral 1.0
    assert engine.calculate_task_success_score(0, 0) == 1.0
    # 8/10 -> 0.80
    assert engine.calculate_task_success_score(8, 10) == 0.80
    # 10/10 -> 1.00
    assert engine.calculate_task_success_score(10, 10) == 1.00
    # 0/5 -> 0.00
    assert engine.calculate_task_success_score(0, 5) == 0.00


def test_reliability_score():
    """Verify reliability score penalizing timeouts heavier than failures."""
    engine = MathematicalTrustEngine()
    # Perfect
    assert engine.calculate_reliability_score(10, 0, 0) == 1.0
    # 8 successes, 2 failures -> 8 / (8 + 2) = 0.80
    score_fails = engine.calculate_reliability_score(8, 2, 0)
    assert score_fails == 0.80
    # 8 successes, 0 failures, 2 timeouts -> 8 / (8 + 2*1.5) = 8 / 11 = 0.727
    score_timeouts = engine.calculate_reliability_score(8, 0, 2)
    assert score_timeouts < score_fails


def test_consistency_score():
    """Verify consistency score based on outcome variance."""
    engine = MathematicalTrustEngine()
    # Single sample
    assert engine.calculate_consistency_score([1]) == 1.0
    # Perfectly consistent success
    assert engine.calculate_consistency_score([1, 1, 1, 1, 1]) == 1.0
    # Alternating inconsistent success/failure
    inconsistent_score = engine.calculate_consistency_score([1, 0, 1, 0, 1, 0])
    assert inconsistent_score < 1.0
    assert inconsistent_score >= 0.50


def test_latency_score():
    """Verify latency normalization against SLA targets."""
    engine = MathematicalTrustEngine()
    cfg = TrustConfig(latency_target_ms=500.0, latency_max_ms=5000.0)
    # Under or equal target latency -> 1.0
    assert engine.calculate_latency_score(300.0, cfg) == 1.0
    assert engine.calculate_latency_score(500.0, cfg) == 1.0
    # At maximum SLA limit -> 0.0
    assert engine.calculate_latency_score(5000.0, cfg) == 0.0
    assert engine.calculate_latency_score(6000.0, cfg) == 0.0
    # Midpoint (2750ms) -> 0.5
    assert pytest.approx(engine.calculate_latency_score(2750.0, cfg), rel=1e-2) == 0.5


def test_security_score():
    """Verify security scoring based on violation severity."""
    engine = MathematicalTrustEngine()
    assert engine.calculate_security_score(None) == 1.0
    assert engine.calculate_security_score("CLEAN") == 1.0
    assert engine.calculate_security_score("SUSPICIOUS_WARNING") == 0.85
    assert engine.calculate_security_score("PROMPT_INJECTION_VIOLATION") == 0.40


def test_resource_score():
    """Verify resource scoring against usage boundaries."""
    engine = MathematicalTrustEngine()
    assert engine.calculate_resource_score(None) == 1.0
    assert engine.calculate_resource_score({"cpu_percent": 30, "memory_mb": 512, "tokens": 1000}) == 1.0
    # High CPU and tokens
    heavy_usage = engine.calculate_resource_score({"cpu_percent": 95, "memory_mb": 3000, "tokens": 10000})
    assert heavy_usage < 0.50


def test_time_decay_calculation():
    """Verify exponential time decay calculation."""
    engine = MathematicalTrustEngine()
    cfg = TrustConfig(time_decay_lambda=0.05, time_decay_tau_seconds=86400.0)
    now = datetime.now(timezone.utc)

    # 0 elapsed seconds -> 0.0 decay
    assert engine.calculate_time_decay(now, now, cfg) == 0.0

    # 1 day (86400s) elapsed -> decay = 0.05 * (1 - 1/e) approx 0.0316
    one_day_ago = now - timedelta(days=1)
    decay_1d = engine.calculate_time_decay(one_day_ago, now, cfg)
    assert 0.030 < decay_1d < 0.035

    # 10 days elapsed -> decay approaches lambda (0.05)
    ten_days_ago = now - timedelta(days=10)
    decay_10d = engine.calculate_time_decay(ten_days_ago, now, cfg)
    assert 0.049 <= decay_10d <= 0.050


def test_confidence_scaling():
    """Verify confidence asymptotic growth with sample count."""
    engine = MathematicalTrustEngine()
    cfg = TrustConfig(confidence_scale=20.0)

    assert engine.calculate_confidence(0, cfg) == 0.0
    assert engine.calculate_confidence(5, cfg) > 0.20
    assert engine.calculate_confidence(20, cfg) > 0.60
    assert engine.calculate_confidence(100, cfg) > 0.99


def test_trust_level_classification():
    """Verify categorical trust level tiers."""
    engine = MathematicalTrustEngine()
    assert engine.classify_trust_level(0.15) == TrustLevel.CRITICAL
    assert engine.classify_trust_level(0.40) == TrustLevel.LOW
    assert engine.classify_trust_level(0.60) == TrustLevel.MODERATE
    assert engine.classify_trust_level(0.75) == TrustLevel.HIGH
    assert engine.classify_trust_level(0.92) == TrustLevel.VERY_HIGH


def test_full_mathematical_trust_formula_evaluation():
    """Verify the primary mathematical trust formulation:

    T_t = clamp(alpha * T_{t-1} + (1 - alpha) * P_task - delta, 0.0, 1.0)
    """
    engine = MathematicalTrustEngine()
    cfg = TrustConfig(
        historical_weight=0.70,
        task_success_weight=0.30,
        reliability_weight=0.20,
        consistency_weight=0.15,
        latency_weight=0.10,
        security_weight=0.20,
        resource_weight=0.05,
    )

    # 1. Successful execution on an agent with T0 = 0.80, perfect performance (P_task = 1.0), no penalty
    # Expected: 0.70 * 0.80 + 0.30 * 1.00 - 0.0 = 0.56 + 0.30 = 0.86
    components_perfect = {
        "task_success": 1.0,
        "reliability": 1.0,
        "consistency": 1.0,
        "latency": 1.0,
        "security": 1.0,
        "resource_efficiency": 1.0,
    }
    t1 = engine.evaluate_trust(0.80, components_perfect, penalty=0.0, time_decay=0.0, config=cfg)
    assert pytest.approx(t1, rel=1e-3) == 0.86

    # 2. Failed execution with penalty 0.05 on T0 = 0.80
    components_fail = {
        "task_success": 0.5,
        "reliability": 0.5,
        "consistency": 0.5,
        "latency": 0.5,
        "security": 1.0,
        "resource_efficiency": 1.0,
    }
    p_task_fail = engine.calculate_performance_score(components_fail, cfg)
    assert p_task_fail > 0.0
    t2 = engine.evaluate_trust(0.80, components_fail, penalty=0.05, time_decay=0.0, config=cfg)
    # Expected: 0.70 * 0.80 + 0.30 * p_task_fail - 0.05 < 0.80
    assert t2 < 0.80


def test_trust_explanation_generation():
    """Verify explainability generator generates descriptive text."""
    engine = MathematicalTrustEngine()
    reasons = engine.generate_explanation(
        previous_score=0.80,
        new_score=0.86,
        components={"latency": 0.95},
        penalty=0.0,
        time_decay=0.0,
        task_success=True,
        is_timeout=False,
        security_event=None,
    )
    assert len(reasons) >= 3
    assert any("Task completed successfully" in r for r in reasons)
    assert any("Clean execution" in r for r in reasons)
    assert any("positive behavioral trend" in r for r in reasons)
