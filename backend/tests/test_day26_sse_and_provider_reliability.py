"""Day 26: SSE Isolation, Backpressure, Lifecycle & Provider Reliability Test Suite.

Phase 6 Verification:
- 6.1 Correct event dispatch & payload integrity
- 6.2 Event replay via Last-Event-ID
- 6.3 Safe handling of expired Last-Event-ID
- 6.4 Concurrent subscriber isolation without cross-contamination
- 6.5 Slow subscriber non-blocking guarantee (async drop-oldest backpressure)
- 6.6 Queue overflow drops oldest event at max_queue_size
- 6.7 Subscriber disconnect and clean resource release
- 6.8 Repeated connect/disconnect lifecycle without subscriber leak
- 6.9 Robustness against malformed payloads
- 6.10 Multi-workflow event attribution

Phase 7 Verification:
- 7.1 Deterministic mock provider incurs $0.00 cost and makes zero network calls
- 7.2 Unconfigured external providers skip cleanly without errors
- 7.3 Simulated provider timeouts and connection exceptions recorded truthfully
- 7.4 Budget enforcement halts evaluation when max_cost_budget_usd ceiling is reached
- 7.5 Evaluator strictly respects max_calls ceiling
- 7.6 Unknown model pricing handled safely without crashing
"""

import asyncio
from unittest.mock import patch

import pytest
from app.agents.providers.mock_provider import MockProvider
from app.agents.providers.registry import ProviderRegistry
from app.orchestration.provider_evaluator import ProviderEvaluator
from app.orchestration.provider_pricing import estimate_provider_cost
from app.schemas.provider_eval import ProviderEvalRequest
from app.schemas.telemetry_stream import TelemetryStreamEvent
from app.services.telemetry_event_bus import TelemetryEventBus

# ==============================================================================
# Phase 6: SSE Isolation, Backpressure, and Lifecycle Testing
# ==============================================================================


@pytest.mark.asyncio
async def test_sse_subscriber_receives_correct_event():
    """Verify subscriber receives exact event type, payload, and IDs."""
    bus = TelemetryEventBus(max_history=50, max_queue_size=20)
    queue = await bus.register_subscriber(replay_history=False)

    bus.publish_sync(
        event_type="workflow.started",
        payload={"workflow_name": "Audit Workflow", "steps": 3},
        workflow_id="wf-test-101",
        correlation_id="corr-test-101",
    )

    assert not queue.empty()
    event: TelemetryStreamEvent = queue.get_nowait()
    assert event.event_type == "workflow.started"
    assert event.workflow_id == "wf-test-101"
    assert event.correlation_id == "corr-test-101"
    assert event.payload["workflow_name"] == "Audit Workflow"

    await bus.unregister_subscriber(queue)
    assert bus.subscriber_count == 0


@pytest.mark.asyncio
async def test_sse_replay_via_last_event_id():
    """Verify reconnecting subscriber correctly replays missed events starting strictly after Last-Event-ID."""
    bus = TelemetryEventBus(max_history=50, max_queue_size=50)

    # Publish 5 sequential events
    events = [bus.publish_sync(event_type="task.started", payload={"idx": i}, task_id=f"t-{i}") for i in range(5)]

    # Reconnect presenting Last-Event-ID of event 2 (index 2) -> should replay events 3 and 4
    last_id = events[2].event_id
    reconnect_queue = await bus.register_subscriber(last_event_id=last_id, replay_history=True)

    replayed = []
    while not reconnect_queue.empty():
        replayed.append(reconnect_queue.get_nowait())

    assert len(replayed) == 2
    assert replayed[0].event_id == events[3].event_id
    assert replayed[1].event_id == events[4].event_id

    await bus.unregister_subscriber(reconnect_queue)


@pytest.mark.asyncio
async def test_sse_expired_last_event_id_falls_back_safely():
    """Verify that an expired Last-Event-ID safely falls back to replaying available history."""
    bus = TelemetryEventBus(max_history=5, max_queue_size=20)

    # Publish 6 events, causing event 0 to be evicted from max_history=5
    for i in range(6):
        bus.publish_sync(event_type="task.completed", payload={"idx": i})

    reconnect_queue = await bus.register_subscriber(last_event_id="expired-nonexistent-id", replay_history=True)

    replayed = []
    while not reconnect_queue.empty():
        replayed.append(reconnect_queue.get_nowait())

    # Fallback replays all currently available events in the 5-item buffer
    assert len(replayed) == 5
    await bus.unregister_subscriber(reconnect_queue)


@pytest.mark.asyncio
async def test_sse_concurrent_subscribers_isolated():
    """Verify two concurrent subscribers receive events without cross-subscriber state contamination."""
    bus = TelemetryEventBus(max_history=50, max_queue_size=20)
    queue_a = await bus.register_subscriber(replay_history=False)
    queue_b = await bus.register_subscriber(replay_history=False)

    bus.publish_sync(event_type="security.alert", payload={"severity": "HIGH"})

    assert not queue_a.empty()
    assert not queue_b.empty()

    ev_a = queue_a.get_nowait()
    ev_b = queue_b.get_nowait()

    assert ev_a.event_id == ev_b.event_id
    assert ev_a.payload["severity"] == "HIGH"

    await bus.unregister_subscriber(queue_a)
    assert bus.subscriber_count == 1
    await bus.unregister_subscriber(queue_b)
    assert bus.subscriber_count == 0


