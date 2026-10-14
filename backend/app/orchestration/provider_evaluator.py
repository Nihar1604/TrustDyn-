"""Standardized Provider Evaluator executing reproducible LLM benchmark trials.

Evaluates latency, token consumption, cost efficiency, and error rates across
configured providers (Mock, Groq, OpenAI, Ollama, Anthropic) under strict
cost budgets and timeout controls.
"""

import asyncio
import logging
import statistics
import time
import uuid
from typing import List, Optional

from app.agents.providers.registry import ProviderRegistry
from app.orchestration.provider_pricing import estimate_provider_cost
from app.schemas.provider_eval import (
    ProviderEvalCallRecord,
    ProviderEvalRequest,
    ProviderEvalSummary,
)
from app.services.telemetry_event_bus import telemetry_event_bus

logger = logging.getLogger("provider_evaluator")

# Standard evaluation test battery spanning diverse multi-agent task profiles
STANDARD_TEST_BATTERY: List[str] = [
    "Analyze the potential attack surface of an unauthenticated telemetry WebSocket endpoint.",
    "Summarize the trade-offs between dynamic agent selection and static routing in distributed LLM architectures.",
    "Formulate a recovery strategy when an orchestration subtask fails due to a rate limit exception.",
    "Explain how Wilson score intervals provide reliable confidence bounds for small-sample agent benchmarks.",
    "Verify whether a proposed database query contains any SQL injection or schema alteration patterns.",
]

# In-memory history of completed provider evaluation runs
_EVAL_RUNS: List[ProviderEvalSummary] = []


