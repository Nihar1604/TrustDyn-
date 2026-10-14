"""End-to-end integration tests for Unified Observability, Explainability, and Runtime Tracing."""

import uuid

from app.models.observability import ExecutionTrace, ExecutionTraceEvent, TraceEventType, TraceStatus
from app.models.workflow import WorkflowStep, WorkflowStepStatus
from app.services.observability_service import ObservabilityService
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_full_orchestration_trace_generation(client: TestClient, db_session: Session):
    """End-to-End: Step execution automatically generates ExecutionTrace, populates events, and returns trace_id."""
    # 1. Register candidate agent
    agent_res = client.post(
        "/api/v1/agents",
        json={"name": "TraceIntegratedAgent", "agent_type": "RESEARCH", "capabilities": ["observability_test"]},
    ).json()
    agent_id = agent_res["id"]

    # 2. Create Task & Workflow
    task_res = client.post("/api/v1/tasks", json={"description": "End-to-end trace observation test"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # Bind capability to step
    step_orm = db_session.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
    if step_orm and step_orm.subtask:
        step_orm.subtask.required_capabilities = ["observability_test"]
        db_session.commit()

    # 3. Execute step
    exec_res = client.post(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()
    assert data["status"] == WorkflowStepStatus.COMPLETED.value
    assert data["selected_agent_id"] == agent_id

    # Verify trace_id returned in result
    trace_id = data.get("trace_id")
    assert trace_id is not None

    # 4. Verify ExecutionTrace entity in database
    trace = db_session.query(ExecutionTrace).filter(ExecutionTrace.id == trace_id).first()
    assert trace is not None
    assert trace.status == TraceStatus.COMPLETED.value
    assert trace.final_outcome == "SUCCESS"
    assert trace.selected_agent_id == agent_id
    assert trace.total_duration_ms is not None
    assert trace.explanation_summary is not None
    assert "TraceIntegratedAgent" in trace.explanation_summary

    # 5. Verify Timeline Events
    events = (
        db_session.query(ExecutionTraceEvent)
        .filter(ExecutionTraceEvent.trace_id == trace_id)
        .order_by(ExecutionTraceEvent.timestamp.asc())
        .all()
    )
    assert len(events) >= 5
    event_types = [e.event_type for e in events]
    assert TraceEventType.TASK_ANALYZED.value in event_types
    assert TraceEventType.AGENT_CANDIDATES_IDENTIFIED.value in event_types
    assert TraceEventType.DECISION_MADE.value in event_types
    assert TraceEventType.DECISION_ENFORCED.value in event_types
    assert TraceEventType.AGENT_EXECUTION_STARTED.value in event_types
    assert TraceEventType.AGENT_EXECUTION_COMPLETED.value in event_types
    assert TraceEventType.FEEDBACK_RECORDED.value in event_types
    assert TraceEventType.TRUST_UPDATED.value in event_types
    assert TraceEventType.WORKFLOW_COMPLETED.value in event_types

    # 6. Verify REST API trace summary
    summary_res = client.get(f"/api/v1/observability/traces/{trace_id}/summary")
    assert summary_res.status_code == status.HTTP_200_OK
    summary_data = summary_res.json()
    assert summary_data["trace_id"] == trace_id
    assert summary_data["selected_agent_name"] == "TraceIntegratedAgent"
    assert summary_data["final_outcome"] == "SUCCESS"
    assert len(summary_data["timeline"]) >= 5


def test_custom_trace_id_propagation(client: TestClient, db_session: Session):
    """Verify that a client-supplied trace_id is preserved throughout orchestration."""
    custom_trace_id = str(uuid.uuid4())

    client.post(
        "/api/v1/agents",
        json={"name": "CustomTraceAgent", "agent_type": "RESEARCH", "capabilities": ["custom_trace_cap"]},
    )

    task_res = client.post("/api/v1/tasks", json={"description": "Custom trace ID propagation test"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    step_orm = db_session.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
    if step_orm and step_orm.subtask:
        step_orm.subtask.required_capabilities = ["custom_trace_cap"]
        db_session.commit()

    # Pass custom trace_id
    exec_res = client.post(
        f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute",
        json={"trace_id": custom_trace_id},
    )
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()
    assert data["trace_id"] == custom_trace_id

    # Verify trace exists with that ID
    trace = ObservabilityService.get_trace(db=db_session, trace_id=custom_trace_id)
    assert trace.id == custom_trace_id
    assert trace.final_outcome == "SUCCESS"