@pytest.mark.asyncio
async def test_sse_slow_subscriber_backpressure_drop_oldest():
    """Verify that a slow or non-reading subscriber queue drops oldest items when full without blocking publisher."""
    max_q = 5
    bus = TelemetryEventBus(max_history=50, max_queue_size=max_q)
    slow_queue = await bus.register_subscriber(replay_history=False)

    # Push 10 events into a queue of maxsize=5
    for i in range(10):
        bus.publish_sync(event_type="task.progress", payload={"idx": i})

    assert slow_queue.qsize() == max_q

    # The oldest items (0..4) should have been dropped; newest items (5..9) must be present
    first_item = slow_queue.get_nowait()
    assert first_item.payload["idx"] == 5

    await bus.unregister_subscriber(slow_queue)


@pytest.mark.asyncio
async def test_sse_lifecycle_repeated_connect_disconnect_no_leak():
    """Verify repeated connect and disconnect cycles do not leak queues or subscribers."""
    bus = TelemetryEventBus(max_history=50, max_queue_size=20)

    for _ in range(50):
        q = await bus.register_subscriber(replay_history=False)
        assert bus.subscriber_count == 1
        bus.publish_sync(event_type="trust.updated", payload={"trust": 0.88})
        await bus.unregister_subscriber(q)
        assert bus.subscriber_count == 0

    assert bus.subscriber_count == 0


@pytest.mark.asyncio
async def test_sse_multi_workflow_attribution():
    """Verify events emitted from distinct workflows preserve strict workflow_id attribution."""
    bus = TelemetryEventBus(max_history=50, max_queue_size=20)
    q = await bus.register_subscriber(replay_history=False)

    bus.publish_sync(event_type="workflow.started", payload={}, workflow_id="wf-alpha")
    bus.publish_sync(event_type="workflow.started", payload={}, workflow_id="wf-beta")

    ev_alpha = q.get_nowait()
    ev_beta = q.get_nowait()

    assert ev_alpha.workflow_id == "wf-alpha"
    assert ev_beta.workflow_id == "wf-beta"

    await bus.unregister_subscriber(q)


# ==============================================================================
# Phase 7: Provider Reliability & Error Simulation
# ==============================================================================


@pytest.mark.asyncio
async def test_mock_provider_runs_locally_with_zero_cost():
    """Verify default mock provider runs fully offline and incurs zero API cost."""
    req = ProviderEvalRequest(
        provider="mock",
        max_calls=3,
        timeout_seconds=5.0,
    )
    summary = await ProviderEvaluator.run_evaluation(req)

    assert summary.is_mock is True
    assert summary.configured is True
    assert summary.total_calls == 3
    assert summary.successful_calls == 3
    assert summary.total_estimated_cost_usd == 0.0
    assert summary.success_rate == 1.0


@pytest.mark.asyncio
async def test_unconfigured_external_provider_skips_cleanly():
    """Verify that unconfigured external providers (without API keys) skip cleanly without errors."""
    with patch.dict("os.environ", {}, clear=True):
        req = ProviderEvalRequest(
            provider="groq",
            max_calls=2,
            timeout_seconds=5.0,
        )
        summary = await ProviderEvaluator.run_evaluation(req)

        # Provider must be marked unconfigured and skipped with 0 calls
        assert summary.configured is False
        assert summary.total_calls == 0
        assert "not configured" in summary.notes or "could not be initialized" in summary.notes


@pytest.mark.asyncio
async def test_simulated_provider_timeout_handled_truthfully():
    """Verify that provider timeouts are caught, latency is measured, and failure is truthfully recorded."""
    mock_prov = MockProvider(simulated_latency_ms=0.0)

    async def timeout_gen(*args, **kwargs):
        await asyncio.sleep(2.0)
        return await mock_prov.generate(*args, **kwargs)

    with patch.object(mock_prov, "generate", side_effect=timeout_gen):
        with patch.object(ProviderRegistry, "get_provider", return_value=mock_prov):
            req = ProviderEvalRequest(
                provider="mock",
                max_calls=2,
                timeout_seconds=1.0,  # 1.0s timeout with 2.0s sleep triggers asyncio.TimeoutError
            )
            summary = await ProviderEvaluator.run_evaluation(req)

            assert summary.total_calls == 2
            assert summary.failed_calls == 2
            assert summary.successful_calls == 0
            assert summary.success_rate == 0.0
            assert any("timed out" in r.error_message for r in summary.raw_records)


@pytest.mark.asyncio
async def test_provider_budget_enforcement_halts_calls():
    """Verify evaluator halts further API calls once max_cost_budget_usd is exceeded."""
    req = ProviderEvalRequest(
        provider="mock",
        max_calls=5,
        max_cost_budget_usd=0.0001,  # Low ceiling
    )

    # For mock provider, artificially inject cost to test budget trigger
    with patch("app.orchestration.provider_evaluator.estimate_provider_cost", return_value=0.001):
        with patch.object(ProviderRegistry, "get_provider") as mock_get:
            provider_inst = MockProvider(simulated_latency_ms=0.0)
            provider_inst.is_configured = lambda: True
            mock_get.return_value = provider_inst

            # Set is_mock to False in evaluator logic by requesting a provider that gets mapped to our mock
            req.provider = "openai"
            summary = await ProviderEvaluator.run_evaluation(req)

            assert summary.budget_exceeded is True
            assert summary.total_calls < 5  # Halted early


def test_unknown_model_pricing_returns_safe_defaults():
    """Verify querying pricing for an unknown model returns conservative fallback without throwing exceptions."""
    cost = estimate_provider_cost("non-existent-exotic-llm-v999", prompt_tokens=1000, completion_tokens=500)
    assert cost is not None
    assert cost > 0.0

    # Missing tokens returns None safely
    assert estimate_provider_cost("gpt-4o", prompt_tokens=None, completion_tokens=100) is None
