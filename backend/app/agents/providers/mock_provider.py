"""Deterministic test double provider for offline execution and automated tests."""

import asyncio
import time
from typing import Any, Callable, Dict, Optional

from app.agents.providers.base import BaseLLMProvider, ProviderResponse
from app.agents.response import TokenUsage


class MockProvider(BaseLLMProvider):
    """Deterministic mock provider requiring zero external network calls or credentials.

    Emulates realistic response latency, token consumption, and response structure.
    """

    def __init__(
        self,
        name: str = "mock",
        model_name: str = "mock-deterministic-v1",
        simulated_latency_ms: float = 10.0,
        should_fail: bool = False,
        failure_error: str = "Simulated provider failure",
        custom_responder: Optional[Callable[[str, Optional[str]], str]] = None,
        **kwargs: Any,
    ):
        super().__init__(
            name=name,
            model_name=model_name,
            api_key=None,
            api_base=None,
            timeout_seconds=kwargs.get("timeout_seconds", 30.0),
            max_retries=kwargs.get("max_retries", 2),
        )
        self.simulated_latency_ms = simulated_latency_ms
        self.should_fail = should_fail
        self.failure_error = failure_error
        self.custom_responder = custom_responder

    def is_configured(self) -> bool:
        return True

    async def health_check(self) -> Dict[str, Any]:
        return {
            "status": "healthy",
            "provider": self.name,
            "model": self.model_name,
            "mode": "deterministic_mock",
            "latency_ms": self.simulated_latency_ms,
        }

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        """Produce deterministic response with simulated token counts and latency."""
        t_start = time.time()
        t_perf_start = time.perf_counter()

        if self.simulated_latency_ms > 0:
            await asyncio.sleep(self.simulated_latency_ms / 1000.0)

        if self.should_fail:
            raise RuntimeError(self.failure_error)

        if self.custom_responder:
            content = self.custom_responder(prompt, system_prompt)
        else:
            content = self._synthesize_response(prompt, system_prompt)

        p_tokens = max(1, len(prompt) // 4)
        c_tokens = max(1, len(content) // 4)
        usage = TokenUsage(
            prompt_tokens=p_tokens,
            completion_tokens=c_tokens,
            total_tokens=p_tokens + c_tokens,
        )

        t_end = time.time()
        latency_ms = round((time.perf_counter() - t_perf_start) * 1000.0, 2)

        return ProviderResponse(
            content=content,
            token_usage=usage,
            raw_response={"mock": True, "prompt_chars": len(prompt)},
            model=self.model_name,
            finish_reason="stop",
            latency_ms=latency_ms,
            request_id=f"mock-req-{int(t_start*1000)}",
            start_time=t_start,
            end_time=t_end,
        )

    def _synthesize_response(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Synthesize plausible contextual response based on prompt keywords."""
        p_lower = prompt.lower()
        sys_lower = (system_prompt or "").lower()

        # Handle programming language requests accurately
        if "java" in p_lower:
            return (
                "// Java Implementation satisfying specification\n"
                "public class TaskSolution {\n"
                "    public static void main(String[] args) {\n"
                f'        System.out.println("Executing specification: {prompt.strip()}");\n'
                "    }\n"
                "}"
            )
        elif "palindrome" in p_lower:
            return (
                "def is_palindrome(text: str) -> bool:\n"
                "    cleaned = ''.join(ch.lower() for ch in text if ch.isalnum())\n"
                "    return cleaned == cleaned[::-1]\n"
            )
        elif "fibonacci" in p_lower:
            return (
                "def fibonacci(n: int) -> list[int]:\n"
                "    if n <= 0: return []\n"
                "    seq = [0, 1]\n"
                "    while len(seq) < n:\n"
                "        seq.append(seq[-1] + seq[-2])\n"
                "    return seq[:n]\n"
            )
        elif "verify" in p_lower or "verification" in sys_lower:
            return "VERIFICATION REPORT: All assertions passed with 100% boundary compliance. Output valid."
        elif "security" in p_lower or "threat" in p_lower or "security" in sys_lower:
            return "SECURITY ASSESSMENT: No injection, leakage, or privilege boundaries violated. Audit clean."
        elif "data" in p_lower or "dataset" in p_lower:
            return "DATA ANALYSIS SUMMARY: Processed 100% of rows. Mean latency: 45ms. Zero null anomalies found."
        else:
            return f"Synthesized research response for task: {prompt.strip()}."
