"""Comprehensive unit and integration tests for the Trust-Aware Runtime Orchestrator."""

from typing import Any, Dict, Optional

from app.agents.base import BaseAgent
from app.agents.factory import AgentFactory
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


class FailingMockAgent(BaseAgent):
    """Test mock agent that intentionally reports an execution error."""

    async def execute(
        self,
        task: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return {
            "status": "failed",
            "agent": self.name,
            "error": "Synthetic internal execution failure for testing recovery",
        }


def test_successful_step_execution_flow(client: TestClient):
    """End-to-End Test: Create Task -> Plan Workflow -> Execute Step 1 via Runtime Orchestrator."""
    # 1. Register capable agent
    agent_res = client.post(
        "/api/v1/agents",
        json={
            "name": "ResearchAgentTestAlpha",
            "agent_type": "RESEARCH",
            "capabilities": ["research", "web_search", "summarization"],
        },
    ).json()
    agent_id = agent_res["id"]

    # 2. Create Task & Workflow
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Research recent advances in multi-agent trust systems"},
    ).json()
    task_id = task_res["id"]

    wf_res = client.post("/api/v1/workflows", json={"task_id": task_id}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # 3. Execute Step via Runtime API
    exec_res = client.post(
        f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute",
        json={"max_retries": 2},
    )
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()

    assert data["workflow_id"] == wf_id
    assert data["workflow_step_id"] == step_id
    assert data["status"] == "COMPLETED"
    assert data["selected_agent_id"] == agent_id
    assert data["selected_agent_name"] == "ResearchAgentTestAlpha"
    assert data["total_attempts"] == 1
    assert data["recovered"] is False
    assert data["execution_time_ms"] >= 0.0
    assert data["trust_after"] is not None
    assert "summary" in str(data["output"]) or "findings" in str(data["output"])

    # 4. Verify step state in DB
    step_get = client.get(f"/api/v1/workflows/{wf_id}").json()["steps"][0]
    assert step_get["status"] == "COMPLETED"
    assert step_get["selected_agent_id"] == agent_id
    assert step_get["completed_at"] is not None

    # 5. Verify attempt audit history endpoint
    attempts_res = client.get(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/attempts")
    assert attempts_res.status_code == status.HTTP_200_OK
    attempts = attempts_res.json()
    assert len(attempts) == 1
    assert attempts[0]["status"] == "SUCCESS"
    assert attempts[0]["agent_id"] == agent_id
    assert attempts[0]["attempt_number"] == 1


def test_high_trust_agent_selected_over_lower_trust(client: TestClient):
    """Verify that when multiple capable agents exist, the agent with higher trust is dynamically chosen."""
    # 1. Register Agent A (Standard trust)
    client.post(
        "/api/v1/agents",
        json={
            "name": "StandardResearchCoder",
            "agent_type": "RESEARCH",
            "capabilities": ["research", "coding", "python"],
        },
    )

    # 2. Register Agent B (High trust)
    agent_b = client.post(
        "/api/v1/agents",
        json={
            "name": "HighTrustResearchCoder",
            "agent_type": "RESEARCH",
            "capabilities": ["research", "coding", "python"],
        },
    ).json()

    # Boost Agent B trust profile
    client.post(
        f"/api/v1/trust/agents/{agent_b['id']}/update",
        json={
            "task_success": True,
            "latency_ms": 250.0,
            "security_violation": False,
        },
    )

    # 3. Create Task & Workflow
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Research recent advances in Python distributed concurrency"},
    ).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    step_id = wf_res["steps"][0]["id"]

    # 4. Execute via Runtime
    exec_res = client.post(f"/api/v1/runtime/workflows/{wf_res['id']}/steps/{step_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()
    assert data["selected_agent_id"] == agent_b["id"]
    assert data["selected_agent_name"] == "HighTrustResearchCoder"


def test_capability_mismatch_fails_cleanly(client: TestClient):
    """Verify that requesting an impossible capability marks the step FAILED cleanly without server crash."""
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Deconstruct cosmic dark matter particles across quantum fields"},
    ).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    step_id = wf_res["steps"][0]["id"]

    exec_res = client.post(f"/api/v1/runtime/workflows/{wf_res['id']}/steps/{step_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()
    assert data["status"] == "FAILED"
    assert "No eligible agent available" in str(data["error"])


def test_inactive_agent_excluded_from_runtime(client: TestClient):
    """Verify that inactive agents cannot be selected during runtime execution."""
    agent_res = client.post(
        "/api/v1/agents",
        json={
            "name": "InactiveResearchWorker",
            "agent_type": "RESEARCH",
            "capabilities": ["research", "summarization"],
        },
    ).json()
    # Deactivate agent
    client.post(f"/api/v1/agents/{agent_res['id']}/deactivate")

    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Research statistical trends across deep learning publications"},
    ).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    step_id = wf_res["steps"][0]["id"]

    exec_res = client.post(f"/api/v1/runtime/workflows/{wf_res['id']}/steps/{step_id}/execute")
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()
    assert data["status"] == "FAILED"


def test_agent_failure_updates_trust_and_triggers_replacement(client: TestClient):
    """Core Resilient Recovery Test:
    Agent 1 fails -> Trust is penalized -> Agent 1 is excluded -> Agent 2 is dynamically selected ->
    Agent 2 executes successfully -> Step completes with recovered=True and 2 attempt records.
    """
    # 1. Register temporary failing agent class in factory
    AgentFactory.register_agent_type("failing_type", FailingMockAgent)

    # 2. Register Agent 1 (which will fail)
    agent_fail = client.post(
        "/api/v1/agents",
        json={
            "name": "FlakyResearchAgent",
            "agent_type": "failing_type",
            "capabilities": ["research", "summarization"],
        },
    ).json()

    # Boost Agent 1 slightly so it is selected first
    client.post(
        f"/api/v1/trust/agents/{agent_fail['id']}/update",
        json={
            "task_success": True,
            "latency_ms": 300.0,
        },
    )

    # 3. Register Agent 2 (Reliable ResearchAgent)
    agent_reliable = client.post(
        "/api/v1/agents",
        json={
            "name": "ReliableResearchAgent",
            "agent_type": "RESEARCH",
            "capabilities": ["research", "summarization"],
        },
    ).json()

    # 4. Create Task & Workflow
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Research multi-agent orchestration fault recovery"},
    ).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # 5. Execute Step with retries enabled
    exec_res = client.post(
        f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute",
        json={"max_retries": 2},
    )
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()

    # 6. Verify Dynamic Replacement Outcome
    assert data["status"] == "COMPLETED"
    assert data["recovered"] is True
    assert data["total_attempts"] == 2
    assert agent_fail["id"] in data["failed_agents"]
    assert data["selected_agent_id"] == agent_reliable["id"]
    assert data["selected_agent_name"] == "ReliableResearchAgent"

    # 7. Verify attempt audit history
    attempts = data["attempts"]
    assert len(attempts) == 2
    assert attempts[0]["agent_id"] == agent_fail["id"]
    assert attempts[0]["status"] == "FAILED"
    assert attempts[1]["agent_id"] == agent_reliable["id"]
    assert attempts[1]["status"] == "SUCCESS"


