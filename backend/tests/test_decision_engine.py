"""Unit tests for the Unified Intelligent Decision & Policy Engine."""

import pytest
from app.models.adaptive import AgentPerformanceProfile, TrendStatus
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.decision import DecisionState, PolicyStatus, ReasonCode
from app.models.security import AgentRiskAssessment
from app.models.trust import AgentTrustProfile
from app.orchestration.decision_config import DecisionConfig
from app.orchestration.decision_engine import UnifiedDecisionEngine
from app.schemas.decision import DecisionEvaluationRequest


def test_decision_config_validation():
    """Test validation of decision configuration weights and thresholds."""
    cfg = DecisionConfig()
    cfg.validate()

    # Invalid weights sum
    with pytest.raises(ValueError, match="Decision utility weights must sum to 1.0"):
        bad_cfg = DecisionConfig(w_trust=0.90)
        bad_cfg.validate()

    # Invalid risk threshold
    with pytest.raises(ValueError, match="max_allowed_risk"):
        bad_cfg = DecisionConfig(max_allowed_risk=1.5)
        bad_cfg.validate()


def test_hard_constraint_capability_mismatch():
    """Test that candidate with missing capabilities is rejected with MISSING_CAPABILITY reason code."""
    engine = UnifiedDecisionEngine()
    agent = Agent(
        name="CodingAgent",
        agent_type="coding",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        capabilities=["python_dev", "debugging"],
    )
    req = DecisionEvaluationRequest(required_capabilities=["python_dev", "penetration_testing"])

    eval_res = engine.evaluate_candidate(
        agent=agent,
        trust_profile=None,
        risk_assessment=None,
        performance_profile=None,
        request=req,
    )

    assert not eval_res.eligible
    assert eval_res.decision_state == DecisionState.REJECT.value
    assert eval_res.policy_status == PolicyStatus.VIOLATION.value
    assert ReasonCode.MISSING_CAPABILITY.value in eval_res.reason_codes
    assert any("Missing required capabilities" in r for r in eval_res.rejection_reasons)


def test_hard_constraint_inactive_and_unavailable():
    """Test rejection when agent is INACTIVE or BUSY."""
    engine = UnifiedDecisionEngine()
    agent_inactive = Agent(
        name="OffAgent",
        status=AgentStatus.INACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        capabilities=["test"],
    )
    agent_busy = Agent(
        name="BusyAgent",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.BUSY.value,
        capabilities=["test"],
    )
    req = DecisionEvaluationRequest(required_capabilities=["test"])

    eval_inact = engine.evaluate_candidate(
        agent=agent_inactive, trust_profile=None, risk_assessment=None, performance_profile=None, request=req
    )
    assert not eval_inact.eligible
    assert ReasonCode.AGENT_INACTIVE.value in eval_inact.reason_codes

    eval_busy = engine.evaluate_candidate(
        agent=agent_busy, trust_profile=None, risk_assessment=None, performance_profile=None, request=req
    )
    assert not eval_busy.eligible
    assert ReasonCode.AGENT_UNAVAILABLE.value in eval_busy.reason_codes


def test_hard_constraint_critical_risk_and_security_status():
    """Test rejection when agent has critical risk score >= 0.70 or COMPROMISED security status."""
    engine = UnifiedDecisionEngine()
    agent_comp = Agent(
        name="BadAgent",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.COMPROMISED.value,
        capabilities=["test"],
    )
    agent_risky = Agent(
        name="RiskyAgent",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        capabilities=["test"],
    )
    risk_high = AgentRiskAssessment(risk_score=0.85, risk_level="CRITICAL")
    req = DecisionEvaluationRequest(required_capabilities=["test"])

    eval_comp = engine.evaluate_candidate(
        agent=agent_comp, trust_profile=None, risk_assessment=None, performance_profile=None, request=req
    )
    assert not eval_comp.eligible
    assert ReasonCode.SECURITY_POLICY_VIOLATION.value in eval_comp.reason_codes

    eval_risk = engine.evaluate_candidate(
        agent=agent_risky, trust_profile=None, risk_assessment=risk_high, performance_profile=None, request=req
    )
    assert not eval_risk.eligible
    assert ReasonCode.HIGH_RISK.value in eval_risk.reason_codes


