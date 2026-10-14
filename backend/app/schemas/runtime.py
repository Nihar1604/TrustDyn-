"""Pydantic schemas for Trust-Aware Runtime Step Execution, Execution Attempts, and Recovery."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class StepExecutionRequest(BaseModel):
    """Configuration and override options for executing a workflow step."""

    max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
        description="Maximum replacement retry attempts permitted if the initial agent fails",
    )
    task_priority: Optional[str] = Field(
        default=None,
        description="Optional priority override for selection policy derivation",
    )
    task_complexity: Optional[str] = Field(
        default=None,
        description="Optional complexity override for trust thresholds and policy weights",
    )
    policy: Optional[str] = Field(
        default=None,
        description="Explicit selection policy override (e.g. BALANCED, CRITICAL_SECURITY, LATENCY_SENSITIVE)",
    )
    security_required: Optional[bool] = Field(
        default=False,
        description="Mandate TRUSTED security status clearance for executing agents",
    )
    input_context_override: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional additional runtime context injected into the executing agent",
    )
    excluded_agent_ids: Optional[List[str]] = Field(
        default=None,
        description="Optional list of agent IDs to exclude from selection during recovery",
    )
    trace_id: Optional[str] = Field(
        default=None,
        description="Optional correlation trace UUID linking this execution to an end-to-end observability trace",
    )
    enable_consensus: Optional[bool] = Field(
        default=False,
        description="Enable multi-agent consensus verification for this step",
    )
    consensus_protocol: Optional[str] = Field(
        default="TRUST_WEIGHTED",
        description="Consensus protocol: MAJORITY_VOTE, TRUST_WEIGHTED, UNANIMOUS, BYZANTINE_FAULT_TOLERANT",
    )
    consensus_threshold: Optional[float] = Field(
        default=0.60,
        ge=0.0,
        le=1.0,
        description="Consensus agreement threshold required to pass",
    )
    enable_dynamic_provisioning: Optional[bool] = Field(
        default=False,
        description="Enable dynamic provisioning of replacement agents when the eligible pool is exhausted",
    )
    fault_rules: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Optional deterministic fault injection rules for controlled resilience testing",
    )

    model_config = ConfigDict(from_attributes=True)


class StepExecutionAttemptResponse(BaseModel):
    """Detailed record of a single execution attempt by an assigned agent."""

    id: str = Field(..., description="Unique attempt record UUID")
    workflow_id: str = Field(..., description="Parent workflow UUID")
    workflow_step_id: str = Field(..., description="Target workflow step UUID")
    agent_id: str = Field(..., description="Executing agent UUID")
    agent_name: Optional[str] = Field(None, description="Executing agent name")
    attempt_number: int = Field(..., description="Sequential attempt index (1-based)")
    status: str = Field(..., description="Attempt outcome: SUCCESS, FAILED, TIMEOUT, SECURITY_VIOLATION")
    started_at: Optional[datetime] = Field(None, description="Start timestamp")
    completed_at: Optional[datetime] = Field(None, description="Completion timestamp")
    execution_time_ms: float = Field(0.0, description="Measured execution duration in ms")
    trust_score_before: float = Field(0.0, description="Effective trust score before execution")
    trust_score_after: float = Field(0.0, description="Effective trust score after feedback observation")
    error: Optional[str] = Field(None, description="Error message if attempt failed")
    output: Dict[str, Any] = Field(default_factory=dict, description="Agent execution output")
    selection_snapshot: Dict[str, Any] = Field(
        default_factory=dict, description="Selection breakdown snapshot for this attempt"
    )

    model_config = ConfigDict(from_attributes=True)


class StepExecutionResult(BaseModel):
    """Comprehensive outcome of executing a workflow step via the Trust-Aware Runtime Orchestrator."""

    workflow_id: str = Field(..., description="Parent workflow UUID")
    workflow_step_id: str = Field(..., description="Executed workflow step UUID")
    subtask_id: str = Field(..., description="Target subtask UUID")
    subtask_title: Optional[str] = Field(None, description="Human-readable subtask title")
    status: str = Field(..., description="Final workflow step status (COMPLETED or FAILED)")
    selected_agent_id: Optional[str] = Field(None, description="UUID of the winning/final executing agent")
    selected_agent_name: Optional[str] = Field(None, description="Name of the winning/final executing agent")
    total_attempts: int = Field(1, description="Total number of execution attempts conducted")
    recovered: bool = Field(
        default=False,
        description="True if an initial agent failed and task was successfully completed by a replacement agent",
    )
    failed_agents: List[str] = Field(
        default_factory=list,
        description="List of agent UUIDs that failed during prior attempts for this step",
    )
    execution_time_ms: float = Field(0.0, description="Cumulative execution time across attempts in ms")
    trust_before: Optional[float] = Field(None, description="Initial trust score of winning agent before execution")
    trust_after: Optional[float] = Field(None, description="Final updated trust score of winning agent after execution")
    selection_reason: Optional[str] = Field(None, description="Explanation for selecting the final agent")
    selection_snapshot: Optional[Dict[str, Any]] = Field(
        default=None, description="Candidate evaluation breakdown snapshot"
    )
    output: Dict[str, Any] = Field(default_factory=dict, description="Final consolidated step output")
    artifacts: List[Dict[str, Any]] = Field(
        default_factory=list, description="List of generated persistent artifact dictionaries"
    )
    error: Optional[str] = Field(None, description="Error message if step ultimately failed after all retries")
    attempts: List[StepExecutionAttemptResponse] = Field(
        default_factory=list, description="Chronological audit records of all execution attempts"
    )
    trace_id: Optional[str] = Field(default=None, description="Associated execution trace UUID")
    consensus_session_id: Optional[str] = Field(
        default=None, description="Associated consensus session UUID if multi-agent consensus was performed"
    )

    model_config = ConfigDict(from_attributes=True)
