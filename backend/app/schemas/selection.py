"""Pydantic schemas for Agent Selection requests, multi-factor utility breakdowns, candidate rankings,
and research metrics."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CandidateScoreBreakdown(BaseModel):
    """Detailed breakdown of individual normalized component scores."""

    trust: float = Field(..., description="Raw trust score T(A)")
    trust_confidence: float = Field(..., description="Estimation sample confidence")
    effective_trust: float = Field(..., description="Confidence-weighted effective trust")
    capability: float = Field(..., description="Normalized capability matching ratio")
    success_rate: float = Field(..., description="Historical smoothed task success rate")
    security: float = Field(..., description="Security compliance score")
    latency: float = Field(..., description="Normalized latency SLA score")
    cost: float = Field(..., description="Normalized computational/resource efficiency")
    availability: float = Field(..., description="Availability status rating")
    risk_score: Optional[float] = Field(default=0.0, description="Normalized agent risk score")
    risk_penalty: Optional[float] = Field(default=0.0, description="Penalty deducted from utility score for risk")
    final_utility: float = Field(..., description="Weighted composite utility score")


class AgentCandidateEvaluation(BaseModel):
    """Evaluation result and eligibility status for an individual candidate agent."""

    agent_id: str = Field(..., description="Agent UUID")
    agent_name: str = Field(..., description="Agent display name")
    agent_type: str = Field(..., description="Specialization domain")
    eligible: bool = Field(..., description="Whether the agent satisfies all hard eligibility constraints")
    utility_score: Optional[float] = Field(None, description="Calculated multi-factor utility score if eligible")
    breakdown: Optional[CandidateScoreBreakdown] = Field(None, description="Component score breakdown")
    rejection_reasons: List[str] = Field(
        default_factory=list, description="Explicit reasons for rejection if ineligible"
    )
    explanation: Optional[str] = Field(None, description="Detailed explanation of candidate score and suitability")

    model_config = ConfigDict(from_attributes=True)


class AgentSelectionRequest(BaseModel):
    """Request payload for ranking or dynamically selecting candidate agents."""

    workflow_id: Optional[str] = Field(None, description="Optional associated workflow UUID")
    workflow_step_id: Optional[str] = Field(None, description="Optional associated workflow step UUID")
    required_capabilities: List[str] = Field(default_factory=list, description="Set of required capabilities to match")
    task_type: Optional[str] = Field(default="GENERAL", description="Task classification category")
    task_priority: Optional[str] = Field(default="MEDIUM", description="Task priority (LOW, MEDIUM, HIGH, URGENT)")
    priority: Optional[str] = Field(None, description="Alias for task_priority")
    task_complexity: Optional[str] = Field(
        default="LOW", description="Task complexity tier (LOW, MEDIUM, HIGH, CRITICAL)"
    )
    complexity: Optional[str] = Field(None, description="Alias for task_complexity")
    policy: Optional[str] = Field(None, description="Optional explicit selection policy override")
    max_latency_ms: Optional[float] = Field(None, ge=0.0, description="Optional hard maximum SLA latency in ms")
    max_cost: Optional[float] = Field(None, ge=0.0, description="Optional cost ceiling")
    security_required: Optional[bool] = Field(
        default=False, description="Whether strict TRUSTED security status is mandated"
    )
    min_trust: Optional[float] = Field(None, ge=0.0, le=1.0, description="Optional custom minimum trust floor")
    excluded_agent_ids: List[str] = Field(
        default_factory=list,
        description="List of agent UUIDs to exclude from candidate evaluation (e.g. for dynamic retry replacement)",
    )

    def get_effective_priority(self) -> str:
        """Resolve effective priority taking alias into account."""
        return (self.priority or self.task_priority or "MEDIUM").upper()

    def get_effective_complexity(self) -> str:
        """Resolve effective complexity taking alias into account."""
        return (self.complexity or self.task_complexity or "LOW").upper()


class AgentSelectionResult(BaseModel):
    """Response returned when an optimal agent is selected and assigned."""

    selected_agent_id: str = Field(..., description="Selected agent UUID")
    selected_agent_name: str = Field(..., description="Selected agent display name")
    utility_score: float = Field(..., description="Winning multi-factor utility score")
    selection_reason: str = Field(..., description="Human-readable explanation of the selection decision")
    selection_policy: Optional[str] = Field(default="BALANCED", description="Policy applied during selection")
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    candidates: List[AgentCandidateEvaluation] = Field(default_factory=list)
    ranking: List[AgentCandidateEvaluation] = Field(default_factory=list)
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class AgentRankingResponse(BaseModel):
    """Response containing ranked candidates without making an assignment."""

    total_candidates: int = Field(..., description="Total candidate agents evaluated")
    eligible_candidates: int = Field(..., description="Number of candidate agents that passed eligibility filters")
    ranked_candidates: List[AgentCandidateEvaluation] = Field(
        default_factory=list, description="Ranked list of candidates ordered by utility score"
    )


class AgentSelectionExplanationResponse(BaseModel):
    """Response explaining how an agent was evaluated against specific task requirements."""

    agent_id: str
    agent_name: str
    evaluation: AgentCandidateEvaluation


class AgentScoreResponse(BaseModel):
    """Current selection and trust metrics for an individual agent."""

    agent_id: str
    agent_name: str
    agent_type: str
    status: str
    availability: str
    security_status: str
    trust_score: float
    effective_trust: float
    confidence: float
    success_rate: float
    average_latency: float
    cost_score: float
    availability_score: float

    model_config = ConfigDict(from_attributes=True)


class ResearchSelectionMetrics(BaseModel):
    """Research evaluation metrics aggregated across selection decisions."""

    total_selections: int = Field(..., description="Total number of selection events recorded")
    average_utility_score: float = Field(..., description="Mean utility score of winning agents")
    average_trust_of_selected_agents: float = Field(..., description="Mean trust score of winning agents")
    average_selection_latency_ms: float = Field(..., description="Estimated average selection evaluation duration")
    fallback_rate: float = Field(default=0.0, description="Rate of selection fallback events")
