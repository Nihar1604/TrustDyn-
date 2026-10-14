"""Adaptive Learning and Historical Intelligence Engine.

Computes time-weighted historical performance, statistical confidence, trend trajectory,
and explainable agent recommendations.
"""

import math
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.models.adaptive import TrendStatus
from app.models.telemetry import ExecutionTelemetry
from app.orchestration.adaptive_config import AdaptiveConfig, default_adaptive_config


def clamp(value: float, min_val: float = 0.0, max_val: float = 1.0) -> float:
    """Clamp a floating point value to specified interval [min_val, max_val]."""
    return max(min_val, min(value, max_val))


class BaseAdaptiveEngine(ABC):
    """Abstract Base Class for Adaptive Intelligence and Historical Learning engines."""

    @abstractmethod
    def evaluate_performance(
        self,
        observations: List[ExecutionTelemetry],
        current_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Compute time-weighted historical performance scores and breakdown from telemetry observations."""
        pass

    @abstractmethod
    def detect_trend(
        self,
        observations: List[ExecutionTelemetry],
        current_time: Optional[datetime] = None,
    ) -> Tuple[float, str, Dict[str, Any]]:
        """Evaluate trajectory delta and classify trend status (IMPROVING, STABLE, DEGRADING, SEVERELY_DEGRADING)."""
        pass


class HistoricalAdaptiveEngine(BaseAdaptiveEngine):
    """Deterministic, mathematical historical intelligence engine."""

    def __init__(self, config: Optional[AdaptiveConfig] = None):
        self.config = config or default_adaptive_config
        self.config.validate()

    def calculate_recency_weight(
        self,
        observation_time: Optional[datetime],
        current_time: datetime,
    ) -> float:
        """Calculate exponential recency decay weight: w(t) = exp(-age_hours / tau)."""
        if observation_time is None:
            return 1.0

        # Ensure timezone-aware comparison in UTC
        if observation_time.tzinfo is None:
            obs_utc = observation_time.replace(tzinfo=timezone.utc)
        else:
            obs_utc = observation_time.astimezone(timezone.utc)

        if current_time.tzinfo is None:
            now_utc = current_time.replace(tzinfo=timezone.utc)
        else:
            now_utc = current_time.astimezone(timezone.utc)

        age_seconds = max(0.0, (now_utc - obs_utc).total_seconds())
        age_hours = age_seconds / 3600.0

        return math.exp(-age_hours / self.config.recency_decay_tau_hours)

    def calculate_confidence(self, observation_count: int) -> float:
        """Calculate statistical confidence: conf = 1 - exp(-N / k)."""
        if observation_count <= 0:
            return 0.0
        return clamp(1.0 - math.exp(-float(observation_count) / self.config.confidence_k), 0.0, 1.0)

    def evaluate_performance(
        self,
        observations: List[ExecutionTelemetry],
        current_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Compute comprehensive time-weighted multi-factor performance metrics from telemetry records."""
        now = current_time or datetime.now(timezone.utc)
        count = len(observations)

        if count == 0:
            return {
                "total_executions": 0,
                "successful_executions": 0,
                "failed_executions": 0,
                "timeout_count": 0,
                "security_violation_count": 0,
                "retry_count": 0,
                "replacement_count": 0,
                "average_latency_ms": 0.0,
                "historical_success_rate": 0.0,
                "historical_failure_rate": 0.0,
                "historical_security_rate": 1.0,
                "historical_recovery_rate": 1.0,
                "historical_efficiency_score": 1.0,
                "raw_performance_score": self.config.cold_start_prior_score,
                "adjusted_performance_score": self.config.cold_start_prior_score,
                "confidence": 0.0,
                "last_execution_at": None,
            }

        total_weight = 0.0
        weighted_success = 0.0
        weighted_reliability = 0.0
        weighted_security = 0.0
        weighted_recovery = 0.0
        weighted_latency = 0.0
        weighted_efficiency = 0.0

        succ_count = 0
        fail_count = 0
        timeout_count = 0
        sec_count = 0
        retry_count = 0
        rep_count = 0
        total_latency = 0.0
        last_exec_time: Optional[datetime] = None

        for obs in observations:
            obs_time = obs.completed_at or obs.started_at
            if obs_time:
                if last_exec_time is None or obs_time > last_exec_time:
                    last_exec_time = obs_time

            w = self.calculate_recency_weight(obs_time, now)
            total_weight += w

            # 1. Success indicator
            is_success = obs.status == "SUCCESS" or obs.outcome == "SUCCESS"
            if is_success:
                succ_count += 1
                weighted_success += w

            # 2. Reliability indicator (absence of failure / timeout / security breach)
            is_failure = obs.status in ["FAILED", "TIMEOUT"] or obs.outcome in ["FAILURE", "TIMEOUT"]
            is_sec_violation = bool(
                obs.security_violation_detected
                or obs.status == "SECURITY_VIOLATION"
                or obs.outcome == "SECURITY_VIOLATION"
            )

            if obs.status == "FAILED" or obs.outcome == "FAILURE":
                fail_count += 1
            if obs.status == "TIMEOUT" or obs.outcome == "TIMEOUT":
                timeout_count += 1
            if is_sec_violation:
                sec_count += 1

            if not is_failure and not is_sec_violation:
                weighted_reliability += w

            # 3. Security compliance indicator
            if not is_sec_violation:
                weighted_security += w

            # 4. Recovery / Autonomy indicator
            is_retry = bool(obs.was_retry)
            is_rep = bool(obs.was_replacement)
            if is_retry:
                retry_count += 1
            if is_rep:
                rep_count += 1
            if not is_retry and not is_rep:
                weighted_recovery += w

            # 5. Latency component score
            lat = obs.duration_ms if obs.duration_ms is not None else 0.0
            total_latency += lat
            if lat <= 0:
                lat_score = 1.0
            elif lat <= self.config.latency_target_ms:
                lat_score = 1.0
            elif lat >= self.config.latency_max_ms:
                lat_score = 0.0
            else:
                lat_score = clamp(
                    1.0
                    - (
                        (lat - self.config.latency_target_ms)
                        / (self.config.latency_max_ms - self.config.latency_target_ms)
                    ),
                    0.0,
                    1.0,
                )
            weighted_latency += w * lat_score

            # 6. Efficiency score (default 1.0 baseline)
            weighted_efficiency += w * 1.0

        if total_weight <= 0.0:
            total_weight = 1.0

        success_rate = weighted_success / total_weight
        reliability_rate = weighted_reliability / total_weight
        security_rate = weighted_security / total_weight
        recovery_rate = weighted_recovery / total_weight
        latency_score = weighted_latency / total_weight
        efficiency_score = weighted_efficiency / total_weight

        # Multi-Factor Formula
        raw_performance = (
            self.config.w_success * success_rate
            + self.config.w_reliability * reliability_rate
            + self.config.w_security * security_rate
            + self.config.w_recovery * recovery_rate
            + self.config.w_latency * latency_score
            + self.config.w_efficiency * efficiency_score
        )
        raw_performance = clamp(raw_performance, 0.0, 1.0)

        # Statistical Confidence & Bayesian Cold-Start Adjustment
        confidence = self.calculate_confidence(count)
        adjusted_performance = (confidence * raw_performance) + (
            (1.0 - confidence) * self.config.cold_start_prior_score
        )
        adjusted_performance = clamp(adjusted_performance, 0.0, 1.0)

        return {
            "total_executions": count,
            "successful_executions": succ_count,
            "failed_executions": fail_count,
            "timeout_count": timeout_count,
            "security_violation_count": sec_count,
            "retry_count": retry_count,
            "replacement_count": rep_count,
            "average_latency_ms": round(total_latency / count, 2),
            "historical_success_rate": round(succ_count / count, 4),
            "historical_failure_rate": round(fail_count / count, 4),
            "historical_security_rate": round(security_rate, 4),
            "historical_recovery_rate": round(recovery_rate, 4),
            "historical_efficiency_score": round(efficiency_score, 4),
            "raw_performance_score": round(raw_performance, 4),
            "adjusted_performance_score": round(adjusted_performance, 4),
            "confidence": round(confidence, 4),
            "last_execution_at": last_exec_time,
        }

    def detect_trend(
        self,
        observations: List[ExecutionTelemetry],
        current_time: Optional[datetime] = None,
    ) -> Tuple[float, str, Dict[str, Any]]:
        """Evaluate trajectory delta between recent execution window and historical baseline."""
        now = current_time or datetime.now(timezone.utc)
        count = len(observations)

        if count < self.config.min_observations_for_trend:
            return (
                0.0,
                TrendStatus.STABLE.value,
                {
                    "recent_count": count,
                    "recent_success_rate": 0.0,
                    "recent_avg_latency_ms": 0.0,
                    "baseline_score": self.config.cold_start_prior_score,
                    "recent_score": self.config.cold_start_prior_score,
                    "explanation": "Insufficient execution history to evaluate trend trajectory.",
                },
            )

        # Sort observations chronologically
        sorted_obs = sorted(
            observations,
            key=lambda x: x.started_at or x.created_at or datetime.min.replace(tzinfo=timezone.utc),
        )

        # When we have more observations than the trend window, baseline is older history
        if count > self.config.trend_window_size:
            window_size = self.config.trend_window_size
            older_obs = sorted_obs[:-window_size]
            recent_obs = sorted_obs[-window_size:]
            recent_display_count = window_size
        else:
            # When observations <= window size, compare first half vs second half for trend
            half = max(1, count // 2)
            older_obs = sorted_obs[:half]
            recent_obs = sorted_obs[half:]
            recent_display_count = count

        baseline_eval = self.evaluate_performance(older_obs, current_time=now)
        recent_eval = self.evaluate_performance(recent_obs, current_time=now)

        baseline_score = baseline_eval["raw_performance_score"]
        recent_score = recent_eval["raw_performance_score"]

        delta = round(recent_score - baseline_score, 4)

        if delta <= self.config.severe_degradation_threshold:
            status = TrendStatus.SEVERELY_DEGRADING.value
            explanation = (
                f"Severe performance degradation detected: Recent {recent_display_count} executions "
                f"score {recent_score:.2f} vs historical baseline {baseline_score:.2f} (delta {delta:+.2f})."
            )
        elif delta <= self.config.degrading_threshold:
            status = TrendStatus.DEGRADING.value
            explanation = (
                f"Performance degradation detected: Recent {recent_display_count} executions "
                f"score {recent_score:.2f} vs historical baseline {baseline_score:.2f} (delta {delta:+.2f})."
            )
        elif delta >= self.config.improving_threshold:
            status = TrendStatus.IMPROVING.value
            explanation = (
                f"Performance improvement detected: Recent {recent_display_count} executions "
                f"score {recent_score:.2f} vs historical baseline {baseline_score:.2f} (delta {delta:+.2f})."
            )
        else:
            status = TrendStatus.STABLE.value
            explanation = (
                f"Performance is stable: Recent {recent_display_count} executions "
                f"score {recent_score:.2f} vs historical baseline {baseline_score:.2f} (delta {delta:+.2f})."
            )

        details = {
            "recent_count": recent_display_count,
            "recent_success_rate": recent_eval["historical_success_rate"],
            "recent_avg_latency_ms": recent_eval["average_latency_ms"],
            "baseline_score": baseline_score,
            "recent_score": recent_score,
            "explanation": explanation,
        }

        return delta, status, details

    def generate_recommendation_tier(
        self,
        is_eligible: bool,
        historical_score: float,
        confidence: float,
        trend_status: str,
        current_risk: float,
    ) -> Tuple[str, str]:
        """Determine recommendation tier and explanation for an agent candidate."""
        if not is_eligible or current_risk >= 0.70:
            return "DISQUALIFIED", "Agent is currently ineligible or presents elevated operational/security risk."

        if trend_status == TrendStatus.SEVERELY_DEGRADING.value:
            return "DEGRADED", "Agent exhibits severe recent performance degradation and is deprioritized."

        if trend_status == TrendStatus.DEGRADING.value:
            return "DEGRADED", "Agent exhibits noticeable recent performance degradation."

        if confidence >= 0.60 and historical_score >= 0.85 and trend_status != TrendStatus.DEGRADING.value:
            return (
                "HIGHLY_RECOMMENDED",
                "High historical performance and high statistical confidence with stable trajectory.",
            )

        if historical_score >= 0.70:
            return "RECOMMENDED", "Strong historical execution performance across domain requirements."

        return "NEUTRAL", "Moderate or cold-start performance profile."
