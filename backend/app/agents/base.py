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
