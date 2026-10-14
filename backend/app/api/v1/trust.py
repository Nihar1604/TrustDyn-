"""REST API endpoints for Agent Trust Profiles, Ingesting Observations, Recalculation, and Audit Event Logs."""

from typing import List

from app.core.database import get_db
from app.schemas.trust import (
    AgentTrustEventResponse,
    AgentTrustProfileResponse,
    TrustObservationRequest,
    TrustUpdateResponse,
)
from app.services.trust_service import trust_service
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter(prefix="/trust", tags=["Trust Engine"])


@router.get(
    "/agents",
    response_model=List[AgentTrustProfileResponse],
    summary="List all agent trust profiles",
    description="Retrieve paginated trust profiles, component ratings, and confidence across all agents.",
)
def list_trust_profiles(
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(50, ge=1, le=100, description="Pagination limit"),
    db: Session = Depends(get_db),
):
    """Retrieve all agent trust profiles."""
    return trust_service.list_trust_profiles(db=db, skip=skip, limit=limit)


@router.get(
    "/agents/{agent_id}",
    response_model=AgentTrustProfileResponse,
    summary="Get agent trust profile",
    description="Retrieve trust score, classification tier, component breakdown, and confidence for an agent.",
)
def get_agent_trust_profile(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve specific agent trust profile."""
    return trust_service.get_trust_profile(db=db, agent_id=agent_id)


@router.get(
    "/agents/{agent_id}/history",
    response_model=List[AgentTrustEventResponse],
    summary="Get agent trust audit event history",
    description="Retrieve an auditable chronologically-ordered log of all historical trust transitions for an agent.",
)
def get_agent_trust_history(
    agent_id: str,
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(50, ge=1, le=100, description="Pagination limit"),
    db: Session = Depends(get_db),
):
    """Retrieve paginated trust audit events."""
    return trust_service.get_trust_history(db=db, agent_id=agent_id, skip=skip, limit=limit)


@router.post(
    "/agents/{agent_id}/update",
    response_model=TrustUpdateResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit task execution observation and update trust",
    description=(
        "Evaluate an observed task execution outcome (latency, success/failure, timeouts, security events), "
        "update trust profile, and log an audit event."
    ),
)
def update_agent_trust(
    agent_id: str,
    observation: TrustObservationRequest,
    db: Session = Depends(get_db),
):
    """Submit a task execution observation to update agent trust."""
    return trust_service.update_trust(db=db, agent_id=agent_id, observation=observation)


@router.post(
    "/agents/{agent_id}/recalculate",
    response_model=TrustUpdateResponse,
    status_code=status.HTTP_200_OK,
    summary="Recalculate trust applying inactivity time decay",
    description="Evaluate elapsed time since last update and apply exponential time-decay to the agent's trust score.",
)
def recalculate_agent_trust(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Recalculate agent trust applying time-decay."""
    return trust_service.recalculate_trust(db=db, agent_id=agent_id)
