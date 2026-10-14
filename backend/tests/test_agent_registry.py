"""Unit tests for Day 2 Agent Registry discovery, lifecycle transitions, heartbeat, and security protections."""

from app.models.agent import Agent, AgentSecurityStatus
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_register_agent_with_metadata(client: TestClient):
    """Test registering an agent with extended provider and model metadata."""
    payload = {
        "name": "Groq-Llama-Coder",
        "description": "Fast coding agent powered by Groq LLaMA 3.3",
        "agent_type": "coding",
        "capabilities": ["code_generation", "refactoring", "syntax_check"],
        "provider": "groq",
        "model_name": "llama-3.3-70b-versatile",
        "model_version": "1.0",
    }
    response = client.post("/api/v1/agents", json=payload)
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()

    assert data["name"] == payload["name"]
    assert data["provider"] == "groq"
    assert data["model_name"] == "llama-3.3-70b-versatile"
    assert data["status"] == "ACTIVE"
    assert data["availability"] == "AVAILABLE"
    assert data["security_status"] == "NORMAL"
    assert data["trust_score"] == 0.5
    assert data["average_latency"] == 0.0
    assert data["success_rate"] == 0.0
    assert data["total_tasks"] == 0


def test_list_agents_filtering_by_type(client: TestClient):
    """Test listing agents with agent_type filtering."""
    client.post(
        "/api/v1/agents",
        json={
            "name": "SearchBot-1",
            "agent_type": "research",
            "capabilities": ["web_search"],
        },
    )
    client.post(
        "/api/v1/agents",
        json={
            "name": "DevBot-1",
            "agent_type": "coding",
            "capabilities": ["python"],
        },
    )

    res = client.get("/api/v1/agents?agent_type=research")
    assert res.status_code == status.HTTP_200_OK
    agents = res.json()
    assert len(agents) >= 1
    assert all(a["agent_type"] == "research" for a in agents)


def test_update_agent_metadata_patch(client: TestClient):
    """Test updating permissible agent metadata via PATCH."""
    create_res = client.post(
        "/api/v1/agents",
        json={
            "name": "Legacy-Bot",
            "agent_type": "data",
            "capabilities": ["csv_parsing"],
            "provider": "mock",
        },
    )
    agent_id = create_res.json()["id"]

    patch_payload = {
        "name": "Upgraded-Data-Bot",
        "description": "Upgraded to fast tabular analysis",
        "capabilities": ["csv_parsing", "sql_query", "visualization"],
        "provider": "ollama",
        "model_name": "qwen2.5-coder",
    }
    patch_res = client.patch(f"/api/v1/agents/{agent_id}", json=patch_payload)
    assert patch_res.status_code == status.HTTP_200_OK
    data = patch_res.json()

    assert data["name"] == "Upgraded-Data-Bot"
    assert data["provider"] == "ollama"
    assert data["model_name"] == "qwen2.5-coder"
    assert "sql_query" in data["capabilities"]


def test_trust_score_protection_on_patch(client: TestClient):
    """Verify that clients cannot arbitrarily modify trust_score via PATCH."""
    create_res = client.post(
        "/api/v1/agents",
        json={
            "name": "Untrusted-Bot",
            "agent_type": "research",
            "capabilities": ["web_search"],
        },
    )
    agent_id = create_res.json()["id"]

    # Attempt to spoof trust_score to 0.99
    patch_res = client.patch(f"/api/v1/agents/{agent_id}", json={"trust_score": 0.99})
    assert patch_res.status_code == 422
    data = patch_res.json()
    assert data["success"] is False
    assert data["error"]["code"] == "VALIDATION_ERROR"


def test_security_status_protection_on_patch(client: TestClient):
    """Verify that clients cannot arbitrarily modify security_status via PATCH."""
    create_res = client.post(
        "/api/v1/agents",
        json={
            "name": "Normal-Bot",
            "agent_type": "security",
            "capabilities": ["risk_analysis"],
        },
    )
    agent_id = create_res.json()["id"]

    patch_res = client.patch(f"/api/v1/agents/{agent_id}", json={"security_status": "TRUSTED"})
    assert patch_res.status_code == 422
    data = patch_res.json()
    assert data["success"] is False
    assert data["error"]["code"] == "VALIDATION_ERROR"


def test_capability_search_normalization(client: TestClient):
    """Test searching for agents by capability with case and delimiter variations."""
    client.post(
        "/api/v1/agents",
        json={
            "name": "Analytics-Specialist",
            "agent_type": "data",
            "capabilities": ["data_analysis", "statistics", "report_generation"],
        },
    )

    # Test exact match
    res1 = client.get("/api/v1/agents/capability/data_analysis")
    assert res1.status_code == status.HTTP_200_OK
    assert any(a["name"] == "Analytics-Specialist" for a in res1.json())

    # Test space and title case: 'Data Analysis'
    res2 = client.get("/api/v1/agents/capability/Data Analysis")
    assert res2.status_code == status.HTTP_200_OK
    assert any(a["name"] == "Analytics-Specialist" for a in res2.json())

    # Test uppercase: 'DATA_ANALYSIS'
    res3 = client.get("/api/v1/agents/capability/DATA_ANALYSIS")
    assert res3.status_code == status.HTTP_200_OK
    assert any(a["name"] == "Analytics-Specialist" for a in res3.json())

    # Test hyphen delimiter: 'data-analysis'
    res4 = client.get("/api/v1/agents/capability/data-analysis")
    assert res4.status_code == status.HTTP_200_OK
    assert any(a["name"] == "Analytics-Specialist" for a in res4.json())


