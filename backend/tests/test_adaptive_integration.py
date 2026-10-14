"""End-to-end integration tests for Adaptive Learning, Telemetry Feedback, and Degradation Detection."""

from datetime import datetime, timedelta, timezone

from app.models.agent import Agent, AgentSecurityStatus
from app.models.telemetry import ExecutionTelemetry
from app.models.workflow import WorkflowStep
from app.services.adaptive_service import AdaptiveService
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_e2e_execution_telemetry_triggers_adaptive_learning(client: TestClient, db_session: Session):
    """End-to-End: Step execution -> Telemetry recording -> Adaptive profile auto-update -> Recommendation."""
    # 1. Register Agent
    agent_res = client.post(
        "/api/v1/agents",
        json={"name": "AutoLearnAgent", "agent_type": "RESEARCH", "capabilities": ["auto_learn_cap"]},
    ).json()
    agent_id = agent_res["id"]

    # 2. Create Task & Workflow
    task_res = client.post("/api/v1/tasks", json={"description": "Analyze market trends and dataset"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # Bind capability
    s = db_session.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
    if s and s.subtask:
        s.subtask.required_capabilities = ["auto_learn_cap"]
        db_session.commit()

    # 3. Execute step via runtime orchestrator
    exec_res = client.post(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK

    # 4. Verify that Adaptive Profile was automatically generated
    perf_res = client.get(f"/api/v1/adaptive/agents/{agent_id}/performance?task_category=OVERALL")
    assert perf_res.status_code == status.HTTP_200_OK
    p_data = perf_res.json()
    assert p_data["agent_id"] == agent_id
    assert p_data["total_executions"] >= 1
    assert p_data["successful_executions"] >= 1
    assert p_data["historical_success_rate"] == 1.0


def test_e2e_security_and_risk_hard_override_historical_score(client: TestClient, db_session: Session):
    """Security Invariant: High historical score MUST NEVER override critical risk or security disqualification."""
    # Register agent
    agent = Agent(
        name="CompromisedStar",
        agent_type="coding",
        capabilities=["security_test_cap"],
        security_status=AgentSecurityStatus.COMPROMISED.value,
        trust_score=0.95,
    )
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    # Add 10 successful telemetries
    for i in range(10):
        t = ExecutionTelemetry(
            agent_id=agent.id,
            status="SUCCESS",
            outcome="SUCCESS",
            duration_ms=100.0,
            started_at=datetime.now(timezone.utc) - timedelta(minutes=5 * i),
        )
        db_session.add(t)
    db_session.commit()

    # Update profile
    AdaptiveService.update_agent_performance(db=db_session, agent_id=agent.id)

    # Request recommendation
    rec_res = client.post(
        "/api/v1/adaptive/recommend",
        json={"required_capabilities": ["security_test_cap"], "limit": 5},
    )
    assert rec_res.status_code == status.HTTP_200_OK
    recs = rec_res.json()["recommendations"]
    target_rec = next((r for r in recs if r["agent_id"] == agent.id), None)

    assert target_rec is not None
    # MUST be DISQUALIFIED despite 1.0 success rate
    assert target_rec["recommendation_tier"] == "DISQUALIFIED"
    assert "ineligible" in target_rec["reason"].lower() or "risk" in target_rec["reason"].lower()


def test_e2e_degradation_detection_deprioritizes_agent(client: TestClient, db_session: Session):
    """Resilience Invariant: Sudden degradation changes recommendation tier to DEGRADED."""
    now = datetime.now(timezone.utc)
    agent = Agent(name="DegradingAgent", agent_type="research", capabilities=["degrade_test_cap"], trust_score=0.70)
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    # 10 old successes
    for i in range(10):
        t = ExecutionTelemetry(
            agent_id=agent.id,
            status="SUCCESS",
            outcome="SUCCESS",
            duration_ms=100.0,
            started_at=now - timedelta(hours=24 - i),
        )
        db_session.add(t)

    # 5 recent failures
    for i in range(5):
        t = ExecutionTelemetry(
            agent_id=agent.id,
            status="FAILED",
            outcome="FAILURE",
            duration_ms=900.0,
            started_at=now - timedelta(minutes=5 * (5 - i)),
        )
        db_session.add(t)
    db_session.commit()

    AdaptiveService.update_agent_performance(db=db_session, agent_id=agent.id)

    # Verify Trend Diagnosis
    trend_res = client.get(f"/api/v1/adaptive/agents/{agent.id}/trend")
    assert trend_res.status_code == status.HTTP_200_OK
    assert trend_res.json()["trend_status"] in ["DEGRADING", "SEVERELY_DEGRADING"]

    # Verify Recommendation is DEGRADED
    rec_res = client.post(
        "/api/v1/adaptive/recommend",
        json={"required_capabilities": ["degrade_test_cap"], "limit": 5},
    )
    recs = rec_res.json()["recommendations"]
    target_rec = next((r for r in recs if r["agent_id"] == agent.id), None)
    assert target_rec is not None
    assert target_rec["recommendation_tier"] == "DEGRADED"
