"""Unit tests for the DecisionEnforcer policy mapping layer."""

from app.models.decision import DecisionState, PolicyStatus, RuntimeAction
from app.orchestration.decision_config import DecisionConfig
from app.orchestration.decision_enforcer import DecisionEnforcer
from app.schemas.decision import DecisionEvaluationResponse


def test_enforcer_approve_to_execute():
    """Test mapping of APPROVE decision state to EXECUTE runtime action."""
    enforcer = DecisionEnforcer()
    dec_res = DecisionEvaluationResponse(
        decision=DecisionState.APPROVE.value,
        policy_status=PolicyStatus.COMPLIANT.value,
        selected_agent_id="agent-123",
        selected_agent_name="AlphaAgent",
        confidence=0.85,
        decision_score=0.92,
        reasons=["High trust and capability match"],
        reason_codes=["HIGH_TRUST", "CAPABILITY_MATCH"],
        candidate_count=2,
        eligible_count=2,
    )

    result = enforcer.enforce(decision_response=dec_res)

    assert result.action == RuntimeAction.EXECUTE.value
    assert result.should_execute is True
    assert result.should_replace is False
    assert result.should_defer is False
    assert result.target_agent_id == "agent-123"
    assert "COMPLIANT" in result.reason


def test_enforcer_approve_with_warning():
    """Test mapping of APPROVE_WITH_WARNING to EXECUTE_WITH_WARNING with monitoring metadata."""
    enforcer = DecisionEnforcer()
    dec_res = DecisionEvaluationResponse(
        decision=DecisionState.APPROVE_WITH_WARNING.value,
        policy_status=PolicyStatus.WARNING.value,
        selected_agent_id="agent-456",
        selected_agent_name="BetaAgent",
        confidence=0.60,
        decision_score=0.72,
        warnings=["Elevated operational risk level (Score: 0.48)"],
        reasons=["Approved with operational warnings"],
        reason_codes=["CAPABILITY_MATCH"],
        candidate_count=2,
        eligible_count=1,
    )

    result = enforcer.enforce(decision_response=dec_res)

    assert result.action == RuntimeAction.EXECUTE_WITH_WARNING.value
    assert result.should_execute is True
    assert result.should_replace is False
    assert result.metadata.get("heightened_monitoring") is True
    assert len(result.warnings) == 1


def test_enforcer_defer_action():
    """Test mapping of DEFER decision state to DEFER runtime action."""
    enforcer = DecisionEnforcer(config=DecisionConfig(max_deferral_retries=3))
    dec_res = DecisionEvaluationResponse(
        decision=DecisionState.DEFER.value,
        policy_status=PolicyStatus.WARNING.value,
        selected_agent_id="agent-789",
        selected_agent_name="GammaAgent",
        confidence=0.10,
        decision_score=0.65,
        reasons=["Critical task complexity requires verified confidence"],
        reason_codes=["LOW_CONFIDENCE"],
        candidate_count=1,
        eligible_count=1,
    )

    result = enforcer.enforce(decision_response=dec_res)

    assert result.action == RuntimeAction.DEFER.value
    assert result.should_execute is False
    assert result.should_defer is True
    assert result.metadata.get("max_deferral_retries") == 3


def test_enforcer_require_replacement_action():
    """Test mapping of REQUIRE_REPLACEMENT to REPLACE runtime action."""
    enforcer = DecisionEnforcer()
    dec_res = DecisionEvaluationResponse(
        decision=DecisionState.REQUIRE_REPLACEMENT.value,
        policy_status=PolicyStatus.WARNING.value,
        selected_agent_id="agent-999",
        selected_agent_name="FailingAgent",
        confidence=0.50,
        decision_score=0.40,
        reasons=["Agent failed execution attempt"],
        reason_codes=["SEVERE_DEGRADATION"],
        candidate_count=3,
        eligible_count=2,
    )

    result = enforcer.enforce(decision_response=dec_res)

    assert result.action == RuntimeAction.REPLACE.value
    assert result.should_execute is False
    assert result.should_replace is True
    assert result.metadata.get("max_replacement_attempts") == 3


def test_enforcer_reject_action():
    """Test mapping of REJECT to REJECT runtime action."""
    enforcer = DecisionEnforcer()
    dec_res = DecisionEvaluationResponse(
        decision=DecisionState.REJECT.value,
        policy_status=PolicyStatus.VIOLATION.value,
        selected_agent_id=None,
        selected_agent_name=None,
        confidence=0.0,
        decision_score=0.0,
        reasons=["No eligible candidates satisfy zero-trust policy"],
        reason_codes=["SECURITY_POLICY_VIOLATION"],
        candidate_count=2,
        eligible_count=0,
    )

    result = enforcer.enforce(decision_response=dec_res)

    assert result.action == RuntimeAction.REJECT.value
    assert result.should_execute is False
    assert result.should_replace is False
    assert result.should_defer is False
    assert "VIOLATION" in result.reason