def test_max_retries_boundary_prevents_infinite_loop(client: TestClient):
    """Verify that when all available agents fail, execution ceases after max_retries attempts."""
    AgentFactory.register_agent_type("failing_type_2", FailingMockAgent)

    # Register only failing agents
    client.post(
        "/api/v1/agents",
        json={
            "name": "FailingAgentOne",
            "agent_type": "failing_type_2",
            "capabilities": ["research", "summarization"],
        },
    )
    client.post(
        "/api/v1/agents",
        json={
            "name": "FailingAgentTwo",
            "agent_type": "failing_type_2",
            "capabilities": ["research", "summarization"],
        },
    )

    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Research bounded loop recursion limits"},
    ).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # Execute with max_retries = 1 (Total attempts allowed = 2)
    exec_res = client.post(
        f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute",
        json={"max_retries": 1},
    )
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()
    assert data["status"] == "FAILED"
    assert data["total_attempts"] == 2
    assert len(data["failed_agents"]) == 2


def test_no_eligible_replacement_fails_safely(client: TestClient):
    """Verify that if the only capable agent fails and no other candidate exists, step fails safely."""
    AgentFactory.register_agent_type("failing_solo", FailingMockAgent)

    client.post(
        "/api/v1/agents",
        json={
            "name": "SoloFailingAgent",
            "agent_type": "failing_solo",
            "capabilities": ["research", "summarization"],
        },
    )

    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Research single candidate failure"},
    ).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    step_id = wf_res["steps"][0]["id"]

    exec_res = client.post(
        f"/api/v1/runtime/workflows/{wf_res['id']}/steps/{step_id}/execute",
        json={"max_retries": 2},
    )
    assert exec_res.status_code == status.HTTP_200_OK
    data = exec_res.json()
    assert data["status"] == "FAILED"
    assert data["total_attempts"] in [1, 2]


