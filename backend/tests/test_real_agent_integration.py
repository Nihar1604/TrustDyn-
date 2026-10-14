"""Comprehensive automated tests for Real-Agent Integration, Provider Abstraction, and Evaluation Scenarios."""

import argparse
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app.agents.providers.anthropic_provider import AnthropicProvider
from app.agents.providers.base import ProviderResponse
from app.agents.providers.mock_provider import MockProvider
from app.agents.providers.openai_provider import OpenAICompatibleProvider
from app.agents.providers.registry import ProviderRegistry
from app.agents.real_agent_adapter import RealAgentAdapter
from app.agents.response import AgentExecutionResponse, TokenUsage
from app.cli.commands.experiment_commands import (
    handle_experiment_export,
    handle_experiment_overhead,
    handle_experiment_scenarios,
)
from app.cli.commands.provider_commands import (
    handle_providers_list,
    handle_providers_status,
    handle_providers_test,
)
from app.core.config import mask_api_key
from app.orchestration.evaluation_scenarios import (
    EvaluationScenarioRunner,
    EvaluationScenarioType,
)
from app.orchestration.overhead_analyzer import OverheadAnalyzer, OverheadBenchmarkResult


def test_token_usage_and_agent_response_normalization():
    """Verify AgentExecutionResponse normalizes data structures across providers."""
    usage = TokenUsage(prompt_tokens=15, completion_tokens=45, total_tokens=60)
    assert usage.to_dict() == {"prompt_tokens": 15, "completion_tokens": 45, "total_tokens": 60}

    resp = AgentExecutionResponse(
        status="success",
        output={"code": "def hello(): pass"},
        execution_time_ms=12.456,
        agent_id="test-ag-01",
        agent_name="CoderTest",
        agent_type="coding",
        provider="mock",
        model_name="mock-model",
        task_id="t-123",
        token_usage=usage,
        error=None,
        metadata={"capabilities": ["coding"]},
    )

    d = resp.to_dict()
    assert d["status"] == "success"
    assert d["agent"] == "CoderTest"
    assert d["agent_id"] == "test-ag-01"
    assert d["task_id"] == "t-123"
    assert d["execution_time_ms"] == 12.46
    assert d["token_usage"]["total_tokens"] == 60
    assert d["result"] == {"code": "def hello(): pass"}
    assert d["error"] is None


def test_mask_api_key_sanitization():
    """Verify API keys are never exposed in plaintext."""
    assert mask_api_key(None) == "[NOT CONFIGURED]"
    assert mask_api_key("") == "[NOT CONFIGURED]"
    assert mask_api_key("   ") == "[NOT CONFIGURED]"
    assert mask_api_key("short") == "sh****"
    assert mask_api_key("sk-proj-1234567890abcdef") == "sk-...cdef"


@pytest.mark.asyncio
async def test_mock_provider_generation_and_health():
    """Verify MockProvider produces deterministic responses and calculates token counts."""
    provider = MockProvider(simulated_latency_ms=5.0)
    assert provider.is_configured() is True

    health = await provider.health_check()
    assert health["status"] == "healthy"
    assert health["provider"] == "mock"

    res = await provider.generate(prompt="Write a python palindrome function")
    assert isinstance(res, ProviderResponse)
    assert "is_palindrome" in res.content
    assert res.token_usage is not None
    assert res.token_usage.total_tokens > 0

    # Test Java generation support
    java_res = await provider.generate(prompt="Write a java code to reverse a number")
    assert "Java Implementation" in java_res.content


@pytest.mark.asyncio
async def test_mock_provider_failure_injection():
    """Verify MockProvider failure injection raises controlled RuntimeError."""
    failing_provider = MockProvider(should_fail=True, failure_error="Simulated upstream 503")
    with pytest.raises(RuntimeError) as exc_info:
        await failing_provider.generate(prompt="test")
    assert "Simulated upstream 503" in str(exc_info.value)


