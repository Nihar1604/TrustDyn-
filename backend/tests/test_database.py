"""Unit tests for agent database persistence, schemas, and API endpoints."""

from app.models.agent import AgentStatus
from app.schemas.agent import AgentCreate
from app.services.agent_service import agent_service
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_create_agent_api(client: TestClient):
    """Test registering a new agent via the POST /api/v1/agents endpoint."""
    payload = {
        "name": "Research-Agent-Alpha",
        "description": "Primary academic search and synthesis agent",
        "agent_type": "research",
        "capabilities": ["web_search", "paper_summarization", "citation_extraction"],
    }
    response = client.post("/api/v1/agents", json=payload)
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()

    assert data["name"] == payload["name"]
    assert data["description"] == payload["description"]
    assert data["agent_type"] == payload["agent_type"]
    assert data["capabilities"] == payload["capabilities"]
    assert data["status"] == "ACTIVE"
    assert data["trust_score"] == 0.5
    assert "id" in data
    assert "created_at" in data
    assert "updated_at" in data


def test_get_agents_api(client: TestClient):
    """Test retrieving agents via the GET /api/v1/agents endpoint."""
    # Create two test agents
    client.post(
        "/api/v1/agents",
        json={
            "name": "Coding-Agent-01",
            "description": "Python specialized code generator",
            "agent_type": "coding",
            "capabilities": ["python", "refactoring", "testing"],
        },
    )
    client.post(
        "/api/v1/agents",
        json={
            "name": "Security-Agent-01",
            "description": "Vulnerability scanning agent",
            "agent_type": "security",
            "capabilities": ["vuln_scan", "prompt_guard"],
        },
    )

    response = client.get("/api/v1/agents")
    assert response.status_code == status.HTTP_200_OK
    agents = response.json()
    assert isinstance(agents, list)
    assert len(agents) >= 2

    # Test filtering by status
    filtered_res = client.get("/api/v1/agents?status=ACTIVE")
    assert filtered_res.status_code == status.HTTP_200_OK
    assert all(a["status"] == "ACTIVE" for a in filtered_res.json())


def test_get_agent_by_id_api(client: TestClient):
    """Test retrieving a single agent by ID."""
    create_res = client.post(
        "/api/v1/agents",
        json={
            "name": "Data-Agent-01",
            "description": "SQL data extraction agent",
            "agent_type": "data",
            "capabilities": ["sql", "etl"],
        },
    )
    created_id = create_res.json()["id"]

    get_res = client.get(f"/api/v1/agents/{created_id}")
    assert get_res.status_code == status.HTTP_200_OK
    data = get_res.json()
    assert data["id"] == created_id
    assert data["name"] == "Data-Agent-01"


def test_get_agent_not_found(client: TestClient):
    """Test retrieving a non-existent agent returns 404 with structured error response."""
    non_existent_id = "00000000-0000-0000-0000-000000000000"
    response = client.get(f"/api/v1/agents/{non_existent_id}")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "AGENT_NOT_FOUND"
    assert "was not found" in data["error"]["message"]


def test_agent_validation_error(client: TestClient):
    """Test registering an agent with invalid payload returns 422 with structured error response."""
    # Missing required name and agent_type
    response = client.post("/api/v1/agents", json={"description": "Missing required fields"})
    assert response.status_code == 422
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "VALIDATION_ERROR"
    assert "details" in data["error"]


def test_agent_service_crud_direct(db_session: Session):
    """Directly test the AgentService CRUD operations with database session."""
    agent_in = AgentCreate(
        name="Verifier-Agent-01",
        description="Formal validation and testing verifier",
        agent_type="verifier",
        capabilities=["logic_check", "unit_test_verification"],
    )
    created = agent_service.create_agent(db_session, agent_in)
    assert created.id is not None
    assert created.name == "Verifier-Agent-01"
    assert created.trust_score == 0.5
    assert created.status == AgentStatus.ACTIVE.value

    retrieved = agent_service.get_agent(db_session, created.id)
    assert retrieved is not None
    assert retrieved.id == created.id
    assert retrieved.agent_type == "verifier"

    all_agents = agent_service.get_agents(db_session)
    assert any(a.id == created.id for a in all_agents)
