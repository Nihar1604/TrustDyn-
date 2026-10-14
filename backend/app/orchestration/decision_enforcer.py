"""Centralized Decision Enforcement Layer.

Converts abstract policy decision states (APPROVE, APPROVE_WITH_WARNING, DEFER, REJECT, REQUIRE_REPLACEMENT)
into concrete, actionable runtime execution directives.
"""

from typing import Any, Dict, List, Optional

from app.models.decision import DecisionState, RuntimeAction
from app.orchestration.decision_config import DecisionConfig, default_decision_config
from app.schemas.decision import DecisionEvaluationResponse, EnforcementResult


class DecisionEnforcer:
    """Centralized policy enforcement abstraction mapping intelligent decisions into runtime actions."""

    def __init__(self, config: Optional[DecisionConfig] = None):
        self.config = config or default_decision_config

    def enforce(
        self,
        decision_response: DecisionEvaluationResponse,
        config: Optional[DecisionConfig] = None,
    ) -> EnforcementResult:
        """Evaluate a decision response and determine the enforced runtime action and control metadata."""
        cfg = config or self.config
        state = decision_response.decision
        policy_status = decision_response.policy_status

        target_agent_id = decision_response.selected_agent_id
        target_agent_name = decision_response.selected_agent_name
        warnings: List[str] = list(decision_response.warnings)
        metadata: Dict[str, Any] = {
            "decision_record_id": decision_response.decision_record_id,
            "decision_score": decision_response.decision_score,
            "confidence": decision_response.confidence,
            "reason_codes": decision_response.reason_codes,
            "candidate_count": decision_response.candidate_count,
            "eligible_count": decision_response.eligible_count,
            "alternative_count": len(decision_response.alternatives),
            "rejected_count": len(decision_response.rejected_candidates),
        }

        # 1. APPROVE State
        if state == DecisionState.APPROVE.value:
            action = RuntimeAction.EXECUTE.value
            should_execute = True
            should_replace = False
            should_defer = False
            reason = (
                f"Policy COMPLIANT: Authorized execution of agent '{target_agent_name}' "
                f"({target_agent_id}) with composite utility {decision_response.decision_score:.3f}"
            )

        # 2. APPROVE_WITH_WARNING State
        elif state == DecisionState.APPROVE_WITH_WARNING.value:
            action = RuntimeAction.EXECUTE_WITH_WARNING.value
            should_execute = True
            should_replace = False
            should_defer = False
            metadata["heightened_monitoring"] = True
            reason = (
                f"Policy WARNING: Authorized execution with operational warnings for agent '{target_agent_name}': "
                f"{'; '.join(warnings)}"
            )

        # 3. DEFER State
        elif state == DecisionState.DEFER.value:
            action = RuntimeAction.DEFER.value
            should_execute = False
            should_replace = False
            should_defer = True
            metadata["max_deferral_retries"] = cfg.max_deferral_retries
            reason = (
                f"Policy DEFERRED: Execution deferred pending verification: " f"{'; '.join(decision_response.reasons)}"
            )

        # 4. REQUIRE_REPLACEMENT State
        elif state == DecisionState.REQUIRE_REPLACEMENT.value:
            action = RuntimeAction.REPLACE.value
            should_execute = False
            should_replace = True
            should_defer = False
            metadata["max_replacement_attempts"] = cfg.max_replacement_attempts
            reason = (
                f"Policy REPLACE: Primary candidate rejected or disqualified; fallback replacement required: "
                f"{'; '.join(decision_response.reasons)}"
            )

        # 5. REJECT or Unknown State
        else:
            action = RuntimeAction.REJECT.value
            should_execute = False
            should_replace = False
            should_defer = False
            reason = (
                f"Policy VIOLATION: Execution rejected. No eligible agent satisfies policy constraints: "
                f"{'; '.join(decision_response.reasons)}"
            )

        return EnforcementResult(
            action=action,
            target_agent_id=target_agent_id,
            target_agent_name=target_agent_name,
            decision_state=state,
            policy_status=policy_status,
            should_execute=should_execute,
            should_replace=should_replace,
            should_defer=should_defer,
            warnings=warnings,
            reason=reason,
            metadata=metadata,
        )


default_decision_enforcer = DecisionEnforcer()
