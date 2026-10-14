"""Unit tests for the Mathematical Risk Engine and multi-factor evaluation."""

import pytest
from app.models.agent import Agent, AgentSecurityStatus, AgentStatus
from app.models.security import RiskLevel
from app.models.trust import AgentTrustProfile
from app.orchestration.risk_config import RiskConfig
from app.orchestration.risk_engine import RuleBasedRiskEngine


@pytest.fixture
def risk_engine() -> RuleBasedRiskEngine:
    return RuleBasedRiskEngine()


def test_low_risk_trusted_agent_evaluation(risk_engine: RuleBasedRiskEngine):
    """Verify that a high-trust, trusted security status agent produces LOW risk score."""
    agent = Agent(
        id="agent-trusted-01",
        name="HighAssuranceAgent",
        agent_type="RESEARCH",
        status=AgentStatus.ACTIVE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
        trust_score=0.92,
        total_tasks=50,
        successful_tasks=49,
        average_latency=250.0,
    )
    profile = AgentTrustProfile(
        agent_id=agent.id,
        current_score=0.92,
        confidence=0.95,
        sample_count=50,
    )

    assessment = risk_engine.evaluate_risk(
        agent=agent,
        profile=profile,
        task_type="RESEARCH",
        task_complexity="LOW",
    )

    assert assessment.risk_score < 0.25
    assert assessment.risk_level == RiskLevel.LOW
    assert assessment.factors.trust_risk < 0.15
    assert assessment.factors.security_risk == 0.0
    assert assessment.factors.failure_risk < 0.15
    assert any("High effective trust" in r for r in assessment.reasons)


def test_high_risk_suspicious_agent_evaluation(risk_engine: RuleBasedRiskEngine):
    """Verify that a low-trust, suspicious agent on a critical task produces HIGH/CRITICAL risk."""
    agent = Agent(
        id="agent-flaky-02",
        name="SuspiciousWorker",
        agent_type="CODING",
        status=AgentStatus.ACTIVE.value,
        security_status=AgentSecurityStatus.SUSPICIOUS.value,
        trust_score=0.35,
        total_tasks=20,
        successful_tasks=8,
        average_latency=6200.0,
    )
    profile = AgentTrustProfile(
        agent_id=agent.id,
        current_score=0.35,
        confidence=0.80,
        sample_count=20,
    )

    assessment = risk_engine.evaluate_risk(
        agent=agent,
        profile=profile,
        task_type="SECURITY",
        task_complexity="CRITICAL",
        observed_retry_count=2,
        recent_security_warning=True,
    )

    assert assessment.risk_score >= 0.50
    assert assessment.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]
    assert assessment.factors.trust_risk > 0.50
    assert assessment.factors.security_risk >= 0.70
    assert assessment.factors.failure_risk > 0.40
    assert len(assessment.reasons) >= 3


def test_risk_score_normalization_boundaries(risk_engine: RuleBasedRiskEngine):
    """Verify risk scores strictly obey 0.0 <= Risk <= 1.0 boundary conditions."""
    agent = Agent(
        id="agent-extreme",
        name="WorstCaseAgent",
        agent_type="SECURITY",
        status=AgentStatus.ACTIVE.value,
        security_status=AgentSecurityStatus.COMPROMISED.value,
        trust_score=0.0,
        total_tasks=10,
        successful_tasks=0,
        average_latency=99999.0,
    )
    profile = AgentTrustProfile(agent_id=agent.id, current_score=0.0, confidence=1.0)

    assessment = risk_engine.evaluate_risk(
        agent=agent,
        profile=profile,
        task_type="SECURITY",
        task_complexity="CRITICAL",
        recent_security_violation=True,
    )

    assert 0.0 <= assessment.risk_score <= 1.0
    assert assessment.risk_score >= 0.75
    assert assessment.risk_level == RiskLevel.CRITICAL


def test_task_sensitivity_influence_on_risk(risk_engine: RuleBasedRiskEngine):
    """Verify executing identical agents on SECURITY domain tasks yields higher risk than on GENERAL tasks."""
    agent = Agent(
        id="agent-neutral",
        name="NeutralAgent",
        agent_type="GENERAL",
        status=AgentStatus.ACTIVE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        trust_score=0.70,
    )
    profile = AgentTrustProfile(agent_id=agent.id, current_score=0.70, confidence=0.50)

    assessment_gen = risk_engine.evaluate_risk(agent=agent, profile=profile, task_type="GENERAL", task_complexity="LOW")
    assessment_sec = risk_engine.evaluate_risk(
        agent=agent, profile=profile, task_type="SECURITY", task_complexity="CRITICAL"
    )

    assert assessment_sec.risk_score > assessment_gen.risk_score
    assert assessment_sec.factors.task_risk > assessment_gen.factors.task_risk


def test_custom_risk_weights_validation():
    """Verify that RiskConfig rejects configurations where weights do not sum to 1.0."""
    with pytest.raises(ValueError, match="Risk weights must sum to 1.0"):
        RiskConfig(
            w_trust=0.50,
            w_security=0.50,
            w_failure=0.50,
            w_behavior=0.10,
            w_task=0.10,
        )
