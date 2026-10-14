"""Pydantic schemas for Execution Telemetry and System-wide Observability Metrics."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ExecutionTelemetryBase(BaseModel):
    """Base schema for execution telemetry attributes."""

    workflow_id: Optional[str] = Field(None, description="Associated workflow UUID")
    workflow_step_id: Optional[str] = Field(None, description="Associated workflow step UUID")
    task_id: Optional[str] = Field(None, description="Associated task UUID")
    subtask_id: Optional[str] = Field(None, description="Associated subtask UUID")
    agent_id: Optional[str] = Field(None, description="Executing agent UUID")
    replacement_agent_id: Optional[str] = Field(None, description="Replacement agent UUID if replacement occurred")
    security_event_id: Optional[str] = Field(None, description="Associated security event UUID if applicable")
    recovery_event_id: Optional[str] = Field(None, description="Associated recovery event UUID if applicable")
    attempt_number: int = Field(1, ge=1, description="Sequential attempt number for this step execution")
    status: str = Field(
        "STARTED", description="Execution status: STARTED, RUNNING, SUCCESS, FAILED, TIMEOUT, SECURITY_VIOLATION"
    )
    outcome: str = Field(
        "PENDING", description="Final outcome classification: PENDING, SUCCESS, FAILURE, SECURITY_VIOLATION, TIMEOUT"
    )
    duration_ms: float = Field(0.0, ge=0.0, description="Execution duration in milliseconds")
    trust_score_at_execution: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="Agent effective trust score snapshot"
    )
    trust_confidence_at_execution: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="Agent trust confidence snapshot"
    )
    risk_score_at_execution: Optional[float] = Field(None, ge=0.0, le=1.0, description="Agent risk score snapshot")
    risk_level_at_execution: Optional[str] = Field(None, description="Agent risk level snapshot")
    selected_agent_reason: Optional[str] = Field(None, description="Human-readable candidate selection rationale")
    selection_utility: Optional[float] = Field(None, description="Evaluated multi-factor utility score")
    selection_snapshot: Dict[str, Any] = Field(
        default_factory=dict, description="Selection candidate ranking and scoring breakdown"
    )
    was_retry: bool = Field(False, description="Whether this attempt was a retry of the same agent")
    was_replacement: bool = Field(False, description="Whether this attempt was executed by a replacement agent")
    replacement_count: int = Field(0, ge=0, description="Cumulative number of replacements for this step")
    security_checked: bool = Field(False, description="Whether security screening was performed")
    security_violation_detected: bool = Field(False, description="Whether security threat was detected")
    failure_type: Optional[str] = Field(None, description="Categorical failure classification")
    recovery_strategy: Optional[str] = Field(None, description="Applied recovery strategy")
    recovery_status: Optional[str] = Field(None, description="Status of recovery action")
    cpu_usage: Optional[float] = Field(None, description="CPU usage percentage")
    memory_usage: Optional[float] = Field(None, description="Memory usage in MB")
    token_usage: Optional[int] = Field(None, description="Estimated/reported token count")
    input_size: Optional[int] = Field(None, description="Input context size in bytes/characters")
    output_size: Optional[int] = Field(None, description="Output payload size in bytes/characters")
    error_type: Optional[str] = Field(None, description="Error or exception classification")
    error_message: Optional[str] = Field(None, description="Error message snippet if execution failed")
    telemetry_metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Extensible structured diagnostic metadata"
    )


class ExecutionTelemetryCreate(ExecutionTelemetryBase):
    """Schema for initializing execution telemetry."""

    started_at: Optional[datetime] = Field(None, description="Execution start timestamp")


class ExecutionTelemetryUpdate(BaseModel):
    """Schema for updating execution telemetry upon completion or failure."""

    status: Optional[str] = None
    outcome: Optional[str] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[float] = None
    output_size: Optional[int] = None
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    security_checked: Optional[bool] = None
    security_violation_detected: Optional[bool] = None
    security_event_id: Optional[str] = None
    recovery_event_id: Optional[str] = None
    replacement_agent_id: Optional[str] = None
    failure_type: Optional[str] = None
    recovery_strategy: Optional[str] = None
    recovery_status: Optional[str] = None
    was_retry: Optional[bool] = None
    was_replacement: Optional[bool] = None
    replacement_count: Optional[int] = None
    cpu_usage: Optional[float] = None
    memory_usage: Optional[float] = None
    token_usage: Optional[int] = None
    telemetry_metadata: Optional[Dict[str, Any]] = None


class ExecutionTelemetryResponse(ExecutionTelemetryBase):
    """Schema for returning execution telemetry entity."""

    id: str = Field(..., description="Unique telemetry record UUID")
    started_at: datetime = Field(..., description="Execution start timestamp")
    completed_at: Optional[datetime] = Field(None, description="Execution finish timestamp")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    model_config = ConfigDict(from_attributes=True)


class PaginatedTelemetryResponse(BaseModel):
    """Paginated envelope for execution telemetry records."""

    total: int = Field(..., description="Total matching telemetry records count")
    items: List[ExecutionTelemetryResponse] = Field(..., description="List of execution telemetry items")
    limit: int = Field(..., description="Pagination limit")
    offset: int = Field(..., description="Pagination offset")


class SystemMetricsResponse(BaseModel):
    """Comprehensive system-wide aggregate execution & resilience metrics."""

    total_executions: int = Field(0, description="Total number of execution attempts recorded")
    successful_executions: int = Field(0, description="Number of successful execution attempts")
    failed_executions: int = Field(0, description="Number of failed execution attempts")
    success_rate: float = Field(0.0, ge=0.0, le=1.0, description="Ratio of successful attempts to total attempts")
    failure_rate: float = Field(0.0, ge=0.0, le=1.0, description="Ratio of failed attempts to total attempts")
    average_latency_ms: float = Field(0.0, ge=0.0, description="Mean execution duration in milliseconds")
    retry_count: int = Field(0, description="Total number of retried execution attempts")
    retry_rate: float = Field(0.0, ge=0.0, le=1.0, description="Ratio of retried executions to total executions")
    replacement_count: int = Field(0, description="Total number of replacement executions")
    replacement_rate: float = Field(
        0.0, ge=0.0, le=1.0, description="Ratio of replacement executions to failed executions or total executions"
    )
    security_violation_count: int = Field(0, description="Total number of security violations intercepted")
    security_violation_rate: float = Field(
        0.0, ge=0.0, le=1.0, description="Ratio of security violations to total executions"
    )
    recovery_attempts: int = Field(0, description="Total recovery processes triggered")
    successful_recoveries: int = Field(0, description="Number of recovery operations that successfully resolved")
    recovery_success_rate: float = Field(
        0.0, ge=0.0, le=1.0, description="Ratio of successful recoveries to total recovery attempts"
    )
    time_window_start: Optional[datetime] = Field(None, description="Start timestamp filter applied")
    time_window_end: Optional[datetime] = Field(None, description="End timestamp filter applied")


class AgentMetricsResponse(BaseModel):
    """Granular performance, reliability, trust, and risk metrics for an individual agent."""

    agent_id: str = Field(..., description="Agent UUID")
    agent_name: Optional[str] = Field(None, description="Agent human-readable name")
    agent_type: Optional[str] = Field(None, description="Agent capability type identifier")
    execution_count: int = Field(0, description="Total number of executions assigned to this agent")
    success_count: int = Field(0, description="Number of successful executions by this agent")
    failure_count: int = Field(0, description="Number of failed executions by this agent")
    success_rate: float = Field(0.0, ge=0.0, le=1.0, description="Agent empirical success rate")
    average_latency_ms: float = Field(0.0, ge=0.0, description="Agent average wall-clock latency in milliseconds")
    retry_count: int = Field(0, description="Number of retry attempts required for this agent")
    replacement_count: int = Field(0, description="Number of times this agent was replaced due to failure")
    security_violation_count: int = Field(0, description="Number of security incidents caused by this agent")
    current_trust_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Current effective trust score")
    current_risk_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Current dynamic risk score")
    time_window_start: Optional[datetime] = Field(None, description="Start timestamp filter applied")
    time_window_end: Optional[datetime] = Field(None, description="End timestamp filter applied")


class TelemetryFilterParams(BaseModel):
    """Filter parameters for querying execution telemetry."""

    agent_id: Optional[str] = None
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    status: Optional[str] = None
    outcome: Optional[str] = None
    failure_type: Optional[str] = None
    was_retry: Optional[bool] = None
    was_replacement: Optional[bool] = None
    security_violation_detected: Optional[bool] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    limit: int = Field(50, ge=1, le=500)
    offset: int = Field(0, ge=0)
