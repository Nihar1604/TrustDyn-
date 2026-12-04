"""OpenAI-compatible REST provider supporting OpenAI, Groq, Ollama, DeepSeek, and vLLM."""

import logging
import time
from typing import Any, Dict, Optional

import httpx
from app.agents.providers.base import BaseLLMProvider, ProviderResponse
from app.agents.response import TokenUsage

logger = logging.getLogger(__name__)


class OpenAICompatibleProvider(BaseLLMProvider):
    """Universal provider for any endpoint implementing the OpenAI Chat Completions API standard."""

    def __init__(
        self,
        name: str = "openai",
        model_name: str = "gpt-4o-mini",
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
    ):
        base_url = (api_base or "https://api.openai.com/v1").rstrip("/")
        super().__init__(
            name=name,
            model_name=model_name,
            api_key=api_key,
            api_base=base_url,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )

    def is_configured(self) -> bool:
        """Check configuration; local Ollama/vLLM endpoints do not require an API key."""
        if self.api_base and ("localhost" in self.api_base or "127.0.0.1" in self.api_base):
            return True
        return bool(self.api_key and self.api_key.strip())

    async def health_check(self) -> Dict[str, Any]:
        """Perform diagnostic ping to provider without exposing sensitive tokens."""
        if not self.is_configured():
            return {
                "status": "unconfigured",
                "provider": self.name,
                "model": self.model_name,
                "error": "Missing API authentication credentials",
            }

        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        models_endpoint = f"{self.api_base}/models"
        try:
            async with httpx.AsyncClient(timeout=min(self.timeout_seconds, 10.0)) as client:
                res = await client.get(models_endpoint, headers=headers)
                if res.status_code == 200:
                    return {
                        "status": "healthy",
                        "provider": self.name,
                        "model": self.model_name,
                        "endpoint": self.api_base,
                    }
                return {
                    "status": "degraded",
                    "provider": self.name,
                    "model": self.model_name,
                    "status_code": res.status_code,
                    "endpoint": self.api_base,
                }
        except httpx.TimeoutException:
            return {
                "status": "timeout",
                "provider": self.name,
                "error": f"Endpoint health check timed out after {self.timeout_seconds}s",
            }
        except Exception as exc:
            return {
                "status": "unreachable",
                "provider": self.name,
                "error": f"Network or endpoint error: {type(exc).__name__}",
            }

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        """Dispatch chat completion request via async HTTP."""
        if not self.is_configured():
            raise RuntimeError(
                f"Provider '{self.name}' is unconfigured. Set the appropriate API key environment variable."
            )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens

        headers: Dict[str, str] = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        endpoint = f"{self.api_base}/chat/completions"

        t_start_utc = time.time()
        t_perf_start = time.perf_counter()

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                res = await client.post(endpoint, json=payload, headers=headers)
                res.raise_for_status()
                data = res.json()

            t_perf_end = time.perf_counter()
            t_end_utc = time.time()
            latency_ms = round((t_perf_end - t_perf_start) * 1000.0, 2)

            choice = data["choices"][0]
            content = choice["message"]["content"]
            usage_data = data.get("usage") or {}
            prompt_details = usage_data.get("prompt_tokens_details") or {}
            completion_details = usage_data.get("completion_tokens_details") or {}

            usage = TokenUsage(
                prompt_tokens=usage_data.get("prompt_tokens", 0),
                completion_tokens=usage_data.get("completion_tokens", 0),
                total_tokens=usage_data.get("total_tokens", 0),
                cached_tokens=prompt_details.get("cached_tokens", 0),
                reasoning_tokens=completion_details.get("reasoning_tokens", 0),
            )

            req_id = data.get("id")
            raw_meta = {"id": req_id, "model": data.get("model")}
            if "system_fingerprint" in data:
                raw_meta["system_fingerprint"] = data.get("system_fingerprint")

            return ProviderResponse(
                content=content,
                token_usage=usage,
                raw_response=raw_meta,
                model=data.get("model", self.model_name),
                finish_reason=choice.get("finish_reason"),
                latency_ms=latency_ms,
                request_id=req_id,
                start_time=t_start_utc,
                end_time=t_end_utc,
            )

        except httpx.TimeoutException as exc:
            logger.error(f"Provider '{self.name}' timed out after {self.timeout_seconds}s")
            raise TimeoutError(f"Provider '{self.name}' timed out after {self.timeout_seconds}s") from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            safe_msg = f"Provider HTTP {status}"
            try:
                err_json = exc.response.json()
                if "error" in err_json:
                    err_field = err_json["error"]
                    safe_msg += f": {err_field.get('message', '')}" if isinstance(err_field, dict) else f": {err_field}"
            except Exception:
                pass
            logger.error(f"Provider '{self.name}' API error: {safe_msg}")
            raise RuntimeError(safe_msg) from exc
        except Exception as exc:
            logger.error(f"Provider '{self.name}' unexpected transport error: {type(exc).__name__}")
            raise RuntimeError(f"Provider transport error: {type(exc).__name__}") from exc
