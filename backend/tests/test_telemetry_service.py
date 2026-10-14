"""Unit tests for TelemetryService lifecycle, snapshots, filtering, and query operations."""

from app.models.agent import Agent
from app.schemas.telemetry import TelemetryFilterParams
from app.services.telemetry_service import TelemetryService
from sqlalchemy.orm import Session


def test_telemetry_start_and_complete_lifecycle(db_session: Session):
    """Test standard start and complete execution telemetry lifecycle."""
    # 1. Create mock agent
    agent = Agent(name="TelemetryWorker", agent_type="research", capabilities=["research"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    # 2. Start telemetry
    tele = TelemetryService.start_execution(
        db=db_session,
        workflow_id="wf-123",
        workflow_step_id="step-456",
        task_id="task-789",
        subtask_id="sub-101",
        agent_id=agent.id,
        attempt_number=1,
        trust_score=0.85,
        trust_confidence=0.92,
        risk_score=0.15,
        risk_level="LOW",
        selected_agent_reason="Highest utility",
        selection_utility=0.88,
        selection_snapshot={"utility": 0.88},
        input_payload={"query": "test research"},
        was_retry=False,
        was_replacement=False,
    )

    assert tele.id is not None
    assert tele.status == "RUNNING"
    assert tele.outcome == "PENDING"
    assert tele.trust_score_at_execution == 0.85
    assert tele.trust_confidence_at_execution == 0.92
    assert tele.risk_score_at_execution == 0.15
    assert tele.risk_level_at_execution == "LOW"
    assert tele.input_size > 0
    assert tele.started_at is not None

    # 3. Complete telemetry
    completed_tele = TelemetryService.complete_execution(
        db=db_session,
        telemetry_id=tele.id,
        duration_ms=124.5,
        output_payload={"result": "success findings"},
        cpu_usage=12.5,
        memory_usage=45.2,
        token_usage=150,
        security_checked=True,
    )

    assert completed_tele is not None
    assert completed_tele.status == "SUCCESS"
    assert completed_tele.outcome == "SUCCESS"
    assert completed_tele.duration_ms == 124.5
    assert completed_tele.output_size > 0
    assert completed_tele.completed_at is not None
    assert completed_tele.cpu_usage == 12.5
    assert completed_tele.memory_usage == 45.2
    assert completed_tele.token_usage == 150


def test_telemetry_start_and_fail_lifecycle(db_session: Session):
    """Test start and fail execution telemetry lifecycle."""
    tele = TelemetryService.start_execution(
        db=db_session,
        workflow_id="wf-fail",
        workflow_step_id="step-fail",
        task_id="task-fail",
        subtask_id="sub-fail",
        agent_id="agent-fail",
        attempt_number=1,
    )

    failed_tele = TelemetryService.fail_execution(
        db=db_session,
        telemetry_id=tele.id,
        duration_ms=45.0,
        error_message="Network socket timeout",
        error_type="TimeoutError",
        status="TIMEOUT",
        outcome="TIMEOUT",
        failure_type="TIMEOUT",
        security_checked=True,
        security_violation_detected=False,
    )

    assert failed_tele is not None
    assert failed_tele.status == "TIMEOUT"
    assert failed_tele.outcome == "TIMEOUT"
    assert failed_tele.failure_type == "TIMEOUT"
    assert failed_tele.error_type == "TimeoutError"
    assert "timeout" in failed_tele.error_message.lower()


def test_telemetry_record_recovery(db_session: Session):
    """Test recording recovery decisions on telemetry records."""
    tele = TelemetryService.start_execution(
        db=db_session,
        workflow_id="wf-rec",
        workflow_step_id="step-rec",
        task_id="task-rec",
        subtask_id="sub-rec",
        agent_id="agent-initial",
        attempt_number=1,
    )

    updated = TelemetryService.record_recovery(
        db=db_session,
        telemetry_id=tele.id,
        recovery_strategy="REPLACE_AGENT",
        recovery_status="IN_PROGRESS",
        recovery_event_id="rec-event-123",
        replacement_agent_id="agent-replacement",
        was_retry=False,
        was_replacement=True,
        replacement_count=1,
    )

    assert updated is not None
    assert updated.recovery_strategy == "REPLACE_AGENT"
    assert updated.recovery_status == "IN_PROGRESS"
    assert updated.recovery_event_id == "rec-event-123"
    assert updated.replacement_agent_id == "agent-replacement"
    assert updated.was_replacement is True
    assert updated.replacement_count == 1


def test_telemetry_snapshots_preserve_historical_state(db_session: Session):
    """Verify that execution telemetry preserves immutable historical snapshots."""
    agent = Agent(name="SnapshotWorker", agent_type="coding", capabilities=["coding"], trust_score=0.90)
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    tele = TelemetryService.start_execution(
        db=db_session,
        workflow_id="wf-snap",
        workflow_step_id="step-snap",
        task_id="task-snap",
        subtask_id="sub-snap",
        agent_id=agent.id,
        trust_score=0.90,
        trust_confidence=0.95,
        risk_score=0.10,
        risk_level="LOW",
    )

    # Modify agent trust later
    agent.trust_score = 0.40
    db_session.commit()

    # Telemetry snapshot must still retain original score
    fetched = TelemetryService.get_telemetry_by_id(db=db_session, telemetry_id=tele.id)
    assert fetched is not None
    assert fetched.trust_score_at_execution == 0.90
    assert fetched.trust_confidence_at_execution == 0.95


def test_telemetry_query_filtering_and_pagination(db_session: Session):
    """Test filtering execution telemetry by agent, status, outcome, was_retry, and pagination."""
    for i in range(10):
        t = TelemetryService.start_execution(
            db=db_session,
            workflow_id="wf-filter",
            workflow_step_id=f"step-{i}",
            task_id="task-filter",
            subtask_id=f"sub-{i}",
            agent_id="agent-A" if i < 6 else "agent-B",
            attempt_number=1,
            was_retry=(i % 2 == 0),
        )
        if i % 3 == 0:
            TelemetryService.fail_execution(
                db=db_session,
                telemetry_id=t.id,
                duration_ms=50.0,
                status="FAILED",
                outcome="FAILURE",
            )
        else:
            TelemetryService.complete_execution(
                db=db_session,
                telemetry_id=t.id,
                duration_ms=100.0,
            )

    # Filter by agent_id
    items_a, total_a = TelemetryService.list_telemetry(
        db=db_session,
        filters=TelemetryFilterParams(agent_id="agent-A", limit=20, offset=0),
    )
    assert total_a == 6
    assert len(items_a) == 6

    # Filter by status SUCCESS
    items_success, total_success = TelemetryService.list_telemetry(
        db=db_session,
        filters=TelemetryFilterParams(status="SUCCESS", limit=20, offset=0),
    )
    assert total_success == 6

    # Filter with pagination
    items_page, total_all = TelemetryService.list_telemetry(
        db=db_session,
        filters=TelemetryFilterParams(workflow_id="wf-filter", limit=4, offset=0),
    )
    assert total_all == 10
    assert len(items_page) == 4


def test_telemetry_workflow_and_agent_retrieval(db_session: Session):
    """Test retrieving workflow and agent telemetry history collections."""
    agent_id = "agent-history-test"
    wf_id = "wf-history-test"

    for i in range(3):
        TelemetryService.start_execution(
            db=db_session,
            workflow_id=wf_id,
            workflow_step_id=f"step-{i}",
            task_id="task-hist",
            subtask_id=f"sub-{i}",
            agent_id=agent_id,
            attempt_number=i + 1,
        )

    wf_records = TelemetryService.get_telemetry_for_workflow(db=db_session, workflow_id=wf_id)
    assert len(wf_records) == 3
    assert all(r.workflow_id == wf_id for r in wf_records)

    agent_records = TelemetryService.get_telemetry_for_agent(db=db_session, agent_id=agent_id, limit=10)
    assert len(agent_records) == 3
    assert all(r.agent_id == agent_id for r in agent_records)
