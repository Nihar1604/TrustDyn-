"""Pydantic schemas for Agent data validation, registry discovery, and API responses."""

from datetime import datetime
from typing import List, Optional, Union

from app.models.agent import AgentAvailability, AgentStatus
from pydantic import BaseModel, ConfigDict, Field


class AgentBase(BaseModel):
    """Base schema containing shared agent properties."""

    name: str = Field(..., min_length=1, max_length=255, description="Name of the agent")
    description: Optional[str] = Field(None, description="Detailed description of agent purpose")
    agent_type: str = Field(..., min_length=1, max_length=100, description="Agent specialization/type")
    capabilities: Union[List[str], dict] = Field(
        default_factory=list,
        description="List of capabilities or structured capability metadata",
    )
    provider: str = Field(
        default="mock",
        max_length=100,
        description="Model provider (e.g., groq, openai, ollama, mock)",
    )
    model_name: str = Field(
        default="mock-model",
        max_length=100,
        description="Underlying AI model name (e.g., llama-3.3-70b, gemma, mock-model)",
    )
    model_version: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Optional model version identifier",
    )


class AgentCreate(AgentBase):
    """Schema for registering a new agent."""

    pass


class AgentUpdate(BaseModel):
    """Schema for updating agent metadata.

    Note: trust_score, security_status, and performance metrics are strictly forbidden
    from modification through this normal update interface to ensure trust/security integrity.
    """

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    agent_type: Optional[str] = Field(None, min_length=1, max_length=100)
    capabilities: Optional[Union[List[str], dict]] = None
    provider: Optional[str] = Field(None, min_length=1, max_length=100)
    model_name: Optional[str] = Field(None, min_length=1, max_length=100)
    model_version: Optional[str] = Field(None, max_length=50)
    availability: Optional[AgentAvailability] = None
    status: Optional[AgentStatus] = None

    model_config = ConfigDict(extra="forbid")


class AgentResponse(AgentBase):
    """Schema for returning full agent information."""

    id: str = Field(..., description="Unique agent identifier (UUID)")
    status: str = Field(..., description="Current agent lifecycle status")
    availability: str = Field(..., description="Runtime availability state")
    security_status: str = Field(..., description="Security risk classification")
    trust_score: float = Field(..., description="Calculated trust score (0.0 to 1.0)")
    average_latency: float = Field(..., description="Average task execution latency in ms")
    success_rate: float = Field(..., description="Ratio of successful tasks (0.0 to 1.0)")
    total_tasks: int = Field(..., description="Total tasks processed")
    successful_tasks: int = Field(..., description="Total tasks successfully completed")
    failed_tasks: int = Field(..., description="Total failed tasks")
    last_heartbeat: Optional[datetime] = Field(None, description="Timestamp of most recent heartbeat")
    created_at: datetime = Field(..., description="Timestamp when the agent was registered")
    updated_at: datetime = Field(..., description="Timestamp of the latest update")

    model_config = ConfigDict(from_attributes=True)


class AgentSummaryResponse(BaseModel):
    """Compact summary schema for agent discovery listings."""

    id: str
    name: str
    agent_type: str
    capabilities: Union[List[str], dict]
    status: str
    availability: str
    provider: str
    model_name: str
    trust_score: float
    security_status: str
    success_rate: float
    average_latency: float
    last_heartbeat: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class AgentHealthResponse(BaseModel):
    """Schema for returning agent health status."""

    agent_id: str
    status: str
    availability: str
    security_status: str
    last_heartbeat: Optional[datetime] = None
    healthy: bool


class AgentHeartbeatResponse(BaseModel):
    """Schema for returning heartbeat acknowledgement."""

    agent_id: str
    status: str
    availability: str
    last_heartbeat: datetime
    message: str
