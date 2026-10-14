"""Configurable parameters, component weights, penalties, and thresholds for the Trust Engine."""

from pydantic import BaseModel, Field, model_validator


class TrustConfig(BaseModel):
    """Configuration defining weights, decay factors, and penalty parameters for trust calculations."""

    # Baseline & Memory Parameters
    initial_trust: float = Field(default=0.70, ge=0.0, le=1.0, description="Cold-start trust score for new agents")
    historical_weight: float = Field(
        default=0.70, ge=0.0, le=1.0, description="Weight alpha given to historical trust score"
    )

    # Multi-factor Component Weights (Must sum to 1.0)
    task_success_weight: float = Field(default=0.30, ge=0.0, le=1.0)
    reliability_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    consistency_weight: float = Field(default=0.15, ge=0.0, le=1.0)
    latency_weight: float = Field(default=0.10, ge=0.0, le=1.0)
    security_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    resource_weight: float = Field(default=0.05, ge=0.0, le=1.0)

    # Latency Boundaries (in ms)
    latency_target_ms: float = Field(default=500.0, gt=0.0, description="Target optimal execution latency in ms")
    latency_max_ms: float = Field(default=5000.0, gt=0.0, description="Maximum acceptable execution latency in ms")

    # Penalties
    failure_penalty: float = Field(default=0.05, ge=0.0, le=1.0, description="Penalty for execution task failure")
    timeout_penalty: float = Field(default=0.10, ge=0.0, le=1.0, description="Penalty for execution timeout")
    security_warning_penalty: float = Field(default=0.08, ge=0.0, le=1.0, description="Penalty for security warning")
    security_violation_penalty: float = Field(
        default=0.25, ge=0.0, le=1.0, description="Penalty for security violation"
    )
    resource_penalty: float = Field(default=0.03, ge=0.0, le=1.0, description="Penalty for resource quota breach")

    # Time Decay Parameters
    time_decay_lambda: float = Field(default=0.05, ge=0.0, le=1.0, description="Maximum time decay contribution factor")
    time_decay_tau_seconds: float = Field(
        default=86400.0, gt=0.0, description="Decay half-life/constant in seconds (24h)"
    )

    # Confidence Parameters
    confidence_scale: float = Field(default=20.0, gt=0.0, description="Sample count scaling parameter for confidence")

    # Trust Level Thresholds
    threshold_critical: float = Field(default=0.30)
    threshold_low: float = Field(default=0.50)
    threshold_moderate: float = Field(default=0.70)
    threshold_high: float = Field(default=0.85)

    @model_validator(mode="after")
    def validate_component_weights(self) -> "TrustConfig":
        """Verify that all component weights sum to 1.0 (with floating-point tolerance)."""
        total = (
            self.task_success_weight
            + self.reliability_weight
            + self.consistency_weight
            + self.latency_weight
            + self.security_weight
            + self.resource_weight
        )
        if abs(total - 1.0) > 1e-4:
            raise ValueError(f"Trust component weights must sum to 1.0, current sum: {total:.4f}")
        return self


# Global singleton configuration
default_trust_config = TrustConfig()
