"""REST API endpoints for the Unified Intelligent Decision & Policy Engine and Closed-Loop Feedback."""

from datetime import datetime, timezone
from typing import List, Optional

from app.core.database import get_db
from app.schemas.decision import (
    DecisionEffectivenessResponse,
    DecisionEvaluationRequest,
    DecisionEvaluationResponse,
    DecisionFeedbackRequest,
    DecisionFeedbackResponse,
    DecisionRecordResponse,
)
from app.services.decision_service import DecisionService
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.post(
    "/evaluate",
    response_model=DecisionEvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate candidate agents against unified policy and produce explainable decision",
)
def evaluate_decision(
    request: DecisionEvaluationRequest,
    db: Session = Depends(get_db),
) -> DecisionEvaluationResponse:
    """Evaluate all candidate agents using multi-signal synthesis (Trust + Risk + Adaptive Performance + SLA)
    and produce an explainable orchestration decision with ranked alternatives and audit trace."""
    return DecisionService.evaluate_decision(db=db, request=request)


@router.get(
    "/effectiveness",
    response_model=DecisionEffectivenessResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve aggregate decision effectiveness and predictive accuracy metrics",
)
def get_decision_effectiveness(
    time_window_hours: Optional[float] = Query(
        None, ge=0.1, description="Optional time window in hours to constrain aggregate metrics"
    ),
    db: Session = Depends(get_db),
) -> DecisionEffectivenessResponse:
    """Compute empirical statistical accuracy metrics for historical policy decisions."""
    return DecisionService.get_decision_effectiveness(db=db, time_window_hours=time_window_hours)


@router.get(
    "/feedback/{decision_id}",
    response_model=DecisionFeedbackResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve closed-loop execution outcome feedback for a specific decision record",
)
def get_decision_feedback(
    decision_id: str,
    db: Session = Depends(get_db),
) -> DecisionFeedbackResponse:
    """Retrieve the real-world execution outcome and accuracy rating for an authorized decision."""
    record = DecisionService.get_decision_record_by_id(db=db, record_id=decision_id)
    is_accurate = None
    if record.feedback_recorded and record.execution_outcome:
        is_accurate = (
            1.0
            if (
                record.decision in ["APPROVE", "APPROVE_WITH_WARNING"] and record.execution_outcome.upper() == "SUCCESS"
            )
            or (record.decision == "REJECT" and record.execution_outcome.upper() == "REJECTED")
            else 0.0
        )

    return DecisionFeedbackResponse(
        decision_id=record.id,
        agent_id=record.selected_agent_id,
        enforced_action=record.enforced_action,
        execution_outcome=record.execution_outcome,
        actual_duration_ms=record.actual_duration_ms,
        feedback_recorded=record.feedback_recorded,
        feedback_recorded_at=record.feedback_recorded_at,
        decision_accuracy=is_accurate,
        message=f"Feedback status: {'recorded' if record.feedback_recorded else 'pending'}",
    )


@router.post(
    "/feedback/{decision_id}",
    response_model=DecisionFeedbackResponse,
    status_code=status.HTTP_200_OK,
    summary="Ingest manual or external execution outcome feedback for a decision record",
)
def submit_decision_feedback(
    decision_id: str,
    request: DecisionFeedbackRequest,
    db: Session = Depends(get_db),
) -> DecisionFeedbackResponse:
    """Ingest execution outcome feedback into the historical decision audit record."""
    record = DecisionService.record_feedback(
        db=db,
        decision_id=decision_id,
        outcome=request.execution_outcome,
        duration_ms=request.actual_duration_ms,
        error_message=request.error_message,
        was_replacement=request.was_replacement or False,
        metadata=request.metadata,
    )
    is_accurate = (
        1.0
        if (record.decision in ["APPROVE", "APPROVE_WITH_WARNING"] and record.execution_outcome.upper() == "SUCCESS")
        or (record.decision == "REJECT" and record.execution_outcome.upper() == "REJECTED")
        else 0.0
    )
    return DecisionFeedbackResponse(
        decision_id=record.id,
        agent_id=record.selected_agent_id,
        enforced_action=record.enforced_action,
        execution_outcome=record.execution_outcome,
        actual_duration_ms=record.actual_duration_ms,
        feedback_recorded=record.feedback_recorded,
        feedback_recorded_at=record.feedback_recorded_at,
        decision_accuracy=is_accurate,
        message="Closed-loop feedback successfully recorded",
    )


@router.post(
    "/re-evaluate/{record_id}",
    response_model=DecisionEvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Re-evaluate an existing decision record using current live agent telemetry and profiles",
)
def reevaluate_decision(
    record_id: str,
    db: Session = Depends(get_db),
) -> DecisionEvaluationResponse:
    """Re-evaluate an existing decision record against the current state of trust and performance profiles."""
    return DecisionService.reevaluate_decision(db=db, record_id=record_id)


@router.get(
    "/records",
    response_model=List[DecisionRecordResponse],
    status_code=status.HTTP_200_OK,
    summary="Query historical decision trace audit records",
)
def get_decision_records(
    task_id: Optional[str] = Query(None, description="Filter by Task UUID"),
    workflow_id: Optional[str] = Query(None, description="Filter by Workflow UUID"),
    workflow_step_id: Optional[str] = Query(None, description="Filter by WorkflowStep UUID"),
    selected_agent_id: Optional[str] = Query(None, description="Filter by Selected Agent UUID"),
    decision: Optional[str] = Query(None, description="Filter by decision state (APPROVE, REJECT, etc.)"),
    limit: int = Query(50, ge=1, le=100, description="Page limit"),
    offset: int = Query(0, ge=0, description="Page offset"),
    db: Session = Depends(get_db),
) -> List[DecisionRecordResponse]:
    """Retrieve paginated historical decision audit records."""
    records = DecisionService.get_decision_records(
        db=db,
        task_id=task_id,
        workflow_id=workflow_id,
        workflow_step_id=workflow_step_id,
        selected_agent_id=selected_agent_id,
        decision=decision,
        limit=limit,
        offset=offset,
    )
    return [DecisionRecordResponse.model_validate(r) for r in records]


@router.get(
    "/records/{record_id}",
    response_model=DecisionRecordResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a specific decision audit record by UUID",
)
def get_decision_record_by_id(
    record_id: str,
    db: Session = Depends(get_db),
) -> DecisionRecordResponse:
    """Retrieve full audit snapshot and mathematical breakdown for an individual decision record."""
    record = DecisionService.get_decision_record_by_id(db=db, record_id=record_id)
    return DecisionRecordResponse.model_validate(record)


@router.get(
    "/health",
    status_code=status.HTTP_200_OK,
    summary="Health check for Unified Decision Engine subsystem",
)
def decision_health() -> dict:
    """Subsystem health diagnostics."""
    return {
        "status": "healthy",
        "subsystem": "decision_engine",
        "version": "1.1.0",
        "enforcement_active": True,
        "closed_loop_feedback_active": True,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
