"""Recovery Manager implementing failure classification, deterministic recovery strategies,
and resilient agent replacement."""

import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.models.agent import Agent, AgentSecurityStatus, AgentStatus
from app.models.recovery import (
    FailureType,
    RecoveryEvent,
    RecoveryStatus,
    RecoveryStrategy,
)
from app.orchestration.recovery_config import RecoveryConfig, default_recovery_config
from app.schemas.recovery import RecoveryDecision
from sqlalchemy.orm import Session

logger = logging.getLogger("trust_orchestrator.recovery_manager")


class BaseRecoveryManager(ABC):
    """Abstract interface defining required contract for failure classification and workflow recovery."""

    @abstractmethod
    def classify_failure(
        self,
        error: Optional[str] = None,
        status: Optional[str] = None,
        security_threats: Optional[List[Any]] = None,
        latency_ms: float = 0.0,
        agent: Optional[Agent] = None,
    ) -> FailureType:
        """Classify execution failure into a structured categorical FailureType."""
        pass

    @abstractmethod
    def decide_strategy(
        self,
        failure_type: FailureType,
        agent_attempt_count: int,
        total_replacements: int,
        current_risk_score: float = 0.0,
        is_optional_step: bool = False,
    ) -> RecoveryDecision:
        """Evaluate failure parameters to choose a deterministic recovery strategy."""
        pass


