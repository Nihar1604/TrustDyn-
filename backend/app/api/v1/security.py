"""Security monitoring, threat detection, and audit REST API endpoints."""

from typing import List, Optional

from app.core.database import get_db
from app.schemas.security import (
    SecurityCheckRequest,
    SecurityCheckResponse,
    SecurityEventCreate,
    SecurityEventResponse,
)
from app.services.security_service import security_service
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.post(
    "/check",
    response_model=SecurityCheckResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect payload for security threats",
    description=(
        "Analyze prompts, tool calls, capabilities, and telemetry for injection patterns, "
        "anomalies, and policy violations."
    ),
)
def inspect_security(
    payload: SecurityCheckRequest,
    persist_threats: bool = Query(
        default=True, description="Whether to persist detected threats into the security audit log"
    ),
    db: Session = Depends(get_db),
) -> SecurityCheckResponse:
    """Run pre-execution or runtime security inspection."""
    return security_service.inspect_and_enforce(db=db, request=payload, persist_threats=persist_threats)


@router.post(
    "/events",
    response_model=SecurityEventResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record security event",
    description="Manually or programmatically log an auditable security event into the audit trail.",
)
def create_security_event(
    payload: SecurityEventCreate,
    db: Session = Depends(get_db),
) -> SecurityEventResponse:
    """Persist a security audit log event."""
    return security_service.record_security_event(db=db, event_in=payload)


@router.get(
    "/events",
    response_model=List[SecurityEventResponse],
    status_code=status.HTTP_200_OK,
    summary="List all security events",
    description="Query security events across all agents with optional severity and workflow filters.",
)
def list_security_events(
    agent_id: Optional[str] = Query(None, description="Optional agent UUID filter"),
    workflow_id: Optional[str] = Query(None, description="Optional workflow UUID filter"),
    severity: Optional[str] = Query(None, description="Optional severity filter (INFO, LOW, MEDIUM, HIGH, CRITICAL)"),
    limit: int = Query(default=100, ge=1, le=500, description="Max events to return"),
    db: Session = Depends(get_db),
) -> List[SecurityEventResponse]:
    """Retrieve security audit events."""
    return security_service.list_security_events(
        db=db,
        agent_id=agent_id,
        workflow_id=workflow_id,
        severity=severity,
        limit=limit,
    )


@router.get(
    "/agents/{agent_id}/events",
    response_model=List[SecurityEventResponse],
    status_code=status.HTTP_200_OK,
    summary="Get security events for a specific agent",
    description="Query chronological security audit history for a single agent.",
)
def get_agent_security_events(
    agent_id: str,
    severity: Optional[str] = Query(None, description="Optional severity filter"),
    limit: int = Query(default=100, ge=1, le=500, description="Max events to return"),
    db: Session = Depends(get_db),
) -> List[SecurityEventResponse]:
    """Retrieve security events for an agent."""
    return security_service.list_security_events(
        db=db,
        agent_id=agent_id,
        severity=severity,
        limit=limit,
    )
