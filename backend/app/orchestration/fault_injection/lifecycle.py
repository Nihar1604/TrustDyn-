"""Deterministic Lifecycle Fault-Injection Framework for Multi-Agent Orchestration.

Supports controlled, reproducible fault injection at discrete execution lifecycle points
with deterministic rule evaluation and seed-based reproducibility.
"""

import random
import threading
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class FaultLifecyclePoint(str, Enum):
    """Execution lifecycle points where controlled faults can be injected."""

    BEFORE_SELECTION = "BEFORE_SELECTION"
    AFTER_SELECTION_BEFORE_EXECUTION = "AFTER_SELECTION_BEFORE_EXECUTION"
    DURING_EXECUTION = "DURING_EXECUTION"
    DURING_VERIFICATION = "DURING_VERIFICATION"
    DURING_SECURITY_EVALUATION = "DURING_SECURITY_EVALUATION"
    DURING_PROVISIONING = "DURING_PROVISIONING"
    DURING_EVENT_PUBLICATION = "DURING_EVENT_PUBLICATION"
    DURING_SSE_SUBSCRIPTION = "DURING_SSE_SUBSCRIPTION"
    DURING_RECOVERY = "DURING_RECOVERY"


class FaultCategory(str, Enum):
    """Categorization of failure modes supported by the fault-injection framework."""

    TRANSIENT_TIMEOUT = "TRANSIENT_TIMEOUT"
    PERMANENT_AGENT_FAILURE = "PERMANENT_AGENT_FAILURE"
    MALFORMED_OUTPUT = "MALFORMED_OUTPUT"
    HEALTH_CHECK_FAILURE = "HEALTH_CHECK_FAILURE"
    SECURITY_REJECTION = "SECURITY_REJECTION"
    PROVISIONING_TIMEOUT = "PROVISIONING_TIMEOUT"
    PROVISIONING_QUOTA_EXHAUSTED = "PROVISIONING_QUOTA_EXHAUSTED"
    TELEMETRY_DISCONNECT = "TELEMETRY_DISCONNECT"
    QUEUE_OVERFLOW = "QUEUE_OVERFLOW"
    DUPLICATE_EVENT = "DUPLICATE_EVENT"
    DEPENDENCY_UNAVAILABLE = "DEPENDENCY_UNAVAILABLE"


class LifecycleFaultRule(BaseModel):
    """Declarative rule specifying when, where, and how a fault should be triggered."""

    point: FaultLifecyclePoint = Field(..., description="Target lifecycle intercept point")
    category: FaultCategory = Field(..., description="Category of failure to inject")
    match_agent_id: Optional[str] = Field(None, description="Optional target agent UUID or prefix")
    match_workflow_id: Optional[str] = Field(None, description="Optional target workflow UUID")
    match_step_id: Optional[str] = Field(None, description="Optional target step UUID or alias")
    match_attempt: Optional[int] = Field(None, description="Optional attempt number filter (1-based)")
    max_triggers: int = Field(default=1, ge=1, description="Maximum number of times this rule fires")
    probability: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Stochastic firing probability (1.0 = deterministic)"
    )
    error_message: Optional[str] = Field(None, description="Custom injected error description")
    payload: Optional[Dict[str, Any]] = Field(None, description="Optional arbitrary payload or return value")
    seed: Optional[int] = Field(None, description="Optional random seed override for stochastic evaluations")

    model_config = ConfigDict(from_attributes=True)


class LifecycleFaultResult(BaseModel):
    """Evaluation result emitted when checking for injected faults at a lifecycle point."""

    triggered: bool = Field(default=False, description="Whether a fault was activated")
    point: Optional[FaultLifecyclePoint] = Field(None, description="Intercept point where fault fired")
    category: Optional[FaultCategory] = Field(None, description="Activated failure category")
    error_message: Optional[str] = Field(None, description="Activated error message")
    payload: Optional[Dict[str, Any]] = Field(None, description="Payload associated with the fault")

    model_config = ConfigDict(from_attributes=True)


class LifecycleFaultInjector:
    """Thread-safe, deterministic lifecycle fault injector for multi-agent workflows."""

    def __init__(
        self,
        rules: Optional[List[LifecycleFaultRule]] = None,
        random_seed: int = 42,
    ):
        self._rules: List[LifecycleFaultRule] = list(rules or [])
        self._trigger_counts: Dict[int, int] = {}
        self._recorded_faults: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self.random_seed = random_seed
        self._rng = random.Random(random_seed)

    def add_rule(self, rule: LifecycleFaultRule) -> None:
        """Register a new fault rule."""
        with self._lock:
            self._rules.append(rule)

    def clear_rules(self) -> None:
        """Clear all registered rules and trigger counts."""
        with self._lock:
            self._rules.clear()
            self._trigger_counts.clear()
            self._recorded_faults.clear()

    def evaluate(
        self,
        point: FaultLifecyclePoint,
        context: Optional[Dict[str, Any]] = None,
    ) -> LifecycleFaultResult:
        """Evaluate registered rules against the current execution context at the given point."""
        ctx = context or {}
        agent_id = ctx.get("agent_id")
        workflow_id = ctx.get("workflow_id")
        step_id = ctx.get("step_id")
        attempt_number = ctx.get("attempt_number")

        with self._lock:
            for idx, rule in enumerate(self._rules):
                if rule.point != point:
                    continue

                # Check max triggers
                fired_count = self._trigger_counts.get(idx, 0)
                if fired_count >= rule.max_triggers:
                    continue

                # Check matching filters
                if rule.match_agent_id and agent_id:
                    if rule.match_agent_id != agent_id and not agent_id.startswith(rule.match_agent_id):
                        continue
                elif rule.match_agent_id and not agent_id:
                    continue

                if rule.match_workflow_id and workflow_id and rule.match_workflow_id != workflow_id:
                    continue

                if rule.match_step_id and step_id:
                    if rule.match_step_id != step_id and not step_id.endswith(rule.match_step_id):
                        continue

                if rule.match_attempt is not None and attempt_number is not None:
                    if rule.match_attempt != attempt_number:
                        continue

                # Check probability
                if rule.probability < 1.0:
                    roll = self._rng.random()
                    if roll >= rule.probability:
                        continue

                # Rule matches! Record trigger
                self._trigger_counts[idx] = fired_count + 1
                msg = rule.error_message or f"Controlled injected fault: {rule.category.value} at {point.value}"
                record = {
                    "rule_index": idx,
                    "point": point.value,
                    "category": rule.category.value,
                    "message": msg,
                    "context": dict(ctx),
                }
                self._recorded_faults.append(record)

                return LifecycleFaultResult(
                    triggered=True,
                    point=point,
                    category=rule.category,
                    error_message=msg,
                    payload=rule.payload,
                )

        return LifecycleFaultResult(triggered=False)

    @property
    def recorded_faults(self) -> List[Dict[str, Any]]:
        """Return audit trail of all faults triggered by this injector."""
        with self._lock:
            return list(self._recorded_faults)

    def count_triggered(self, category: Optional[FaultCategory] = None) -> int:
        """Count how many faults of a specific category were triggered."""
        with self._lock:
            if category is None:
                return len(self._recorded_faults)
            return sum(1 for f in self._recorded_faults if f.get("category") == category.value)
