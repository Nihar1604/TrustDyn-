"""Risk assessment and management REST API endpoints."""

from typing import Optional

from app.core.database import get_db
from app.schemas.risk import (
    RiskAssessmentRequest,
    RiskAssessmentResponse,
    RiskHistoryResponse,
)
from app.services.risk_service import risk_service
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.post(
    "/assess",
    response_model=RiskAssessmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate agent multi-factor risk",
    description=(
        "Compute a normalized risk score and explainable factor breakdown for an agent in a specific task context."
    ),
)
def assess_agent_risk(
    payload: RiskAssessmentRequest,
    persist: bool = Query(default=True, description="Whether to persist the evaluation snapshot in history"),
    db: Session = Depends(get_db),
) -> RiskAssessmentResponse:
    """Assess multi-factor risk for an agent."""
    return risk_service.assess_agent_risk(db=db, request=payload, persist=persist)


@router.get(
    "/agents/{agent_id}",
    response_model=RiskAssessmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current agent risk profile",
    description="Fetch the on-demand multi-factor risk assessment profile for an agent.",
)
def get_agent_risk_profile(
    agent_id: str,
    task_type: Optional[str] = Query(default="GENERAL", description="Context task domain"),
    task_complexity: Optional[str] = Query(default="LOW", description="Context task complexity tier"),
    db: Session = Depends(get_db),
) -> RiskAssessmentResponse:
    """Retrieve on-demand risk profile for an agent."""
    return risk_service.get_agent_risk_profile(
        db=db,
        agent_id=agent_id,
        task_type=task_type,
        task_complexity=task_complexity,
    )


@router.get(
    "/agents/{agent_id}/history",
    response_model=RiskHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get agent risk assessment history",
    description="Retrieve historical time-series of persisted risk snapshots for an agent.",
)
def get_agent_risk_history(
    agent_id: str,
    limit: int = Query(default=50, ge=1, le=200, description="Max historical snapshots to return"),
    db: Session = Depends(get_db),
) -> RiskHistoryResponse:
    """Retrieve chronological risk assessment history for an agent."""
    return risk_service.get_agent_risk_history(db=db, agent_id=agent_id, limit=limit)
