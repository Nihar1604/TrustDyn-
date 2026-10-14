"""Anthropic Messages API provider implementation."""

import logging
from typing import Any, Dict, Optional

import httpx
from app.agents.providers.base import BaseLLMProvider, ProviderResponse
from app.agents.response import TokenUsage

logger = logging.getLogger(__name__)


class AnthropicProvider(BaseLLMProvider):
    """Provider integrating Anthropic's Claude family using Messages REST API."""

    def __init__(
        self,
        name: str = "anthropic",
        model_name: str = "claude-3-5-sonnet-20241022",
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
    ):
        base_url = (api_base or "https://api.anthropic.com/v1").rstrip("/")
        super().__init__(
            name=name,
            model_name=model_name,
            api_key=api_key,
            api_base=base_url,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def health_check(self) -> Dict[str, Any]:
        """Perform diagnostic check for Anthropic API."""
        if not self.is_configured():
            return {
                "status": "unconfigured",
                "provider": self.name,
                "model": self.model_name,
                "error": "Missing Anthropic API authentication credentials",
            }
        return {
            "status": "healthy",
            "provider": self.name,
            "model": self.model_name,
            "endpoint": self.api_base,
        }

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        """Execute prompt against Anthropic Messages API."""
        if not self.is_configured():
            raise RuntimeError(
                f"Provider '{self.name}' is unconfigured. Set the ANTHROPIC_API_KEY environment variable."
            )

        endpoint = f"{self.api_base}/messages"
        headers = {
            "x-api-key": self.api_key or "",
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        payload: Dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": max_tokens or 1024,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                res = await client.post(endpoint, json=payload, headers=headers)
                res.raise_for_status()
                data = res.json()

            text_blocks = data.get("content", [])
            content = "".join(b.get("text", "") for b in text_blocks if b.get("type") == "text")

            usage_dict = data.get("usage", {})
            input_tokens = usage_dict.get("input_tokens", 0)
            output_tokens = usage_dict.get("output_tokens", 0)
            usage = TokenUsage(
                prompt_tokens=input_tokens,
                completion_tokens=output_tokens,
                total_tokens=input_tokens + output_tokens,
            )

            return ProviderResponse(
                content=content,
                token_usage=usage,
                raw_response={"id": data.get("id"), "model": data.get("model")},
                model=data.get("model", self.model_name),
                finish_reason=data.get("stop_reason"),
            )

        except httpx.TimeoutException as exc:
            logger.error(f"Anthropic provider timed out after {self.timeout_seconds}s")
            raise TimeoutError(f"Anthropic provider timed out after {self.timeout_seconds}s") from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            safe_msg = f"Anthropic HTTP {status}"
            try:
                err_json = exc.response.json()
                if "error" in err_json:
                    err_field = err_json["error"]
                    safe_msg += f": {err_field.get('message', '')}" if isinstance(err_field, dict) else f": {err_field}"
            except Exception:
                pass
            logger.error(f"Anthropic provider API error: {safe_msg}")
            raise RuntimeError(safe_msg) from exc
        except Exception as exc:
            logger.error(f"Anthropic unexpected error: {type(exc).__name__}")
            raise RuntimeError(f"Anthropic transport error: {type(exc).__name__}") from exc
