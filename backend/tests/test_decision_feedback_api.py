"""Integration tests for Decision Feedback and Effectiveness REST APIs."""

from app.models.agent import Agent
from app.models.decision import AgentDecisionRecord, DecisionState, RuntimeAction
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_api_get_decision_effectiveness(client: TestClient, db_session: Session):
    """Test GET /api/v1/decision/effectiveness endpoint."""
    agent = Agent(name="EffWorker", agent_type="research", capabilities=["eff_cap"])
    db_session.add(agent)
    db_session.commit()

    rec1 = AgentDecisionRecord(
        selected_agent_id=agent.id,
        decision=DecisionState.APPROVE.value,
        enforced_action=RuntimeAction.EXECUTE.value,
        execution_outcome="SUCCESS",
        actual_duration_ms=150.0,
        feedback_recorded=True,
        decision_score=0.90,
        confidence=0.80,
    )
    rec2 = AgentDecisionRecord(
        selected_agent_id=agent.id,
        decision=DecisionState.APPROVE_WITH_WARNING.value,
        enforced_action=RuntimeAction.EXECUTE_WITH_WARNING.value,
        execution_outcome="FAILURE",
        actual_duration_ms=200.0,
        feedback_recorded=True,
        decision_score=0.75,
        confidence=0.70,
    )
    db_session.add_all([rec1, rec2])
    db_session.commit()

    res = client.get("/api/v1/decision/effectiveness")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["total_decisions"] >= 2
    assert data["approved_count"] >= 1
    assert data["total_feedback_recorded"] >= 2
    assert data["successful_outcomes"] >= 1
    assert data["failed_outcomes"] >= 1
    assert data["decision_success_rate"] >= 0.0


def test_api_get_and_post_decision_feedback(client: TestClient, db_session: Session):
    """Test GET and POST /api/v1/decision/feedback/{id} endpoints."""
    agent = Agent(name="FeedbackTarget", agent_type="coding", capabilities=["coding"])
    db_session.add(agent)
    db_session.commit()

    rec = AgentDecisionRecord(
        selected_agent_id=agent.id,
        decision=DecisionState.APPROVE.value,
        decision_score=0.88,
        confidence=0.80,
    )
    db_session.add(rec)
    db_session.commit()

    # 1. GET initial pending feedback
    get_res = client.get(f"/api/v1/decision/feedback/{rec.id}")
    assert get_res.status_code == status.HTTP_200_OK
    get_data = get_res.json()
    assert get_data["decision_id"] == rec.id
    assert get_data["feedback_recorded"] is False

    # 2. POST feedback
    post_payload = {
        "execution_outcome": "SUCCESS",
        "actual_duration_ms": 250.5,
        "was_replacement": False,
        "metadata": {"test_run": True},
    }
    post_res = client.post(f"/api/v1/decision/feedback/{rec.id}", json=post_payload)
    assert post_res.status_code == status.HTTP_200_OK
    post_data = post_res.json()
    assert post_data["feedback_recorded"] is True
    assert post_data["execution_outcome"] == "SUCCESS"
    assert post_data["actual_duration_ms"] == 250.5
    assert post_data["decision_accuracy"] == 1.0


def test_api_reevaluate_decision(client: TestClient, db_session: Session):
    """Test POST /api/v1/decision/re-evaluate/{record_id} endpoint."""
    agent = Agent(name="ReevalTarget", agent_type="research", capabilities=["reeval_cap"], trust_score=0.90)
    db_session.add(agent)
    db_session.commit()

    rec = AgentDecisionRecord(
        selected_agent_id=agent.id,
        decision=DecisionState.APPROVE.value,
        decision_score=0.85,
        confidence=0.75,
    )
    db_session.add(rec)
    db_session.commit()

    res = client.post(f"/api/v1/decision/re-evaluate/{rec.id}")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["decision"] in ["APPROVE", "APPROVE_WITH_WARNING"]
    assert data["selected_agent_id"] == agent.id
