"""Unit tests for Observability ORM models: ExecutionTrace and ExecutionTraceEvent."""

import uuid

from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.observability import (
    ExecutionTrace,
    ExecutionTraceEvent,
    TraceEventSeverity,
    TraceEventType,
    TraceStatus,
)


def test_execution_trace_creation_and_defaults(db_session):
    """Verify ExecutionTrace creation, default values, and column integrity."""
    trace_id = str(uuid.uuid4())
    trace = ExecutionTrace(
        id=trace_id,
        status=TraceStatus.STARTED.value,
        candidate_count=5,
        eligible_count=3,
        rejection_count=2,
    )
    db_session.add(trace)
    db_session.commit()
    db_session.refresh(trace)

    assert trace.id == trace_id
    assert trace.status == TraceStatus.STARTED.value
    assert trace.final_outcome is None
    assert trace.candidate_count == 5
    assert trace.eligible_count == 3
    assert trace.rejection_count == 2
    assert trace.replacement_count == 0
    assert trace.started_at is not None
    assert trace.completed_at is None
    assert trace.explanation_details == {}
    assert trace.trace_metadata == {}


def test_execution_trace_event_creation_and_cascade(db_session):
    """Verify ExecutionTraceEvent creation, association with ExecutionTrace, and cascade delete."""
    trace_id = str(uuid.uuid4())
    trace = ExecutionTrace(
        id=trace_id,
        status=TraceStatus.IN_PROGRESS.value,
    )
    db_session.add(trace)
    db_session.commit()

    event1 = ExecutionTraceEvent(
        trace_id=trace_id,
        event_type=TraceEventType.TASK_ANALYZED.value,
        severity=TraceEventSeverity.INFO.value,
        event_message="Task analyzed successfully",
        duration_ms=12.5,
    )
    event2 = ExecutionTraceEvent(
        trace_id=trace_id,
        event_type=TraceEventType.SECURITY_VIOLATION.value,
        severity=TraceEventSeverity.CRITICAL.value,
        event_message="Security threat intercepted",
        duration_ms=5.0,
    )
    db_session.add_all([event1, event2])
    db_session.commit()

    db_session.refresh(trace)
    assert len(trace.events) == 2
    assert trace.events[0].event_type == TraceEventType.TASK_ANALYZED.value
    assert trace.events[1].severity == TraceEventSeverity.CRITICAL.value

    # Verify Cascade Delete: Deleting trace should remove child events
    db_session.delete(trace)
    db_session.commit()

    remaining_events = db_session.query(ExecutionTraceEvent).filter(ExecutionTraceEvent.trace_id == trace_id).all()
    assert len(remaining_events) == 0


def test_execution_trace_agent_relationship(db_session):
    """Verify ExecutionTrace foreign key linkages to selected and initial agents."""
    agent = Agent(
        name="ObservabilityAgent",
        agent_type="RESEARCH",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
        capabilities=["research", "analysis"],
        trust_score=0.88,
    )
    db_session.add(agent)
    db_session.commit()

    trace_id = str(uuid.uuid4())
    trace = ExecutionTrace(
        id=trace_id,
        selected_agent_id=agent.id,
        initial_agent_id=agent.id,
        status=TraceStatus.COMPLETED.value,
        final_outcome="SUCCESS",
        trust_score_before=0.88,
        trust_score_after=0.91,
        trust_delta=0.03,
    )
    db_session.add(trace)
    db_session.commit()
    db_session.refresh(trace)

    assert trace.selected_agent is not None
    assert trace.selected_agent.name == "ObservabilityAgent"
    assert trace.trust_delta == 0.03
