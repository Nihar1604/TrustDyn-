"""Official Groq LLM Provider implementation using Groq SDK and OpenAI-compatible REST fallback."""

import asyncio
import logging
import os
import time
from typing import Any, Dict, List, Optional

import httpx
from app.agents.providers.base import BaseLLMProvider, ProviderResponse
from app.agents.response import TokenUsage

logger = logging.getLogger(__name__)

# Supported and validated production models on Groq Cloud
SUPPORTED_GROQ_MODELS: List[str] = [
    "llama-3.1-8b-instant",
    "llama-3.3-70b-versatile",
    "gemma2-9b-it",
    "deepseek-r1-distill-llama-70b",
    "mixtral-8x7b-32768",
]


class GroqProvider(BaseLLMProvider):
    """Production provider integration for Groq cloud LPUs.

    Supports asynchronous execution via the official groq SDK, structured responses,
    token telemetry extraction, latency measurement, bounded retry loops, and fail-safe sanitization.
    """

    def __init__(
        self,
        name: str = "groq",
        model_name: str = "qwen/qwen3.8-27b",
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
        temperature: float = 0.2,
    ):
        from app.core.config import get_settings

        settings = get_settings()
        resolved_key = (
            api_key
            or os.environ.get("GROQ_API_KEY")
            or os.environ.get("LLM_API_KEY")
        )
        if not resolved_key and os.environ:
            resolved_key = settings.groq_api_key or settings.llm_api_key
        base_url = (
            api_base
            or os.environ.get("GROQ_API_BASE")
            or settings.groq_api_base
            or "https://api.groq.com"
        ).rstrip("/")
        super().__init__(
            name=name,
            model_name=model_name or settings.groq_model,
            api_key=resolved_key,
            api_base=base_url,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )
        self.temperature = temperature
        self._groq_client = None

    def is_configured(self) -> bool:
        """Check whether valid authentication credentials are provided."""
        return bool(self.api_key and self.api_key.strip() and not self.api_key.startswith("gsk_YourGroq"))

    def _get_async_client(self):
        """Lazy-initialize the official AsyncGroq client for the current running event loop."""
        if not self.is_configured():
            return None

        try:
            curr_loop = asyncio.get_running_loop()
        except RuntimeError:
            curr_loop = None

        if self._groq_client is not None and getattr(self, "_bound_loop", None) is curr_loop:
            return self._groq_client

        try:
            from groq import AsyncGroq

            # Official AsyncGroq SDK expects base_url without trailing '/openai/v1'
            sdk_base = self.api_base
            if sdk_base:
                sdk_base = sdk_base.replace("/openai/v1", "").rstrip("/")
                if not sdk_base:
                    sdk_base = None

            self._groq_client = AsyncGroq(
                api_key=self.api_key,
                base_url=sdk_base or "https://api.groq.com",
                timeout=self.timeout_seconds,
                max_retries=0,  # We manage bounded retries explicitly
            )
            self._bound_loop = curr_loop
        except ImportError:
            self._groq_client = None
        return self._groq_client

    async def health_check(self) -> Dict[str, Any]:
        """Perform diagnostic ping to Groq API without exposing sensitive credentials."""
        if not self.is_configured():
            return {
                "status": "unconfigured",
                "provider": self.name,
                "model": self.model_name,
                "error": "Missing or placeholder GROQ_API_KEY environment variable",
            }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        models_endpoint = (
            f"{self.api_base}/models"
            if self.api_base.endswith("/openai/v1")
            else f"{self.api_base}/openai/v1/models"
        )

        try:
            async with httpx.AsyncClient(timeout=min(self.timeout_seconds, 10.0)) as client:
                res = await client.get(models_endpoint, headers=headers)
                if res.status_code == 200:
                    data = res.json()
                    available_models = [m.get("id") for m in data.get("data", [])]
                    model_supported = self.model_name in available_models if available_models else True
                    return {
                        "status": "healthy" if model_supported else "degraded",
                        "provider": self.name,
                        "model": self.model_name,
                        "endpoint": self.api_base,
                        "model_confirmed": model_supported,
                    }
                elif res.status_code == 401:
                    return {
                        "status": "unauthorized",
                        "provider": self.name,
                        "error": "Invalid GROQ_API_KEY credentials",
                    }
                return {
                    "status": "degraded",
                    "provider": self.name,
                    "status_code": res.status_code,
                    "error": f"Groq API returned HTTP {res.status_code}",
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
                "error": f"Network transport error: {type(exc).__name__}",
            }

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        """Dispatch inference request to Groq with bounded retries, usage extraction, and latency tracking."""
        if not self.is_configured():
            raise RuntimeError(
                f"Provider '{self.name}' is unconfigured. Set GROQ_API_KEY "
                "environment variable to enable live execution."
            )

        temp = temperature if temperature is not None else self.temperature
        effective_max_tokens = min(max_tokens or 150, 300)
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        # Attempt official Groq SDK first
        groq_client = self._get_async_client()
        last_error = None
        attempts = 0
        max_attempts = max(1, self.max_retries + 1)

        t_start_utc = time.time()
        t_perf_start = time.perf_counter()

        while attempts < max_attempts:
            attempts += 1
            try:
                if groq_client:
                    # Official AsyncGroq SDK path
                    chat_completion = await groq_client.chat.completions.create(
                        model=self.model_name,
                        messages=messages,
                        temperature=temp,
                        max_tokens=effective_max_tokens,
                    )

                    t_perf_end = time.perf_counter()
                    t_end_utc = time.time()
                    latency_ms = round((t_perf_end - t_perf_start) * 1000.0, 2)

                    choice = chat_completion.choices[0]
                    content = choice.message.content or ""
                    usage = chat_completion.usage

                    token_usage = TokenUsage(
                        prompt_tokens=usage.prompt_tokens if usage else 0,
                        completion_tokens=usage.completion_tokens if usage else 0,
                        total_tokens=usage.total_tokens if usage else 0,
                    )

                    return ProviderResponse(
                        content=content,
                        token_usage=token_usage,
                        raw_response={
                            "id": chat_completion.id,
                            "model": chat_completion.model,
                            "system_fingerprint": getattr(chat_completion, "system_fingerprint", None),
                        },
                        model=chat_completion.model or self.model_name,
                        finish_reason=choice.finish_reason,
                        latency_ms=latency_ms,
                        request_id=chat_completion.id,
                        start_time=t_start_utc,
                        end_time=t_end_utc,
                    )
                else:
                    # Fallback HTTP REST path
                    return await self._generate_http_fallback(
                        messages=messages,
                        temp=temp,
                        max_tokens=max_tokens,
                        t_start_utc=t_start_utc,
                        t_perf_start=t_perf_start,
                    )

            except Exception as exc:
                last_error = exc
                exc_type = type(exc).__name__

                # Check for fatal auth error (do not retry invalid keys)
                if "AuthenticationError" in exc_type or "401" in str(exc):
                    logger.error("Groq authentication failure. Invalid GROQ_API_KEY.")
                    raise RuntimeError("Groq authentication failed: Invalid GROQ_API_KEY.") from exc

                # Check for model not found (404) - auto-switch to active chat model on this Groq account
                if ("NotFoundError" in exc_type or "404" in str(exc) or "model_not_found" in str(exc)) and groq_client:
                    try:
                        models_resp = await groq_client.models.list()
                        chat_candidates = [
                            m.id
                            for m in models_resp.data
                            if getattr(m, "active", True)
                            and not m.id.startswith("whisper")
                            and "prompt-guard" not in m.id
                        ]
                        preferred = next(
                            (c for c in chat_candidates if "qwen" in c or "llama" in c or "gpt" in c),
                            chat_candidates[0] if chat_candidates else None,
                        )
                        if preferred and preferred != self.model_name:
                            logger.warning(
                                "Groq model '%s' unavailable (404). Auto-switching to active model '%s'.",
                                self.model_name,
                                preferred,
                            )
                            self.model_name = preferred
                            chat_completion = await groq_client.chat.completions.create(
                                model=self.model_name,
                                messages=messages,
                                temperature=temp,
                                max_tokens=effective_max_tokens,
                            )
                            t_perf_end = time.perf_counter()
                            t_end_utc = time.time()
                            latency_ms = round((t_perf_end - t_perf_start) * 1000.0, 2)
                            choice = chat_completion.choices[0]
                            content = choice.message.content or ""
                            usage = chat_completion.usage
                            token_usage = TokenUsage(
                                prompt_tokens=usage.prompt_tokens if usage else 0,
                                completion_tokens=usage.completion_tokens if usage else 0,
                                total_tokens=usage.total_tokens if usage else 0,
                            )
                            return ProviderResponse(
                                content=content,
                                token_usage=token_usage,
                                raw_response={
                                    "id": chat_completion.id,
                                    "model": chat_completion.model,
                                    "system_fingerprint": getattr(chat_completion, "system_fingerprint", None),
                                },
                                model=chat_completion.model or self.model_name,
                                finish_reason=choice.finish_reason,
                                latency_ms=latency_ms,
                                request_id=chat_completion.id,
                                start_time=t_start_utc,
                                end_time=t_end_utc,
                            )
                    except Exception as auto_switch_err:
                        logger.error("Auto-switch model attempt failed: %s", auto_switch_err)
                    break

                # Check for rate limit or transient network error
                if attempts < max_attempts:
                    if "RateLimitError" in exc_type or "429" in str(exc) or "rate_limit" in str(exc).lower():
                        backoff = 4.5
                    else:
                        backoff = 0.5 * (2 ** (attempts - 1))
                    logger.warning(
                        "Groq call failed on attempt %d/%d (%s). Retrying in %.2fs...",
                        attempts,
                        max_attempts,
                        exc_type,
                        backoff,
                    )
                    await asyncio.sleep(backoff)
                else:
                    break

        # Max retries exhausted - extract clean human-readable error detail
        detail = ""
        if hasattr(last_error, "response") and hasattr(last_error.response, "text"):
            try:
                import json

                err_dict = json.loads(last_error.response.text)
                detail = err_dict.get("error", {}).get("message", last_error.response.text)
            except Exception:
                detail = last_error.response.text
        elif hasattr(last_error, "message"):
            detail = getattr(last_error, "message")
        else:
            detail = str(last_error)

        err_msg = f"Groq provider request failed: {detail}"
        logger.error(err_msg)
        raise RuntimeError(err_msg) from last_error

    async def _generate_http_fallback(
        self,
        messages: List[Dict[str, str]],
        temp: float,
        max_tokens: Optional[int],
        t_start_utc: float,
        t_perf_start: float,
    ) -> ProviderResponse:
        """HTTP fallback path when SDK is unavailable."""
        endpoint = (
            f"{self.api_base}/chat/completions"
            if self.api_base.endswith("/openai/v1")
            else f"{self.api_base}/openai/v1/chat/completions"
        )
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temp,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens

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

        token_usage = TokenUsage(
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
        )

        return ProviderResponse(
            content=content,
            token_usage=token_usage,
            raw_response={"id": data.get("id"), "model": data.get("model")},
            model=data.get("model", self.model_name),
            finish_reason=choice.get("finish_reason"),
            latency_ms=latency_ms,
            request_id=data.get("id"),
            start_time=t_start_utc,
            end_time=t_end_utc,
        )
