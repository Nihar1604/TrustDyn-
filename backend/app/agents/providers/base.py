"""Base abstraction and contract for provider-independent LLM integrations."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Optional

from app.agents.response import TokenUsage


@dataclass
class ProviderResponse:
    """Normalized response payload directly returned by an LLM provider."""

    content: str
    token_usage: Optional[TokenUsage] = None
    raw_response: Optional[Dict[str, Any]] = None
    model: str = ""
    finish_reason: Optional[str] = None
    latency_ms: Optional[float] = None
    request_id: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None


class BaseLLMProvider(ABC):
    """Abstract provider interface decoupling agent logic from LLM vendors.

    Allows any model (OpenAI, Anthropic, Groq, Ollama, local models, or deterministic
    mock providers) to be plugged in interchangeably without modifying orchestration,
    trust evaluation, or risk engines.
    """

    def __init__(
        self,
        name: str,
        model_name: str,
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
    ):
        self.name = name
        self.model_name = model_name
        self.api_key = api_key
        self.api_base = api_base
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        """Send prompt to LLM and return normalized ProviderResponse."""
        pass

    @abstractmethod
    async def health_check(self) -> Dict[str, Any]:
        """Perform provider connectivity and credential verification."""
        pass

    def is_configured(self) -> bool:
        """Check if necessary authentication credentials or local endpoints are present."""
        return True

    def get_info(self) -> Dict[str, Any]:
        """Return provider metadata without leaking sensitive keys."""
        from app.core.config import mask_api_key

        return {
            "provider_name": self.name,
            "model_name": self.model_name,
            "api_base": self.api_base or "[DEFAULT]",
            "configured": self.is_configured(),
            "masked_key": mask_api_key(self.api_key),
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
        }
