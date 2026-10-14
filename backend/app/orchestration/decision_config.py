"""Configuration settings, policy thresholds, and mathematical weights for the Unified Decision & Policy Engine."""

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class DecisionConfig:
    """Configurable weights, policy thresholds, and constraints for unified intelligent decision making."""

    # 1. Multi-Signal Utility Weights (Must sum to 1.0)
    w_trust: float = 0.25
    w_performance: float = 0.25
    w_capability: float = 0.15
    w_latency: float = 0.10
    w_resource: float = 0.05
    w_availability: float = 0.05
    w_risk: float = 0.15

    # 2. Penalty Weights
    w_degradation: float = 0.15

    # 3. Hard Constraint Thresholds
    min_trust_default: float = 0.30
    min_trust_high: float = 0.50
    min_trust_critical: float = 0.70
    max_allowed_risk: float = 0.70
    min_confidence: float = 0.20
    latency_target_ms: float = 1000.0
    latency_max_ms: float = 5000.0
    allowed_security_statuses: List[str] = field(default_factory=lambda: ["TRUSTED", "NORMAL"])

    # 4. Degradation Penalties by Trajectory Status
    degradation_penalties: Dict[str, float] = field(
        default_factory=lambda: {
            "IMPROVING": 0.0,
            "STABLE": 0.0,
            "DEGRADING": 0.15,
            "SEVERELY_DEGRADING": 0.35,
        }
    )

    # 5. Baseline / Cold-Start Prior
    cold_start_prior_score: float = 0.50

    # 6. Runtime Enforcement & Replacement Limits
    max_replacement_attempts: int = 3
    max_deferral_retries: int = 2
    strict_enforcement_mode: bool = True

    def validate(self) -> None:
        """Validate mathematical invariants and weight bounds."""
        weights = [
            self.w_trust,
            self.w_performance,
            self.w_capability,
            self.w_latency,
            self.w_resource,
            self.w_availability,
            self.w_risk,
        ]
        for w in weights:
            if not 0.0 <= w <= 1.0:
                raise ValueError(f"Weight {w} must be within range [0.0, 1.0]")

        total_weight = sum(weights)
        if abs(total_weight - 1.0) > 1e-4:
            raise ValueError(f"Decision utility weights must sum to 1.0, got {total_weight:.4f}")

        if not 0.0 <= self.max_allowed_risk <= 1.0:
            raise ValueError("max_allowed_risk must be within range [0.0, 1.0]")
        if not 0.0 <= self.w_degradation <= 1.0:
            raise ValueError("w_degradation must be within range [0.0, 1.0]")


default_decision_config = DecisionConfig()
