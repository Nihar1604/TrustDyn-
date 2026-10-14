"""Unit and service tests for DecisionService policy orchestration and trace audit persistence."""

from app.models.adaptive import AgentPerformanceProfile
from app.models.agent import Agent
from app.models.decision import AgentDecisionRecord, DecisionState
from app.models.task import Task, TaskType
from app.models.trust import AgentTrustProfile
from app.schemas.decision import DecisionEvaluationRequest
from app.services.decision_service import DecisionService
from sqlalchemy.orm import Session


def test_decision_service_evaluate_and_persist(db_session: Session):
    """Test full candidate evaluation and persistence of AgentDecisionRecord."""
    # 1. Create Agents
    a1 = Agent(name="DecWorker1", agent_type="research", capabilities=["res_cap"], trust_score=0.90)
    a2 = Agent(name="DecWorker2", agent_type="research", capabilities=["res_cap"], trust_score=0.75)
    db_session.add_all([a1, a2])
    db_session.commit()

    # 2. Add Profiles
    tp1 = AgentTrustProfile(agent_id=a1.id, current_score=0.90, confidence=0.80)
    tp2 = AgentTrustProfile(agent_id=a2.id, current_score=0.75, confidence=0.80)
    db_session.add_all([tp1, tp2])
    db_session.commit()

    task = Task(description="Research task", task_type=TaskType.RESEARCH.value)
    db_session.add(task)
    db_session.commit()

    # 3. Evaluate Decision
    req = DecisionEvaluationRequest(
        task_id=task.id,
        task_type="RESEARCH",
        task_category="RESEARCH",
        required_capabilities=["res_cap"],
        persist_trace=True,
    )
    res = DecisionService.evaluate_decision(db=db_session, request=req)

    assert res.decision == DecisionState.APPROVE.value
    assert res.selected_agent_id == a1.id
    assert res.decision_record_id is not None
    assert len(res.alternatives) == 1
    assert res.alternatives[0].agent_id == a2.id

    # 4. Verify Record in DB
    record = db_session.query(AgentDecisionRecord).filter(AgentDecisionRecord.id == res.decision_record_id).first()
    assert record is not None
    assert record.selected_agent_id == a1.id
    assert record.decision == DecisionState.APPROVE.value
    assert record.candidate_count == 2
    assert record.eligible_count == 2


def test_decision_service_domain_specific_preference(db_session: Session):
    """Test that domain category historical performance dictates the winning agent."""
    # a1 has high overall trust, but lower data analysis profile
    a1 = Agent(name="GeneralLeader", agent_type="data", capabilities=["data_etl"], trust_score=0.92)
    # a2 has slightly lower overall trust, but high specialized data analysis profile
    a2 = Agent(name="DataSpecialist", agent_type="data", capabilities=["data_etl"], trust_score=0.88)
    db_session.add_all([a1, a2])
    db_session.commit()

    p1 = AgentPerformanceProfile(
        agent_id=a1.id, task_category="DATA_ANALYSIS", capability="OVERALL", performance_score=0.60, confidence=0.80
    )
    p2 = AgentPerformanceProfile(
        agent_id=a2.id, task_category="DATA_ANALYSIS", capability="OVERALL", performance_score=0.98, confidence=0.80
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    req = DecisionEvaluationRequest(
        task_type="DATA_ANALYSIS",
        task_category="DATA_ANALYSIS",
        required_capabilities=["data_etl"],
    )
    res = DecisionService.evaluate_decision(db=db_session, request=req)

    # DataSpecialist (a2) wins due to specialized domain competence
    assert res.selected_agent_id == a2.id
    assert res.decision == DecisionState.APPROVE.value


def test_decision_service_evaluate_replacement(db_session: Session):
    """Test fallback evaluation excluding a failed agent."""
    a1 = Agent(name="FailingPrimary", agent_type="coding", capabilities=["coding_cap"], trust_score=0.90)
    a2 = Agent(name="StandbySecondary", agent_type="coding", capabilities=["coding_cap"], trust_score=0.85)
    db_session.add_all([a1, a2])
    db_session.commit()

    req = DecisionEvaluationRequest(
        task_type="CODING",
        task_category="CODING",
        required_capabilities=["coding_cap"],
        persist_trace=False,
    )

    # When a1 is excluded for replacement, a2 is approved
    rep_res = DecisionService.evaluate_replacement(db=db_session, failed_agent_id=a1.id, request=req)
    assert rep_res.selected_agent_id == a2.id
    assert any(rej.agent_id == a1.id for rej in rep_res.rejected_candidates)
    assert "replacement" in rep_res.reasons[0].lower()


def test_decision_service_get_records_and_filter(db_session: Session):
    """Test querying historical decision traces with filtering."""
    a1 = Agent(name="AuditWorker", agent_type="research", capabilities=["audit_cap"])
    db_session.add(a1)
    db_session.commit()

    rec1 = AgentDecisionRecord(
        selected_agent_id=a1.id,
        decision=DecisionState.APPROVE.value,
        decision_score=0.88,
        confidence=0.75,
    )
    rec2 = AgentDecisionRecord(
        selected_agent_id=a1.id,
        decision=DecisionState.APPROVE_WITH_WARNING.value,
        decision_score=0.72,
        confidence=0.60,
    )
    db_session.add_all([rec1, rec2])
    db_session.commit()

    # Query all
    records = DecisionService.get_decision_records(db=db_session, selected_agent_id=a1.id)
    assert len(records) >= 2

    # Query by decision filter
    warning_records = DecisionService.get_decision_records(
        db=db_session, decision=DecisionState.APPROVE_WITH_WARNING.value
    )
    assert len(warning_records) >= 1
    assert warning_records[0].decision == DecisionState.APPROVE_WITH_WARNING.value

    # Query by ID
    single = DecisionService.get_decision_record_by_id(db=db_session, record_id=rec1.id)
    assert single.id == rec1.id
