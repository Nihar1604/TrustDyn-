"""Unit tests for ObservabilityService managing trace lifecycle, event logging, fault-isolation, and queries."""

import uuid

from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.observability import TraceEventType, TraceStatus
from app.services.observability_service import ObservabilityService


def test_create_and_record_events(db_session):
    """Test creating a trace, logging various lifecycle events, and retrieving ordered timeline."""
    trace_id = str(uuid.uuid4())
    trace = ObservabilityService.create_trace(
        db=db_session,
        trace_id=trace_id,
        metadata={"scenario": "test_trace_logging"},
    )
    assert trace.id == trace_id
    assert trace.status == TraceStatus.STARTED.value

    # Record sequential events
    e1 = ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.TASK_ANALYZED.value,
        message="Task requirements verified",
        duration_ms=8.0,
    )
    e2 = ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.AGENT_SELECTED.value,
        message="Agent Alpha chosen",
        duration_ms=4.5,
    )
    assert e1 is not None
    assert e2 is not None

    events = ObservabilityService.get_trace_events(db=db_session, trace_id=trace_id)
    assert len(events) == 2
    assert events[0].event_type == TraceEventType.TASK_ANALYZED.value
    assert events[1].event_type == TraceEventType.AGENT_SELECTED.value


def test_update_and_complete_trace(db_session):
    """Test updating trace metrics and completing trace with delta calculation and narrative."""
    agent = Agent(
        name="ServiceTraceAgent",
        agent_type="CODING",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
        capabilities=["coding"],
        trust_score=0.75,
    )
    db_session.add(agent)
    db_session.commit()

    trace_id = str(uuid.uuid4())
    ObservabilityService.create_trace(db=db_session, trace_id=trace_id)

    ObservabilityService.update_trace(
        db=db_session,
        trace_id=trace_id,
        selected_agent_id=agent.id,
        trust_score_before=0.75,
        candidate_count=4,
        eligible_count=3,
        rejection_count=1,
    )

    completed = ObservabilityService.complete_trace(
        db=db_session,
        trace_id=trace_id,
        final_outcome="SUCCESS",
        status=TraceStatus.COMPLETED.value,
        total_duration_ms=125.0,
        execution_duration_ms=110.0,
        trust_score_after=0.82,
    )

    assert completed is not None
    assert completed.final_outcome == "SUCCESS"
    assert completed.status == TraceStatus.COMPLETED.value
    assert completed.trust_delta == 0.07
    assert completed.explanation_summary is not None
    assert "ServiceTraceAgent" in completed.explanation_summary


def test_get_trace_summary_and_agent_history(db_session):
    """Test get_trace_summary and get_agent_execution_history service methods."""
    agent = Agent(
        name="HistoricalAgent",
        agent_type="DATA",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
        capabilities=["data"],
        trust_score=0.80,
    )
    db_session.add(agent)
    db_session.commit()

    trace_id = str(uuid.uuid4())
    ObservabilityService.create_trace(db=db_session, trace_id=trace_id)
    ObservabilityService.update_trace(
        db=db_session,
        trace_id=trace_id,
        selected_agent_id=agent.id,
        trust_score_before=0.80,
    )
    ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.AGENT_EXECUTION_COMPLETED.value,
        message="Agent completed work",
        duration_ms=45.0,
    )
    ObservabilityService.complete_trace(
        db=db_session,
        trace_id=trace_id,
        final_outcome="SUCCESS",
        total_duration_ms=50.0,
        execution_duration_ms=45.0,
        trust_score_after=0.84,
    )

    summary = ObservabilityService.get_trace_summary(db=db_session, trace_id=trace_id)
    assert summary.trace_id == trace_id
    assert summary.selected_agent_name == "HistoricalAgent"
    assert summary.final_outcome == "SUCCESS"
    assert len(summary.timeline) == 1

    history = ObservabilityService.get_agent_execution_history(db=db_session, agent_id=agent.id)
    assert history.agent_id == agent.id
    assert history.total_traces == 1
    assert history.successful_executions == 1
    assert history.failed_executions == 0
    assert history.average_duration_ms == 45.0


def test_observability_statistics_calculation(db_session):
    """Test get_observability_statistics returns accurate system ratios and aggregates."""
    # Create 2 successful traces, 1 failed trace
    t1_id = str(uuid.uuid4())
    ObservabilityService.create_trace(db=db_session, trace_id=t1_id)
    ObservabilityService.update_trace(db=db_session, trace_id=t1_id, enforced_action="EXECUTE")
    ObservabilityService.complete_trace(db=db_session, trace_id=t1_id, final_outcome="SUCCESS", total_duration_ms=100.0)

    t2_id = str(uuid.uuid4())
    ObservabilityService.create_trace(db=db_session, trace_id=t2_id)
    ObservabilityService.update_trace(db=db_session, trace_id=t2_id, enforced_action="EXECUTE_WITH_WARNING")
    ObservabilityService.complete_trace(db=db_session, trace_id=t2_id, final_outcome="SUCCESS", total_duration_ms=200.0)

    t3_id = str(uuid.uuid4())
    ObservabilityService.create_trace(db=db_session, trace_id=t3_id)
    ObservabilityService.update_trace(db=db_session, trace_id=t3_id, enforced_action="REJECT")
    ObservabilityService.complete_trace(db=db_session, trace_id=t3_id, final_outcome="FAILURE", total_duration_ms=50.0)

    stats = ObservabilityService.get_observability_statistics(db=db_session)
    assert stats.total_traces >= 3
    assert stats.successful_executions >= 2
    assert stats.failed_executions >= 1
    assert stats.success_rate > 0.0
