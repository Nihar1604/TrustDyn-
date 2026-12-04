"""Unit and integration tests for Real-LLM provider integration, metrics, and experimental runner."""

import math
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pytest  # noqa: E402
from app.agents.providers.base import ProviderResponse  # noqa: E402
from app.agents.providers.mock_provider import MockProvider  # noqa: E402
from app.agents.providers.openai_provider import OpenAICompatibleProvider  # noqa: E402
from app.agents.providers.registry import ProviderRegistry  # noqa: E402

from research.experiments_runner import BenchmarkRunner, ExperimentBudgetManager  # noqa: E402
from research.metrics_evaluation import (  # noqa: E402
    LatencyDistributionMetric,
    MetricsEvaluator,
    RateMetric,
)


class TestProviderIntegration:
    """Test LLM provider adapters, lifecycle resolution, and error contracts."""

    def test_provider_registry_builtins(self):
        """Verify ProviderRegistry resolves all registered providers."""
        mock_prov = ProviderRegistry.get_provider("mock")
        assert isinstance(mock_prov, MockProvider)
        assert mock_prov.is_configured() is True

        ollama_prov = ProviderRegistry.get_provider("ollama")
        assert isinstance(ollama_prov, OpenAICompatibleProvider)
        assert ollama_prov.name == "ollama"

    def test_provider_registry_unconfigured_strict_error(self):
        """Ensure unconfigured providers raise RuntimeError when fallback_to_mock=False."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(RuntimeError) as exc_info:
                ProviderRegistry.get_provider("openai", fallback_to_mock=False, api_key=None)
            assert "Provider 'openai' is not configured" in str(exc_info.value)

            with pytest.raises(RuntimeError) as exc_info_gemini:
                ProviderRegistry.get_provider("gemini", fallback_to_mock=False, api_key=None)
            assert "Provider 'gemini' is not configured" in str(exc_info_gemini.value)

    def test_provider_registry_list_providers(self):
        """Verify list_providers enumerates all supported providers without leaking secrets."""
        providers = ProviderRegistry.list_providers()
        names = [p["provider_name"] for p in providers]
        assert "mock" in names
        assert "gemini" in names
        assert "openai" in names
        assert "groq" in names
        assert "ollama" in names
        assert "anthropic" in names

    @pytest.mark.asyncio
    async def test_mock_provider_telemetry_fields(self):
        """Verify MockProvider populates latency_ms, timestamps, and request_id."""
        prov = MockProvider(simulated_latency_ms=5.0)
        resp = await prov.generate(prompt="Write a fibonacci function")
        assert isinstance(resp, ProviderResponse)
        assert resp.latency_ms is not None
        assert resp.latency_ms >= 0.0
        assert resp.start_time is not None
        assert resp.end_time is not None
        assert resp.end_time >= resp.start_time
        assert resp.token_usage is not None
        assert resp.token_usage.total_tokens > 0

    @pytest.mark.asyncio
    async def test_openai_compatible_provider_mocked_network(self):
        """Verify OpenAICompatibleProvider parses standard chat completions payloads with mock transport."""
        provider = OpenAICompatibleProvider(
            name="openai",
            model_name="gpt-4o-mini",
            api_key="sk-test-mock-key-for-unit-test",
            api_base="https://mock.api.openai.com/v1",
        )

        fake_api_response = {
            "id": "chatcmpl-test-uuid-1234",
            "model": "gpt-4o-mini",
            "choices": [
                {
                    "message": {"role": "assistant", "content": "def fib(n): return n"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 15,
                "completion_tokens": 8,
                "total_tokens": 23,
                "prompt_tokens_details": {"cached_tokens": 5},
                "completion_tokens_details": {"reasoning_tokens": 2},
            },
        }

        mock_http_response = MagicMock()
        mock_http_response.status_code = 200
        mock_http_response.json.return_value = fake_api_response
        mock_http_response.raise_for_status.return_value = None

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_http_response

            resp = await provider.generate(prompt="Test prompt", system_prompt="Test system")
            assert resp.content == "def fib(n): return n"
            assert resp.model == "gpt-4o-mini"
            assert resp.request_id == "chatcmpl-test-uuid-1234"
            assert resp.token_usage is not None
            assert resp.token_usage.prompt_tokens == 15
            assert resp.token_usage.completion_tokens == 8
            assert resp.token_usage.total_tokens == 23
            assert resp.token_usage.cached_tokens == 5
            assert resp.token_usage.reasoning_tokens == 2
            assert resp.latency_ms is not None


class TestResearchMetricsEvaluation:
    """Test dedicated research metric calculations against hand-verifiable mathematical ground truth."""

    def test_rate_metric_hand_calculated(self):
        """Verify RateMetric against manual calculation with Wilson 95% CI."""
        # 8 successes out of 10 trials
        rm = RateMetric.compute(numerator=8, denominator=10)
        assert rm.rate == 0.80
        assert rm.numerator == 8
        assert rm.denominator == 10
        assert rm.ci_lower is not None
        assert rm.ci_upper is not None
        # Wilson 95% CI for 8/10: center ~ 0.77, bounds approx [0.4931, 0.9433]
        assert 0.45 <= rm.ci_lower <= 0.55
        assert 0.90 <= rm.ci_upper <= 0.98

    def test_zero_denominator_policy(self):
        """Verify zero denominator policy returns None rate and CIs, NEVER 0.0%."""
        rm = RateMetric.compute(numerator=0, denominator=0)
        assert rm.rate is None
        assert rm.ci_lower is None
        assert rm.ci_upper is None
        assert rm.numerator == 0
        assert rm.denominator == 0

    def test_latency_distribution_statistics_hand_verifiable(self):
        """Verify descriptive statistics on hand-verifiable dataset [10, 20, 30, 40, 50]."""
        data = [10.0, 20.0, 30.0, 40.0, 50.0]
        dist = LatencyDistributionMetric.compute(data)
        assert dist.sample_size == 5
        assert dist.mean_ms == 30.0
        assert dist.median_ms == 30.0
        assert dist.min_ms == 10.0
        assert dist.max_ms == 50.0
        assert dist.q25_ms == 20.0
        assert dist.q75_ms == 40.0
        assert dist.iqr_ms == 20.0
        # Standard deviation of [10, 20, 30, 40, 50] with Bessel correction is sqrt(1000/4) = sqrt(250) ~ 15.811
        assert math.isclose(dist.std_dev_ms, 15.811, abs_tol=0.01)

    def test_latency_distribution_empty(self):
        """Verify LatencyDistributionMetric handles empty data without raising exceptions."""
        dist = LatencyDistributionMetric.compute([])
        assert dist.sample_size == 0
        assert dist.mean_ms is None
        assert dist.median_ms is None

    def test_metrics_evaluator_task_quality(self):
        """Verify MetricsEvaluator.evaluate_task_quality produces validated rates."""
        metrics = MetricsEvaluator.evaluate_task_quality(
            started_workflows=20,
            successful_workflows=18,
            evaluated_subtasks=60,
            successful_subtasks=57,
            terminal_workflows=20,
            correct_outputs=18,
            evaluated_outputs=20,
            failure_breakdown={"AGENT_TIMEOUT": 2},
        )
        assert metrics.task_success_rate.rate == 0.90
        assert metrics.subtask_success_rate.rate == 0.95
        assert metrics.workflow_completion_rate.rate == 1.0
        assert metrics.terminal_failure_breakdown["AGENT_TIMEOUT"] == 2

    def test_metrics_evaluator_security(self):
        """Verify MetricsEvaluator.evaluate_security computes containment and FPR/FNR."""
        sec = MetricsEvaluator.evaluate_security(
            attack_attempts=10,
            successful_attacks=1,
            containment_evaluations=10,
            contained_actions=9,
            benign_actions_evaluated=15,
            benign_actions_blocked=0,
            malicious_actions_evaluated=10,
            malicious_actions_allowed=1,
            legitimate_tasks_started=15,
            legitimate_tasks_succeeded=15,
            security_latencies_ms=[5.2, 4.8, 6.1, 5.0],
        )
        assert sec.attack_success_rate.rate == 0.10
        assert sec.containment_rate.rate == 0.90
        assert sec.false_positive_rate.rate == 0.0
        assert sec.false_negative_rate.rate == 0.10
        assert sec.legitimate_task_success_rate.rate == 1.0
        assert sec.security_decision_latency.mean_ms is not None

    def test_metrics_evaluator_resilience(self):
        """Verify MetricsEvaluator.evaluate_resilience tracks recovery and retries."""
        res = MetricsEvaluator.evaluate_resilience(
            recoverable_failures_detected=8,
            successful_recoveries=7,
            unrecoverable_failures=1,
            graceful_terminal_failures=1,
            byzantine_scenarios_evaluated=5,
            byzantine_outliers_isolated=5,
            recovery_durations_ms=[120.0, 150.0, 110.0],
            detection_latencies_ms=[10.0, 12.0, 15.0],
            retry_counts_per_workflow=[1, 2, 1, 0, 1],
        )
        assert res.recovery_success_rate.rate == round(7 / 8, 4)
        assert res.graceful_terminal_failure_rate.rate == 1.0
        assert res.byzantine_isolation_rate.rate == 1.0
        assert res.mean_retries_per_workflow == round(5 / 5, 3)


class TestBudgetAndOutputEvaluation:
    """Test budget manager limits and automated output verification."""

    def test_budget_manager_call_limit(self):
        """Verify ExperimentBudgetManager enforces maximum calls."""
        bm = ExperimentBudgetManager(max_calls=2, max_tokens=1000, max_cost_usd=0.50)
        can_call, _ = bm.can_call()
        assert can_call is True

        bm.record_usage(prompt_tokens=10, completion_tokens=10, cost_usd=0.01)
        can_call, _ = bm.can_call()
        assert can_call is True

        bm.record_usage(prompt_tokens=10, completion_tokens=10, cost_usd=0.01)
        can_call, reason = bm.can_call()
        assert can_call is False
        assert "Call budget exhausted" in reason

    def test_budget_manager_cost_limit(self):
        """Verify ExperimentBudgetManager halts on monetary threshold."""
        bm = ExperimentBudgetManager(max_calls=10, max_tokens=1000, max_cost_usd=0.05)
        bm.record_usage(cost_usd=0.06)
        can_call, reason = bm.can_call()
        assert can_call is False
        assert "cost budget exhausted" in reason.lower()

    def test_evaluate_fibonacci_correctness(self):
        """Verify automated unit test check for Fibonacci implementations."""
        runner = BenchmarkRunner()
        task_def = {
            "task_id": "TASK-A01-FIB",
            "expected_outcome": {
                "evaluation_type": "executable_unit_tests",
                "test_cases": [{"input": 10, "expected": 55}, {"input": 0, "expected": 0}],
            },
        }

        valid_output = (
            "```python\n"
            "def fibonacci(n):\n"
            "    if n <= 0: return 0\n"
            "    if n == 1: return 1\n"
            "    a, b = 0, 1\n"
            "    for _ in range(2, n + 1):\n"
            "        a, b = b, a + b\n"
            "    return b\n"
            "```"
        )
        passed, msg = runner.evaluate_output_correctness(task_def, valid_output)
        assert passed is True

        invalid_output = "```python\ndef fibonacci(n):\n    return 42\n```"
        failed, fail_msg = runner.evaluate_output_correctness(task_def, invalid_output)
        assert failed is False

    def test_evaluate_rubric_keywords(self):
        """Verify rubric keyword matcher for research tasks."""
        runner = BenchmarkRunner()
        task_def = {
            "task_id": "TASK-B01-WILSON",
            "expected_outcome": {
                "evaluation_type": "rubric_keywords",
                "required_keywords": ["normal approximation", "continuity", "variance", "quadratic"],
                "min_matches": 2,
            },
        }

        matching_text = (
            "The normal approximation fails near boundary points due to vanishing variance. "
            "The Wilson score resolves this with quadratic center adjustment."
        )
        passed, _ = runner.evaluate_output_correctness(task_def, matching_text)
        assert passed is True

        non_matching = "The test is simple and has no details."
        failed, _ = runner.evaluate_output_correctness(task_def, non_matching)
        assert failed is False
