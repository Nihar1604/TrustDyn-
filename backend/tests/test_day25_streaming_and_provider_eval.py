"""Comprehensive test suite for Day 25: Real-LLM Provider Evaluation, Cost Tracking,
and Live Server-Sent Events (SSE) Telemetry Streaming.
"""

import asyncio
import json
from unittest.mock import patch

import pytest
from app.agents.providers.registry import ProviderRegistry
from app.orchestration.provider_evaluator import ProviderEvaluator
from app.orchestration.provider_pricing import estimate_provider_cost
from app.schemas.provider_eval import ProviderEvalRequest, ProviderEvalSummary
from app.schemas.telemetry_stream import TelemetryStreamEvent
from app.services.telemetry_event_bus import TelemetryEventBus
from fastapi.testclient import TestClient

# ==============================================================================
# 1. TelemetryStreamEvent Schema & Serialization Tests
# ==============================================================================


def test_telemetry_stream_event_schema_defaults():
    """Verify TelemetryStreamEvent creates valid UUIDs, UTC timestamps, and fields."""
    event = TelemetryStreamEvent(
        event_type="workflow.started",
        workflow_id="wf-test-1",
        task_id="step-01",
        payload={"batch": 1, "status": "RUNNING"},
    )
    assert event.schema_version == "1.0"
    assert event.event_id is not None
    assert event.event_type == "workflow.started"
    assert event.workflow_id == "wf-test-1"
    assert event.payload["batch"] == 1


def test_telemetry_stream_event_sse_formatting():
    """Verify W3C Server-Sent Events protocol formatting (id, event, data, double newline)."""
    event = TelemetryStreamEvent(
        event_type="agent.selected",
        agent_id="ag-researcher",
        payload={"reason": "High trust score"},
    )
    sse_text = event.to_sse_message()
    assert sse_text.startswith(f"id: {event.event_id}\n")
    assert f"event: {event.event_type}\n" in sse_text
    assert "data: " in sse_text
    assert sse_text.endswith("\n\n")

    # Verify data line parses as valid JSON
    data_line = [line for line in sse_text.split("\n") if line.startswith("data: ")][0]
    json_str = data_line[6:]
    parsed = json.loads(json_str)
    assert parsed["event_id"] == event.event_id
    assert parsed["event_type"] == "agent.selected"
    assert parsed["payload"]["reason"] == "High trust score"


# ==============================================================================
# 2. TelemetryEventBus In-Memory Pub/Sub Tests
# ==============================================================================


@pytest.mark.asyncio
async def test_event_bus_publish_and_subscriber_receive():
    """Verify event bus distributes published events to active subscriber queues."""
    bus = TelemetryEventBus(max_history=10, max_queue_size=10)
    queue = await bus.register_subscriber(replay_history=False)
    assert bus.subscriber_count == 1

    ev = TelemetryStreamEvent(event_type="test.event", payload={"key": "val"})
    bus.publish(ev)

    received = await asyncio.wait_for(queue.get(), timeout=1.0)
    assert received.event_id == ev.event_id
    assert received.payload["key"] == "val"

    await bus.unregister_subscriber(queue)
    assert bus.subscriber_count == 0


@pytest.mark.asyncio
async def test_event_bus_ring_buffer_and_history_replay():
    """Verify ring buffer stores recent events and replays them upon subscriber reconnect."""
    bus = TelemetryEventBus(max_history=5, max_queue_size=10)
    events = [bus.publish_sync(event_type=f"event.{i}", payload={"index": i}) for i in range(5)]
    assert len(bus.get_history()) == 5

    # New subscriber connects specifying last_event_id=events[2].event_id
    last_id = events[2].event_id
    queue = await bus.register_subscriber(last_event_id=last_id, replay_history=True)

    # Should replay events[3] and events[4]
    replayed_1 = await asyncio.wait_for(queue.get(), timeout=1.0)
    replayed_2 = await asyncio.wait_for(queue.get(), timeout=1.0)
    assert replayed_1.event_type == "event.3"
    assert replayed_2.event_type == "event.4"
    assert queue.empty()

    await bus.unregister_subscriber(queue)


