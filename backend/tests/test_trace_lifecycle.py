"""Tests for complete Execution Trace lifecycle transitions under varied orchestration conditions."""

import uuid

from app.models.observability import TraceEventSeverity, TraceEventType, TraceStatus
from app.services.observability_service import ObservabilityService


def test_trace_lifecycle_with_replacement_sequence(db_session):
    """Test trace recording through a realistic replacement iteration sequence."""
    trace_id = str(uuid.uuid4())
    trace = ObservabilityService.create_trace(
        db=db_session,
        trace_id=trace_id,
        metadata={"scenario": "agent_replacement_lifecycle"},
    )
    assert trace.status == TraceStatus.STARTED.value

    # Event 1: Initial agent selected
    ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.AGENT_SELECTED.value,
        message="Initial Agent Selected: Agent-A",
    )

    # Event 2: Agent execution failed
    ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.AGENT_EXECUTION_FAILED.value,
        severity=TraceEventSeverity.ERROR.value,
        message="Agent-A execution failed due to timeout",
    )

    # Event 3: Replacement triggered
    ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.REPLACEMENT_TRIGGERED.value,
        severity=TraceEventSeverity.WARNING.value,
        message="Triggered dynamic replacement for step",
    )

    # Event 4: Replacement agent selected
    ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.AGENT_REPLACED.value,
        message="Agent-B assigned as replacement",
    )

    # Event 5: Completed successfully
    ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.AGENT_EXECUTION_COMPLETED.value,
        message="Agent-B finished successfully",
    )

    # Complete trace
    ObservabilityService.update_trace(
        db=db_session,
        trace_id=trace_id,
        replacement_count=1,
    )
    completed_trace = ObservabilityService.complete_trace(
        db=db_session,
        trace_id=trace_id,
        final_outcome="SUCCESS",
        status=TraceStatus.COMPLETED.value,
        total_duration_ms=210.5,
    )

    assert completed_trace.final_outcome == "SUCCESS"
    assert completed_trace.status == TraceStatus.COMPLETED.value
    assert completed_trace.replacement_count == 1

    events = ObservabilityService.get_trace_events(db=db_session, trace_id=trace_id)
    assert len(events) == 5
    event_types = [e.event_type for e in events]
    assert event_types == [
        TraceEventType.AGENT_SELECTED.value,
        TraceEventType.AGENT_EXECUTION_FAILED.value,
        TraceEventType.REPLACEMENT_TRIGGERED.value,
        TraceEventType.AGENT_REPLACED.value,
        TraceEventType.AGENT_EXECUTION_COMPLETED.value,
    ]


def test_trace_lifecycle_deferred_execution(db_session):
    """Test trace recording when execution is deferred by policy."""
    trace_id = str(uuid.uuid4())
    ObservabilityService.create_trace(db=db_session, trace_id=trace_id)

    ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.DECISION_ENFORCED.value,
        severity=TraceEventSeverity.WARNING.value,
        message="Enforced action DEFER due to system overload",
    )

    completed = ObservabilityService.complete_trace(
        db=db_session,
        trace_id=trace_id,
        final_outcome="DEFERRED",
        status=TraceStatus.DEFERRED.value,
        error_message="Step deferred for later execution",
    )

    assert completed.final_outcome == "DEFERRED"
    assert completed.status == TraceStatus.DEFERRED.value
    assert completed.trace_metadata.get("error_message") == "Step deferred for later execution"
