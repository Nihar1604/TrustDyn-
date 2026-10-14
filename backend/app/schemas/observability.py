"""Pydantic schemas for Unified Observability, Explainability, and Runtime Traces."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TraceEventResponse(BaseModel):
    """Schema representing an individual chronological event within an execution trace."""

    id: str = Field(..., description="Event UUID")
    trace_id: str = Field(..., description="Parent ExecutionTrace UUID")
    event_type: str = Field(..., description="Categorical event taxonomy code")
    severity: str = Field(..., description="Severity level: INFO, WARNING, ERROR, CRITICAL")
    timestamp: datetime = Field(..., description="Timestamp when event occurred")
    agent_id: Optional[str] = Field(None, description="Target agent UUID if applicable")
    workflow_id: Optional[str] = Field(None, description="Associated Workflow UUID")
    workflow_step_id: Optional[str] = Field(None, description="Associated WorkflowStep UUID")
    task_id: Optional[str] = Field(None, description="Associated Task UUID")
    decision_record_id: Optional[str] = Field(None, description="Associated Decision Record UUID")
    event_message: str = Field(..., description="Human-readable event explanation")
    duration_ms: Optional[float] = Field(None, description="Elapsed execution time for timed events")
    event_metadata: Dict[str, Any] = Field(default_factory=dict, description="Structured event payload")

    model_config = ConfigDict(from_attributes=True)


class ExecutionTraceResponse(BaseModel):
    """Comprehensive schema representing a complete execution trace."""

    id: str = Field(..., description="Trace UUID")
    task_id: Optional[str] = Field(None, description="Associated Task UUID")
    subtask_id: Optional[str] = Field(None, description="Associated SubTask UUID")
    workflow_id: Optional[str] = Field(None, description="Associated Workflow UUID")
    workflow_step_id: Optional[str] = Field(None, description="Associated WorkflowStep UUID")
    selected_agent_id: Optional[str] = Field(None, description="Winning selected agent UUID")
    initial_agent_id: Optional[str] = Field(None, description="Originally selected agent UUID before replacements")
    decision_record_id: Optional[str] = Field(None, description="AgentDecisionRecord UUID")
    telemetry_id: Optional[str] = Field(None, description="ExecutionTelemetry UUID")
    recovery_event_id: Optional[str] = Field(None, description="RecoveryEvent UUID")
    security_event_id: Optional[str] = Field(None, description="SecurityEvent UUID")
    status: str = Field(..., description="Trace lifecycle status")
    final_outcome: Optional[str] = Field(None, description="Final execution outcome")
    enforced_action: Optional[str] = Field(None, description="Enforced RuntimeAction directive")
    total_duration_ms: Optional[float] = Field(None, description="Total orchestration latency in ms")
    execution_duration_ms: Optional[float] = Field(None, description="Raw agent execution latency in ms")
    started_at: datetime = Field(..., description="Trace start timestamp")
    completed_at: Optional[datetime] = Field(None, description="Trace completion timestamp")
    candidate_count: int = Field(0, description="Total candidate agents evaluated")
    eligible_count: int = Field(0, description="Total candidates satisfying hard constraints")
    rejection_count: int = Field(0, description="Candidates rejected by policy or constraints")
    replacement_count: int = Field(0, description="Total replacement iterations performed")
    trust_score_before: Optional[float] = Field(None, description="Agent trust score before execution")
    trust_score_after: Optional[float] = Field(None, description="Agent trust score after feedback")
    trust_delta: Optional[float] = Field(None, description="Net shift in trust score")
    risk_score: Optional[float] = Field(None, description="Dynamic risk assessment score")
    risk_level: Optional[str] = Field(None, description="Risk classification level")
    adaptive_performance_score: Optional[float] = Field(None, description="Historical domain performance score")
    explanation_summary: Optional[str] = Field(None, description="Human-readable decision explanation")
    explanation_details: Dict[str, Any] = Field(default_factory=dict, description="Structured factor breakdown")
    trace_metadata: Dict[str, Any] = Field(default_factory=dict, description="Diagnostic metadata")

    model_config = ConfigDict(from_attributes=True)


class ExecutionTraceSummaryResponse(BaseModel):
    """Aggregated, UI-optimized summary of an execution trace with event timeline."""

    trace_id: str = Field(..., description="Trace UUID")
    task_id: Optional[str] = None
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    status: str = Field(..., description="Trace status")
    final_outcome: Optional[str] = Field(None, description="Final outcome: SUCCESS, FAILURE, TIMEOUT, etc.")
    total_duration_ms: Optional[float] = Field(None, description="Total orchestration duration in ms")
    selected_agent_id: Optional[str] = None
    selected_agent_name: Optional[str] = None
    candidate_count: int = 0
    rejection_count: int = 0
    replacement_count: int = 0
    decision_state: Optional[str] = None
    enforced_action: Optional[str] = None
    trust_score_before: Optional[float] = None
    trust_score_after: Optional[float] = None
    trust_delta: Optional[float] = None
    risk_score: Optional[float] = None
    risk_level: Optional[str] = None
    adaptive_performance_score: Optional[float] = None
    security_event_count: int = Field(0, description="Count of security alerts during this trace")
    explanation_summary: Optional[str] = None
    explanation_details: Dict[str, Any] = Field(default_factory=dict)
    timeline: List[TraceEventResponse] = Field(default_factory=list, description="Ordered event timeline")

    model_config = ConfigDict(from_attributes=True)


class AgentExecutionHistoryResponse(BaseModel):
    """Historical execution summary for an individual agent."""

    agent_id: str = Field(..., description="Target Agent UUID")
    agent_name: str = Field(..., description="Target Agent display name")
    total_traces: int = Field(0, description="Total traces where agent was selected")
    successful_executions: int = Field(0, description="Count of successful trace outcomes")
    failed_executions: int = Field(0, description="Count of failed trace outcomes")
    average_duration_ms: float = Field(0.0, description="Mean execution duration in ms")
    recent_traces: List[ExecutionTraceResponse] = Field(default_factory=list, description="Recent execution traces")

    model_config = ConfigDict(from_attributes=True)


class ObservabilityStatisticsResponse(BaseModel):
    """System-wide execution, explainability, and observability aggregate statistics."""

    total_traces: int = Field(..., description="Total execution traces logged")
    successful_executions: int = Field(..., description="Total successful executions")
    failed_executions: int = Field(..., description="Total failed executions")
    timeout_count: int = Field(0, description="Total timeout occurrences")
    security_violation_count: int = Field(0, description="Total security violations intercepted")
    replacement_count: int = Field(0, description="Total agent replacements triggered")
    average_execution_latency_ms: float = Field(..., description="Average task execution duration in ms")
    decision_approval_rate: float = Field(..., description="Ratio of approved decisions")
    decision_rejection_rate: float = Field(..., description="Ratio of rejected decisions")
    decision_defer_rate: float = Field(..., description="Ratio of deferred decisions")
    success_rate: float = Field(..., description="Overall execution success rate (0.0 - 1.0)")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)
