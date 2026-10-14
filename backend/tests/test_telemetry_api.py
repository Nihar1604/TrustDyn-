"""Integration tests for Observability, Execution Telemetry, and Metrics REST APIs."""

from app.models.agent import Agent
from app.models.workflow import WorkflowStep
from app.services.telemetry_service import TelemetryService
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_api_get_executions_paginated(client: TestClient, db_session: Session):
    """Test listing execution telemetry records with pagination."""
    agent = Agent(name="ApiTestWorker", agent_type="research", capabilities=["research"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    for i in range(5):
        TelemetryService.start_execution(
            db=db_session,
            workflow_id="wf-api-page",
            workflow_step_id=f"step-{i}",
            task_id="task-page",
            subtask_id=f"sub-{i}",
            agent_id=agent.id,
            attempt_number=1,
        )

    res = client.get("/api/v1/telemetry/executions?workflow_id=wf-api-page&limit=3&offset=0")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["total"] == 5
    assert len(data["items"]) == 3
    assert data["limit"] == 3
    assert data["offset"] == 0


def test_api_get_execution_by_id(client: TestClient, db_session: Session):
    """Test retrieving a single execution telemetry record by UUID."""
    tele = TelemetryService.start_execution(
        db=db_session,
        workflow_id="wf-single",
        workflow_step_id="step-single",
        task_id="task-single",
        subtask_id="sub-single",
        agent_id="agent-single",
        trust_score=0.82,
        risk_score=0.18,
    )
    TelemetryService.complete_execution(db=db_session, telemetry_id=tele.id, duration_ms=145.0)

    # 1. Existing ID
    res = client.get(f"/api/v1/telemetry/executions/{tele.id}")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["id"] == tele.id
    assert data["status"] == "SUCCESS"
    assert data["trust_score_at_execution"] == 0.82
    assert data["duration_ms"] == 145.0

    # 2. Non-existent ID returns 404
    missing_res = client.get("/api/v1/telemetry/executions/00000000-0000-0000-0000-000000000000")
    assert missing_res.status_code == status.HTTP_404_NOT_FOUND


def test_api_get_workflow_and_agent_telemetry(client: TestClient, db_session: Session):
    """Test querying workflow and agent telemetry collections."""
    agent = Agent(name="HistoryAgent", agent_type="research", capabilities=["research"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    t = TelemetryService.start_execution(
        db=db_session,
        workflow_id="wf-coll-123",
        workflow_step_id="step-coll-123",
        task_id="task-coll",
        subtask_id="sub-coll",
        agent_id=agent.id,
    )
    TelemetryService.complete_execution(db=db_session, telemetry_id=t.id, duration_ms=88.0)

    # Workflow telemetry
    wf_res = client.get("/api/v1/telemetry/workflows/wf-coll-123")
    assert wf_res.status_code == status.HTTP_200_OK
    assert len(wf_res.json()) >= 1

    # Agent telemetry
    ag_res = client.get(f"/api/v1/telemetry/agents/{agent.id}")
    assert ag_res.status_code == status.HTTP_200_OK
    assert len(ag_res.json()) >= 1


def test_api_get_system_and_agent_metrics(client: TestClient, db_session: Session):
    """Test system and agent metrics API endpoints."""
    agent = Agent(name="MetricTargetAgent", agent_type="research", capabilities=["research"], trust_score=0.88)
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    t = TelemetryService.start_execution(
        db=db_session,
        workflow_id="wf-met",
        workflow_step_id="step-met",
        task_id="task-met",
        subtask_id="sub-met",
        agent_id=agent.id,
    )
    TelemetryService.complete_execution(db=db_session, telemetry_id=t.id, duration_ms=95.0)

    # System metrics
    sys_res = client.get("/api/v1/telemetry/metrics")
    assert sys_res.status_code == status.HTTP_200_OK
    sys_data = sys_res.json()
    assert "total_executions" in sys_data
    assert "success_rate" in sys_data
    assert "average_latency_ms" in sys_data

    # Agent metrics
    ag_res = client.get(f"/api/v1/telemetry/agents/{agent.id}/metrics")
    assert ag_res.status_code == status.HTTP_200_OK
    ag_data = ag_res.json()
    assert ag_data["agent_id"] == agent.id
    assert ag_data["execution_count"] >= 1
    assert ag_data["success_rate"] >= 0.0


def test_api_telemetry_health(client: TestClient):
    """Test telemetry subsystem health endpoint."""
    res = client.get("/api/v1/telemetry/health")
    assert res.status_code == status.HTTP_200_OK
    assert res.json()["status"] == "healthy"


def test_api_runtime_orchestrator_creates_telemetry_end_to_end(client: TestClient, db_session: Session):
    """End-to-End Verification: Workflow execution automatically creates and persists ExecutionTelemetry."""
    # 1. Register capable agent
    agent_res = client.post(
        "/api/v1/agents",
        json={"name": "LiveTelemetryAgent", "agent_type": "RESEARCH", "capabilities": ["telemetry_e2e_cap"]},
    ).json()

    # 2. Create Task & Workflow
    task_res = client.post("/api/v1/tasks", json={"description": "Analyze telemetry data flow"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # Bind step subtask to capability
    s = db_session.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
    if s and s.subtask:
        s.subtask.required_capabilities = ["telemetry_e2e_cap"]
        db_session.commit()

    # 3. Execute step via runtime orchestrator
    exec_res = client.post(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK

    # 4. Verify telemetry was recorded and is queryable
    tele_res = client.get(f"/api/v1/telemetry/workflows/{wf_id}")
    assert tele_res.status_code == status.HTTP_200_OK
    tele_items = tele_res.json()
    assert len(tele_items) >= 1
    t = tele_items[0]
    assert t["workflow_id"] == wf_id
    assert t["workflow_step_id"] == step_id
    assert t["agent_id"] == agent_res["id"]
    assert t["status"] == "SUCCESS"
    assert t["outcome"] == "SUCCESS"
    assert t["duration_ms"] > 0
    assert t["trust_score_at_execution"] is not None
