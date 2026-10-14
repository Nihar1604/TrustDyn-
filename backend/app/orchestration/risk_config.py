"""Centralized configuration for mathematical risk evaluation and security monitoring."""

from typing import Dict

from app.models.security import RiskLevel
from pydantic import BaseModel, Field, model_validator


class RiskConfig(BaseModel):
    """Configuration parameters and mathematical weights for multi-factor risk assessment."""

    # 1. Multi-factor Risk Weights (Must sum to 1.0)
    w_trust: float = Field(0.30, ge=0.0, le=1.0, description="Weight of historical trust risk contribution")
    w_security: float = Field(0.25, ge=0.0, le=1.0, description="Weight of security audit and status history")
    w_failure: float = Field(0.20, ge=0.0, le=1.0, description="Weight of failure/timeout history")
    w_behavior: float = Field(0.15, ge=0.0, le=1.0, description="Weight of runtime behavior / anomaly indicators")
    w_task: float = Field(0.10, ge=0.0, le=1.0, description="Weight of contextual task sensitivity")

    # 2. Risk Level Categorical Boundaries
    low_threshold: float = Field(0.25, ge=0.0, le=1.0, description="Upper bound for LOW risk tier")
    medium_threshold: float = Field(0.50, ge=0.0, le=1.0, description="Upper bound for MEDIUM risk tier")
    high_threshold: float = Field(0.75, ge=0.0, le=1.0, description="Upper bound for HIGH risk tier")
    critical_threshold: float = Field(0.75, ge=0.0, le=1.0, description="Lower bound for CRITICAL risk tier")

    # 3. Maximum Allowed Risk Floor for Agent Selection
    max_allowed_selection_risk: float = Field(
        0.75, ge=0.0, le=1.0, description="Agents with risk score >= threshold are hard-filtered from selection"
    )

    # 4. Security Severity Threat Scores
    prompt_injection_risk: float = Field(0.95, ge=0.0, le=1.0)
    security_violation_risk: float = Field(0.90, ge=0.0, le=1.0)
    unauthorized_tool_risk: float = Field(0.85, ge=0.0, le=1.0)
    unauthorized_action_risk: float = Field(0.80, ge=0.0, le=1.0)
    abnormal_behavior_risk: float = Field(0.60, ge=0.0, le=1.0)
    resource_anomaly_risk: float = Field(0.50, ge=0.0, le=1.0)
    security_warning_risk: float = Field(0.40, ge=0.0, le=1.0)

    # 5. Task Domain Sensitivity Scores
    task_sensitivity_map: Dict[str, float] = Field(
        default_factory=lambda: {
            "GENERAL": 0.10,
            "RESEARCH": 0.20,
            "DATA_ANALYSIS": 0.40,
            "CODING": 0.50,
            "SECURITY": 0.85,
            "MULTI_DOMAIN": 0.60,
        }
    )

    # 6. Task Complexity Multipliers
    complexity_risk_map: Dict[str, float] = Field(
        default_factory=lambda: {
            "LOW": 0.10,
            "MEDIUM": 0.35,
            "HIGH": 0.65,
            "CRITICAL": 0.90,
        }
    )

    # 7. Runtime Telemetry Boundaries
    latency_sla_target_ms: float = Field(1000.0, gt=0.0)
    latency_sla_max_ms: float = Field(5000.0, gt=0.0)
    max_tolerated_retries: int = Field(2, ge=0)

    @model_validator(mode="after")
    def validate_weights_sum(self) -> "RiskConfig":
        total_w = self.w_trust + self.w_security + self.w_failure + self.w_behavior + self.w_task
        if abs(total_w - 1.0) > 1e-4:
            raise ValueError(f"Risk weights must sum to 1.0 (current sum = {total_w:.4f})")
        return self

    def classify_risk_level(self, risk_score: float) -> RiskLevel:
        """Categorize a normalized risk score into its corresponding categorical tier."""
        score = max(0.0, min(1.0, risk_score))
        if score < self.low_threshold:
            return RiskLevel.LOW
        elif score < self.medium_threshold:
            return RiskLevel.MEDIUM
        elif score < self.high_threshold:
            return RiskLevel.HIGH
        return RiskLevel.CRITICAL


# Global default configuration singleton
default_risk_config = RiskConfig()
