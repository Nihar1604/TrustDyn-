"""Unit tests for HistoricalAdaptiveEngine mathematical formulas, weights, recency decay, and trend detection."""

from datetime import datetime, timedelta, timezone

import pytest
from app.models.adaptive import TrendStatus
from app.models.telemetry import ExecutionTelemetry
from app.orchestration.adaptive_config import AdaptiveConfig
from app.orchestration.adaptive_engine import HistoricalAdaptiveEngine, clamp


def test_adaptive_config_validation():
    """Test validation of weights and configuration parameters."""
    cfg = AdaptiveConfig()
    cfg.validate()

    # Invalid weights sum
    with pytest.raises(ValueError, match="weights must sum to 1.0"):
        bad_cfg = AdaptiveConfig(w_success=0.80)
        bad_cfg.validate()

    # Invalid tau
    with pytest.raises(ValueError, match="recency_decay_tau_hours must be strictly positive"):
        bad_cfg = AdaptiveConfig(recency_decay_tau_hours=-1.0)
        bad_cfg.validate()


def test_clamp_function():
    """Test clamp utility function."""
    assert clamp(0.5, 0.0, 1.0) == 0.5
    assert clamp(-0.2, 0.0, 1.0) == 0.0
    assert clamp(1.5, 0.0, 1.0) == 1.0


def test_recency_decay_calculation():
    """Test exponential recency decay weighting."""
    engine = HistoricalAdaptiveEngine()
    now = datetime.now(timezone.utc)

    # Observation now -> weight is 1.0
    w0 = engine.calculate_recency_weight(now, now)
    assert pytest.approx(w0, abs=1e-3) == 1.0

    # Observation 24 hours ago (tau=24) -> weight is exp(-1) approx 0.3678
    w24 = engine.calculate_recency_weight(now - timedelta(hours=24), now)
    assert pytest.approx(w24, abs=1e-3) == 0.3678

    # Observation 48 hours ago -> weight is exp(-2) approx 0.1353
    w48 = engine.calculate_recency_weight(now - timedelta(hours=48), now)
    assert pytest.approx(w48, abs=1e-3) == 0.1353

    # Newer observation has strictly higher weight than older
    assert w0 > w24 > w48


def test_confidence_scaling_and_cold_start():
    """Test statistical confidence scaling: conf = 1 - exp(-N / k)."""
    engine = HistoricalAdaptiveEngine()

    assert engine.calculate_confidence(0) == 0.0

    # For k=10, N=10 gives 1 - exp(-1) = 0.6321
    conf_10 = engine.calculate_confidence(10)
    assert pytest.approx(conf_10, abs=1e-3) == 0.6321

    # Monotonically increasing with observation count
    conf_20 = engine.calculate_confidence(20)
    conf_50 = engine.calculate_confidence(50)
    assert 0.0 < conf_10 < conf_20 < conf_50 <= 1.0


def test_empty_observations_evaluation():
    """Test that empty observations return neutral cold-start defaults without error."""
    engine = HistoricalAdaptiveEngine()
    result = engine.evaluate_performance([])

    assert result["total_executions"] == 0
    assert result["confidence"] == 0.0
    assert result["adjusted_performance_score"] == 0.50
    assert result["raw_performance_score"] == 0.50


def test_flawless_agent_evaluation():
    """Test evaluation of a consistently successful agent with low latency and zero violations."""
    engine = HistoricalAdaptiveEngine()
    now = datetime.now(timezone.utc)

    obs_list = []
    for i in range(15):
        obs = ExecutionTelemetry(
            status="SUCCESS",
            outcome="SUCCESS",
            duration_ms=120.0,
            was_retry=False,
            was_replacement=False,
            security_violation_detected=False,
            started_at=now - timedelta(minutes=i * 10),
            completed_at=now - timedelta(minutes=i * 10 - 1),
        )
        obs_list.append(obs)

    res = engine.evaluate_performance(obs_list, current_time=now)

    assert res["total_executions"] == 15
    assert res["successful_executions"] == 15
    assert res["failed_executions"] == 0
    assert res["historical_success_rate"] == 1.0
    assert res["raw_performance_score"] >= 0.95
    assert res["confidence"] > 0.70
    assert res["adjusted_performance_score"] >= 0.85