def test_available_agents_filtering(client: TestClient, db_session: Session):
    """Test GET /api/v1/agents/available excludes inactive, busy, or compromised agents."""
    # 1. Healthy active available agent
    client.post(
        "/api/v1/agents",
        json={
            "name": "Avail-Agent-1",
            "agent_type": "coding",
            "capabilities": ["python"],
        },
    )

    # 2. Suspended agent
    res2 = client.post(
        "/api/v1/agents",
        json={
            "name": "Suspended-Agent",
            "agent_type": "coding",
            "capabilities": ["python"],
        },
    )
    client.post(f"/api/v1/agents/{res2.json()['id']}/suspend")

    # 3. Blocked security agent
    res3 = client.post(
        "/api/v1/agents",
        json={
            "name": "Blocked-Agent",
            "agent_type": "coding",
            "capabilities": ["python"],
        },
    )
    blocked_id = res3.json()["id"]
    db_agent = db_session.query(Agent).filter(Agent.id == blocked_id).first()
    db_agent.security_status = AgentSecurityStatus.BLOCKED.value
    db_session.commit()

    avail_res = client.get("/api/v1/agents/available")
    assert avail_res.status_code == status.HTTP_200_OK
    avail_agents = avail_res.json()
    avail_ids = [a["id"] for a in avail_agents]

    assert res2.json()["id"] not in avail_ids
    assert blocked_id not in avail_ids


def test_agent_heartbeat(client: TestClient):
    """Test recording an operational heartbeat."""
    create_res = client.post(
        "/api/v1/agents",
        json={"name": "Live-Agent", "agent_type": "verifier", "capabilities": ["qa"]},
    )
    agent_id = create_res.json()["id"]

    hb_res = client.post(f"/api/v1/agents/{agent_id}/heartbeat")
    assert hb_res.status_code == status.HTTP_200_OK
    hb_data = hb_res.json()
    assert hb_data["agent_id"] == agent_id
    assert hb_data["status"] == "ACTIVE"
    assert hb_data["availability"] == "AVAILABLE"
    assert hb_data["last_heartbeat"] is not None


def test_agent_health_endpoint(client: TestClient):
    """Test health diagnostic endpoint returns correct health state."""
    create_res = client.post(
        "/api/v1/agents",
        json={
            "name": "Health-Check-Agent",
            "agent_type": "data",
            "capabilities": ["sql"],
        },
    )
    agent_id = create_res.json()["id"]

    # Active & Normal -> healthy
    h_res = client.get(f"/api/v1/agents/{agent_id}/health")
    assert h_res.status_code == status.HTTP_200_OK
    assert h_res.json()["healthy"] is True

    # Suspend -> unhealthy
    client.post(f"/api/v1/agents/{agent_id}/suspend")
    h_res2 = client.get(f"/api/v1/agents/{agent_id}/health")
    assert h_res2.status_code == status.HTTP_200_OK
    assert h_res2.json()["healthy"] is False


def test_agent_lifecycle_transitions(client: TestClient):
    """Test activate, deactivate, suspend, and restore transitions."""
    create_res = client.post(
        "/api/v1/agents",
        json={
            "name": "Lifecycle-Agent",
            "agent_type": "research",
            "capabilities": ["search"],
        },
    )
    agent_id = create_res.json()["id"]

    # Deactivate
    deact_res = client.post(f"/api/v1/agents/{agent_id}/deactivate")
    assert deact_res.status_code == status.HTTP_200_OK
    assert deact_res.json()["status"] == "INACTIVE"
    assert deact_res.json()["availability"] == "UNAVAILABLE"

    # Activate
    act_res = client.post(f"/api/v1/agents/{agent_id}/activate")
    assert act_res.status_code == status.HTTP_200_OK
    assert act_res.json()["status"] == "ACTIVE"

    # Suspend
    susp_res = client.post(f"/api/v1/agents/{agent_id}/suspend")
    assert susp_res.status_code == status.HTTP_200_OK
    assert susp_res.json()["status"] == "SUSPENDED"
    assert susp_res.json()["availability"] == "UNAVAILABLE"

    # Restore
    rest_res = client.post(f"/api/v1/agents/{agent_id}/restore")
    assert rest_res.status_code == status.HTTP_200_OK
    assert rest_res.json()["status"] == "ACTIVE"
    assert rest_res.json()["availability"] == "AVAILABLE"


def test_invalid_lifecycle_transition_blocked_agent(client: TestClient, db_session: Session):
    """Verify that a BLOCKED agent cannot be activated without explicit restoration."""
    create_res = client.post(
        "/api/v1/agents",
        json={
            "name": "Compromised-Agent",
            "agent_type": "security",
            "capabilities": ["audit"],
        },
    )
    agent_id = create_res.json()["id"]

    # Simulate security engine blocking this agent
    db_agent = db_session.query(Agent).filter(Agent.id == agent_id).first()
    db_agent.security_status = AgentSecurityStatus.BLOCKED.value
    db_session.commit()

    # Attempting to activate should fail with 422 ValidationException
    act_res = client.post(f"/api/v1/agents/{agent_id}/activate")
    assert act_res.status_code == 422
    assert act_res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "Cannot activate agent" in act_res.json()["error"]["message"]
