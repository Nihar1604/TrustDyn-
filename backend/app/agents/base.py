"""Base abstract interface for all AI agents participating in the orchestration system."""

import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BaseAgent(ABC):
    """Abstract base class that all specialized AI agent implementations must inherit from."""

    def __init__(
        self,
        agent_id: str,
        name: str,
        agent_type: str,
        capabilities: Optional[List[str]] = None,
        provider: str = "mock",
        model_name: str = "mock-model",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.agent_id = agent_id
        self.name = name
        self.agent_type = agent_type
        self.capabilities = capabilities or []
        self.provider = provider
        self.model_name = model_name
        self.metadata = metadata or {}

    @abstractmethod
    async def execute(
        self,
        task: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute a decomposed subtask and return structured output."""
        pass

    def is_live_mode(self) -> bool:
        """Check if agent is operating in live LLM provider execution mode."""
        from app.core.config import get_settings

        settings = get_settings()
        return (
            self.provider.lower() not in ["mock", "deterministic", ""]
            or settings.agent_execution_mode == "live"
            or settings.real_agent_enabled
            or bool(self.metadata and self.metadata.get("execution_mode") == "live")
        )

    def get_effective_provider_name(self) -> str:
        """Resolve effective provider name respecting global execution mode."""
        from app.core.config import get_settings

        settings = get_settings()
        if self.is_live_mode():
            if self.provider.lower() not in ["mock", "deterministic", ""]:
                return self.provider.lower()
            return (settings.llm_provider or "groq").lower()
        return "mock"

    def get_effective_model_name(self) -> str:
        """Resolve effective model name respecting provider configurations."""
        from app.core.config import get_settings

        settings = get_settings()
        if self.is_live_mode():
            if self.model_name and self.model_name not in ["mock-model", "mock"]:
                return self.model_name
            prov = self.get_effective_provider_name()
            if prov == "groq":
                return settings.groq_model or "llama-3.1-8b-instant"
            return settings.llm_model or "llama-3.1-8b-instant"
        return self.model_name or "mock-model"

    async def _call_provider(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 150,
    ):
        """Invoke configured LLM provider in live mode with strict fail-fast error behavior."""
        from app.agents.providers.registry import ProviderRegistry

        prov_name = self.get_effective_provider_name()
        model = self.get_effective_model_name()
        provider = ProviderRegistry.get_provider(
            name=prov_name,
            model_name=model,
            fallback_to_mock=False,
        )
        return await provider.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    async def health_check(self) -> Dict[str, Any]:
        """Perform a local diagnostic check on the agent."""
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "agent_type": self.agent_type,
            "status": "healthy",
            "provider": self.provider,
            "model_name": self.model_name,
            "timestamp": time.time(),
        }

    def get_metadata(self) -> Dict[str, Any]:
        """Return agent metadata dictionary."""
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "agent_type": self.agent_type,
            "capabilities": self.capabilities,
            "provider": self.provider,
            "model_name": self.model_name,
            **self.metadata,
        }

    def get_capabilities(self) -> List[str]:
        """Return list of supported capabilities."""
        return list(self.capabilities)

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(id='{self.agent_id}', name='{self.name}', type='{self.agent_type}')>"