def test_failing_and_violating_agent_evaluation():
    """Test evaluation of an agent suffering frequent failures and security breaches."""
    engine = HistoricalAdaptiveEngine()
    now = datetime.now(timezone.utc)

    obs_list = []
    for i in range(10):
        is_sec = i % 2 == 0
        obs = ExecutionTelemetry(
            status="SECURITY_VIOLATION" if is_sec else "FAILED",
            outcome="SECURITY_VIOLATION" if is_sec else "FAILURE",
            duration_ms=500.0,
            was_retry=True,
            was_replacement=True,
            security_violation_detected=is_sec,
            started_at=now - timedelta(minutes=i * 10),
        )
        obs_list.append(obs)

    res = engine.evaluate_performance(obs_list, current_time=now)

    assert res["total_executions"] == 10
    assert res["successful_executions"] == 0
    assert res["failed_executions"] == 5
    assert res["security_violation_count"] == 5
    assert res["raw_performance_score"] < 0.30
    assert res["adjusted_performance_score"] < 0.40


def test_trend_detection_stable_improving_degrading():
    """Test performance trajectory and degradation diagnosis."""
    engine = HistoricalAdaptiveEngine()
    now = datetime.now(timezone.utc)

    # 1. Stable High Performer (10 successes)
    stable_obs = [
        ExecutionTelemetry(
            status="SUCCESS",
            outcome="SUCCESS",
            duration_ms=100.0,
            started_at=now - timedelta(hours=i),
        )
        for i in range(10, 0, -1)
    ]
    delta_s, status_s, _ = engine.detect_trend(stable_obs, current_time=now)
    assert status_s == TrendStatus.STABLE.value
    assert abs(delta_s) < 0.05

    # 2. Degrading Agent: Starts with 10 successes, followed by 5 failures
    degrading_obs = [
        ExecutionTelemetry(
            status="SUCCESS",
            outcome="SUCCESS",
            duration_ms=100.0,
            started_at=now - timedelta(hours=20 - i),
        )
        for i in range(10)
    ] + [
        ExecutionTelemetry(
            status="FAILED",
            outcome="FAILURE",
            duration_ms=800.0,
            started_at=now - timedelta(hours=5 - i),
        )
        for i in range(5)
    ]

    delta_d, status_d, details_d = engine.detect_trend(degrading_obs, current_time=now)
    assert status_d in [TrendStatus.DEGRADING.value, TrendStatus.SEVERELY_DEGRADING.value]
    assert delta_d < -0.10
    assert "degradation" in details_d["explanation"].lower()


def test_recommendation_tier_classification():
    """Test recommendation tier assignment."""
    engine = HistoricalAdaptiveEngine()

    # Eligible + High Score + High Confidence -> HIGHLY_RECOMMENDED
    tier_hr, _ = engine.generate_recommendation_tier(
        is_eligible=True,
        historical_score=0.92,
        confidence=0.85,
        trend_status="STABLE",
        current_risk=0.10,
    )
    assert tier_hr == "HIGHLY_RECOMMENDED"

    # Eligible + Degrading -> DEGRADED
    tier_deg, _ = engine.generate_recommendation_tier(
        is_eligible=True,
        historical_score=0.90,
        confidence=0.85,
        trend_status="DEGRADING",
        current_risk=0.10,
    )
    assert tier_deg == "DEGRADED"

    # Ineligible or High Risk -> DISQUALIFIED
    tier_dis, _ = engine.generate_recommendation_tier(
        is_eligible=False,
        historical_score=0.95,
        confidence=0.95,
        trend_status="STABLE",
        current_risk=0.85,
    )
    assert tier_dis == "DISQUALIFIED"
