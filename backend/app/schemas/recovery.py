"""Pydantic schemas for Recovery Management, Failure Classification, and Resilient Agent Replacement."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from app.models.recovery import FailureType, RecoveryStatus, RecoveryStrategy
from pydantic import BaseModel, Field


class RecoveryDecision(BaseModel):
    """Structured decision produced by RecoveryManager for an execution failure."""

    failure_type: FailureType = Field(..., description="Categorical classification of the failure")
    strategy: RecoveryStrategy = Field(..., description="Chosen recovery strategy")
    should_retry: bool = Field(default=False, description="Whether to retry the same agent")
    should_replace: bool = Field(default=False, description="Whether to discover and select a replacement agent")
    is_terminal: bool = Field(default=False, description="Whether recovery cannot proceed and workflow should fail")
    reason: str = Field(..., description="Explainable justification for the decision")
    excluded_agents: List[str] = Field(default_factory=list, description="Set of agent IDs excluded from selection")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional context and metrics")


class RecoveryEventBase(BaseModel):
    """Base schema for recovery event audit entities."""

    workflow_id: str = Field(..., description="ID of the workflow")
    workflow_step_id: str = Field(..., description="ID of the workflow step")
    failed_agent_id: Optional[str] = Field(default=None, description="ID of the agent that encountered failure")
    replacement_agent_id: Optional[str] = Field(default=None, description="ID of newly selected replacement agent")
    failure_type: FailureType = Field(..., description="Classification of failure")
    recovery_strategy: RecoveryStrategy = Field(..., description="Strategy enacted")
    attempt_number: int = Field(default=1, ge=1, description="Attempt number when recovery occurred")
    status: RecoveryStatus = Field(default=RecoveryStatus.IN_PROGRESS, description="Current recovery status")
    reason: Optional[str] = Field(default=None, description="Detailed explanation")
    context_snapshot: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Preserved execution context")
    recovery_metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Diagnostic metadata")


class RecoveryEventCreate(RecoveryEventBase):
    """Schema for recording a new recovery event."""

    pass


class RecoveryEventResponse(RecoveryEventBase):
    """Response schema representing a persisted recovery event."""

    id: str = Field(..., description="Unique UUID of the recovery event")
    started_at: datetime = Field(..., description="Timestamp when recovery operation started")
    completed_at: Optional[datetime] = Field(default=None, description="Timestamp when recovery resolved")
    created_at: datetime = Field(..., description="Record creation timestamp")

    model_config = {"from_attributes": True}


class WorkflowStepRecoveryRequest(BaseModel):
    """Request payload for manually or programmatically initiating step recovery."""

    force_replacement: bool = Field(default=False, description="Force selection of a replacement agent")
    excluded_agent_ids: Optional[List[str]] = Field(default=None, description="Additional agents to exclude")
    policy: Optional[str] = Field(default=None, description="Selection policy override for replacement")
    max_retries: Optional[int] = Field(default=None, ge=0, description="Max retries override")


class WorkflowStepRecoveryResult(BaseModel):
    """Result payload after executing workflow step recovery."""

    workflow_id: str = Field(..., description="ID of the workflow")
    workflow_step_id: str = Field(..., description="ID of the workflow step")
    recovered: bool = Field(..., description="Whether recovery successfully resolved the step")
    previous_agent_id: Optional[str] = Field(default=None, description="Previous failed agent ID")
    replacement_agent_id: Optional[str] = Field(default=None, description="Replacement agent ID")
    replacement_agent_name: Optional[str] = Field(default=None, description="Replacement agent name")
    recovery_strategy: RecoveryStrategy = Field(..., description="Recovery strategy enacted")
    total_attempts: int = Field(default=1, description="Total attempts recorded during recovery")
    status: str = Field(..., description="Resulting step status: COMPLETED, FAILED, or READY")
    error: Optional[str] = Field(default=None, description="Error message if recovery failed")
    output: Optional[Dict[str, Any]] = Field(default=None, description="Execution output if recovered successfully")
    recovery_event_id: Optional[str] = Field(default=None, description="UUID of recorded recovery audit event")


class StepRecoveryHistoryResponse(BaseModel):
    """Response schema containing the recovery audit history for a workflow step."""

    workflow_step_id: str = Field(..., description="Workflow step ID")
    workflow_id: str = Field(..., description="Parent workflow ID")
    total_events: int = Field(..., description="Total recovery events recorded")
    events: List[RecoveryEventResponse] = Field(default_factory=list, description="Ordered list of recovery events")
