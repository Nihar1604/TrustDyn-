"""REST API router for Recovery Management, Step Recovery Triggers, and Recovery Audit Trails."""

from typing import List, Optional

from app.core.database import get_db
from app.schemas.recovery import (
    RecoveryEventResponse,
    StepRecoveryHistoryResponse,
    WorkflowStepRecoveryRequest,
    WorkflowStepRecoveryResult,
)
from app.services.recovery_service import recovery_service
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter(prefix="/recovery", tags=["Recovery Management"])


@router.post(
    "/workflows/{workflow_id}/steps/{step_id}/recover",
    response_model=WorkflowStepRecoveryResult,
    status_code=status.HTTP_200_OK,
    summary="Trigger step recovery and dynamic agent replacement",
    description=(
        "Initiates intelligent recovery, alternative agent selection, " "and execution resumption for a workflow step."
    ),
)
def recover_workflow_step(
    workflow_id: str,
    step_id: str,
    request: Optional[WorkflowStepRecoveryRequest] = None,
    db: Session = Depends(get_db),
):
    """Recover a failed or degraded workflow step."""
    return recovery_service.recover_workflow_step(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
        request=request,
    )


@router.get(
    "/events",
    response_model=List[RecoveryEventResponse],
    status_code=status.HTTP_200_OK,
    summary="List all recovery events",
    description="Retrieve chronological recovery events across workflows with optional filtering.",
)
def list_all_recovery_events(
    workflow_id: Optional[str] = Query(None, description="Optional workflow UUID filter"),
    workflow_step_id: Optional[str] = Query(None, description="Optional step UUID filter"),
    failed_agent_id: Optional[str] = Query(None, description="Optional failed agent UUID filter"),
    failure_type: Optional[str] = Query(None, description="Optional failure type filter"),
    status: Optional[str] = Query(None, description="Optional status filter"),
    limit: int = Query(100, ge=1, le=500, description="Max recovery events to return"),
    db: Session = Depends(get_db),
):
    """List recovery audit events across the platform."""
    return recovery_service.list_recovery_events(
        db=db,
        workflow_id=workflow_id,
        workflow_step_id=workflow_step_id,
        failed_agent_id=failed_agent_id,
        failure_type=failure_type,
        status=status,
        limit=limit,
    )


@router.get(
    "/workflows/{workflow_id}",
    response_model=List[RecoveryEventResponse],
    status_code=status.HTTP_200_OK,
    summary="List recovery events for a workflow",
    description="Retrieve chronological recovery events recorded for the specified workflow.",
)
def get_workflow_recovery_events(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """List recovery audit events for a workflow."""
    return recovery_service.list_recovery_events(db=db, workflow_id=workflow_id)


@router.get(
    "/steps/{step_id}/history",
    response_model=StepRecoveryHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get recovery history for a workflow step",
    description="Retrieve the complete sequence of recovery attempts and decisions for a workflow step.",
)
def get_step_recovery_history(
    step_id: str,
    db: Session = Depends(get_db),
):
    """Get recovery history for a specific step."""
    return recovery_service.get_step_recovery_history(db=db, step_id=step_id)


@router.get(
    "/agents/{agent_id}/history",
    response_model=List[RecoveryEventResponse],
    status_code=status.HTTP_200_OK,
    summary="Get recovery events involving an agent",
    description=(
        "Retrieve recovery records where the specified agent was either " "the failed candidate or chosen replacement."
    ),
)
def get_agent_recovery_history(
    agent_id: str,
    limit: int = Query(50, ge=1, le=200, description="Max records to return"),
    db: Session = Depends(get_db),
):
    """Get recovery history for an agent."""
    return recovery_service.get_agent_recovery_history(db=db, agent_id=agent_id, limit=limit)
