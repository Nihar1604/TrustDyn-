"""Pydantic schemas for Workflow Execution Planning, DAG batching, and Workflow Step states."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class WorkflowCreateRequest(BaseModel):
    """Request payload to create a new workflow from an analyzed/decomposed Task."""

    task_id: str = Field(..., description="UUID of the parent decomposed task")


class WorkflowLaunchRequest(BaseModel):
    """Request payload to analyze, decompose, plan, and execute a natural-language task end-to-end."""

    title: Optional[str] = Field(None, description="Optional high-level workflow/task title")
    description: str = Field(..., min_length=3, description="Natural language task description")
    task_type: Optional[str] = Field(
        None,
        description="Optional task category (RESEARCH, CODING, DATA_ANALYSIS, SECURITY, GENERAL, MULTI_DOMAIN)",
    )
    priority: Optional[str] = Field("MEDIUM", description="Task scheduling priority: LOW, MEDIUM, HIGH, CRITICAL")
    complexity: Optional[str] = Field(None, description="Task complexity tier: LOW, MEDIUM, HIGH, CRITICAL")
    run_mode: Optional[str] = Field("live", description="Execution mode: live (Groq LLM) or mock")
    max_retries: Optional[int] = Field(2, ge=0, le=5, description="Max dynamic agent replacement retries")
    enable_consensus_on_critical: Optional[bool] = Field(
        True, description="Enable multi-agent consensus on CRITICAL steps"
    )


class WorkflowBatchSubtask(BaseModel):
    """Subtask descriptor within an execution plan batch."""

    subtask_id: str = Field(..., description="Unique subtask UUID or identifier")
    subtask_alias: Optional[str] = Field(None, description="Local DAG alias (e.g. S1, S2)")
    title: str = Field(..., description="Subtask title")
    required_capabilities: List[str] = Field(
        default_factory=list, description="Capabilities required for future agent selection"
    )
    dependencies: List[str] = Field(default_factory=list, description="Predecessor subtask IDs/aliases")
    complexity: str = Field(default="LOW", description="Subtask complexity tier")
    priority: str = Field(default="MEDIUM", description="Subtask scheduling priority")


class WorkflowBatch(BaseModel):
    """A parallel execution batch containing independent subtasks."""

    batch_number: int = Field(..., description="1-indexed topological execution level")
    subtasks: List[WorkflowBatchSubtask] = Field(
        default_factory=list, description="Subtasks that can execute concurrently"
    )


class WorkflowExecutionPlan(BaseModel):
    """Topologically ordered execution plan structured into sequential parallel batches."""

    task_id: str = Field(..., description="Parent task UUID")
    total_batches: int = Field(..., description="Total execution depth/levels")
    batches: List[WorkflowBatch] = Field(default_factory=list, description="Ordered parallel batches")


class WorkflowStepResponse(BaseModel):
    """Response schema for an individual workflow step."""

    id: str = Field(..., description="Step UUID")
    workflow_id: str = Field(..., description="Workflow UUID")
    subtask_id: str = Field(..., description="SubTask UUID")
    subtask_alias: Optional[str] = None
    batch_number: int
    status: str
    input_context: Dict[str, Any] = Field(default_factory=dict)
    output_context: Dict[str, Any] = Field(default_factory=dict)
    artifacts: List[Dict[str, Any]] = Field(default_factory=list)
    error: Optional[str] = None
    selected_agent_id: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class WorkflowStepStartRequest(BaseModel):
    """Payload to transition a step from READY to RUNNING."""

    agent_id: Optional[str] = Field(None, description="Optional agent UUID executing the step")


class WorkflowStepCompleteRequest(BaseModel):
    """Payload to transition a step from RUNNING to COMPLETED."""

    output_context: Optional[Dict[str, Any]] = Field(
        default_factory=dict, description="Results and outputs produced by the subtask"
    )
    artifacts: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Generated artifact metadata")


class WorkflowStepFailRequest(BaseModel):
    """Payload to transition a step from RUNNING to FAILED."""

    error: str = Field(..., min_length=1, description="Error message or exception details")
    details: Optional[Dict[str, Any]] = Field(default_factory=dict)


class WorkflowResponse(BaseModel):
    """Complete workflow response with nested execution plan and workflow steps."""

    id: str = Field(..., description="Workflow UUID")
    task_id: str = Field(..., description="Parent Task UUID")
    status: str
    current_batch: int
    total_batches: int
    execution_plan: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)
    failure_reason: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    steps: List[WorkflowStepResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WorkflowAdvanceResponse(BaseModel):
    """Response returned when evaluating and advancing workflow execution state."""

    workflow_id: str
    status: str
    current_batch: int
    total_batches: int
    ready_steps: List[WorkflowStepResponse] = Field(default_factory=list)
    completed_steps: List[WorkflowStepResponse] = Field(default_factory=list)
    blocked_steps: List[WorkflowStepResponse] = Field(default_factory=list)
    is_completed: bool = False
    is_failed: bool = False
