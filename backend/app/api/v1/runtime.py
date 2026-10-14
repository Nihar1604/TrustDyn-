"""REST API endpoints for Trust-Aware Runtime Step Execution and Execution Attempts History."""

from typing import List, Optional

from app.core.database import get_db
from app.schemas.runtime import (
    StepExecutionAttemptResponse,
    StepExecutionRequest,
    StepExecutionResult,
)
from app.services.runtime_service import runtime_service
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

router = APIRouter(prefix="/runtime", tags=["Runtime Orchestration"])


@router.post(
    "/workflows/{workflow_id}/steps/{step_id}/execute",
    response_model=StepExecutionResult,
    status_code=status.HTTP_200_OK,
    summary="Execute workflow step with trust-aware selection and recovery",
    description=(
        "Execute a workflow step through the trust-aware runtime orchestrator. Performs dynamic agent "
        "selection, executes the agent, collects execution telemetry, updates trust scores, and dynamically "
        "re-selects replacement candidates if the initial agent fails."
    ),
)
def execute_step(
    workflow_id: str,
    step_id: str,
    request: Optional[StepExecutionRequest] = None,
    db: Session = Depends(get_db),
):
    """Execute a workflow step via trust-aware runtime with dynamic selection and recovery."""
    return runtime_service.execute_workflow_step(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
        request=request,
    )


@router.get(
    "/workflows/{workflow_id}/steps/{step_id}/attempts",
    response_model=List[StepExecutionAttemptResponse],
    summary="Get workflow step execution attempts history",
    description="Retrieve the chronological list of execution attempts and telemetry snapshots recorded for a step.",
)
def get_step_attempts(
    workflow_id: str,
    step_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve chronological audit trail of all execution attempts for a step."""
    return runtime_service.get_step_attempts(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
    )
