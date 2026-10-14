"""Pydantic schemas for the Unified Intelligent Decision & Policy Engine."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DecisionComponentScores(BaseModel):
    """Detailed mathematical breakdown of individual normalized component scores."""

    trust: float = Field(..., description="Raw trust score T(A)")
    trust_confidence: float = Field(..., description="Trust sample confidence")
    effective_trust: float = Field(..., description="Confidence-weighted effective trust")
    historical_performance: float = Field(..., description="Adaptive historical performance score")
    adaptive_confidence: float = Field(..., description="Adaptive intelligence sample confidence")
    effective_performance: float = Field(..., description="Confidence-weighted effective domain performance")
    capability_match: float = Field(..., description="Normalized capability matching ratio")
    latency_score: float = Field(..., description="Normalized latency SLA score")
    resource_efficiency: float = Field(..., description="Normalized resource/cost efficiency")
    availability: float = Field(..., description="Availability rating (1.0 or 0.0)")
    risk_score: float = Field(..., description="Dynamic multi-factor risk score")
    risk_penalty: float = Field(..., description="Deduction applied for risk")
    degradation_penalty: float = Field(..., description="Deduction applied for degradation trajectory")
    utility_score: float = Field(..., description="Final composite utility score")


class CandidateDecisionEvaluation(BaseModel):
    """Evaluation result for an individual candidate agent against unified policy."""

    agent_id: str = Field(..., description="Agent UUID")
    agent_name: str = Field(..., description="Agent display name")
    agent_type: Optional[str] = Field(default="GENERAL", description="Specialization domain")
    eligible: bool = Field(..., description="Whether the agent satisfies all hard constraints")
    decision_state: str = Field(..., description="Candidate decision state (APPROVE, APPROVE_WITH_WARNING, REJECT)")
    policy_status: str = Field(..., description="Candidate policy compliance status")
    utility_score: Optional[float] = Field(None, description="Calculated multi-factor utility score if eligible")
    component_scores: Optional[DecisionComponentScores] = Field(None, description="Component score breakdown")
    reason_codes: List[str] = Field(default_factory=list, description="Categorical reason codes")
    rejection_reasons: List[str] = Field(
        default_factory=list, description="Explicit reasons for rejection if ineligible"
    )
    warnings: List[str] = Field(default_factory=list, description="Non-critical operational warnings")
    explanation: str = Field(..., description="Human-readable evaluation summary")
    ml_advisory: Optional[Dict[str, Any]] = Field(
        default=None, description="Optional advisory ML predictive intelligence metrics"
    )

    model_config = ConfigDict(from_attributes=True)


class DecisionEvaluationRequest(BaseModel):
    """Request payload to evaluate candidates and produce an orchestration decision."""

    task_id: Optional[str] = Field(None, description="Associated Task UUID")
    task_type: Optional[str] = Field(default="GENERAL", description="Task classification category")
    task_category: Optional[str] = Field(default="GENERAL", description="Domain category (RESEARCH, CODING, etc.)")
    task_complexity: Optional[str] = Field(
        default="LOW", description="Task complexity tier (LOW, MEDIUM, HIGH, CRITICAL)"
    )
    required_capabilities: List[str] = Field(default_factory=list, description="Mandatory capabilities required")
    workflow_id: Optional[str] = Field(None, description="Associated Workflow UUID")
    workflow_step_id: Optional[str] = Field(None, description="Associated WorkflowStep UUID")
    candidate_agent_ids: Optional[List[str]] = Field(None, description="Optional explicit candidate agent UUID filter")
    excluded_agent_ids: List[str] = Field(default_factory=list, description="Agent UUIDs to exclude from selection")
    max_latency_ms: Optional[float] = Field(None, ge=0.0, description="Maximum SLA latency ceiling in ms")
    security_required: Optional[bool] = Field(
        default=False, description="Whether strict TRUSTED security status is mandated"
    )
    min_trust: Optional[float] = Field(None, ge=0.0, le=1.0, description="Optional custom trust floor")
    persist_trace: Optional[bool] = Field(default=True, description="Whether to persist the decision record to DB")


class DecisionEvaluationResponse(BaseModel):
    """Explainable response returned by the Unified Decision Engine."""

    decision: str = Field(..., description="Winning decision outcome state")
    policy_status: str = Field(..., description="Overall policy compliance status")
    selected_agent_id: Optional[str] = Field(None, description="Selected agent UUID")
    selected_agent_name: Optional[str] = Field(None, description="Selected agent display name")
    confidence: float = Field(..., description="Decision statistical confidence")
    decision_score: float = Field(..., description="Winning composite utility score")
    component_scores: Optional[DecisionComponentScores] = Field(None, description="Winning candidate component scores")
    reasons: List[str] = Field(default_factory=list, description="Human-readable selection rationale")
    reason_codes: List[str] = Field(default_factory=list, description="Categorical reason codes")
    warnings: List[str] = Field(default_factory=list, description="Operational warnings")
    alternatives: List[CandidateDecisionEvaluation] = Field(
        default_factory=list, description="Ranked alternative candidates"
    )
    rejected_candidates: List[CandidateDecisionEvaluation] = Field(
        default_factory=list, description="Ineligible candidates"
    )
    candidate_count: int = Field(..., description="Total candidates evaluated")
    eligible_count: int = Field(..., description="Total candidates satisfying hard constraints")
    decision_record_id: Optional[str] = Field(None, description="Persisted AgentDecisionRecord UUID")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Evaluation timestamp")

    model_config = ConfigDict(from_attributes=True)


class EnforcementResult(BaseModel):
    """Enforcement result mapping a decision outcome to a concrete runtime directive."""

    action: str = Field(
        ...,
        description="Actionable runtime directive: EXECUTE, EXECUTE_WITH_WARNING, DEFER, REJECT, REPLACE",
    )
    target_agent_id: Optional[str] = Field(None, description="Target agent UUID to execute if approved")
    target_agent_name: Optional[str] = Field(None, description="Target agent display name")
    decision_state: str = Field(..., description="Decision outcome state")
    policy_status: str = Field(..., description="Policy compliance status")
    should_execute: bool = Field(..., description="Whether execution may proceed")
    should_replace: bool = Field(..., description="Whether dynamic replacement should be triggered")
    should_defer: bool = Field(..., description="Whether execution is deferred")
    warnings: List[str] = Field(default_factory=list, description="Warnings to attach to execution telemetry")
    reason: str = Field(..., description="Enforcement rationale")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Diagnostic enforcement metadata")


class DecisionFeedbackRequest(BaseModel):
    """Request payload to report the real-world execution outcome of an authorized decision."""

    execution_outcome: str = Field(
        ...,
        description="Execution outcome: SUCCESS, FAILURE, TIMEOUT, SECURITY_VIOLATION, DEFERRED, REJECTED",
    )
    actual_duration_ms: Optional[float] = Field(None, ge=0.0, description="Actual execution latency in ms")
    error_message: Optional[str] = Field(None, description="Error message if execution failed")
    was_replacement: Optional[bool] = Field(default=False, description="Whether execution was a replacement")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional feedback diagnostics")


class DecisionFeedbackResponse(BaseModel):
    """Response payload confirming closed-loop decision feedback ingestion."""

    decision_id: str = Field(..., description="Decision record UUID")
    agent_id: Optional[str] = Field(None, description="Executing agent UUID")
    enforced_action: Optional[str] = Field(None, description="Enforced runtime action")
    execution_outcome: Optional[str] = Field(None, description="Recorded execution outcome")
    actual_duration_ms: Optional[float] = Field(None, description="Execution duration in ms")
    feedback_recorded: bool = Field(..., description="Whether feedback was successfully recorded")
    feedback_recorded_at: Optional[datetime] = Field(None, description="Feedback timestamp")
    decision_accuracy: Optional[float] = Field(None, description="Decision accuracy rating (1.0 or 0.0)")
    message: str = Field(..., description="Summary confirmation message")

    model_config = ConfigDict(from_attributes=True)


class DecisionEffectivenessResponse(BaseModel):
    """Aggregate statistical metrics evaluating the predictive accuracy of the Unified Decision Engine."""

    total_decisions: int = Field(..., description="Total decisions evaluated")
    approved_count: int = Field(..., description="Total APPROVE decisions")
    approved_with_warning_count: int = Field(..., description="Total APPROVE_WITH_WARNING decisions")
    deferred_count: int = Field(..., description="Total DEFER decisions")
    rejected_count: int = Field(..., description="Total REJECT decisions")
    replacement_count: int = Field(..., description="Total REQUIRE_REPLACEMENT decisions")
    total_feedback_recorded: int = Field(..., description="Decisions with closed-loop feedback recorded")
    successful_outcomes: int = Field(..., description="Successful executions following approval")
    failed_outcomes: int = Field(..., description="Failed executions following approval")
    timeout_outcomes: int = Field(..., description="Timeout executions following approval")
    security_violation_outcomes: int = Field(..., description="Security violations following approval")
    decision_success_rate: float = Field(
        ..., description="Ratio of successful executions to total executed approved decisions"
    )
    average_decision_score: float = Field(..., description="Average composite utility score")
    average_confidence: float = Field(..., description="Average statistical confidence")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Metrics timestamp")


class DecisionRecordResponse(BaseModel):
    """Schema for querying historical decision audit records."""

    id: str = Field(..., description="Decision record UUID")
    task_id: Optional[str] = None
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    selected_agent_id: Optional[str] = None
    decision: str = Field(..., description="Decision outcome state")
    policy_status: str = Field(..., description="Policy status")
    decision_score: float = Field(..., description="Composite decision score")
    confidence: float = Field(..., description="Confidence score")
    candidate_count: int = Field(..., description="Candidate count")
    eligible_count: int = Field(..., description="Eligible candidate count")
    enforced_action: Optional[str] = None
    execution_outcome: Optional[str] = None
    actual_duration_ms: Optional[float] = None
    feedback_recorded: bool = False
    feedback_recorded_at: Optional[datetime] = None
    reason_codes: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    explanation: Optional[str] = None
    component_scores: Dict[str, Any] = Field(default_factory=dict)
    policy_snapshot: Dict[str, Any] = Field(default_factory=dict)
    feedback_metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(..., description="Audit record creation timestamp")

    model_config = ConfigDict(from_attributes=True)
