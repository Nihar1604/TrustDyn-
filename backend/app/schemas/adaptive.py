"""Pydantic schemas for Adaptive Learning, Historical Performance Intelligence, and Recommendations."""

from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class PerformanceProfileResponse(BaseModel):
    """Schema for individual AgentPerformanceProfile records."""

    id: str = Field(..., description="Unique profile UUID")
    agent_id: str = Field(..., description="Associated Agent UUID")
    task_category: str = Field(..., description="Task category domain ('OVERALL', 'RESEARCH', etc.)")
    capability: str = Field(..., description="Specific capability domain ('OVERALL', 'coding', etc.)")
    total_executions: int = Field(..., description="Total execution attempts")
    successful_executions: int = Field(..., description="Number of successful execution attempts")
    failed_executions: int = Field(..., description="Number of failed execution attempts")
    timeout_count: int = Field(..., description="Number of timeout occurrences")
    security_violation_count: int = Field(..., description="Number of security violations")
    retry_count: int = Field(..., description="Number of retries triggered")
    replacement_count: int = Field(..., description="Number of agent replacements")
    average_latency_ms: float = Field(..., description="Average latency in milliseconds")
    historical_success_rate: float = Field(..., description="Empirical success rate [0, 1]")
    historical_failure_rate: float = Field(..., description="Empirical failure rate [0, 1]")
    historical_security_rate: float = Field(..., description="Empirical security compliance rate [0, 1]")
    historical_recovery_rate: float = Field(..., description="Empirical recovery success rate [0, 1]")
    historical_efficiency_score: float = Field(..., description="Resource & token efficiency score [0, 1]")
    performance_score: float = Field(..., description="Multi-factor time-weighted performance score [0, 1]")
    trend_score: float = Field(..., description="Delta between recent performance and historical baseline")
    trend_status: str = Field(..., description="Trajectory status: IMPROVING, STABLE, DEGRADING, SEVERELY_DEGRADING")
    confidence: float = Field(..., description="Statistical confidence score [0, 1]")
    last_execution_at: Optional[datetime] = Field(None, description="Timestamp of most recent execution")
    created_at: datetime = Field(..., description="Profile creation timestamp")
    updated_at: datetime = Field(..., description="Profile last update timestamp")

    model_config = ConfigDict(from_attributes=True)


class AgentTrendResponse(BaseModel):
    """Schema representing an agent's performance trajectory and degradation diagnosis."""

    agent_id: str = Field(..., description="Agent UUID")
    agent_name: str = Field(..., description="Agent Name")
    overall_performance_score: float = Field(..., description="Overall time-weighted performance score [0, 1]")
    historical_confidence: float = Field(..., description="Statistical confidence score [0, 1]")
    trend_score: float = Field(..., description="Performance delta (recent - historical baseline)")
    trend_status: str = Field(..., description="Trend classification: IMPROVING, STABLE, DEGRADING, SEVERELY_DEGRADING")
    recent_executions_count: int = Field(..., description="Number of executions in recent trend window")
    recent_success_rate: float = Field(..., description="Success rate across recent executions [0, 1]")
    recent_average_latency_ms: float = Field(..., description="Average latency across recent executions (ms)")
    historical_baseline_score: float = Field(..., description="Baseline historical performance score [0, 1]")
    explanation: str = Field(..., description="Explainable diagnostic summary")


class TaskCategoryPerformanceItem(BaseModel):
    """Performance breakdown for a single task category."""

    task_category: str = Field(..., description="Task category name")
    performance_score: float = Field(..., description="Category-specific performance score [0, 1]")
    success_rate: float = Field(..., description="Category-specific success rate [0, 1]")
    total_executions: int = Field(..., description="Total executions for this category")
    average_latency_ms: float = Field(..., description="Average latency for this category (ms)")
    confidence: float = Field(..., description="Statistical confidence score [0, 1]")


class AgentTaskPerformanceResponse(BaseModel):
    """Categorical performance breakdown for an agent across all task domains."""

    agent_id: str = Field(..., description="Agent UUID")
    agent_name: str = Field(..., description="Agent Name")
    categories: List[TaskCategoryPerformanceItem] = Field(default_factory=list, description="Performance per category")


class AdaptiveRecommendationRequest(BaseModel):
    """Request payload to retrieve explainable agent recommendations based on historical intelligence."""

    task_category: Optional[str] = Field(None, description="Task category (e.g. RESEARCH, CODING, DATA_ANALYSIS)")
    required_capabilities: Optional[List[str]] = Field(default_factory=list, description="Required capabilities")
    task_id: Optional[str] = Field(None, description="Optional Task UUID")
    subtask_id: Optional[str] = Field(None, description="Optional SubTask UUID")
    workflow_id: Optional[str] = Field(None, description="Optional Workflow UUID")
    limit: int = Field(5, ge=1, le=50, description="Max recommendations to return")


class AgentRecommendationItem(BaseModel):
    """Individual agent recommendation item with explainability metrics."""

    agent_id: str = Field(..., description="Agent UUID")
    agent_name: str = Field(..., description="Agent Name")
    agent_type: str = Field(..., description="Agent Type")
    recommendation_tier: str = Field(
        ..., description="Recommendation tier: HIGHLY_RECOMMENDED, RECOMMENDED, NEUTRAL, DEGRADED, DISQUALIFIED"
    )
    historical_score: float = Field(..., description="Historical performance score [0, 1]")
    historical_confidence: float = Field(..., description="Historical confidence [0, 1]")
    task_category_score: float = Field(..., description="Task category-specific performance score [0, 1]")
    current_trust: float = Field(..., description="Current trust score [0, 1]")
    current_risk: float = Field(..., description="Current risk score [0, 1]")
    trend_status: str = Field(..., description="Trajectory status: IMPROVING, STABLE, DEGRADING, SEVERELY_DEGRADING")
    success_rate: float = Field(..., description="Overall empirical success rate [0, 1]")
    total_executions: int = Field(..., description="Total executions on record")
    reason: str = Field(..., description="Deterministic explainability rationale")


class AdaptiveRecommendationResponse(BaseModel):
    """Response payload containing ranked agent recommendations."""

    task_category: Optional[str] = Field(None, description="Evaluated task category")
    required_capabilities: List[str] = Field(default_factory=list, description="Evaluated capabilities")
    recommendations: List[AgentRecommendationItem] = Field(default_factory=list, description="Ranked recommendations")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Evaluation timestamp")


class AgentLeaderboardEntry(BaseModel):
    """Single leaderboard entry for top-performing agents."""

    rank: int = Field(..., description="Leaderboard rank (1-based)")
    agent_id: str = Field(..., description="Agent UUID")
    agent_name: str = Field(..., description="Agent Name")
    agent_type: str = Field(..., description="Agent Type")
    task_category: str = Field(..., description="Task category domain")
    performance_score: float = Field(..., description="Performance score [0, 1]")
    success_rate: float = Field(..., description="Success rate [0, 1]")
    total_executions: int = Field(..., description="Total executions on record")
    average_latency_ms: float = Field(..., description="Average latency in milliseconds")
    confidence: float = Field(..., description="Statistical confidence [0, 1]")
    trend_status: str = Field(..., description="Trajectory status")


class LeaderboardResponse(BaseModel):
    """Response payload for domain-specific agent leaderboards."""

    task_category: str = Field(..., description="Task category evaluated")
    total_agents: int = Field(..., description="Total agents evaluated")
    entries: List[AgentLeaderboardEntry] = Field(default_factory=list, description="Leaderboard ranking entries")
