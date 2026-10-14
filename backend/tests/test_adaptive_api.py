"""Integration tests for Adaptive Intelligence REST APIs."""

from app.models.adaptive import AgentPerformanceProfile
from app.models.agent import Agent
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_api_get_agent_performance_profile(client: TestClient, db_session: Session):
    """Test retrieving individual agent domain performance profile."""
    agent = Agent(name="ApiAdaptWorker", agent_type="research", capabilities=["research"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    prof = AgentPerformanceProfile(
        agent_id=agent.id,
        task_category="RESEARCH",
        capability="OVERALL",
        total_executions=8,
        successful_executions=7,
        historical_success_rate=0.875,
        performance_score=0.89,
        confidence=0.55,
    )
    db_session.add(prof)
    db_session.commit()

    # 1. Existing Profile
    res = client.get(f"/api/v1/adaptive/agents/{agent.id}/performance?task_category=RESEARCH")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["agent_id"] == agent.id
    assert data["task_category"] == "RESEARCH"
    assert data["total_executions"] == 8
    assert data["performance_score"] == 0.89

    # 2. Non-existent Profile returns 404
    missing_res = client.get(f"/api/v1/adaptive/agents/{agent.id}/performance?task_category=NONEXISTENT")
    assert missing_res.status_code == status.HTTP_404_NOT_FOUND


def test_api_get_agent_history_and_task_performance(client: TestClient, db_session: Session):
    """Test retrieving all profiles and task-specific breakdowns for an agent."""
    agent = Agent(name="HistoryProfileAgent", agent_type="coding", capabilities=["coding"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    p1 = AgentPerformanceProfile(
        agent_id=agent.id,
        task_category="OVERALL",
        capability="OVERALL",
        total_executions=5,
        performance_score=0.85,
    )
    p2 = AgentPerformanceProfile(
        agent_id=agent.id,
        task_category="CODING",
        capability="OVERALL",
        total_executions=5,
        performance_score=0.88,
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    # History API
    hist_res = client.get(f"/api/v1/adaptive/agents/{agent.id}/history")
    assert hist_res.status_code == status.HTTP_200_OK
    assert len(hist_res.json()) >= 2

    # Task performance API
    task_res = client.get(f"/api/v1/adaptive/agents/{agent.id}/task-performance")
    assert task_res.status_code == status.HTTP_200_OK
    data = task_res.json()
    assert data["agent_id"] == agent.id
    assert len(data["categories"]) >= 1


def test_api_get_agent_trend(client: TestClient, db_session: Session):
    """Test retrieving trajectory trend and degradation evaluation."""
    agent = Agent(name="TrendApiAgent", agent_type="research", capabilities=["research"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    res = client.get(f"/api/v1/adaptive/agents/{agent.id}/trend")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["agent_id"] == agent.id
    assert data["trend_status"] in ["IMPROVING", "STABLE", "DEGRADING", "SEVERELY_DEGRADING"]


def test_api_recommend_agents(client: TestClient, db_session: Session):
    """Test adaptive agent recommendation endpoint."""
    agent = Agent(name="RecTargetAgent", agent_type="research", capabilities=["research_domain"])
    db_session.add(agent)
    db_session.commit()

    payload = {
        "task_category": "RESEARCH",
        "required_capabilities": ["research_domain"],
        "limit": 5,
    }
    res = client.post("/api/v1/adaptive/recommend", json=payload)
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert "recommendations" in data
    assert len(data["recommendations"]) >= 1
    rec = data["recommendations"][0]
    assert "recommendation_tier" in rec
    assert "historical_score" in rec
    assert "reason" in rec


def test_api_get_leaderboard(client: TestClient, db_session: Session):
    """Test domain leaderboard API."""
    agent = Agent(name="LeaderWorker", agent_type="research", capabilities=["research"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    prof = AgentPerformanceProfile(
        agent_id=agent.id,
        task_category="RESEARCH",
        capability="OVERALL",
        total_executions=6,
        performance_score=0.91,
    )
    db_session.add(prof)
    db_session.commit()

    res = client.get("/api/v1/adaptive/leaderboard?task_category=RESEARCH&limit=5")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["task_category"] == "RESEARCH"
    assert len(data["entries"]) >= 1


def test_api_adaptive_health(client: TestClient):
    """Test adaptive subsystem health endpoint."""
    res = client.get("/api/v1/adaptive/health")
    assert res.status_code == status.HTTP_200_OK
    assert res.json()["status"] == "healthy"