@pytest.mark.asyncio
async def test_event_bus_backpressure_drop_oldest():
    """Verify queue backpressure drops the oldest item without raising QueueFull or blocking."""
    bus = TelemetryEventBus(max_history=10, max_queue_size=2)
    queue = await bus.register_subscriber(replay_history=False)

    bus.publish_sync(event_type="e1", payload={"id": 1})
    bus.publish_sync(event_type="e2", payload={"id": 2})
    # Queue is now full (size=2). Third event should trigger drop of e1
    bus.publish_sync(event_type="e3", payload={"id": 3})

    item_a = await queue.get()
    item_b = await queue.get()
    assert item_a.event_type == "e2"
    assert item_b.event_type == "e3"

    await bus.unregister_subscriber(queue)


# ==============================================================================
# 3. Provider Cost Modeling & Pricing Tests
# ==============================================================================


def test_estimate_provider_cost_mock_zero():
    """Verify mock provider incur zero cost."""
    cost = estimate_provider_cost("mock-model", prompt_tokens=500, completion_tokens=500)
    assert cost == 0.0


def test_estimate_provider_cost_openai():
    """Verify gpt-4o-mini price calculation ($0.15/1M in, $0.60/1M out)."""
    # 10,000 in ($0.0015) + 5,000 out ($0.003) = $0.0045
    cost = estimate_provider_cost("gpt-4o-mini", prompt_tokens=10_000, completion_tokens=5_000)
    assert cost == pytest.approx(0.0045, abs=1e-5)


def test_estimate_provider_cost_groq():
    """Verify Groq llama-3.1-8b-instant price calculation ($0.05/1M in, $0.08/1M out)."""
    # 20,000 in ($0.001) + 10,000 out ($0.0008) = $0.0018
    cost = estimate_provider_cost("llama-3.1-8b-instant", prompt_tokens=20_000, completion_tokens=10_000)
    assert cost == pytest.approx(0.0018, abs=1e-5)


def test_estimate_provider_cost_ollama_local():
    """Verify local Ollama daemon incurs zero API billing cost."""
    cost = estimate_provider_cost("llama3.2", prompt_tokens=10_000, completion_tokens=5_000)
    assert cost == 0.0


def test_estimate_provider_cost_missing_tokens():
    """Verify missing token count returns None without error."""
    assert estimate_provider_cost("gpt-4o-mini", prompt_tokens=None, completion_tokens=100) is None
    assert estimate_provider_cost("gpt-4o-mini", prompt_tokens=100, completion_tokens=None) is None


# ==============================================================================
# 4. Standardized Provider Evaluator Tests
# ==============================================================================


@pytest.mark.asyncio
async def test_provider_evaluator_mock_execution():
    """Verify deterministic mock provider evaluation completes with valid summary statistics."""
    req = ProviderEvalRequest(
        provider="mock",
        max_calls=3,
        max_cost_budget_usd=1.0,
    )
    summary: ProviderEvalSummary = await ProviderEvaluator.run_evaluation(req)

    assert summary.provider == "mock"
    assert summary.total_calls == 3
    assert summary.successful_calls == 3
    assert summary.failed_calls == 0
    assert summary.success_rate == 1.0
    assert summary.is_mock is True
    assert summary.configured is True
    assert summary.budget_exceeded is False
    assert summary.total_estimated_cost_usd == 0.0
    assert len(summary.raw_records) == 3
    assert summary.mean_latency_ms > 0.0


