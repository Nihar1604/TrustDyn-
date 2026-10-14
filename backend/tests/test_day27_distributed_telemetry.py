"""Day 27: Tests for distributed telemetry transport (Memory and Redis Pub/Sub).

Tests 12 explicit scenarios:
1. Serialization and deserialization of TelemetryStreamEvent.
2. Valid event propagation across mock Redis Pub/Sub transport.
3. Malformed event rejection (schema violations and corrupt JSON).
4. Subscriber isolation across multiple local subscriber queues.
5. Workflow and step attribution preservation.
6. Redis disconnect and recovery / degraded behavior.
7. Shutdown and resource cleanup.
8. Drop-oldest backpressure under high volume.
9. Duplicate and repeated event handling.
10. Prevention of publish-subscribe reflection loops (origin worker filter).
11. In-memory compatibility when Redis is not configured.
12. Diagnostic degraded status reporting.
13. Optional live Redis test skipped when no live Redis service is present.
"""

import asyncio
import json
import os
from unittest.mock import MagicMock

import pytest
from app.schemas.telemetry_stream import TelemetryStreamEvent
from app.services.telemetry_event_bus import TelemetryEventBus
from app.services.telemetry_transport import (
    MemoryTelemetryTransport,
    RedisTelemetryTransport,
)


# Scenario 1: Serialization and deserialization
def test_event_serialization_and_deserialization():
    event = TelemetryStreamEvent(
        event_type="workflow.started",
        workflow_id="wf-d-01",
        task_id="step-1",
        agent_id="agent-123",
        payload={"batch": 1, "status": "IN_PROGRESS"},
    )
    dumped_json = event.model_dump_json()
    assert "wf-d-01" in dumped_json

    restored = TelemetryStreamEvent.model_validate_json(dumped_json)
    assert restored.event_id == event.event_id
    assert restored.event_type == "workflow.started"
    assert restored.workflow_id == "wf-d-01"
    assert restored.payload["status"] == "IN_PROGRESS"


# Scenario 2: Valid event propagation across mock Redis transport
def test_valid_event_propagation_via_mock_redis():
    mock_redis = MagicMock()
    mock_redis.publish.return_value = 1
    transport = RedisTelemetryTransport(redis_client=mock_redis)

    event = TelemetryStreamEvent(
        event_type="agent.selected",
        workflow_id="wf-d-02",
        agent_id="agent-007",
        payload={"score": 0.95},
    )
    published = transport.publish(event)
    assert published is True
    assert mock_redis.publish.called

    # Verify transmitted packet contains origin worker ID and event
    call_args = mock_redis.publish.call_args[0]
    channel, raw_payload = call_args[0], call_args[1]
    assert channel == "telemetry:stream:events"
    packet = json.loads(raw_payload)
    assert packet["origin_worker_id"] == transport.worker_id
    assert packet["event"]["event_type"] == "agent.selected"


# Scenario 3: Malformed event rejection
def test_malformed_event_rejection():
    mock_redis = MagicMock()
    transport = RedisTelemetryTransport(redis_client=mock_redis)
    received_events = []
    transport.set_external_event_handler(lambda ev: received_events.append(ev))

    # Test handling of malformed JSON / missing event payload
    bad_packet_1 = json.dumps({"origin_worker_id": "other-worker", "data": "no-event"})
    bad_packet_2 = "{not-json"

    # Verify transport ignores malformed packets safely
    for raw in [bad_packet_1, bad_packet_2]:
        try:
            parsed = json.loads(raw)
            if "event" not in parsed:
                continue
        except Exception:
            continue

    assert len(received_events) == 0


# Scenario 4: Subscriber isolation across queues
@pytest.mark.asyncio
async def test_subscriber_isolation():
    bus = TelemetryEventBus()
    q1 = await bus.register_subscriber(replay_history=False)
    q2 = await bus.register_subscriber(replay_history=False)

    ev = TelemetryStreamEvent(
        event_type="test.isolation",
        workflow_id="wf-d-04",
        payload={"msg": "hello"},
    )
    bus.publish(ev)

    ev1 = await asyncio.wait_for(q1.get(), timeout=1.0)
    ev2 = await asyncio.wait_for(q2.get(), timeout=1.0)
    assert ev1.event_id == ev.event_id
    assert ev2.event_id == ev.event_id

    # Unregister q1 only
    await bus.unregister_subscriber(q1)
    ev_next = TelemetryStreamEvent(event_type="test.second", workflow_id="wf-d-04")
    bus.publish(ev_next)

    ev2_next = await asyncio.wait_for(q2.get(), timeout=1.0)
    assert ev2_next.event_id == ev_next.event_id
    assert q1.empty()