class ProviderEvaluator:
    """Orchestrates controlled provider evaluations with budget guards and standardized telemetry."""

    @classmethod
    async def run_evaluation(cls, request: ProviderEvalRequest) -> ProviderEvalSummary:
        """Execute a controlled evaluation against a configured or mock provider."""
        provider_name = (request.provider or "mock").lower().strip()
        is_mock = provider_name == "mock"

        # Resolve provider instance
        provider_kwargs = {
            "timeout_seconds": request.timeout_seconds,
            "fallback_to_mock": False,
        }
        if request.model_name:
            provider_kwargs["model_name"] = request.model_name
        if request.api_key_override:
            provider_kwargs["api_key"] = request.api_key_override

        try:
            provider = ProviderRegistry.get_provider(
                name=provider_name,
                **provider_kwargs,
            )
        except Exception as resolve_err:
            logger.warning("Failed to resolve provider '%s': %s", provider_name, resolve_err)
            return ProviderEvalSummary(
                provider=provider_name,
                model=request.model_name or "unknown",
                total_calls=0,
                successful_calls=0,
                failed_calls=0,
                success_rate=0.0,
                mean_latency_ms=0.0,
                median_latency_ms=0.0,
                p95_latency_ms=0.0,
                total_prompt_tokens=0,
                total_completion_tokens=0,
                total_tokens=0,
                total_estimated_cost_usd=0.0,
                budget_exceeded=False,
                is_mock=is_mock,
                configured=False,
                raw_records=[],
                notes=f"Provider '{provider_name}' could not be initialized: {resolve_err}",
            )

        target_model = getattr(provider, "model_name", None) or request.model_name or "mock-model"

        # Check configuration readiness
        if not provider.is_configured() and not is_mock:
            return ProviderEvalSummary(
                provider=provider_name,
                model=target_model,
                total_calls=0,
                successful_calls=0,
                failed_calls=0,
                success_rate=0.0,
                mean_latency_ms=0.0,
                median_latency_ms=0.0,
                p95_latency_ms=0.0,
                total_prompt_tokens=0,
                total_completion_tokens=0,
                total_tokens=0,
                total_estimated_cost_usd=0.0,
                budget_exceeded=False,
                is_mock=False,
                configured=False,
                raw_records=[],
                notes=(
                    f"Provider '{provider_name}' is not configured with active credentials. "
                    "Skipped cleanly without network error."
                ),
            )

        prompts = request.prompts or STANDARD_TEST_BATTERY
        total_calls_to_run = min(request.max_calls, len(prompts))
        raw_records: List[ProviderEvalCallRecord] = []
        cumulative_cost = 0.0
        budget_exceeded = False

        eval_id = str(uuid.uuid4())

        for idx in range(total_calls_to_run):
            prompt = prompts[idx]

            # Check per-run budget safeguard
            if cumulative_cost >= request.max_cost_budget_usd and request.max_cost_budget_usd > 0.0:
                budget_exceeded = True
                logger.info(
                    "Provider evaluation '%s' reached cost ceiling ($%.4f >= $%.4f). Halting remaining calls.",
                    eval_id,
                    cumulative_cost,
                    request.max_cost_budget_usd,
                )
                break

            t_start = time.perf_counter()
            call_success = False
            error_msg: Optional[str] = None
            prompt_tok: Optional[int] = None
            compl_tok: Optional[int] = None
            tot_tok: Optional[int] = None
            cost: Optional[float] = None

            try:
                res = await asyncio.wait_for(
                    provider.generate(
                        prompt=prompt,
                        temperature=request.temperature,
                        max_tokens=512,
                    ),
                    timeout=request.timeout_seconds,
                )
                latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                call_success = True

                # Extract token usage and cost estimation
                if is_mock:
                    # Deterministic mock provider incurs zero API billing cost
                    prompt_tok = res.token_usage.prompt_tokens if res.token_usage else len(prompt.split())
                    compl_tok = res.token_usage.completion_tokens if res.token_usage else len(res.content.split())
                    tot_tok = prompt_tok + compl_tok
                    cost = 0.0
                elif res.token_usage:
                    prompt_tok = res.token_usage.prompt_tokens
                    compl_tok = res.token_usage.completion_tokens
                    tot_tok = res.token_usage.total_tokens
                    cost = estimate_provider_cost(
                        model_name=target_model,
                        prompt_tokens=prompt_tok,
                        completion_tokens=compl_tok,
                    )
                    if cost:
                        cumulative_cost += cost

            except asyncio.TimeoutError:
                latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                error_msg = f"Request timed out after {request.timeout_seconds}s"
            except Exception as call_err:
                latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                error_msg = str(call_err)

            rec = ProviderEvalCallRecord(
                provider=provider_name,
                model=target_model,
                prompt_tokens=prompt_tok,
                completion_tokens=compl_tok,
                total_tokens=tot_tok,
                latency_ms=latency_ms,
                time_to_first_token_ms=None,  # Null when streaming is not active
                cost_estimate_usd=cost,
                success=call_success,
                error_message=error_msg,
            )
            raw_records.append(rec)

            # Publish progressive experiment telemetry
            telemetry_event_bus.publish_sync(
                event_type="experiment.progress",
                correlation_id=eval_id,
                payload={
                    "eval_id": eval_id,
                    "provider": provider_name,
                    "call_index": idx + 1,
                    "total_calls": total_calls_to_run,
                    "success": call_success,
                    "latency_ms": latency_ms,
                },
            )

        # Statistical analysis
        latencies = [r.latency_ms for r in raw_records]
        successful_calls = sum(1 for r in raw_records if r.success)
        failed_calls = len(raw_records) - successful_calls
        success_rate = round(successful_calls / len(raw_records), 4) if raw_records else 0.0

        mean_lat = round(statistics.mean(latencies), 2) if latencies else 0.0
        median_lat = round(statistics.median(latencies), 2) if latencies else 0.0
        p95_lat = (
            round(statistics.quantiles(latencies, n=20)[18], 2)
            if len(latencies) >= 20
            else (round(max(latencies), 2) if latencies else 0.0)
        )

        total_p_tok = sum(r.prompt_tokens or 0 for r in raw_records)
        total_c_tok = sum(r.completion_tokens or 0 for r in raw_records)
        total_tok = sum(r.total_tokens or 0 for r in raw_records)

        summary = ProviderEvalSummary(
            eval_id=eval_id,
            provider=provider_name,
            model=target_model,
            total_calls=len(raw_records),
            successful_calls=successful_calls,
            failed_calls=failed_calls,
            success_rate=success_rate,
            mean_latency_ms=mean_lat,
            median_latency_ms=median_lat,
            p95_latency_ms=p95_lat,
            total_prompt_tokens=total_p_tok,
            total_completion_tokens=total_c_tok,
            total_tokens=total_tok,
            total_estimated_cost_usd=round(cumulative_cost, 6),
            budget_exceeded=budget_exceeded,
            is_mock=is_mock,
            configured=True,
            raw_records=raw_records,
            notes=(
                f"Completed evaluation of '{provider_name}' ({target_model}) "
                f"across {len(raw_records)} calls. "
                f"Estimated cost: ${cumulative_cost:.6f} USD."
            ),
        )

        _EVAL_RUNS.append(summary)

        telemetry_event_bus.publish_sync(
            event_type="experiment.completed",
            correlation_id=eval_id,
            payload={
                "eval_id": eval_id,
                "provider": provider_name,
                "model": target_model,
                "success_rate": success_rate,
                "mean_latency_ms": mean_lat,
                "total_estimated_cost_usd": summary.total_estimated_cost_usd,
            },
        )

        return summary

    @classmethod
    def list_evaluation_results(cls) -> List[ProviderEvalSummary]:
        """Retrieve historical provider evaluation summaries."""
        return list(_EVAL_RUNS)

    @classmethod
    def clear_history(cls) -> None:
        """Clear evaluation run history (used in test isolation)."""
        _EVAL_RUNS.clear()
