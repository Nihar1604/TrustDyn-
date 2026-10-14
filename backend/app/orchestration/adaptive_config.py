"""Configuration settings and mathematical weights for the Adaptive Learning and Historical Intelligence Engine."""

from dataclasses import dataclass


@dataclass
class AdaptiveConfig:
    """Configurable weights, decay parameters, and thresholds for historical learning and trend detection."""

    # 1. Historical Performance Score Weights (Must sum to 1.0)
    # Correctness & Functional Delivery (35%)
    w_success: float = 0.35
    # Low Failure / Error Frequency (20%)
    w_reliability: float = 0.20
    # Zero-Trust Security Compliance & Absence of Violations (20%)
    w_security: float = 0.20
    # Self-Healing Resilience / Low Need for Retries or Replacement (10%)
    w_recovery: float = 0.10
    # Wall-Clock Execution Latency vs SLA (10%)
    w_latency: float = 0.10
    # Resource & Token Efficiency (5%)
    w_efficiency: float = 0.05

    # 2. Time-Weighted Recency Decay
    # Decay constant in hours: weight(t) = exp(-age_hours / recency_decay_tau_hours)
    recency_decay_tau_hours: float = 24.0

    # 3. Statistical Confidence & Cold-Start Prior
    # Sample constant k in: conf = 1 - exp(-N / confidence_k)
    confidence_k: float = 10.0
    # Neutral prior score used when confidence is low
    cold_start_prior_score: float = 0.50

    # 4. Performance Trend & Degradation Detection
    # Number of recent executions to compare against historical baseline
    trend_window_size: int = 10
    # Minimum observations required before evaluating trend
    min_observations_for_trend: int = 3
    # Delta thresholds: delta = recent_score - historical_baseline
    improving_threshold: float = 0.08
    degrading_threshold: float = -0.10
    severe_degradation_threshold: float = -0.25

    # 5. Latency SLA Boundaries (Milliseconds)
    latency_target_ms: float = 200.0
    latency_max_ms: float = 2000.0

    # 6. Dynamic Agent Selection Integration
    # Weight of historical performance in selection utility
    w_history: float = 0.15
    # Penalty weight deducted if agent is exhibiting degradation
    w_degradation_penalty: float = 0.20
    w_severe_degradation_penalty: float = 0.40

    def validate(self) -> None:
        """Validate mathematical invariants of configuration parameters."""
        total_weight = (
            self.w_success + self.w_reliability + self.w_security + self.w_recovery + self.w_latency + self.w_efficiency
        )
        if abs(total_weight - 1.0) > 1e-4:
            raise ValueError(f"Historical performance weights must sum to 1.0 (got {total_weight:.4f})")

        if self.recency_decay_tau_hours <= 0:
            raise ValueError("recency_decay_tau_hours must be strictly positive")

        if self.confidence_k <= 0:
            raise ValueError("confidence_k must be strictly positive")

        if not (0.0 <= self.cold_start_prior_score <= 1.0):
            raise ValueError("cold_start_prior_score must be within [0.0, 1.0]")


# Global default configuration instance
default_adaptive_config = AdaptiveConfig()
default_adaptive_config.validate()
