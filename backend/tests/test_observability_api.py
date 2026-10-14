"""Functional API tests for all 7 endpoints in /api/v1/observability."""

import uuid

from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.observability import TraceEventType
from app.services.observability_service import ObservabilityService


def test_observability_health_endpoint(client):
    """Test GET /api/v1/observability/health."""
    response = client.get("/api/v1/observability/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "Unified Observability" in data["service"]


def test_traces_list_and_filter_endpoints(client, db_session):
    """Test GET /api/v1/observability/traces with filtering."""
    trace_id = str(uuid.uuid4())
    ObservabilityService.create_trace(
        db=db_session,
        trace_id=trace_id,
        metadata={"test": "api_list"},
    )
    ObservabilityService.complete_trace(
        db=db_session,
        trace_id=trace_id,
        final_outcome="SUCCESS",
    )

    # 1. List without filters
    res = client.get("/api/v1/observability/traces")
    assert res.status_code == 200
    traces = res.json()
    assert len(traces) >= 1

    # 2. Filter by final_outcome
    res_filtered = client.get("/api/v1/observability/traces?final_outcome=SUCCESS")
    assert res_filtered.status_code == 200
    filtered_traces = res_filtered.json()
    assert any(t["id"] == trace_id for t in filtered_traces)


def test_trace_detail_and_events_endpoints(client, db_session):
    """Test GET /api/v1/observability/traces/{trace_id} and /events."""
    trace_id = str(uuid.uuid4())
    ObservabilityService.create_trace(db=db_session, trace_id=trace_id)
    ObservabilityService.record_event(
        db=db_session,
        trace_id=trace_id,
        event_type=TraceEventType.TASK_ANALYZED.value,
        message="Endpoint event test",
    )

    # Detail
    detail_res = client.get(f"/api/v1/observability/traces/{trace_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["id"] == trace_id

    # Events
    events_res = client.get(f"/api/v1/observability/traces/{trace_id}/events")
    assert events_res.status_code == 200
    events = events_res.json()
    assert len(events) >= 1
    assert events[0]["event_type"] == TraceEventType.TASK_ANALYZED.value


def test_trace_summary_endpoint(client, db_session):
    """Test GET /api/v1/observability/traces/{trace_id}/summary."""
    trace_id = str(uuid.uuid4())
    ObservabilityService.create_trace(db=db_session, trace_id=trace_id)
    ObservabilityService.complete_trace(
        db=db_session,
        trace_id=trace_id,
        final_outcome="SUCCESS",
        total_duration_ms=42.0,
    )

    res = client.get(f"/api/v1/observability/traces/{trace_id}/summary")
    assert res.status_code == 200
    summary = res.json()
    assert summary["trace_id"] == trace_id
    assert summary["final_outcome"] == "SUCCESS"
    assert summary["total_duration_ms"] == 42.0


def test_agent_history_and_statistics_endpoints(client, db_session):
    """Test GET /api/v1/observability/agents/{agent_id}/history and /statistics."""
    agent = Agent(
        name="HistoryAgentAPI",
        agent_type="RESEARCH",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
        capabilities=["research"],
        trust_score=0.90,
    )
    db_session.add(agent)
    db_session.commit()

    trace_id = str(uuid.uuid4())
    ObservabilityService.create_trace(db=db_session, trace_id=trace_id)
    ObservabilityService.update_trace(db=db_session, trace_id=trace_id, selected_agent_id=agent.id)
    ObservabilityService.complete_trace(db=db_session, trace_id=trace_id, final_outcome="SUCCESS")

    # Agent history
    hist_res = client.get(f"/api/v1/observability/agents/{agent.id}/history")
    assert hist_res.status_code == 200
    hist = hist_res.json()
    assert hist["agent_id"] == agent.id
    assert hist["total_traces"] >= 1

    # System statistics
    stats_res = client.get("/api/v1/observability/statistics")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_traces"] >= 1
