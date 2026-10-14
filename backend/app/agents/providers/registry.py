"""Provider registry and lifecycle resolver."""

import logging
from typing import Any, Dict, List, Optional, Type

from app.agents.providers.anthropic_provider import AnthropicProvider
from app.agents.providers.base import BaseLLMProvider
from app.agents.providers.mock_provider import MockProvider
from app.agents.providers.openai_provider import OpenAICompatibleProvider
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ProviderRegistry:
    """Central registry resolving LLM provider implementations."""

    _providers: Dict[str, BaseLLMProvider] = {}
    _classes: Dict[str, Type[BaseLLMProvider]] = {
        "mock": MockProvider,
        "openai": OpenAICompatibleProvider,
        "anthropic": AnthropicProvider,
        "groq": OpenAICompatibleProvider,
        "ollama": OpenAICompatibleProvider,
    }

    @classmethod
    def register_provider_class(cls, name: str, provider_cls: Type[BaseLLMProvider]) -> None:
        """Register a new provider class."""
        cls._classes[name.lower()] = provider_cls

    @classmethod
    def register_provider_instance(cls, name: str, provider_instance: BaseLLMProvider) -> None:
        """Register an active provider instance directly (e.g. for testing doubles)."""
        cls._providers[name.lower()] = provider_instance

    @classmethod
    def get_provider(
        cls,
        name: Optional[str] = None,
        fallback_to_mock: bool = True,
        **kwargs: Any,
    ) -> BaseLLMProvider:
        """Resolve a configured provider instance.

        If the requested provider is missing or unconfigured, falls back
        gracefully to MockProvider when fallback_to_mock is True.
        """
        settings = get_settings()
        provider_name = (name or settings.llm_provider or "mock").lower()

        # Return registered instance if available
        if provider_name in cls._providers:
            return cls._providers[provider_name]

        # Built-in instantiations
        if provider_name == "mock":
            inst = MockProvider(
                model_name=kwargs.get("model_name", settings.llm_model or "mock-model"),
                timeout_seconds=kwargs.get("timeout_seconds", settings.llm_timeout_seconds),
                max_retries=kwargs.get("max_retries", settings.llm_max_retries),
            )
            cls._providers["mock"] = inst
            return inst

        if provider_name == "openai":
            key = kwargs.get("api_key", settings.llm_api_key)
            inst = OpenAICompatibleProvider(
                name="openai",
                model_name=kwargs.get("model_name", settings.llm_model or "gpt-4o-mini"),
                api_key=key,
                api_base=kwargs.get("api_base", settings.llm_api_base or "https://api.openai.com/v1"),
                timeout_seconds=kwargs.get("timeout_seconds", settings.llm_timeout_seconds),
                max_retries=kwargs.get("max_retries", settings.llm_max_retries),
            )
            if not inst.is_configured() and fallback_to_mock:
                logger.info(f"Provider '{provider_name}' lacks credentials; falling back to MockProvider")
                return cls.get_provider("mock")
            return inst

        if provider_name == "groq":
            key = kwargs.get("api_key", settings.llm_api_key)
            inst = OpenAICompatibleProvider(
                name="groq",
                model_name=kwargs.get("model_name", settings.llm_model or "llama-3.1-8b-instant"),
                api_key=key,
                api_base=kwargs.get("api_base", settings.llm_api_base or "https://api.groq.com/openai/v1"),
                timeout_seconds=kwargs.get("timeout_seconds", settings.llm_timeout_seconds),
                max_retries=kwargs.get("max_retries", settings.llm_max_retries),
            )
            if not inst.is_configured() and fallback_to_mock:
                return cls.get_provider("mock")
            return inst

        if provider_name == "ollama":
            inst = OpenAICompatibleProvider(
                name="ollama",
                model_name=kwargs.get("model_name", settings.llm_model or "llama3.2"),
                api_key=None,
                api_base=kwargs.get("api_base", settings.llm_api_base or "http://localhost:11434/v1"),
                timeout_seconds=kwargs.get("timeout_seconds", settings.llm_timeout_seconds),
                max_retries=kwargs.get("max_retries", settings.llm_max_retries),
            )
            return inst

        if provider_name == "anthropic":
            key = kwargs.get("api_key", settings.llm_api_key)
            inst = AnthropicProvider(
                name="anthropic",
                model_name=kwargs.get("model_name", settings.llm_model or "claude-3-5-sonnet-20241022"),
                api_key=key,
                api_base=kwargs.get("api_base", settings.llm_api_base),
                timeout_seconds=kwargs.get("timeout_seconds", settings.llm_timeout_seconds),
                max_retries=kwargs.get("max_retries", settings.llm_max_retries),
            )
            if not inst.is_configured() and fallback_to_mock:
                return cls.get_provider("mock")
            return inst

        # Custom provider class
        if provider_name in cls._classes:
            provider_cls = cls._classes[provider_name]
            return provider_cls(name=provider_name, **kwargs)

        if fallback_to_mock:
            logger.warning(f"Unknown provider '{provider_name}'; falling back to MockProvider")
            return cls.get_provider("mock")

        raise ValueError(f"Unknown provider '{provider_name}' and fallback_to_mock is False.")

    @classmethod
    def list_providers(cls) -> List[Dict[str, Any]]:
        """List all supported providers with their active configuration status."""
        settings = get_settings()
        results = []
        for name in ["mock", "openai", "groq", "ollama", "anthropic"]:
            try:
                prov = cls.get_provider(name, fallback_to_mock=False)
                info = prov.get_info()
            except Exception:
                info = {
                    "provider_name": name,
                    "model_name": settings.llm_model,
                    "api_base": settings.llm_api_base or "[DEFAULT]",
                    "configured": False,
                    "masked_key": "[NOT CONFIGURED]",
                    "timeout_seconds": settings.llm_timeout_seconds,
                    "max_retries": settings.llm_max_retries,
                }
            results.append(info)
        return results

    @classmethod
    def clear_cache(cls) -> None:
        """Clear cached provider instances."""
        cls._providers.clear()
