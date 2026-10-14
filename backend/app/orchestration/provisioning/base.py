"""Base abstractions and schemas for bounded dynamic agent provisioning."""

import enum
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session


class ProvisioningStatus(str, enum.Enum):
    """Lifecycle statuses for agent provisioning."""

    REQUESTED = "REQUESTED"
    PROVISIONING = "PROVISIONING"
    READY = "READY"
    FAILED = "FAILED"
    HEALTH_CHECK_FAILED = "HEALTH_CHECK_FAILED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    UNAVAILABLE = "UNAVAILABLE"
    TERMINATED = "TERMINATED"


class ProvisioningRequest(BaseModel):
    """Specification for dynamically provisioning a capability replacement agent."""

    workflow_id: str
    workflow_step_id: str
    required_capabilities: List[str] = Field(default_factory=list)
    task_type: Optional[str] = None
    security_required: bool = False
    max_timeout_seconds: float = 10.0
    metadata: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class ProvisioningResult(BaseModel):
    """Structured outcome from a dynamic provisioning attempt."""

    success: bool
    agent_id: Optional[str] = None
    agent_name: Optional[str] = None
    status: ProvisioningStatus
    error_message: Optional[str] = None
    initial_trust_score: float = Field(default=0.50, ge=0.0, le=1.0)
    capabilities: List[str] = Field(default_factory=list)
    provisioning_time_ms: float = 0.0
    backend_type: str = "mock"
    metadata: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class BaseAgentProvisioner(ABC):
    """Abstract interface for dynamic agent provisioning backends."""

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this provisioning backend is currently available and ready."""
        pass

    @abstractmethod
    def provision_agent(
        self,
        db: Session,
        request: ProvisioningRequest,
    ) -> ProvisioningResult:
        """Provision, register, and health-check a new agent instance matching the request."""
        pass

    @abstractmethod
    def health_check(self, agent_id: str) -> bool:
        """Verify the operational health and readiness of an agent instance."""
        pass

    @abstractmethod
    def deprovision_agent(self, db: Session, agent_id: str) -> bool:
        """Safely clean up and decommission a provisioned agent instance."""
        pass
