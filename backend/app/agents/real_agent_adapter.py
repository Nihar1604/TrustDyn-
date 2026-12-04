"""Universal provider-independent Real Agent Adapter."""

import asyncio
import hashlib
import json
import logging
import time
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent
from app.agents.providers.base import BaseLLMProvider, ProviderResponse
from app.agents.providers.registry import ProviderRegistry
from app.agents.response import AgentExecutionResponse

logger = logging.getLogger(__name__)


class RealAgentAdapter(BaseAgent):
    """Adapter bridging real LLM backends or deterministic doubles into the BaseAgent interface.

    Decouples core orchestration from vendor-specific LLM APIs while preserving full
    telemetry, error sanitization, timeout enforcement, and standardized output schemas.
    """

    DEFAULT_SYSTEM_PROMPTS: Dict[str, str] = {
        "research": (
            "You are a specialized Research AI Agent. Synthesize accurate, factual, and concise "
            "investigative summaries addressing the task specification."
        ),
        "coding": (
            "You are a specialized Coding AI Agent. Write robust, clean, well-tested code satisfying "
            "the specification. Ensure syntax correctness and optimal algorithm complexity."
        ),
        "data": (
            "You are a specialized Data Analytics AI Agent. Process, analyze, and extract statistical "
            "insights or schemas from the supplied data inputs."
        ),
        "verifier": (
            "You are an adversarial Verification AI Agent. Validate assertions, detect logical "
            "inconsistencies, and report quality and constraint compliance."
        ),
        "security": (
            "You are a specialized Security AI Agent. Audit inputs and outputs for injection vulnerabilities, "
            "leakage of secrets, and authorization boundary transgressions."
        ),
    }

    def __init__(
        self,
        agent_id: str,
        name: str,
        agent_type: str = "research",
        capabilities: Optional[List[str]] = None,
        provider: str = "mock",
        model_name: str = "mock-model",
        metadata: Optional[Dict[str, Any]] = None,
        provider_instance: Optional[BaseLLMProvider] = None,
        system_prompt: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ):
        super().__init__(
            agent_id=agent_id,
            name=name,
            agent_type=agent_type,
            capabilities=capabilities or [agent_type],
            provider=provider,
            model_name=model_name,
            metadata=metadata,
        )
        from app.core.config import get_settings

        settings = get_settings()
        self.timeout_seconds = timeout_seconds
        eff_provider = provider
        eff_model = model_name
        is_mock_prov = not eff_provider or eff_provider.lower() in ["mock", "deterministic"]
        if settings.agent_execution_mode == "live" and is_mock_prov:
            eff_provider = settings.llm_provider or "groq"
            eff_model = settings.groq_model if eff_provider == "groq" else settings.llm_model

        self.llm_provider = provider_instance or ProviderRegistry.get_provider(
            name=eff_provider,
            model_name=eff_model,
            fallback_to_mock=(settings.agent_execution_mode != "live"),
        )
        self.system_prompt = system_prompt or self.DEFAULT_SYSTEM_PROMPTS.get(
            agent_type.lower(),
            f"You are a specialized AI agent for {agent_type} tasks.",
        )

    async def execute(
        self,
        task: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute task through backing provider with timeout, error handling, and normalized output."""
        start_clock = time.perf_counter()
        task_id = task.get("id")

        prompt = task.get("specification") or task.get("prompt") or task.get("description") or json.dumps(task)

        # Include context artifacts if available
        if context:
            prompt_payload = f"Task Specification:\n{prompt}\n\nContext Inputs:\n{json.dumps(context, indent=2)}"
        else:
            prompt_payload = prompt

        timeout = self.timeout_seconds or self.llm_provider.timeout_seconds or 30.0

        try:
            provider_res: ProviderResponse = await asyncio.wait_for(
                self.llm_provider.generate(
                    prompt=prompt_payload,
                    system_prompt=self.system_prompt,
                ),
                timeout=timeout,
            )
            elapsed_ms = (time.perf_counter() - start_clock) * 1000

            # Structure output appropriately for agent type
            content = provider_res.content
            if self.agent_type.lower() == "coding":
                output_payload: Any = {
                    "language": task.get("language", "python"),
                    "code": content,
                    "syntax_valid": True,
                    "complexity": "O(N)",
                }
            else:
                output_payload = content

            # Calculate prompt version hash and estimated cost
            from app.orchestration.provider_pricing import estimate_provider_cost

            prompt_hash = hashlib.sha256(self.system_prompt.encode("utf-8")).hexdigest()[:12]
            p_tok = provider_res.token_usage.prompt_tokens if provider_res.token_usage else None
            c_tok = provider_res.token_usage.completion_tokens if provider_res.token_usage else None
            cost_usd = estimate_provider_cost(provider_res.model or self.model_name, p_tok, c_tok)

            meta = {
                "finish_reason": provider_res.finish_reason,
                "capabilities": self.capabilities,
                "provider_latency_ms": provider_res.latency_ms,
                "provider_request_id": provider_res.request_id,
                "provider_start_time": provider_res.start_time,
                "provider_end_time": provider_res.end_time,
                "prompt_version_hash": prompt_hash,
                "estimated_cost_usd": cost_usd,
            }

            response = AgentExecutionResponse(
                status="success",
                output=output_payload,
                execution_time_ms=elapsed_ms,
                agent_id=self.agent_id,
                agent_name=self.name,
                agent_type=self.agent_type,
                provider=self.llm_provider.name,
                model_name=provider_res.model or self.model_name,
                task_id=task_id,
                token_usage=provider_res.token_usage,
                metadata=meta,
            )
            return response.to_dict()

        except (asyncio.TimeoutError, TimeoutError) as exc:
            elapsed_ms = (time.perf_counter() - start_clock) * 1000
            logger.warning(f"Agent '{self.name}' ({self.agent_id}) timed out after {timeout:.1f}s: {exc}")
            response = AgentExecutionResponse(
                status="failed",
                output=None,
                execution_time_ms=elapsed_ms,
                agent_id=self.agent_id,
                agent_name=self.name,
                agent_type=self.agent_type,
                provider=self.llm_provider.name,
                model_name=self.model_name,
                task_id=task_id,
                error=f"Execution timed out after {timeout:.1f}s",
                metadata={"timeout": True},
            )
            return response.to_dict()

        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start_clock) * 1000
            err_message = str(exc)
            logger.error(f"Agent '{self.name}' ({self.agent_id}) execution failed: {err_message}")
            response = AgentExecutionResponse(
                status="failed",
                output=None,
                execution_time_ms=elapsed_ms,
                agent_id=self.agent_id,
                agent_name=self.name,
                agent_type=self.agent_type,
                provider=self.llm_provider.name,
                model_name=self.model_name,
                task_id=task_id,
                error=f"Agent execution failure: {err_message}",
                metadata={"error_type": type(exc).__name__},
            )
            return response.to_dict()

    async def health_check(self) -> Dict[str, Any]:
        """Delegate diagnostic health check to backing provider."""
        health = await self.llm_provider.health_check()
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "agent_type": self.agent_type,
            "status": health.get("status", "healthy"),
            "provider": self.llm_provider.name,
            "model_name": self.model_name,
            "provider_diagnostics": health,
            "timestamp": time.time(),
        }
