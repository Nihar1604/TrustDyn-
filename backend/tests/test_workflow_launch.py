"""Tests for custom task submission, DAG launch, and final result synthesis."""

from app.core.config import get_settings
from app.models.workflow import WorkflowStatus
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.test_autonomous_workflow_and_consensus import _seed_agent_fleet


def test_launch_workflow_mock(client: TestClient, db_session: Session):
    """Verify that launching a workflow end-to-end creates task, decomposes DAG, and synthesizes final output."""
    _seed_agent_fleet(db_session)

    response = client.post(
        "/api/v1/workflows/launch",
        json={
            "title": "Clinical Trial Analysis",
            "description": "Analyze clinical trial efficacy metrics and verify safety constraints.",
            "priority": "HIGH",
            "run_mode": "mock",
            "max_retries": 2,
            "enable_consensus_on_critical": True,
        },
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()

    assert data["id"] is not None
    assert data["status"] in [WorkflowStatus.COMPLETED.value, WorkflowStatus.RUNNING.value]
    assert data["total_batches"] >= 1
    assert len(data["steps"]) >= 1

    # Verify final result synthesis is attached in context
    context = data.get("context", {})
    final_res = context.get("final_result")
    assert final_res is not None
    assert final_res["status"] == data["status"]
    assert "steps" in final_res
    assert len(final_res["steps"]) == len(data["steps"])
    assert final_res["final_output"] is not None


def test_launch_workflow_missing_description(client: TestClient):
    """Verify that empty task descriptions are rejected with validation error."""
    response = client.post(
        "/api/v1/workflows/launch",
        json={
            "description": "",
            "run_mode": "mock",
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_launch_workflow_live_without_key(client: TestClient, monkeypatch):
    """Verify clear error messaging when attempting live Groq execution without valid key."""
    settings = get_settings()
    monkeypatch.setattr(settings, "groq_api_key", None)

    response = client.post(
        "/api/v1/workflows/launch",
        json={
            "description": "Perform deep research on LLM agent security.",
            "run_mode": "live",
        },
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "Groq API key is not configured" in response.json()["detail"]