@pytest.mark.asyncio
async def test_provider_evaluator_unconfigured_skips_cleanly():
    """Verify unconfigured provider returns clear status without making external network calls."""
    # Ensure openai has no API key in this test
    with patch.dict("os.environ", {"LLM_API_KEY": ""}):
        ProviderRegistry.clear_cache()
        req = ProviderEvalRequest(
            provider="openai",
            max_calls=2,
            api_key_override="",
        )
        summary = await ProviderEvaluator.run_evaluation(req)
        assert summary.provider == "openai"
        assert summary.configured is False
        assert summary.successful_calls == 0
        assert "not configured" in summary.notes.lower()


@pytest.mark.asyncio
async def test_provider_evaluator_cost_budget_ceiling():
    """Verify evaluation halts when cumulative cost budget is reached."""
    from app.agents.providers.base import BaseLLMProvider, ProviderResponse
    from app.agents.response import TokenUsage

    class SimulatedPaidProvider(BaseLLMProvider):
        def __init__(self):
            super().__init__(name="simulated_paid", model_name="gpt-4o-mini")

        async def generate(self, prompt, **kwargs):
            return ProviderResponse(
                content="Response text",
                token_usage=TokenUsage(prompt_tokens=10_000, completion_tokens=5_000, total_tokens=15_000),
            )

        async def health_check(self):
            return {"status": "ok"}

        def is_configured(self):
            return True

    ProviderRegistry.register_provider_instance("simulated_paid", SimulatedPaidProvider())

    req = ProviderEvalRequest(
        provider="simulated_paid",
        max_calls=5,
        max_cost_budget_usd=0.002,  # 1 call costs $0.0045, exceeding $0.002 on second iteration
    )

    summary = await ProviderEvaluator.run_evaluation(req)
    assert summary.budget_exceeded is True
    assert summary.total_calls == 1


# ==============================================================================
# 5. REST & SSE Endpoints Integration Tests (TestClient)
# ==============================================================================


def test_telemetry_stream_status_endpoint(client: TestClient):
    """Verify GET /api/v1/telemetry/stream/status reports event bus metrics."""
    res = client.get("/api/v1/telemetry/stream/status")
    assert res.status_code == 200
    data = res.json()
    assert "active_subscribers" in data
    assert "history_buffer_depth" in data
    assert "max_history" in data


def test_telemetry_stream_publish_endpoint(client: TestClient):
    """Verify POST /api/v1/telemetry/stream/publish broadcasts test event."""
    payload = {
        "event_type": "workflow.test",
        "workflow_id": "wf-custom-123",
        "payload": {"test_key": "test_val"},
    }
    res = client.post("/api/v1/telemetry/stream/publish", json=payload)
    assert res.status_code == 202
    data = res.json()
    assert data["status"] == "published"
    assert data["event_type"] == "workflow.test"


def test_provider_eval_api_endpoints(client: TestClient):
    """Verify POST /api/v1/experiments/eval/provider and GET /results."""
    req_payload = {
        "provider": "mock",
        "max_calls": 2,
        "max_cost_budget_usd": 0.50,
    }
    eval_res = client.post("/api/v1/experiments/eval/provider", json=req_payload)
    assert eval_res.status_code == 200
    eval_data = eval_res.json()
    assert eval_data["provider"] == "mock"
    assert eval_data["total_calls"] == 2
    assert eval_data["success_rate"] == 1.0

    # Retrieve history
    history_res = client.get("/api/v1/experiments/eval/provider/results")
    assert history_res.status_code == 200
    history_list = history_res.json()
    assert isinstance(history_list, list)
    assert len(history_list) >= 1


def test_list_available_providers_masks_credentials(client: TestClient):
    """Verify GET /api/v1/experiments/eval/providers masks credentials."""
    res = client.get("/api/v1/experiments/eval/providers")
    assert res.status_code == 200
    providers = res.json()
    assert isinstance(providers, list)
    names = [p["provider_name"] for p in providers]
    assert "mock" in names
    assert "openai" in names
    assert "groq" in names
    for p in providers:
        # Verify no raw secret key is ever exposed
        assert "sk-proj" not in p.get("masked_key", "")
        assert "gsk_" not in p.get("masked_key", "")
