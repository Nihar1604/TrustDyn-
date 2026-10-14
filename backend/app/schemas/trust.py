"""Pydantic schemas for Trust Observation ingestion, Multi-factor Component breakdowns, and Audit Events."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TrustComponents(BaseModel):
    """Normalized components comprising the composite performance rating P_task."""

    task_success: float = Field(..., ge=0.0, le=1.0, description="Historical task success ratio")
    reliability: float = Field(..., ge=0.0, le=1.0, description="Completion reliability rating")
    consistency: float = Field(..., ge=0.0, le=1.0, description="Outcome variance stability rating")
    latency: float = Field(..., ge=0.0, le=1.0, description="Normalized latency SLA score")
    security: float = Field(..., ge=0.0, le=1.0, description="Security policy compliance score")
    resource_efficiency: float = Field(..., ge=0.0, le=1.0, description="Resource quota efficiency score")


class TrustExplanation(BaseModel):
    """Human-readable explainability breakdown for a trust score transition."""

    previous_score: float = Field(..., description="Trust score prior to update")
    new_score: float = Field(..., description="Calculated updated trust score")
    score_delta: float = Field(..., description="Net trust score difference")
    performance_score: float = Field(..., description="Weighted composite performance P_task")
    penalty_applied: float = Field(..., description="Total execution penalties deducted")
    time_decay_applied: float = Field(..., description="Inactivity time decay deducted")
    reasons: List[str] = Field(default_factory=list, description="Descriptive reasons for score change")


class TrustObservationRequest(BaseModel):
    """Payload representing an observed task execution outcome submitted to the Trust Engine."""

    agent_id: Optional[str] = Field(None, description="Target agent UUID")
    task_success: bool = Field(default=True, description="Whether the task finished successfully")
    execution_latency_ms: Optional[float] = Field(None, ge=0.0, description="Observed task duration in ms")
    is_timeout: bool = Field(default=False, description="Whether the execution timed out")
    security_event: Optional[str] = Field(
        None, description="Observed security event classification (e.g. WARNING, VIOLATION)"
    )
    resource_usage: Optional[Dict[str, Any]] = Field(
        default_factory=dict, description="Resource telemetry (cpu_percent, memory_mb, tokens)"
    )
    workflow_id: Optional[str] = Field(None, description="Optional associated workflow UUID")
    workflow_step_id: Optional[str] = Field(None, description="Optional associated workflow step UUID")
    custom_reason: Optional[str] = Field(None, description="Optional explicit override reason")


class AgentTrustProfileResponse(BaseModel):
    """Response schema for an agent's current persistent trust profile."""

    agent_id: str = Field(..., description="Target agent UUID")
    trust_score: float = Field(..., ge=0.0, le=1.0, description="Current overall trust score")
    trust_level: str = Field(..., description="Categorical trust classification tier")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Sample-based estimation confidence")
    sample_count: int = Field(..., ge=0, description="Total sample observations evaluated")
    components: TrustComponents = Field(..., description="Breakdown of individual component scores")
    last_updated_at: datetime
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class AgentTrustEventResponse(BaseModel):
    """Response schema representing an auditable trust transition log entry."""

    id: str = Field(..., description="Unique event UUID")
    agent_id: str = Field(..., description="Target agent UUID")
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    event_type: str = Field(..., description="Trust event classification")
    previous_score: float = Field(..., description="Trust score before event")
    new_score: float = Field(..., description="Trust score after event")
    score_delta: float = Field(..., description="Numerical score adjustment")
    reason: Optional[str] = None
    metrics: Dict[str, Any] = Field(default_factory=dict)
    severity: str = Field(default="INFO")
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TrustUpdateResponse(BaseModel):
    """Response returned upon applying a trust observation."""

    profile: AgentTrustProfileResponse
    event: AgentTrustEventResponse
    explanation: TrustExplanation
