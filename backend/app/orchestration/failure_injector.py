"""Controlled experiment-only failure and security threat injector for resilience benchmarking."""

import random
from typing import List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field


class FailureInjectionConfig(BaseModel):
    """Configuration for controlled, reproducible failure and threat simulation."""

    fail_agent_ids: List[str] = Field(
        default_factory=list, description="Agent IDs designated to fail deterministically"
    )
    failure_probability: float = Field(default=0.0, ge=0.0, le=1.0, description="Stochastic task failure probability")
    timeout_probability: float = Field(default=0.0, ge=0.0, le=1.0, description="Stochastic timeout probability")
    security_violation_probability: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Stochastic security violation probability"
    )
    simulated_latency_ms: Optional[float] = Field(default=None, description="Base simulated agent latency in ms")
    degraded_agent_ids: List[str] = Field(default_factory=list, description="Agents exhibiting performance degradation")
    random_seed: int = Field(default=42, description="Random seed for deterministic fault injection")

    model_config = ConfigDict(from_attributes=True)


class FailureInjector:
    """Isolated fault injector active only during benchmark experiment executions."""

    def __init__(self, config: Optional[FailureInjectionConfig] = None):
        self.config = config or FailureInjectionConfig()
        self._rng = random.Random(self.config.random_seed)

    def evaluate_fault_injection(self, agent_id: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """Determine if a fault should be injected for the given agent execution.

        Returns:
            Tuple of (should_fault: bool, fault_type: Optional[str], fault_message: Optional[str])
        """
        # 1. Deterministic agent failure by ID
        if agent_id in self.config.fail_agent_ids:
            return True, "AGENT_FAILURE", f"Controlled injected failure for target agent '{agent_id}'"

        # 2. Stochastic failure probability
        if self.config.failure_probability > 0.0:
            if self._rng.random() < self.config.failure_probability:
                return (
                    True,
                    "AGENT_FAILURE",
                    f"Stochastically injected task failure (p={self.config.failure_probability})",
                )

        # 3. Stochastic timeout probability
        if self.config.timeout_probability > 0.0:
            if self._rng.random() < self.config.timeout_probability:
                return True, "TIMEOUT", f"Simulated agent timeout (p={self.config.timeout_probability})"

        # 4. Stochastic security violation
        if self.config.security_violation_probability > 0.0:
            if self._rng.random() < self.config.security_violation_probability:
                return (
                    True,
                    "SECURITY_VIOLATION",
                    f"Simulated prompt injection (p={self.config.security_violation_probability})",
                )

        return False, None, None

    def compute_simulated_latency(self, agent_id: str, base_latency_ms: float = 50.0) -> float:
        """Compute execution latency incorporating simulated delay and degradation."""
        latency = self.config.simulated_latency_ms if self.config.simulated_latency_ms is not None else base_latency_ms

        # Add degradation penalty if agent is degraded
        if agent_id in self.config.degraded_agent_ids:
            latency += 350.0

        # Small deterministic jitter based on seed
        jitter = self._rng.uniform(1.0, 15.0)
        return round(latency + jitter, 2)


# Re-exports for Day 28 lifecycle fault injection framework
from app.orchestration.fault_injection.lifecycle import (  # noqa: E402
    FaultCategory,
    FaultLifecyclePoint,
    LifecycleFaultInjector,
    LifecycleFaultResult,
    LifecycleFaultRule,
)

__all__ = [
    "FailureInjectionConfig",
    "FailureInjector",
    "FaultCategory",
    "FaultLifecyclePoint",
    "LifecycleFaultInjector",
    "LifecycleFaultResult",
    "LifecycleFaultRule",
]