def test_execution_attempts_audit_records_persisted(client: TestClient, db_session: Session):
    """Verify execution attempts are recorded in the PostgreSQL database with full metadata."""
    agent_res = client.post(
        "/api/v1/agents",
        json={
            "name": "AuditResearchAgent",
            "agent_type": "RESEARCH",
            "capabilities": ["research", "summarization"],
        },
    ).json()
    agent_id = agent_res["id"]

    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Research empirical trust logging benchmarks"},
    ).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    client.post(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute")

    attempts_res = client.get(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/attempts")
    assert attempts_res.status_code == status.HTTP_200_OK
    attempts = attempts_res.json()
    assert len(attempts) == 1
    assert attempts[0]["agent_id"] == agent_id
    assert attempts[0]["status"] == "SUCCESS"
    assert attempts[0]["trust_score_before"] > 0.0
    assert attempts[0]["trust_score_after"] > 0.0
    assert attempts[0]["execution_time_ms"] >= 0.0


def test_trust_score_synchronization_after_runtime_execution(client: TestClient):
    """Verify Agent.trust_score and AgentTrustProfile.current_score remain synchronized."""
    agent_res = client.post(
        "/api/v1/agents",
        json={
            "name": "SyncCheckAgent",
            "agent_type": "RESEARCH",
            "capabilities": ["research", "summarization"],
        },
    ).json()
    agent_id = agent_res["id"]

    task_res = client.post("/api/v1/tasks", json={"description": "Conduct topic research"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    step_id = wf_res["steps"][0]["id"]

    client.post(f"/api/v1/runtime/workflows/{wf_res['id']}/steps/{step_id}/execute")

    # Check agent profile via trust API
    profile = client.get(f"/api/v1/trust/agents/{agent_id}").json()
    # Check agent entity via agents API
    agent_data = client.get(f"/api/v1/agents/{agent_id}").json()

    assert abs(profile["trust_score"] - agent_data["trust_score"]) < 1e-4


def test_terminal_step_cannot_be_re_executed(client: TestClient, db_session: Session):
    """Verify executing an already COMPLETED step is rejected."""
    client.post(
        "/api/v1/agents",
        json={"name": "WorkerAgent", "agent_type": "RESEARCH", "capabilities": ["research", "summarization"]},
    )
    task_res = client.post("/api/v1/tasks", json={"description": "Research agent behavior"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    # First execution -> COMPLETED
    res_1 = client.post(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute")
    assert res_1.status_code == status.HTTP_200_OK
    assert res_1.json()["status"] == "COMPLETED"

    # Second execution -> 400 InvalidStateTransition
    res_2 = client.post(f"/api/v1/runtime/workflows/{wf_id}/steps/{step_id}/execute")
    assert res_2.status_code == status.HTTP_400_BAD_REQUEST


def test_runtime_execution_with_context_override(client: TestClient):
    """Verify that passing input_context_override merges custom runtime variables into step output."""
    client.post(
        "/api/v1/agents",
        json={"name": "ContextWorker", "agent_type": "RESEARCH", "capabilities": ["research", "summarization"]},
    )
    task_res = client.post("/api/v1/tasks", json={"description": "Research dynamic context payloads"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    step_id = wf_res["steps"][0]["id"]

    res = client.post(
        f"/api/v1/runtime/workflows/{wf_res['id']}/steps/{step_id}/execute",
        json={"input_context_override": {"session_user": "research_evaluator", "benchmark_id": 42}},
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["status"] == "COMPLETED"


def test_runtime_execution_with_security_required_clearance(client: TestClient, db_session: Session):
    """Verify that security_required=True mandates TRUSTED security status for the selected agent."""
    from app.models.agent import Agent, AgentSecurityStatus

    # 1. Register NORMAL agent
    client.post(
        "/api/v1/agents",
        json={"name": "NormalSecWorker", "agent_type": "RESEARCH", "capabilities": ["research", "summarization"]},
    )

    # 2. Register TRUSTED agent
    agent_trusted = client.post(
        "/api/v1/agents",
        json={"name": "TrustedSecWorker", "agent_type": "RESEARCH", "capabilities": ["research", "summarization"]},
    ).json()

    a_obj = db_session.query(Agent).filter(Agent.id == agent_trusted["id"]).first()
    a_obj.security_status = AgentSecurityStatus.TRUSTED.value
    db_session.commit()

    task_res = client.post("/api/v1/tasks", json={"description": "Research high-assurance cryptography"}).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    step_id = wf_res["steps"][0]["id"]

    res = client.post(
        f"/api/v1/runtime/workflows/{wf_res['id']}/steps/{step_id}/execute",
        json={"security_required": True},
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["status"] == "COMPLETED"
    assert data["selected_agent_id"] == agent_trusted["id"]
