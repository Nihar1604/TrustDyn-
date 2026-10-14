"""Configurable parameters, utility weights, thresholds, and priority modifiers for Agent Selection."""

import enum
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class SelectionPolicy(str, enum.Enum):
    """Dynamic policy adapting utility weights based on task characteristics."""

    BALANCED = "BALANCED"
    CRITICAL_SECURITY = "CRITICAL_SECURITY"
    LATENCY_SENSITIVE = "LATENCY_SENSITIVE"
    COST_SENSITIVE = "COST_SENSITIVE"
    RESEARCH_SPECIALIZED = "RESEARCH_SPECIALIZED"


class SelectionConfig(BaseModel):
    """Configuration defining utility weights, trust thresholds, and SLA constraints for dynamic agent selection."""

    # Utility Component Weights (Must sum to 1.0)
    trust_weight: float = Field(default=0.45, ge=0.0, le=1.0, description="Weight for effective trust score")
    capability_weight: float = Field(default=0.20, ge=0.0, le=1.0, description="Weight for capability matching ratio")
    success_rate_weight: float = Field(default=0.10, ge=0.0, le=1.0, description="Weight for historical task success")
    security_weight: float = Field(default=0.10, ge=0.0, le=1.0, description="Weight for security classification")
    latency_weight: float = Field(default=0.10, ge=0.0, le=1.0, description="Weight for normalized latency score")
    cost_weight: float = Field(default=0.03, ge=0.0, le=1.0, description="Weight for computational/resource efficiency")
    availability_weight: float = Field(default=0.02, ge=0.0, le=1.0, description="Weight for runtime availability")

    # Thresholds & Cold-start Baselines
    min_trust_threshold_default: float = Field(default=0.30, ge=0.0, le=1.0, description="Default minimum trust floor")
    min_trust_threshold_critical: float = Field(
        default=0.70, ge=0.0, le=1.0, description="Minimum trust floor for CRITICAL tasks"
    )
    min_trust_threshold_high: float = Field(
        default=0.50, ge=0.0, le=1.0, description="Minimum trust floor for HIGH complexity tasks"
    )
    min_confidence_threshold: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Optional minimum sample confidence"
    )
    cold_start_baseline_trust: float = Field(
        default=0.70, ge=0.0, le=1.0, description="Baseline trust used when confidence is 0.0"
    )

    # Latency Boundaries (in ms)
    latency_target_ms: float = Field(default=500.0, gt=0.0)
    latency_max_ms: float = Field(default=5000.0, gt=0.0)

    # Risk Multiplier & Safety Ceiling
    risk_penalty_weight: float = Field(
        default=0.15, ge=0.0, le=1.0, description="Deduction penalty factor applied for agent evaluated risk score"
    )
    max_allowed_risk: float = Field(
        default=0.75, ge=0.0, le=1.0, description="Candidates with risk score >= max_allowed_risk are disqualified"
    )

    @model_validator(mode="after")
    def validate_weights_sum(self) -> "SelectionConfig":
        """Verify that all ranking utility weights sum to 1.0."""
        total = (
            self.trust_weight
            + self.capability_weight
            + self.success_rate_weight
            + self.security_weight
            + self.latency_weight
            + self.cost_weight
            + self.availability_weight
        )
        if abs(total - 1.0) > 1e-4:
            raise ValueError(f"Selection weights must sum to 1.0, current sum: {total:.4f}")
        return self

    @classmethod
    def from_policy(cls, policy: SelectionPolicy) -> "SelectionConfig":
        """Generate a validated SelectionConfig tailored to a specific execution policy."""
        if policy == SelectionPolicy.CRITICAL_SECURITY:
            return cls(
                trust_weight=0.45,
                capability_weight=0.20,
                success_rate_weight=0.10,
                security_weight=0.20,
                latency_weight=0.03,
                cost_weight=0.01,
                availability_weight=0.01,
                min_trust_threshold_default=0.70,
            )
        elif policy == SelectionPolicy.LATENCY_SENSITIVE:
            return cls(
                trust_weight=0.30,
                capability_weight=0.20,
                success_rate_weight=0.10,
                security_weight=0.05,
                latency_weight=0.25,
                cost_weight=0.05,
                availability_weight=0.05,
            )
        elif policy == SelectionPolicy.COST_SENSITIVE:
            return cls(
                trust_weight=0.30,
                capability_weight=0.20,
                success_rate_weight=0.10,
                security_weight=0.05,
                latency_weight=0.05,
                cost_weight=0.25,
                availability_weight=0.05,
            )
        elif policy == SelectionPolicy.RESEARCH_SPECIALIZED:
            return cls(
                trust_weight=0.40,
                capability_weight=0.30,
                success_rate_weight=0.15,
                security_weight=0.05,
                latency_weight=0.05,
                cost_weight=0.03,
                availability_weight=0.02,
            )
        return cls()

    @classmethod
    def derive_policy_config(
        cls,
        task_type: Optional[str] = None,
        priority: Optional[str] = None,
        complexity: Optional[str] = None,
    ) -> "SelectionConfig":
        """Derive the optimal SelectionConfig based on task metadata."""
        p_upper = (priority or "").upper()
        c_upper = (complexity or "").upper()
        t_upper = (task_type or "").upper()

        if c_upper == "CRITICAL" or t_upper == "SECURITY":
            return cls.from_policy(SelectionPolicy.CRITICAL_SECURITY)
        elif p_upper == "URGENT":
            return cls.from_policy(SelectionPolicy.LATENCY_SENSITIVE)
        elif t_upper == "RESEARCH":
            return cls.from_policy(SelectionPolicy.RESEARCH_SPECIALIZED)
        elif p_upper == "LOW":
            return cls.from_policy(SelectionPolicy.COST_SENSITIVE)
        return cls.from_policy(SelectionPolicy.BALANCED)


# Global singleton selection configuration
default_selection_config = SelectionConfig()
