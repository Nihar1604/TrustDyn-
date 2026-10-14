"""Integration tests for ConsensusService persistence, committee execution, and closed-loop trust updates."""

import uuid

from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.consensus import ConsensusProtocol, ConsensusSession, ConsensusVote
from app.models.trust import AgentTrustProfile
from app.schemas.consensus import ConsensusEvaluationRequest, ConsensusVotePayload
from app.services.consensus_service import ConsensusService
from sqlalchemy.orm import Session


def _create_test_agent(db: Session, name: str, trust: float = 0.8) -> Agent:
    """Helper to create and persist an agent with trust profile."""
    agent_id = f"test-agent-{uuid.uuid4().hex[:8]}"
    agent = Agent(
        id=agent_id,
        name=name,
        agent_type="research",
        capabilities=["research", "analysis"],
        status=AgentStatus.ACTIVE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        availability=AgentAvailability.AVAILABLE.value,
        trust_score=trust,
    )
    db.add(agent)
    profile = AgentTrustProfile(
        agent_id=agent_id,
        current_score=trust,
        confidence=0.9,
        sample_count=10,
    )
    db.add(profile)
    db.commit()
    db.refresh(agent)
    return agent


def test_evaluate_consensus_persistence(db_session: Session):
    """Verify evaluation persists ConsensusSession, ConsensusVote records, and adjusts trust."""
    a1 = _create_test_agent(db_session, "Agent Alpha", 0.90)
    a2 = _create_test_agent(db_session, "Agent Beta", 0.85)
    a3 = _create_test_agent(db_session, "Agent Gamma (Byzantine)", 0.50)

    req = ConsensusEvaluationRequest(
        protocol=ConsensusProtocol.TRUST_WEIGHTED,
        threshold=0.60,
        byzantine_deviation_threshold=0.45,
        candidate_votes=[
            ConsensusVotePayload(agent_id=a1.id, verdict="APPROVE", output_payload={"doc": "verified"}),
            ConsensusVotePayload(agent_id=a2.id, verdict="APPROVE", output_payload={"doc": "verified"}),
            ConsensusVotePayload(agent_id=a3.id, verdict="REJECT", output_payload={"doc": "corrupted"}),
        ],
    )

    resp = ConsensusService.evaluate_consensus(db=db_session, request=req)

    assert resp.consensus_reached is True
    assert resp.winning_verdict == "APPROVE"
    assert a3.id in resp.byzantine_dissenters

    # Check persistence
    session_db = db_session.query(ConsensusSession).filter(ConsensusSession.id == resp.session_id).first()
    assert session_db is not None
    assert session_db.consensus_reached is True
    assert session_db.winning_verdict == "APPROVE"

    votes_db = db_session.query(ConsensusVote).filter(ConsensusVote.session_id == resp.session_id).all()
    assert len(votes_db) == 3

    # Check trust penalty applied to Byzantine agent
    db_session.refresh(a3)
    assert a3.trust_score < 0.50


def test_execute_committee_consensus(db_session: Session):
    """Verify concurrent committee execution across multiple mock agents."""
    a1 = _create_test_agent(db_session, "Worker Agent 1", 0.80)
    a2 = _create_test_agent(db_session, "Worker Agent 2", 0.85)

    task_payload = {"id": "subtask-101", "description": "Execute security verification check"}
    context_payload = {"input_data": "valid_token"}

    resp = ConsensusService.execute_committee_consensus(
        db=db_session,
        committee_agents=[a1, a2],
        task_payload=task_payload,
        context_payload=context_payload,
        protocol=ConsensusProtocol.MAJORITY_VOTE,
    )

    assert resp.session_id is not None
    assert resp.total_participants == 2
    assert resp.consensus_reached is True
    assert resp.winning_verdict is not None


def test_consensus_session_queries(db_session: Session):
    """Verify session retrieval and vote list queries."""
    a1 = _create_test_agent(db_session, "Agent 1", 0.75)
    req = ConsensusEvaluationRequest(
        protocol=ConsensusProtocol.MAJORITY_VOTE,
        candidate_votes=[ConsensusVotePayload(agent_id=a1.id, verdict="PASS")],
    )
    resp = ConsensusService.evaluate_consensus(db=db_session, request=req)

    fetched = ConsensusService.get_session(db=db_session, session_id=resp.session_id)
    assert fetched is not None
    assert fetched.id == resp.session_id

    sessions = ConsensusService.list_sessions(db=db_session, limit=10)
    assert any(s.id == resp.session_id for s in sessions)

    votes = ConsensusService.get_session_votes(db=db_session, session_id=resp.session_id)
    assert len(votes) == 1
    assert votes[0].agent_id == a1.id