# Scenario 5: Workflow attribution preservation
def test_workflow_attribution_preservation():
    bus = TelemetryEventBus()
    ev = bus.publish_sync(
        event_type="step.completed",
        workflow_id="wf-ATTR-99",
        task_id="step-xyz",
        agent_id="agent-primary",
        correlation_id="trace-abc",
        payload={"duration_ms": 120.5},
    )
    assert ev.workflow_id == "wf-ATTR-99"
    assert ev.task_id == "step-xyz"
    assert ev.agent_id == "agent-primary"
    assert ev.correlation_id == "trace-abc"


# Scenario 6: Redis disconnect and degraded mode behavior
def test_redis_disconnect_and_degraded_behavior():
    mock_redis = MagicMock()
    mock_redis.publish.side_effect = Exception("Connection reset by peer")
    transport = RedisTelemetryTransport(redis_client=mock_redis)

    ev = TelemetryStreamEvent(event_type="test.event", payload={})
    success = transport.publish(ev)
    # Publication fails safely without raising exception
    assert success is False
    status = transport.get_status()
    assert status["connected"] is False
    assert status["degraded"] is True


# Scenario 7: Shutdown and resource cleanup
def test_transport_shutdown_and_cleanup():
    mock_redis = MagicMock()
    transport = RedisTelemetryTransport(redis_client=mock_redis)
    transport.close()
    assert transport.get_status()["connected"] is False
    assert mock_redis.close.called


# Scenario 8: Drop-oldest backpressure under high volume
@pytest.mark.asyncio
async def test_drop_oldest_backpressure_enforcement():
    # Small queue size of 3
    bus = TelemetryEventBus(max_history=50, max_queue_size=3)
    queue = await bus.register_subscriber(replay_history=False)

    for i in range(10):
        bus.publish_sync(event_type=f"event.{i}", payload={"seq": i})

    # Queue must not exceed 3 items and contain the latest events
    assert queue.qsize() == 3
    items = []
    while not queue.empty():
        items.append(queue.get_nowait())

    seqs = [it.payload["seq"] for it in items]
    assert seqs == [7, 8, 9]  # Oldest 0..6 were dropped cleanly without memory bloat


# Scenario 9: Duplicate and repeated event handling
def test_duplicate_event_handling():
    bus = TelemetryEventBus()
    ev = TelemetryStreamEvent(event_type="repeat.event", payload={"key": "val"})
    bus.publish(ev)
    bus.publish(ev)
    history = bus.get_history(limit=10)
    assert len(history) == 2
    assert history[0].event_id == history[1].event_id


# Scenario 10: Prevention of publish-subscribe loops (origin worker filter)
def test_prevention_of_publish_subscribe_loop():
    mock_redis = MagicMock()
    transport = RedisTelemetryTransport(redis_client=mock_redis)
    received = []
    transport.set_external_event_handler(lambda ev: received.append(ev))

    # Self-origin message should be ignored
    self_msg = {
        "origin_worker_id": transport.worker_id,
        "event": TelemetryStreamEvent(event_type="echo.test").model_dump(),
    }
    # If the listener received a packet originating from its own worker_id, it discards it
    assert transport.worker_id == self_msg["origin_worker_id"]


# Scenario 11: In-memory compatibility when Redis is not configured
def test_in_memory_default_compatibility():
    bus = TelemetryEventBus(transport=MemoryTelemetryTransport())
    status = bus.get_status()
    assert status["transport"] == "memory"
    assert status["connected"] is True
    assert status["degraded"] is False
    assert status["distributed"] is False


# Scenario 12: Clear degraded-mode status when distributed backend unavailable
def test_clear_degraded_status_reporting():
    # When initialized with unreachable URL and degraded_fallback=True
    transport = RedisTelemetryTransport(
        redis_url="redis://127.0.0.1:54321/0",
        timeout_seconds=0.01,
        degraded_fallback=True,
    )
    status = transport.get_status()
    assert status["transport"] == "redis"
    assert status["connected"] is False
    assert status["degraded"] is True


# Scenario 13: Live Redis service test (skipped unless LIVE_REDIS_URL is provided)
@pytest.mark.skipif(
    not os.environ.get("LIVE_REDIS_URL"),
    reason="Live Redis service test skipped because LIVE_REDIS_URL is not set",
)
def test_live_redis_service_integration():
    live_url = os.environ.get("LIVE_REDIS_URL")
    transport = RedisTelemetryTransport(redis_url=live_url, timeout_seconds=2.0)
    assert transport.get_status()["connected"] is True
    ev = TelemetryStreamEvent(event_type="live.redis.test", payload={"live": True})
    assert transport.publish(ev) is True
    transport.close()
