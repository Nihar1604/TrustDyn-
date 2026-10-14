from datetime import datetime
from typing import List, Optional

from app.models.security import RiskLevel
from pydantic import BaseModel, ConfigDict, Field


class RiskFactorBreakdown(BaseModel):
    """Normalized multi-factor components of an overall risk score."""

    trust_risk: float = Field(..., ge=0.0, le=1.0, description="Risk derived from agent's trust profile (1 - T_eff)")
    security_risk: float = Field(..., ge=0.0, le=1.0, description="Risk derived from security history and status")
    failure_risk: float = Field(..., ge=0.0, le=1.0, description="Risk derived from execution failures and timeouts")
    behavior_risk: float = Field(..., ge=0.0, le=1.0, description="Risk derived from runtime telemetry anomalies")
    task_risk: float = Field(..., ge=0.0, le=1.0, description="Contextual risk derived from task domain & complexity")


class RiskAssessmentRequest(BaseModel):
    """Request payload to evaluate an agent's multi-factor risk for a specific context."""

    agent_id: str = Field(..., description="Target agent UUID")
    task_type: Optional[str] = Field("GENERAL", description="Task domain category")
    task_complexity: Optional[str] = Field("LOW", description="Task complexity level")
    workflow_id: Optional[str] = Field(None, description="Optional workflow UUID context")
    workflow_step_id: Optional[str] = Field(None, description="Optional workflow step UUID context")
    observed_latency_ms: Optional[float] = Field(None, description="Optional observed execution latency")
    observed_retry_count: Optional[int] = Field(0, ge=0, description="Number of retry attempts executed")
    recent_security_warning: Optional[bool] = Field(False, description="Flag indicating recent security warning")
    recent_security_violation: Optional[bool] = Field(False, description="Flag indicating recent security violation")


class RiskAssessmentResponse(BaseModel):
    """Structured response detailing the computed risk score, tier, and explainable breakdown."""

    agent_id: str = Field(..., description="Target agent UUID")
    risk_score: float = Field(..., ge=0.0, le=1.0, description="Overall normalized risk score")
    risk_level: RiskLevel = Field(..., description="Categorical risk tier (LOW, MEDIUM, HIGH, CRITICAL)")
    factors: RiskFactorBreakdown = Field(..., description="Component breakdown of risk factors")
    reasons: List[str] = Field(default_factory=list, description="Human-readable explainability rationale")
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(from_attributes=True)


class RiskHistoryResponse(BaseModel):
    """Collection of historical risk assessment snapshots for an agent."""

    agent_id: str
    total_assessments: int
    assessments: List[RiskAssessmentResponse]
