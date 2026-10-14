"""Integration tests for autonomous multi-step workflow execution and step-level consensus verification."""

from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.trust import AgentTrustProfile
from app.models.workflow import WorkflowStatus
from app.orchestration.runtime_orchestrator import runtime_orchestrator
from app.schemas.runtime import StepExecutionRequest
from app.schemas.task import TaskCreateRequest, TaskPriority
from app.services.task_service import TaskService
from app.services.workflow_service import WorkflowService
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def _seed_agent_fleet(db: Session):
    """Seed comprehensive agent fleet covering all standard task and subtask capabilities."""
    roles = [
        (
            "ResearchAgent",
            "research",
            ["research", "web_search", "summarization", "literature_review", "data_analysis", "report_generation"],
        ),
        (
            "CodingAgent",
            "coding",
            ["coding", "debugging", "code_generation", "data_analysis", "data_processing", "report_generation"],
        ),
        (
            "DataAgent",
            "data",
            ["data_analysis", "statistics", "visualization", "data_processing", "coding", "report_generation"],
        ),
        (
            "SecurityAgent",
            "security",
            [
                "security_analysis",
                "threat_detection",
                "risk_analysis",
                "vulnerability_scan",
                "compliance",
                "audit",
                "report_generation",
            ],
        ),
        (
            "VerifierAgent",
            "verifier",
            ["verification", "fact_checking", "quality_assurance", "audit", "security_analysis", "report_generation"],
        ),
        (
            "PolymathAgent",
            "research",
            [
                "research",
                "coding",
                "data_analysis",
                "statistics",
                "security_analysis",
                "verification",
                "summarization",
                "report_generation",
                "audit",
            ],
        ),
    ]
    for name, a_type, caps in roles:
        agent = Agent(
            name=name,
            agent_type=a_type,
            capabilities=caps,
            status=AgentStatus.ACTIVE.value,
            security_status=AgentSecurityStatus.TRUSTED.value,
            availability=AgentAvailability.AVAILABLE.value,
            trust_score=0.90,
        )
        db.add(agent)
        db.flush()
        prof = AgentTrustProfile(agent_id=agent.id, current_score=0.90, confidence=0.95, sample_count=15)
        db.add(prof)
    db.commit()


def test_runtime_orchestrator_execute_workflow_autonomous(db_session: Session):
    """Verify runtime_orchestrator.execute_workflow executes a multi-step DAG end-to-end to COMPLETED."""
    _seed_agent_fleet(db_session)

    # 1. Create and decompose a multi-step task
    task = TaskService.create_task_with_decomposition(
        db=db_session,
        task_in=TaskCreateRequest(
            description="Process dataset, audit security risks, and compile report",
            priority=TaskPriority.HIGH,
        ),
    )
    assert len(task.subtasks) >= 2

    # 2. Create Workflow
    wf = WorkflowService.create_workflow(db=db_session, task_id=task.id)
    assert wf.status == WorkflowStatus.PLANNED.value

    # 3. Autonomous execution
    exec_summary = runtime_orchestrator.execute_workflow(
        db=db_session,
        workflow_id=wf.id,
        max_steps=20,
        enable_consensus_on_critical=True,
    )

    assert exec_summary["workflow_id"] == wf.id
    assert exec_summary["status"] == WorkflowStatus.COMPLETED.value
    assert exec_summary["total_steps_executed"] >= len(task.subtasks)
    assert len(exec_summary["completed_step_ids"]) >= len(task.subtasks)
    assert len(exec_summary["failed_step_ids"]) == 0
    assert exec_summary["duration_ms"] > 0


def test_step_execution_with_consensus_enabled(db_session: Session):
    """Verify executing a step with enable_consensus=True forms a committee and creates a consensus session."""
    _seed_agent_fleet(db_session)

    task = TaskService.create_task_with_decomposition(
        db=db_session,
        task_in=TaskCreateRequest(
            description="Process dataset, audit security risks, and compile report",
            priority=TaskPriority.HIGH,
        ),
    )
    wf = WorkflowService.create_workflow(db=db_session, task_id=task.id)
    wf = WorkflowService.start_workflow(db=db_session, workflow_id=wf.id)

    ready_step = [s for s in wf.steps if s.status == "READY"][0]

    req = StepExecutionRequest(
        enable_consensus=True,
        consensus_protocol="TRUST_WEIGHTED",
        consensus_threshold=0.50,
    )
    res = runtime_orchestrator.execute_step(
        db=db_session,
        workflow_id=wf.id,
        step_id=ready_step.id,
        request=req,
    )

    assert res.status == "COMPLETED"
    assert res.consensus_session_id is not None
    assert "_consensus_metadata" in res.output or res.consensus_session_id is not None


def test_api_workflow_execute_autonomous(client: TestClient, db_session: Session):
    """Verify POST /api/v1/consensus/workflows/{workflow_id}/execute executes entire DAG via REST API."""
    _seed_agent_fleet(db_session)

    # 1. Create task
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Process dataset, audit security risks, and compile report", "priority": "HIGH"},
    )
    assert task_res.status_code == status.HTTP_201_CREATED
    task_id = task_res.json()["id"]

    # 2. Create workflow
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_id})
    assert wf_res.status_code == status.HTTP_201_CREATED
    wf_id = wf_res.json()["id"]

    # 3. Trigger autonomous execution
    exec_res = client.post(f"/api/v1/consensus/workflows/{wf_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK
    exec_data = exec_res.json()
    assert exec_data["workflow_id"] == wf_id
    assert exec_data["status"] == "COMPLETED"
    assert exec_data["total_steps_executed"] >= 2
    assert len(exec_data["completed_step_ids"]) >= 2
