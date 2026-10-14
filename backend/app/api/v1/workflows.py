"""API v1 routes for Workflow Planning, DAG Execution batches, and Workflow Step State tracking."""

from typing import List, Optional

from app.core.database import get_db
from app.schemas.workflow import (
    WorkflowAdvanceResponse,
    WorkflowCreateRequest,
    WorkflowResponse,
    WorkflowStepCompleteRequest,
    WorkflowStepFailRequest,
    WorkflowStepResponse,
    WorkflowStepStartRequest,
)
from app.services.workflow_service import workflow_service
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.get(
    "",
    response_model=List[WorkflowResponse],
    summary="List workflows",
    description="Retrieve execution workflows with optional status/task_id filters and pagination.",
)
async def list_workflows(
    task_id: Optional[str] = Query(None, description="Filter by parent task UUID"),
    status: Optional[str] = Query(None, description="Filter by workflow status"),
    skip: int = Query(0, ge=0, description="Pagination skip offset"),
    limit: int = Query(50, ge=1, le=100, description="Max workflows to return"),
    db: Session = Depends(get_db),
):
    """List workflows with filtering and pagination."""
    return workflow_service.list_workflows(db=db, task_id=task_id, status=status, skip=skip, limit=limit)


@router.post(
    "",
    response_model=WorkflowResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create workflow execution plan",
    description="Generate a topologically ordered DAG execution plan and persist workflow with steps.",
)
async def create_workflow(
    request: WorkflowCreateRequest,
    db: Session = Depends(get_db),
):
    """Create a workflow plan for a decomposed task."""
    return workflow_service.create_workflow(db=db, task_id=request.task_id)


@router.get(
    "/{workflow_id}",
    response_model=WorkflowResponse,
    summary="Get workflow details and steps",
    description="Retrieve workflow execution status, current batch, and step details.",
)
async def get_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve full workflow state by ID."""
    return workflow_service.get_workflow_or_404(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/start",
    response_model=WorkflowResponse,
    summary="Start workflow execution",
    description="Transition workflow to RUNNING and mark root subtasks READY for execution.",
)
async def start_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Start workflow execution."""
    return workflow_service.start_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/advance",
    response_model=WorkflowAdvanceResponse,
    summary="Advance workflow state",
    description="Evaluate completed steps, mark eligible dependent steps READY, and propagate upstream contexts.",
)
async def advance_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Evaluate and advance workflow DAG dependencies."""
    return workflow_service.advance_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/pause",
    response_model=WorkflowResponse,
    summary="Pause running workflow",
    description="Pause an active workflow, preventing new step executions.",
)
async def pause_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Pause workflow execution."""
    return workflow_service.pause_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/resume",
    response_model=WorkflowResponse,
    summary="Resume paused workflow",
    description="Resume a paused workflow back to RUNNING state.",
)
async def resume_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Resume paused workflow execution."""
    return workflow_service.resume_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/cancel",
    response_model=WorkflowResponse,
    summary="Cancel workflow execution",
    description="Cancel workflow and mark all non-terminal steps as SKIPPED.",
)
async def cancel_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Cancel workflow execution."""
    return workflow_service.cancel_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/steps/{step_id}/start",
    response_model=WorkflowStepResponse,
    summary="Start step execution",
    description="Transition an eligible READY step to RUNNING.",
)
async def start_step(
    workflow_id: str,
    step_id: str,
    request: WorkflowStepStartRequest = WorkflowStepStartRequest(),
    db: Session = Depends(get_db),
):
    """Mark a workflow step RUNNING."""
    return workflow_service.start_step(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
        agent_id=request.agent_id,
    )


@router.post(
    "/{workflow_id}/steps/{step_id}/complete",
    response_model=WorkflowStepResponse,
    summary="Complete step execution",
    description="Transition a RUNNING step to COMPLETED, recording output context and artifacts.",
)
async def complete_step(
    workflow_id: str,
    step_id: str,
    request: WorkflowStepCompleteRequest = WorkflowStepCompleteRequest(),
    db: Session = Depends(get_db),
):
    """Mark a workflow step COMPLETED with results."""
    return workflow_service.complete_step(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
        output_context=request.output_context,
        artifacts=request.artifacts,
    )


@router.post(
    "/{workflow_id}/steps/{step_id}/fail",
    response_model=WorkflowStepResponse,
    summary="Mark step as failed",
    description="Transition a RUNNING step to FAILED and cascade BLOCKED status to downstream steps.",
)
async def fail_step(
    workflow_id: str,
    step_id: str,
    request: WorkflowStepFailRequest,
    db: Session = Depends(get_db),
):
    """Mark a workflow step FAILED."""
    return workflow_service.fail_step(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
        error=request.error,
        details=request.details,
    )
