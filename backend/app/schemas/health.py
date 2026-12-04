"""Pydantic schemas for System Health, Liveness, Readiness, and Detailed Diagnostics."""

from datetime import datetime
from typing import Any, Dict

from pydantic import BaseModel, Field


class LivenessResponse(BaseModel):
    """Schema for basic liveness probe indicating process is alive."""

    status: str = Field("healthy", description="Process liveness state")
    service: str = Field("trust-aware-orchestrator", description="Service identifier")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Liveness check timestamp")


class ReadinessResponse(BaseModel):
    """Schema for readiness probe indicating service can handle incoming traffic."""

    status: str = Field(..., description="Readiness state (ready or unready)")
    database: str = Field(..., description="Database connectivity state")
    database_connected: bool = Field(..., description="Flag indicating active DB connection")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Readiness check timestamp")


class AgentStatusCounts(BaseModel):
    """Breakdown of registered agents by lifecycle and security state."""

    total: int = Field(0, description="Total registered agents")
    active: int = Field(0, description="Active agents")
    available: int = Field(0, description="Available for dispatch")
    busy: int = Field(0, description="Currently executing tasks")
    inactive: int = Field(0, description="Inactive / offline agents")
    quarantined: int = Field(0, description="Blocked or quarantined agents")


class SystemStatusResponse(BaseModel):
    """Comprehensive system status and platform diagnostic overview for the live dashboard."""

    status: str = Field(..., description="Composite system health state")
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="Application release version")
    environment: str = Field(..., description="Deployment environment tier")
    database_connected: bool = Field(..., description="Database connectivity flag")
    database_dialect: str = Field(..., description="Active database backend dialect")
    agents: AgentStatusCounts = Field(default_factory=AgentStatusCounts, description="Fleet agent status counts")
    total_tasks: int = Field(0, description="Total persisted user tasks")
    total_workflows: int = Field(0, description="Total persisted workflows")
    active_workflows: int = Field(0, description="Currently running or pending workflows")
    completed_workflows: int = Field(0, description="Successfully completed workflows")
    failed_workflows: int = Field(0, description="Failed workflows")
    recent_failures: int = Field(0, description="Recent failure count across workflow steps")
    execution_mode: str = Field("mock", description="Current execution mode ('mock' or 'live')")
    llm_provider: str = Field("groq", description="Configured default LLM provider")
    llm_model: str = Field("llama-3.1-8b-instant", description="Active LLM model identifier")
    provider_configured: bool = Field(False, description="Whether active provider has valid credentials")
    ml_readiness: Dict[str, Any] = Field(default_factory=dict, description="ML intelligence subsystem readiness")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Report timestamp")
