"""Integration tests for Decision Engine REST APIs."""

from app.models.agent import Agent
from app.models.decision import AgentDecisionRecord, DecisionState
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_api_evaluate_decision_endpoint(client: TestClient, db_session: Session):
    """Test POST /api/v1/decision/evaluate endpoint."""
    agent = Agent(name="ApiDecAgent", agent_type="research", capabilities=["api_dec_cap"], trust_score=0.90)
    db_session.add(agent)
    db_session.commit()

    payload = {
        "task_type": "RESEARCH",
        "task_category": "RESEARCH",
        "required_capabilities": ["api_dec_cap"],
        "persist_trace": True,
    }
    res = client.post("/api/v1/decision/evaluate", json=payload)
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["decision"] in ["APPROVE", "APPROVE_WITH_WARNING"]
    assert data["selected_agent_id"] == agent.id
    assert "component_scores" in data
    assert "reasons" in data
    assert "reason_codes" in data
    assert data["decision_record_id"] is not None


def test_api_get_decision_records_and_by_id(client: TestClient, db_session: Session):
    """Test GET /api/v1/decision/records and GET /api/v1/decision/records/{id}."""
    agent = Agent(name="TraceAgent", agent_type="coding", capabilities=["coding"])
    db_session.add(agent)
    db_session.commit()

    rec = AgentDecisionRecord(
        selected_agent_id=agent.id,
        decision=DecisionState.APPROVE.value,
        decision_score=0.91,
        confidence=0.82,
        reason_codes=["HIGH_TRUST", "LOW_RISK"],
        component_scores={"trust": 0.9, "risk": 0.1},
    )
    db_session.add(rec)
    db_session.commit()

    # List endpoint
    list_res = client.get(f"/api/v1/decision/records?selected_agent_id={agent.id}")
    assert list_res.status_code == status.HTTP_200_OK
    assert len(list_res.json()) >= 1

    # Detail endpoint
    detail_res = client.get(f"/api/v1/decision/records/{rec.id}")
    assert detail_res.status_code == status.HTTP_200_OK
    data = detail_res.json()
    assert data["id"] == rec.id
    assert data["decision"] == "APPROVE"
    assert data["decision_score"] == 0.91


def test_api_decision_health(client: TestClient):
    """Test GET /api/v1/decision/health endpoint."""
    res = client.get("/api/v1/decision/health")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["status"] == "healthy"
    assert data["subsystem"] == "decision_engine"
