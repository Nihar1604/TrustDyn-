"""Configuration parameters and threshold settings for workflow resilience and agent recovery."""

from typing import Any, Dict

from pydantic import BaseModel, Field


class RecoveryConfig(BaseModel):
    """Configuration governing failure classification, retry counts, agent replacement, and escalation."""

    max_retries_per_agent: int = Field(
        default=1,
        ge=0,
        le=5,
        description="Maximum transient retries permitted using the same agent before forcing replacement",
    )
    max_replacements_per_step: int = Field(
        default=2,
        ge=0,
        le=10,
        description="Maximum different replacement agents permitted for a step before exhaustion",
    )
    timeout_threshold_ms: float = Field(
        default=10000.0,
        gt=0.0,
        description="Execution latency threshold above which an attempt is classified as TIMEOUT",
    )
    retry_backoff_ms: float = Field(
        default=50.0,
        ge=0.0,
        description="Backoff duration in milliseconds between sequential retries",
    )
    replacement_enabled: bool = Field(
        default=True,
        description="Whether dynamic agent replacement is enabled on agent failure/degradation",
    )
    allow_security_violation_retry_same_agent: bool = Field(
        default=False,
        description="Security invariant: Never retry the same offending agent on a security breach",
    )
    critical_risk_threshold: float = Field(
        default=0.75,
        ge=0.0,
        le=1.0,
        description="Risk score at or above which an agent is disqualified from recovery selection",
    )
    auto_quarantine_on_security_violation: bool = Field(
        default=True,
        description="Whether an agent causing a security violation has its status downgraded to SUSPICIOUS",
    )
    allow_step_skipping: bool = Field(
        default=False,
        description="Whether optional/non-critical steps can be skipped if all recovery avenues fail",
    )

    def to_dict(self) -> Dict[str, Any]:
        """Export configuration parameters as dictionary."""
        return self.model_dump()


# Global default configuration instance
default_recovery_config = RecoveryConfig()
