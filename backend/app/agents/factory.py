"""Agent Factory and Resolver for dynamically instantiating agent implementations."""

from typing import Any, Dict, List, Optional, Type

from app.agents.base import BaseAgent
from app.agents.coding_agent import CodingAgent
from app.agents.data_agent import DataAgent
from app.agents.real_agent_adapter import RealAgentAdapter
from app.agents.research_agent import ResearchAgent
from app.agents.security_agent import SecurityAgent
from app.agents.verifier_agent import VerifierAgent
from app.core.config import get_settings
from app.core.exceptions import ValidationException


class AgentFactory:
    """Registry and resolver mapping agent types to concrete BaseAgent implementation classes."""

    _registry: Dict[str, Type[BaseAgent]] = {
        "research": ResearchAgent,
        "coding": CodingAgent,
        "data": DataAgent,
        "verifier": VerifierAgent,
        "verification": VerifierAgent,
        "security": SecurityAgent,
        "real": RealAgentAdapter,
        "adapter": RealAgentAdapter,
        "dynamic_worker": ResearchAgent,
        "general": ResearchAgent,
    }

    @classmethod
    def register_agent_type(cls, agent_type: str, agent_class: Type[BaseAgent]) -> None:
        """Register a new agent class mapped to an agent_type string."""
        cls._registry[agent_type.lower()] = agent_class

    @classmethod
    def get_agent_class(cls, agent_type: str) -> Optional[Type[BaseAgent]]:
        """Retrieve the agent class registered for a given agent_type."""
        return cls._registry.get(agent_type.lower())

    @classmethod
    def create_agent_instance(
        cls,
        agent_type: str,
        agent_id: str,
        name: str,
        capabilities: Optional[List[str]] = None,
        provider: str = "mock",
        model_name: str = "mock-model",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> BaseAgent:
        """Instantiate a concrete agent object from its type identifier.

        Routes non-mock providers or explicitly configured adapter requests to RealAgentAdapter,
        while maintaining existing specialized mock agent implementations for deterministic testing.
        """
        settings = get_settings()
        is_live = (
            settings.agent_execution_mode == "live"
            or settings.real_agent_enabled
            or bool(metadata and metadata.get("execution_mode") == "live")
        )

        effective_provider = provider
        effective_model = model_name
        if is_live and (not effective_provider or effective_provider.lower() in ["mock", "deterministic"]):
            effective_provider = settings.llm_provider or "groq"
            effective_model = settings.groq_model if effective_provider == "groq" else settings.llm_model

        use_real = (
            agent_type.lower() in ["real", "adapter"]
            or (metadata and metadata.get("use_real_adapter", False))
            or (settings.real_agent_enabled and provider.lower() not in ["mock", "deterministic", ""])
            or is_live
        )

        if use_real:
            return RealAgentAdapter(
                agent_id=agent_id,
                name=name,
                agent_type=agent_type,
                capabilities=capabilities,
                provider=effective_provider,
                model_name=effective_model,
                metadata=metadata,
            )

        agent_cls = cls.get_agent_class(agent_type)
        if not agent_cls:
            raise ValidationException(
                message=f"No agent implementation registered for agent_type: '{agent_type}'",
                details={
                    "requested_type": agent_type,
                    "supported_types": cls.list_supported_types(),
                },
            )
        return agent_cls(
            agent_id=agent_id,
            name=name,
            capabilities=capabilities,
            provider=effective_provider,
            model_name=effective_model,
            metadata=metadata,
        )

    @classmethod
    def list_supported_types(cls) -> List[str]:
        """List all agent types currently supported by the factory."""
        return list(cls._registry.keys())


# Alias for semantic clarity
AgentResolver = AgentFactory