class RecoveryManager(BaseRecoveryManager):
    """Concrete orchestrator component managing failure classification, resilience policies,
    and agent replacement."""

    def __init__(self, config: Optional[RecoveryConfig] = None):
        self.config = config or default_recovery_config

    def classify_failure(
        self,
        error: Optional[str] = None,
        status: Optional[str] = None,
        security_threats: Optional[List[Any]] = None,
        latency_ms: float = 0.0,
        agent: Optional[Agent] = None,
    ) -> FailureType:
        """Classify execution failure into a structured categorical FailureType."""
        err_lower = (error or "").lower()

        # 1. Security Violation Priority
        if (
            security_threats
            or status == "SECURITY_VIOLATION"
            or "security" in err_lower
            or "prompt injection" in err_lower
            or "unauthorized" in err_lower
            or "exfiltration" in err_lower
            or "blacklist" in err_lower
        ):
            return FailureType.SECURITY_VIOLATION

        # 2. Timeout Classification
        if (
            status == "TIMEOUT"
            or latency_ms >= self.config.timeout_threshold_ms
            or "timeout" in err_lower
            or "timed out" in err_lower
        ):
            return FailureType.TIMEOUT

        # 3. Agent Availability / Lifecycle Status
        if agent is not None:
            if agent.status in [AgentStatus.INACTIVE.value, AgentStatus.SUSPENDED.value]:
                return FailureType.AGENT_UNAVAILABLE
            if agent.security_status == AgentSecurityStatus.BLOCKED.value:
                return FailureType.SECURITY_VIOLATION
            if agent.security_status == AgentSecurityStatus.COMPROMISED.value:
                return FailureType.HIGH_RISK

        # 4. Tool & External Resource Failures
        if "tool" in err_lower or "api" in err_lower or "call_tool" in err_lower:
            return FailureType.TOOL_FAILURE

        # 5. Resource & Memory Exhaustion
        if (
            "rate limit" in err_lower
            or "out of memory" in err_lower
            or "oom" in err_lower
            or "quota" in err_lower
            or "resource" in err_lower
        ):
            return FailureType.RESOURCE_EXHAUSTION

        # 6. Infrastructure / Network
        if "connection" in err_lower or "network" in err_lower or "unreachable" in err_lower or "socket" in err_lower:
            return FailureType.INFRASTRUCTURE_FAILURE

        # 7. Default Agent Execution Failure
        if err_lower:
            return FailureType.AGENT_FAILURE

        return FailureType.UNKNOWN

    def decide_strategy(
        self,
        failure_type: FailureType,
        agent_attempt_count: int,
        total_replacements: int,
        current_risk_score: float = 0.0,
        is_optional_step: bool = False,
    ) -> RecoveryDecision:
        """Evaluate failure parameters to choose a deterministic recovery strategy."""
        # 1. Security Violation Invariant: Never retry the same offending agent
        if failure_type == FailureType.SECURITY_VIOLATION:
            if total_replacements < self.config.max_replacements_per_step and self.config.replacement_enabled:
                return RecoveryDecision(
                    failure_type=failure_type,
                    strategy=RecoveryStrategy.REPLACE_AGENT,
                    should_retry=False,
                    should_replace=True,
                    is_terminal=False,
                    reason=(
                        "Security violation detected. Current agent is quarantined and excluded; "
                        "initiating dynamic replacement with a verified trusted agent."
                    ),
                    metadata={"security_breach": True, "replacement_number": total_replacements + 1},
                )
            else:
                return RecoveryDecision(
                    failure_type=failure_type,
                    strategy=RecoveryStrategy.FAIL_WORKFLOW,
                    should_retry=False,
                    should_replace=False,
                    is_terminal=True,
                    reason=(
                        "Security violation detected and replacement budget exhausted. "
                        "Workflow terminated safely to prevent further exposure."
                    ),
                    metadata={"security_breach": True, "exhausted": True},
                )

        # 2. Critical Risk Invariant: Do not reuse candidate with critical risk
        if current_risk_score >= self.config.critical_risk_threshold:
            if total_replacements < self.config.max_replacements_per_step and self.config.replacement_enabled:
                return RecoveryDecision(
                    failure_type=FailureType.HIGH_RISK,
                    strategy=RecoveryStrategy.REPLACE_AGENT,
                    should_retry=False,
                    should_replace=True,
                    is_terminal=False,
                    reason=(
                        f"Agent risk score ({current_risk_score:.2f}) exceeds critical threshold "
                        f"({self.config.critical_risk_threshold:.2f}). Replacing candidate."
                    ),
                    metadata={"risk_score": current_risk_score, "replacement_number": total_replacements + 1},
                )
            else:
                return RecoveryDecision(
                    failure_type=FailureType.HIGH_RISK,
                    strategy=RecoveryStrategy.FAIL_WORKFLOW,
                    should_retry=False,
                    should_replace=False,
                    is_terminal=True,
                    reason="Critical risk threshold reached and replacement budget exhausted.",
                    metadata={"risk_score": current_risk_score, "exhausted": True},
                )

        # 3. Transient Failure: Retry Same Agent if under retry limit
        if agent_attempt_count <= self.config.max_retries_per_agent and failure_type in [
            FailureType.AGENT_FAILURE,
            FailureType.TOOL_FAILURE,
            FailureType.INFRASTRUCTURE_FAILURE,
            FailureType.TIMEOUT,
        ]:
            return RecoveryDecision(
                failure_type=failure_type,
                strategy=RecoveryStrategy.RETRY_SAME_AGENT,
                should_retry=True,
                should_replace=False,
                is_terminal=False,
                reason=(
                    f"Transient failure ({failure_type.value}) on attempt {agent_attempt_count}. "
                    f"Retrying same agent (attempt {agent_attempt_count + 1}/"
                    f"{self.config.max_retries_per_agent + 1})."
                ),
                metadata={"retry_count": agent_attempt_count + 1},
            )

        # 4. Replacement: If retries exceeded or agent unavailable/timed out
        if total_replacements < self.config.max_replacements_per_step and self.config.replacement_enabled:
            return RecoveryDecision(
                failure_type=failure_type,
                strategy=RecoveryStrategy.REPLACE_AGENT,
                should_retry=False,
                should_replace=True,
                is_terminal=False,
                reason=(
                    f"Failure ({failure_type.value}) exceeded retry limit for current agent. "
                    f"Excluding agent and selecting replacement "
                    f"{total_replacements + 1}/{self.config.max_replacements_per_step}."
                ),
                metadata={"replacement_number": total_replacements + 1},
            )

        # 5. Optional Step Skipping
        if is_optional_step and self.config.allow_step_skipping:
            return RecoveryDecision(
                failure_type=failure_type,
                strategy=RecoveryStrategy.SKIP_STEP,
                should_retry=False,
                should_replace=False,
                is_terminal=False,
                reason="All recovery avenues exhausted for optional step. Skipping step to preserve workflow.",
                metadata={"skipped": True},
            )

        # 6. Terminal Failure
        return RecoveryDecision(
            failure_type=failure_type,
            strategy=RecoveryStrategy.FAIL_WORKFLOW,
            should_retry=False,
            should_replace=False,
            is_terminal=True,
            reason=(
                f"Recovery exhausted for step failure ({failure_type.value}). "
                f"All {self.config.max_replacements_per_step} replacements and retries completed without success."
            ),
            metadata={"exhausted": True},
        )

    def create_recovery_event(
        self,
        db: Session,
        workflow_id: str,
        workflow_step_id: str,
        failed_agent_id: Optional[str],
        failure_type: FailureType,
        strategy: RecoveryStrategy,
        attempt_number: int,
        reason: str,
        context_snapshot: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        status: RecoveryStatus = RecoveryStatus.IN_PROGRESS,
    ) -> RecoveryEvent:
        """Persist a new immutable RecoveryEvent audit entity."""
        event = RecoveryEvent(
            workflow_id=workflow_id,
            workflow_step_id=workflow_step_id,
            failed_agent_id=failed_agent_id,
            failure_type=failure_type.value if hasattr(failure_type, "value") else str(failure_type),
            recovery_strategy=strategy.value if hasattr(strategy, "value") else str(strategy),
            attempt_number=attempt_number,
            status=status.value if hasattr(status, "value") else str(status),
            reason=reason,
            context_snapshot=context_snapshot or {},
            recovery_metadata=metadata or {},
            started_at=datetime.now(timezone.utc),
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        logger.info(
            f"Recorded RecoveryEvent '{event.id}': step='{workflow_step_id}' "
            f"failure='{failure_type.value}' strategy='{strategy.value}' status='{status.value}'"
        )
        return event

    def resolve_recovery_event(
        self,
        db: Session,
        event: RecoveryEvent,
        status: RecoveryStatus,
        replacement_agent_id: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> RecoveryEvent:
        """Update and finalize a persisted RecoveryEvent outcome."""
        event.status = status.value if hasattr(status, "value") else str(status)
        event.completed_at = datetime.now(timezone.utc)
        if replacement_agent_id:
            event.replacement_agent_id = replacement_agent_id
        if reason:
            event.reason = f"{event.reason} | Resolution: {reason}"
        db.commit()
        db.refresh(event)
        logger.info(
            f"Resolved RecoveryEvent '{event.id}': status='{status.value}' "
            f"replacement_agent='{replacement_agent_id}'"
        )
        return event


# Global singleton instance
recovery_manager = RecoveryManager()
