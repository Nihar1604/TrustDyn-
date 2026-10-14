"""End-to-end tests for Closed-Loop Decision Enforcement, Execution, and Feedback Control."""

from app.models.adaptive import AgentPerformanceProfile
from app.models.agent import Agent
from app.models.decision import AgentDecisionRecord, DecisionState, RuntimeAction
from app.models.telemetry import ExecutionTelemetry
from app.models.trust import AgentTrustProfile
from app.models.workflow import WorkflowStep, WorkflowStepStatus
from app.schemas.decision import DecisionEvaluationRequest
from app.services.decision_service import DecisionService
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_closed_loop_execution_records_feedback_and_updates_profiles(client: TestClient, db_session: Session):
    """Closed-Loop Test: Step execution enforces decision, links telemetry, updates profiles, and logs feedback."""
    # 1. Register Agent
    agent_res = client.post(
        "/api/v1/agents",
        json={"name": "FeedbackLoopWorker", "agent_type": "RESEARCH", "capabilities": ["closed_loop_cap"]},
    ).json()
    agent_id = agent_res["id"]

    # 2. Create Task & Workflow
    task_res = client.post("/api/v1/tasks", json={"description": "Closed-loop research experiment"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # Bind capability to step
    step_orm = db_session.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
    if step_orm and step_orm.subtask:
        step_orm.subtask.required_capabilities = ["closed_loop_cap"]
        db_session.commit()

    # 3. Execute Step through Runtime Orchestrator
    exec_res = client.post(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()
    assert data["status"] == WorkflowStepStatus.COMPLETED.value
    assert data["selected_agent_id"] == agent_id

    # 4. Verify Decision Record Feedback
    decision_records = (
        db_session.query(AgentDecisionRecord)
        .filter(
            AgentDecisionRecord.workflow_id == wf_id,
            AgentDecisionRecord.workflow_step_id == step_id,
        )
        .all()
    )
    assert len(decision_records) >= 1
    rec = decision_records[0]
    assert rec.selected_agent_id == agent_id
    assert rec.enforced_action in [RuntimeAction.EXECUTE.value, RuntimeAction.EXECUTE_WITH_WARNING.value]
    assert rec.feedback_recorded is True
    assert rec.execution_outcome == "SUCCESS"
    assert rec.feedback_recorded_at is not None

    # 5. Verify Telemetry Decision Linkage
    telemetry = (
        db_session.query(ExecutionTelemetry)
        .filter(
            ExecutionTelemetry.workflow_id == wf_id,
            ExecutionTelemetry.workflow_step_id == step_id,
        )
        .first()
    )
    assert telemetry is not None
    assert telemetry.decision_record_id == rec.id
    assert telemetry.outcome == "SUCCESS"

    # 6. Verify Trust and Adaptive Profiles Updated
    trust_prof = db_session.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == agent_id).first()
    assert trust_prof is not None
    assert trust_prof.sample_count >= 1

    perf_prof = db_session.query(AgentPerformanceProfile).filter(AgentPerformanceProfile.agent_id == agent_id).first()
    assert perf_prof is not None
    assert perf_prof.total_executions >= 1
    assert perf_prof.successful_executions >= 1


def test_closed_loop_feedback_affects_subsequent_decision(client: TestClient, db_session: Session):
    """Closed-Loop Feedback: A failed execution drops trust/performance and alters subsequent decision winner."""
    # Agent 1 starts slightly higher but will fail
    a1 = Agent(name="DegradingLeader", agent_type="coding", capabilities=["code_loop_cap"], trust_score=0.85)
    # Agent 2 is reliable standby
    a2 = Agent(name="ReliableStandby", agent_type="coding", capabilities=["code_loop_cap"], trust_score=0.82)
    db_session.add_all([a1, a2])
    db_session.commit()

    # Initial Decision Evaluation selects a1
    req1 = DecisionEvaluationRequest(
        task_type="CODING",
        task_category="CODING",
        required_capabilities=["code_loop_cap"],
        persist_trace=True,
    )
    dec1 = DecisionService.evaluate_decision(db=db_session, request=req1)
    assert dec1.selected_agent_id == a1.id

    # Record a critical execution failure on a1
    DecisionService.record_feedback(
        db=db_session,
        decision_id=dec1.decision_record_id,
        outcome="FAILURE",
        duration_ms=500.0,
        error_message="Severe runtime crash in execution",
    )

    # Ingest trust penalty and update adaptive profile for a1
    from app.schemas.trust import TrustObservationRequest
    from app.services.adaptive_service import AdaptiveService
    from app.services.trust_service import TrustService

    TrustService.update_trust(
        db=db_session,
        agent_id=a1.id,
        observation=TrustObservationRequest(
            task_success=False,
            task_failure=True,
            reason="Severe crash",
        ),
    )
    AdaptiveService.update_agent_performance(db=db_session, agent_id=a1.id)

    # Subsequent Decision Evaluation on the same task now selects a2!
    dec2 = DecisionService.evaluate_decision(db=db_session, request=req1)
    assert dec2.selected_agent_id == a2.id
    assert dec2.decision in [DecisionState.APPROVE.value, DecisionState.APPROVE_WITH_WARNING.value]


def test_enforcement_replacement_loop_prevented_beyond_max_attempts(client: TestClient, db_session: Session):
    """Loop Protection Invariant: When all candidates fail or require replacement, loop cleanly halts."""
    # Create task & workflow
    task_res = client.post("/api/v1/tasks", json={"description": "Exhaustion task"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # Bind unique capability that NO agent possesses
    step_orm = db_session.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
    if step_orm and step_orm.subtask:
        step_orm.subtask.required_capabilities = ["nonexistent_impossible_capability"]
        db_session.commit()

    exec_res = client.post(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()
    assert data["status"] == WorkflowStepStatus.FAILED.value
    assert "No eligible agent" in data["error"] or "capabilities" in data["error"]
