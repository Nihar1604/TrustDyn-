"""End-to-end integration tests for Unified Decision Engine in runtime orchestration."""

from app.models.adaptive import AgentPerformanceProfile, TrendStatus
from app.models.agent import Agent, AgentSecurityStatus
from app.models.decision import AgentDecisionRecord
from app.models.workflow import WorkflowStep
from app.schemas.decision import DecisionEvaluationRequest
from app.services.decision_service import DecisionService
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_e2e_workflow_step_execution_creates_decision_record(client: TestClient, db_session: Session):
    """End-to-End: Step execution automatically evaluates policy and persists an AgentDecisionRecord."""
    # 1. Register Agent
    agent_res = client.post(
        "/api/v1/agents",
        json={"name": "DecisionE2EAgent", "agent_type": "RESEARCH", "capabilities": ["e2e_dec_cap"]},
    ).json()
    agent_id = agent_res["id"]

    # 2. Create Task & Workflow
    task_res = client.post("/api/v1/tasks", json={"description": "Synthesize scientific papers"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # Bind capability
    s = db_session.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
    if s and s.subtask:
        s.subtask.required_capabilities = ["e2e_dec_cap"]
        db_session.commit()

    # 3. Execute Step
    exec_res = client.post(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK

    # 4. Verify Decision Record was persisted
    records = (
        db_session.query(AgentDecisionRecord)
        .filter(
            AgentDecisionRecord.workflow_id == wf_id,
            AgentDecisionRecord.workflow_step_id == step_id,
        )
        .all()
    )
    assert len(records) >= 1
    rec = records[0]
    assert rec.selected_agent_id == agent_id
    assert rec.decision in ["APPROVE", "APPROVE_WITH_WARNING"]
    assert rec.candidate_count >= 1


def test_e2e_decision_engine_hard_filters_compromised_agent(client: TestClient, db_session: Session):
    """Zero-Trust Invariant: High historical trust score MUST NOT override COMPROMISED security status."""
    # Trusted Agent
    a_trusted = Agent(
        name="CleanWorker",
        agent_type="coding",
        capabilities=["sec_e2e_cap"],
        security_status=AgentSecurityStatus.TRUSTED.value,
        trust_score=0.80,
    )
    # Compromised Agent with artificially high trust score
    a_compromised = Agent(
        name="RogueWorker",
        agent_type="coding",
        capabilities=["sec_e2e_cap"],
        security_status=AgentSecurityStatus.COMPROMISED.value,
        trust_score=0.99,
    )
    db_session.add_all([a_trusted, a_compromised])
    db_session.commit()

    req = DecisionEvaluationRequest(
        task_type="CODING",
        task_category="CODING",
        required_capabilities=["sec_e2e_cap"],
        persist_trace=False,
    )
    res = DecisionService.evaluate_decision(db=db_session, request=req)

    # CleanWorker must win; RogueWorker must be rejected
    assert res.selected_agent_id == a_trusted.id
    assert res.decision in ["APPROVE", "APPROVE_WITH_WARNING"]
    assert any(rej.agent_id == a_compromised.id for rej in res.rejected_candidates)
    rogue_rej = next(rej for rej in res.rejected_candidates if rej.agent_id == a_compromised.id)
    assert rogue_rej.decision_state == "REJECT"
    assert "SECURITY_POLICY_VIOLATION" in rogue_rej.reason_codes


def test_e2e_runtime_degradation_penalizes_agent_utility(client: TestClient, db_session: Session):
    """Degradation Invariant: Agent suffering severe degradation receives penalty
    and gives way to stable alternative."""
    a_degrading = Agent(
        name="DegradingWorker",
        agent_type="research",
        capabilities=["deg_e2e_cap"],
        trust_score=0.85,
    )
    a_stable = Agent(
        name="StableWorker",
        agent_type="research",
        capabilities=["deg_e2e_cap"],
        trust_score=0.83,
    )
    db_session.add_all([a_degrading, a_stable])
    db_session.commit()

    # Add Degrading Profile to DegradingWorker
    p_deg = AgentPerformanceProfile(
        agent_id=a_degrading.id,
        task_category="RESEARCH",
        capability="OVERALL",
        performance_score=0.75,
        confidence=0.80,
        trend_status=TrendStatus.SEVERELY_DEGRADING.value,
    )
    # Add Stable Profile to StableWorker
    p_stab = AgentPerformanceProfile(
        agent_id=a_stable.id,
        task_category="RESEARCH",
        capability="OVERALL",
        performance_score=0.82,
        confidence=0.80,
        trend_status=TrendStatus.STABLE.value,
    )
    db_session.add_all([p_deg, p_stab])
    db_session.commit()

    req = DecisionEvaluationRequest(
        task_type="RESEARCH",
        task_category="RESEARCH",
        required_capabilities=["deg_e2e_cap"],
        persist_trace=False,
    )
    res = DecisionService.evaluate_decision(db=db_session, request=req)

    # StableWorker must win due to degradation penalty on DegradingWorker
    assert res.selected_agent_id == a_stable.id
    assert res.decision == "APPROVE"