@pytest.mark.asyncio
async def test_openai_compatible_provider_unconfigured():
    """Verify OpenAICompatibleProvider refuses generation if API key is missing."""
    provider = OpenAICompatibleProvider(api_key=None, api_base="https://api.openai.com/v1")
    assert provider.is_configured() is False

    health = await provider.health_check()
    assert health["status"] == "unconfigured"

    with pytest.raises(RuntimeError) as exc_info:
        await provider.generate(prompt="test prompt")
    assert "unconfigured" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_openai_compatible_provider_mocked_http():
    """Verify OpenAI REST provider correctly parses completions using mocked httpx."""
    provider = OpenAICompatibleProvider(api_key="sk-mocked-key", api_base="https://api.openai.com/v1")
    assert provider.is_configured() is True

    mock_resp_payload = {
        "id": "chatcmpl-test",
        "model": "gpt-4o-mini",
        "choices": [
            {
                "message": {"role": "assistant", "content": "def reversed_str(s): return s[::-1]"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 18, "total_tokens": 30},
    }

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = mock_resp_payload
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response

        res = await provider.generate(prompt="reverse string", system_prompt="You are a coder.")
        assert "reversed_str" in res.content
        assert res.token_usage.total_tokens == 30
        assert res.model == "gpt-4o-mini"
        mock_post.assert_called_once()


@pytest.mark.asyncio
async def test_anthropic_provider_mocked_http():
    """Verify Anthropic Messages API provider correctly parses response using mocked httpx."""
    provider = AnthropicProvider(api_key="sk-ant-test", model_name="claude-3-5-sonnet-20241022")
    assert provider.is_configured() is True

    mock_payload = {
        "id": "msg_test",
        "model": "claude-3-5-sonnet-20241022",
        "content": [{"type": "text", "text": "Anthropic synthesized response."}],
        "usage": {"input_tokens": 15, "output_tokens": 25},
        "stop_reason": "end_turn",
    }

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = mock_payload
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response

        res = await provider.generate(prompt="Research federated consensus")
        assert "Anthropic synthesized" in res.content
        assert res.token_usage.total_tokens == 40
        mock_post.assert_called_once()


def test_provider_registry_resolution_and_fallback():
    """Verify ProviderRegistry resolves mock and falls back gracefully when unconfigured."""
    ProviderRegistry.clear_cache()

    # Explicit mock resolution
    mock_p = ProviderRegistry.get_provider("mock")
    assert isinstance(mock_p, MockProvider)

    # Resolution of unconfigured cloud provider should fall back to MockProvider
    fallback_p = ProviderRegistry.get_provider("openai", fallback_to_mock=True, api_key=None)
    assert isinstance(fallback_p, MockProvider)

    # Listing providers returns all metadata without crashing
    all_provs = ProviderRegistry.list_providers()
    assert len(all_provs) >= 4
    names = [p["provider_name"] for p in all_provs]
    assert "mock" in names
    assert "openai" in names


@pytest.mark.asyncio
async def test_real_agent_adapter_execution():
    """Verify RealAgentAdapter coordinates provider execution into standardized dict."""
    provider = MockProvider(simulated_latency_ms=10.0)
    adapter = RealAgentAdapter(
        agent_id="test-adapt-01",
        name="AdapterTester",
        agent_type="coding",
        provider_instance=provider,
    )

    task = {"id": "t-001", "specification": "Write a python fibonacci generator"}
    res = await adapter.execute(task=task)

    assert res["status"] == "success"
    assert res["agent"] == "AdapterTester"
    assert res["agent_type"] == "coding"
    assert "fibonacci" in res["result"]["code"]
    assert res["execution_time_ms"] >= 8.0


@pytest.mark.asyncio
async def test_real_agent_adapter_timeout_handling():
    """Verify RealAgentAdapter enforces timeout and returns failed response without crashing."""
    slow_provider = MockProvider(simulated_latency_ms=200.0)
    adapter = RealAgentAdapter(
        agent_id="test-timeout-01",
        name="TimeoutTester",
        agent_type="research",
        provider_instance=slow_provider,
        timeout_seconds=0.05,  # 50ms timeout
    )

    task = {"id": "t-timeout", "specification": "Long research query"}
    res = await adapter.execute(task=task)

    assert res["status"] == "failed"
    assert "timed out" in res["error"].lower()
    assert res["metadata"]["timeout"] is True


@pytest.mark.asyncio
async def test_real_agent_adapter_failure_handling():
    """Verify RealAgentAdapter converts unexpected errors into standardized failed response."""
    failing_provider = MockProvider(should_fail=True, failure_error="Simulated network failure")
    adapter = RealAgentAdapter(
        agent_id="test-fail-01",
        name="FailTester",
        agent_type="data",
        provider_instance=failing_provider,
    )

    task = {"id": "t-fail", "specification": "Process data"}
    res = await adapter.execute(task=task)

    assert res["status"] == "failed"
    assert "Simulated network failure" in res["error"]


@pytest.mark.asyncio
async def test_all_10_evaluation_scenarios():
    """Verify all 10 realistic evaluation scenarios execute deterministically and pass."""
    runner = EvaluationScenarioRunner()
    report = await runner.run_all_scenarios()

    assert report["total_scenarios"] == 10
    assert report["verified_scenarios"] == 10
    assert report["pass_rate"] == 1.0
    assert report["all_passed"] is True

    # Assert specific scenarios
    scenarios_by_id = {s["scenario"]: s for s in report["scenarios"]}
    assert scenarios_by_id[EvaluationScenarioType.SUCCESSFUL_EXECUTION.value]["verified"] is True
    assert scenarios_by_id[EvaluationScenarioType.SECURITY_VIOLATION.value]["verified"] is True
    assert scenarios_by_id[EvaluationScenarioType.CONFLICTING_RESPONSES.value]["verified"] is True
    assert scenarios_by_id[EvaluationScenarioType.AGENT_REPLACEMENT.value]["verified"] is True


@pytest.mark.asyncio
async def test_overhead_analyzer_benchmark():
    """Verify OverheadAnalyzer calculates positive computational overhead."""
    analyzer = OverheadAnalyzer()
    res: OverheadBenchmarkResult = await analyzer.benchmark(num_trials=3, simulated_agent_latency_ms=10.0)

    assert res.trials_count == 3
    assert res.baseline_direct_latency_ms > 0
    assert res.proposed_total_latency_ms >= res.baseline_direct_latency_ms
    assert res.orchestration_overhead_ms >= 0
    assert res.decision_checks_count == 3
    assert res.security_checks_count == 6
    assert "continuous Dirichlet trust" in res.trade_off_analysis


def test_cli_provider_commands(capsys):
    """Verify CLI provider subcommands work in text and JSON modes."""
    # 1. providers list
    args_list = argparse.Namespace(json=True)
    code = handle_providers_list(args_list)
    assert code == 0
    captured = capsys.readouterr()
    assert "mock" in captured.out

    # 2. providers status
    args_status = argparse.Namespace(provider="mock", json=True)
    code = handle_providers_status(args_status)
    assert code == 0
    captured = capsys.readouterr()
    assert '"active_provider": "mock"' in captured.out

    # 3. providers test
    args_test = argparse.Namespace(provider="mock", model="gpt-4o-mini", prompt="Reverse string", json=True)
    code = handle_providers_test(args_test)
    assert code == 0
    captured = capsys.readouterr()
    assert '"status": "success"' in captured.out


def test_cli_experiment_overhead_and_scenarios(capsys):
    """Verify CLI experiment overhead and scenario subcommands."""
    # 1. experiment overhead
    args_overhead = argparse.Namespace(trials=2, simulated_latency=5.0, json=True)
    code = handle_experiment_overhead(args_overhead)
    assert code == 0
    captured = capsys.readouterr()
    assert "orchestration_overhead_ms" in captured.out

    # 2. experiment scenarios
    args_scenarios = argparse.Namespace(json=True)
    code = handle_experiment_scenarios(args_scenarios)
    assert code == 0
    captured = capsys.readouterr()
    assert '"all_passed": true' in captured.out

    # 3. experiment export when empty
    args_export = argparse.Namespace(
        experiment_id="nonexistent-id", format="json", output=None, json=True, allow_empty=True
    )
    code = handle_experiment_export(args_export)
    assert code == 0
    captured = capsys.readouterr()
    assert "No experiment data available." in captured.out


def test_cli_execute_real_agent(capsys):
    """Verify CLI execute real-agent command runs through full 10-stage pipeline."""
    from app.cli.commands.execution_commands import handle_execute_real_agent

    args = argparse.Namespace(
        prompt="Write a python function to check palindrome",
        provider="mock",
        model="mock-model",
        agent_type="coding",
        priority="MEDIUM",
        json=True,
    )
    code = handle_execute_real_agent(args)
    assert code == 0
    captured = capsys.readouterr()
    assert '"status": "COMPLETED"' in captured.out
    assert '"provider": "mock"' in captured.out