def test_soft_preferences_high_trust_and_performance():
    """Test utility calculation and APPROVE decision for high trust, high performing agent."""
    engine = UnifiedDecisionEngine()
    agent = Agent(
        name="StarAgent",
        agent_type="research",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
        capabilities=["research"],
        trust_score=0.95,
        average_latency=200.0,
    )
    trust_prof = AgentTrustProfile(agent_id="star-id", current_score=0.92, confidence=0.85, resource_score=1.0)
    risk_assess = AgentRiskAssessment(risk_score=0.10, risk_level="LOW")
    perf_prof = AgentPerformanceProfile(
        task_category="RESEARCH",
        capability="OVERALL",
        performance_score=0.94,
        confidence=0.80,
        trend_status=TrendStatus.STABLE.value,
    )
    req = DecisionEvaluationRequest(task_type="RESEARCH", task_category="RESEARCH", required_capabilities=["research"])

    eval_res = engine.evaluate_candidate(
        agent=agent,
        trust_profile=trust_prof,
        risk_assessment=risk_assess,
        performance_profile=perf_prof,
        request=req,
    )

    assert eval_res.eligible
    assert eval_res.decision_state == DecisionState.APPROVE.value
    assert eval_res.policy_status == PolicyStatus.COMPLIANT.value
    assert eval_res.utility_score >= 0.75
    assert ReasonCode.HIGH_TRUST.value in eval_res.reason_codes
    assert ReasonCode.LOW_RISK.value in eval_res.reason_codes
    assert ReasonCode.HIGH_HISTORICAL_PERFORMANCE.value in eval_res.reason_codes


def test_degradation_penalty_and_warning_decision_state():
    """Test that degrading trend trajectory applies penalty and produces APPROVE_WITH_WARNING."""
    engine = UnifiedDecisionEngine()
    agent = Agent(
        name="DegradingWorker",
        agent_type="coding",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        capabilities=["coding"],
        trust_score=0.80,
    )
    trust_prof = AgentTrustProfile(current_score=0.80, confidence=0.80)
    risk_assess = AgentRiskAssessment(risk_score=0.20, risk_level="LOW")
    perf_prof = AgentPerformanceProfile(
        task_category="CODING",
        capability="OVERALL",
        performance_score=0.80,
        confidence=0.80,
        trend_status=TrendStatus.DEGRADING.value,
    )
    req = DecisionEvaluationRequest(task_type="CODING", task_category="CODING", required_capabilities=["coding"])

    eval_res = engine.evaluate_candidate(
        agent=agent,
        trust_profile=trust_prof,
        risk_assessment=risk_assess,
        performance_profile=perf_prof,
        request=req,
    )

    assert eval_res.eligible
    assert eval_res.decision_state == DecisionState.APPROVE_WITH_WARNING.value
    assert eval_res.policy_status == PolicyStatus.WARNING.value
    assert eval_res.component_scores.degradation_penalty > 0.0
    assert any("degradation" in w.lower() for w in eval_res.warnings)


def test_deterministic_candidate_ranking_and_tie_breaking():
    """Test ranking ordering by utility score, effective trust, and agent id tie-breaking."""
    engine = UnifiedDecisionEngine()
    a1 = Agent(
        name="Alpha",
        agent_type="research",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        capabilities=["research"],
        trust_score=0.90,
    )
    a2 = Agent(
        name="Beta",
        agent_type="research",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        capabilities=["research"],
        trust_score=0.80,
    )
    req = DecisionEvaluationRequest(required_capabilities=["research"])

    c1 = engine.evaluate_candidate(
        agent=a1, trust_profile=None, risk_assessment=None, performance_profile=None, request=req
    )
    c2 = engine.evaluate_candidate(
        agent=a2, trust_profile=None, risk_assessment=None, performance_profile=None, request=req
    )

    ranked = engine.rank_candidates([c2, c1])
    assert len(ranked) == 2
    assert ranked[0].agent_id == c1.agent_id
    assert ranked[0].utility_score > ranked[1].utility_score


def test_evaluate_orchestration_decision_no_eligible_rejection():
    """Test that when all candidates are ineligible, decision engine returns REJECT with reasons."""
    engine = UnifiedDecisionEngine()
    a1 = Agent(
        name="Blocked1",
        status=AgentStatus.ACTIVE.value,
        security_status=AgentSecurityStatus.BLOCKED.value,
        capabilities=["res"],
    )
    a2 = Agent(
        name="Busy1", status=AgentStatus.ACTIVE.value, availability=AgentAvailability.BUSY.value, capabilities=["res"]
    )
    req = DecisionEvaluationRequest(required_capabilities=["res"])

    c1 = engine.evaluate_candidate(
        agent=a1, trust_profile=None, risk_assessment=None, performance_profile=None, request=req
    )
    c2 = engine.evaluate_candidate(
        agent=a2, trust_profile=None, risk_assessment=None, performance_profile=None, request=req
    )

    decision_res = engine.evaluate_orchestration_decision([c1, c2], request=req)
    assert decision_res.decision == DecisionState.REJECT.value
    assert decision_res.policy_status == PolicyStatus.VIOLATION.value
    assert decision_res.selected_agent_id is None
    assert decision_res.eligible_count == 0
    assert len(decision_res.rejected_candidates) == 2
