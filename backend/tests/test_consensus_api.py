"""Functional tests for the Multi-Agent Consensus REST API endpoints."""

import uuid

from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.trust import AgentTrustProfile
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def _seed_agent(db: Session, name: str, trust: float = 0.85) -> str:
    """Helper to seed agent and trust profile for API testing."""
    aid = f"api-agent-{uuid.uuid4().hex[:6]}"
    agent = Agent(
        id=aid,
        name=name,
        agent_type="research",
        capabilities=["research"],
        status=AgentStatus.ACTIVE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        availability=AgentAvailability.AVAILABLE.value,
        trust_score=trust,
    )
    db.add(agent)
    profile = AgentTrustProfile(agent_id=aid, current_score=trust, confidence=0.9, sample_count=5)
    db.add(profile)
    db.commit()
    return aid


def test_consensus_health_endpoint(client: TestClient):
    """Test GET /api/v1/consensus/health."""
    res = client.get("/api/v1/consensus/health")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["status"] == "healthy"
    assert "MultiAgentConsensusEngine" in data["engine"]
    assert data["byzantine_fault_tolerance"] is True


def test_consensus_api_lifecycle(client: TestClient, db_session: Session):
    """Test POST /evaluate -> GET /sessions -> GET /sessions/{id} -> GET /sessions/{id}/votes."""
    a1 = _seed_agent(db_session, "Node-1", 0.90)
    a2 = _seed_agent(db_session, "Node-2", 0.85)
    a3 = _seed_agent(db_session, "Node-3", 0.40)

    # 1. Evaluate consensus
    eval_payload = {
        "protocol": "TRUST_WEIGHTED",
        "threshold": 0.60,
        "byzantine_deviation_threshold": 0.50,
        "candidate_votes": [
            {"agent_id": a1, "verdict": "VERIFIED", "output_payload": {"text": "accurate"}},
            {"agent_id": a2, "verdict": "VERIFIED", "output_payload": {"text": "accurate"}},
            {"agent_id": a3, "verdict": "UNVERIFIED", "output_payload": {"text": "deviant"}},
        ],
    }

    eval_res = client.post("/api/v1/consensus/evaluate", json=eval_payload)
    assert eval_res.status_code == status.HTTP_201_CREATED
    eval_data = eval_res.json()
    session_id = eval_data["session_id"]
    assert eval_data["consensus_reached"] is True
    assert eval_data["winning_verdict"] == "VERIFIED"
    assert a3 in eval_data["byzantine_dissenters"]

    # 2. List sessions
    list_res = client.get("/api/v1/consensus/sessions")
    assert list_res.status_code == status.HTTP_200_OK
    sessions_list = list_res.json()
    assert any(s["id"] == session_id for s in sessions_list)

    # 3. Get session details
    detail_res = client.get(f"/api/v1/consensus/sessions/{session_id}")
    assert detail_res.status_code == status.HTTP_200_OK
    detail_data = detail_res.json()
    assert detail_data["id"] == session_id
    assert detail_data["winning_verdict"] == "VERIFIED"
    assert len(detail_data["votes"]) == 3

    # 4. Get session votes
    votes_res = client.get(f"/api/v1/consensus/sessions/{session_id}/votes")
    assert votes_res.status_code == status.HTTP_200_OK
    votes_data = votes_res.json()
    assert len(votes_data) == 3
    byzantine_votes = [v for v in votes_data if v["is_byzantine"]]
    assert len(byzantine_votes) == 1
    assert byzantine_votes[0]["agent_id"] == a3
