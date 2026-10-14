"""Pydantic schemas for security monitoring, threat detection, and audit events."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from app.models.security import (
    SecurityActionTaken,
    SecurityEventType,
    SecuritySeverity,
)
from pydantic import BaseModel, ConfigDict, Field


class DetectedThreat(BaseModel):
    """Specific threat or policy violation detected by the security monitor."""

    threat_type: SecurityEventType
    severity: SecuritySeverity
    description: str
    evidence: Dict[str, Any] = Field(default_factory=dict)
    recommended_action: SecurityActionTaken = SecurityActionTaken.ALLOW


class SecurityCheckRequest(BaseModel):
    """Request payload for pre-execution or runtime security inspection."""

    agent_id: str = Field(..., description="Target agent UUID")
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    attempt_id: Optional[str] = None
    prompt_text: Optional[str] = Field(None, description="Input prompt text to analyze for injection patterns")
    context_data: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Execution context payload")
    prior_steps: Optional[List[Dict[str, Any]]] = Field(
        default_factory=list, description="Historical prior steps within the same workflow"
    )
    requested_tool: Optional[str] = Field(None, description="Tool name requested by the agent")
    requested_capability: Optional[str] = Field(None, description="Capability requested for action")
    output_payload: Optional[Dict[str, Any]] = Field(None, description="Output payload produced by the agent")
    observed_latency_ms: Optional[float] = Field(None, description="Observed execution latency in milliseconds")


class SecurityCheckResponse(BaseModel):
    """Outcome of security inspection with detection results and enforced action."""

    agent_id: str
    passed: bool = Field(..., description="True if no blocking security threats were detected")
    status: str = Field(..., description="PASSED, WARNING, or BLOCKED")
    highest_severity: SecuritySeverity = SecuritySeverity.INFO
    threat_count: int = 0
    threats: List[DetectedThreat] = Field(default_factory=list)
    action_taken: SecurityActionTaken = SecurityActionTaken.ALLOW
    risk_contribution: float = Field(0.0, ge=0.0, le=1.0)
    reasons: List[str] = Field(default_factory=list)


class SecurityEventCreate(BaseModel):
    """Schema for persisting a new security event audit record."""

    agent_id: str
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    attempt_id: Optional[str] = None
    event_type: SecurityEventType
    severity: SecuritySeverity = SecuritySeverity.INFO
    risk_score: float = Field(0.0, ge=0.0, le=1.0)
    description: str
    evidence: Dict[str, Any] = Field(default_factory=dict)
    action_taken: SecurityActionTaken = SecurityActionTaken.ALLOW


class SecurityEventResponse(BaseModel):
    """Response schema representing a persisted security event."""

    id: str
    agent_id: str
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    attempt_id: Optional[str] = None
    event_type: str
    severity: str
    risk_score: float
    description: str
    evidence: Dict[str, Any] = Field(default_factory=dict)
    action_taken: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
