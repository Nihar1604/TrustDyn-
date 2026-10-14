"""Pydantic validation schemas for Experimental Evaluation, Benchmarking, and Research Validation."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ExperimentScenarioConfig(BaseModel):
    """Configuration defining an experimental evaluation scenario."""

    task_category: str = Field(default="RESEARCH", description="Task classification category")
    task_complexity: str = Field(default="MEDIUM", description="Estimated subtask complexity: LOW, MEDIUM, HIGH")
    required_capabilities: List[str] = Field(
        default_factory=lambda: ["research"],
        description="Required capabilities for candidate agent filtering",
    )
    number_of_agents: int = Field(default=5, ge=1, le=50, description="Number of candidate agents available")
    failure_probability: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Probability of injecting agent task failure"
    )
    timeout_probability: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Probability of injecting simulated timeout"
    )
    security_threat_probability: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Probability of injecting simulated security violation"
    )
    simulated_latency_ms: Optional[float] = Field(
        default=None, ge=0.0, description="Simulated execution latency in milliseconds"
    )
    fail_agent_ids: List[str] = Field(
        default_factory=list, description="Explicit agent IDs designated to fail deterministically"
    )
    degraded_agent_ids: List[str] = Field(
        default_factory=list, description="Agent IDs designated to exhibit degraded latency/performance"
    )

    model_config = ConfigDict(from_attributes=True)


class ExperimentCreateRequest(BaseModel):
    """Request payload to define and initialize a new benchmark experiment."""

    name: str = Field(..., min_length=1, max_length=128, description="Human-readable experiment title")
    description: Optional[str] = Field(None, description="Detailed research objective or scenario description")
    scenario_config: ExperimentScenarioConfig = Field(
        default_factory=ExperimentScenarioConfig,
        description="Scenario parameters defining agent fleet, failures, and task complexity",
    )
    strategies: List[str] = Field(
        default_factory=lambda: ["RANDOM", "ROUND_ROBIN", "CAPABILITY_ONLY", "TRUST_AWARE", "PROPOSED"],
        description="List of selection and orchestration strategies to evaluate",
    )
    random_seed: int = Field(default=42, description="Random seed ensuring deterministic reproducibility")
    number_of_runs: int = Field(default=10, ge=1, le=100, description="Number of evaluation trials per strategy")

    model_config = ConfigDict(from_attributes=True)


class ExperimentRunResponse(BaseModel):
    """Execution details for an individual trial within an experiment."""

    id: str
    experiment_id: str
    run_index: int
    strategy_name: str
    trace_id: Optional[str] = None
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    selected_agent_id: Optional[str] = None
    initial_agent_id: Optional[str] = None
    status: str
    duration_ms: float
    total_replacements: int
    security_violations: int
    trust_before: Optional[float] = None
    trust_after: Optional[float] = None
    risk_score: Optional[float] = None
    failure_injected: bool
    failure_type: Optional[str] = None
    explanation_present: bool
    metrics: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ExperimentResultResponse(BaseModel):
    """Aggregated empirical benchmark metrics for a specific strategy."""

    id: str
    experiment_id: str
    strategy_name: str
    total_trials: int
    successful_trials: int
    failed_trials: int
    success_rate: float
    wilson_ci_lower: float
    wilson_ci_upper: float
    security_violation_rate: float
    recovery_success_rate: float
    average_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    average_replacements: float
    explanation_coverage: float
    resilience_score: float
    security_score: float
    decision_overhead_ms: float
    aggregated_metrics: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ExperimentResponse(BaseModel):
    """High-level summary of an experiment including configuration and aggregated results."""

    id: str
    name: str
    description: Optional[str] = None
    scenario_config: Dict[str, Any] = Field(default_factory=dict)
    strategies: List[str] = Field(default_factory=list)
    random_seed: int
    number_of_runs: int
    status: str
    summary: Dict[str, Any] = Field(default_factory=dict)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    results: List[ExperimentResultResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ExperimentComparisonResponse(BaseModel):
    """Head-to-head comparison matrix across strategies for an experiment."""

    experiment_id: Optional[str] = None
    strategies: List[str] = Field(default_factory=list)
    metrics_comparison: Dict[str, Dict[str, float]] = Field(default_factory=dict)
    winner_by_metric: Dict[str, str] = Field(default_factory=dict)
    hypotheses_evaluation: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    summary: str

    model_config = ConfigDict(from_attributes=True)


class ExperimentReportResponse(BaseModel):
    """Complete academic research evaluation report."""

    experiment_id: str
    title: str
    generated_at: datetime
    markdown_content: str
    structured_data: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class StressJobRequest(BaseModel):
    """Configuration to initiate a background sustained load stress test."""

    tasks: int = Field(default=25, ge=5, le=250, description="Tasks per trial (default: 25)")
    concurrency: int = Field(default=5, ge=1, le=20, description="Concurrent worker count (default: 5)")
    trials: int = Field(default=1, ge=1, le=5, description="Number of stress test trials (default: 1)")
    seed: int = Field(default=42, description="Deterministic random seed")

    model_config = ConfigDict(from_attributes=True)


class StressJobResponse(BaseModel):
    """Status and telemetry for a background stress test job."""

    job_id: str
    status: str
    config: Dict[str, Any] = Field(default_factory=dict)
    result: Optional[Dict[str, Any]] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    error: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class LatestBenchmarkResponse(BaseModel):
    """Aggregated latest benchmark summary for live dashboard evaluation view."""

    timestamp: datetime
    strategies: List[str] = Field(default_factory=list)
    strategy_metrics: Dict[str, Dict[str, float]] = Field(default_factory=dict)
    security_summary: Dict[str, Any] = Field(default_factory=dict)
    consensus_summary: Dict[str, Any] = Field(default_factory=dict)
    hypotheses_evaluation: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    summary: str

    model_config = ConfigDict(from_attributes=True)
