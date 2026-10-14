"""API v1 routes for agent registration, discovery, lifecycle, and health."""

from typing import List, Optional

from app.core.database import get_db
from app.schemas.agent import (
    AgentCreate,
    AgentHealthResponse,
    AgentHeartbeatResponse,
    AgentResponse,
    AgentSummaryResponse,
    AgentUpdate,
)
from app.services.agent_service import agent_service
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.post(
    "",
    response_model=AgentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new agent",
    description="Registers an AI agent in the platform registry with default baseline trust score (0.5).",
)
async def register_agent(
    agent_in: AgentCreate,
    db: Session = Depends(get_db),
):
    """Create and register a new AI agent."""
    return agent_service.register_agent(db=db, agent_in=agent_in)


@router.get(
    "",
    response_model=List[AgentResponse],
    summary="List registered agents",
    description="Retrieve registered agents with optional status/type filtering and pagination.",
)
async def list_agents(
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(100, ge=1, le=1000, description="Max agents to return"),
    status: Optional[str] = Query(
        None,
        description="Filter by status (ACTIVE, INACTIVE, WARNING, FAILED, SUSPENDED)",
    ),
    agent_type: Optional[str] = Query(
        None,
        description="Filter by agent type (research, coding, data, verifier, security)",
    ),
    db: Session = Depends(get_db),
):
    """Retrieve multiple agents from the registry."""
    return agent_service.list_agents(db=db, skip=skip, limit=limit, status=status, agent_type=agent_type)


@router.get(
    "/available",
    response_model=List[AgentSummaryResponse],
    summary="Find available agents",
    description="Retrieve all active, available agents suitable for task assignment.",
)
async def get_available_agents(
    db: Session = Depends(get_db),
):
    """Get active, available agents for dynamic scheduling."""
    return agent_service.find_available_agents(db=db)


@router.get(
    "/capability/{capability}",
    response_model=List[AgentResponse],
    summary="Find agents by capability",
    description="Search for registered agents possessing a specific capability with fuzzy matching.",
)
async def find_agents_by_capability(
    capability: str,
    db: Session = Depends(get_db),
):
    """Find agents possessing the requested capability."""
    return agent_service.find_agents_by_capability(db=db, capability=capability)


@router.get(
    "/{agent_id}",
    response_model=AgentResponse,
    summary="Get agent by ID",
    description="Retrieve details for a specific registered agent by its unique identifier.",
)
async def get_agent_by_id(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve a single agent by ID."""
    return agent_service.get_agent_or_404(db=db, agent_id=agent_id)


@router.patch(
    "/{agent_id}",
    response_model=AgentResponse,
    summary="Update agent metadata",
    description=(
        "Update permissible metadata (name, description, capabilities, provider, model). "
        "Trust score and security status are protected."
    ),
)
async def update_agent(
    agent_id: str,
    agent_update: AgentUpdate,
    db: Session = Depends(get_db),
):
    """Update agent metadata while preserving trust and security integrity."""
    return agent_service.update_agent(db=db, agent_id=agent_id, agent_update=agent_update)


@router.get(
    "/{agent_id}/health",
    response_model=AgentHealthResponse,
    summary="Get agent health status",
    description="Evaluate and retrieve agent operational health.",
)
async def get_agent_health(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve health and availability status for an agent."""
    return agent_service.get_agent_health(db=db, agent_id=agent_id)


@router.post(
    "/{agent_id}/heartbeat",
    response_model=AgentHeartbeatResponse,
    summary="Record agent heartbeat",
    description="Update the last heartbeat timestamp and confirm availability.",
)
async def record_agent_heartbeat(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Record an operational heartbeat from an agent."""
    agent = agent_service.record_heartbeat(db=db, agent_id=agent_id)
    return {
        "agent_id": agent.id,
        "status": agent.status,
        "availability": agent.availability,
        "last_heartbeat": agent.last_heartbeat,
        "message": "Heartbeat recorded successfully",
    }


# Lifecycle Endpoints


@router.post(
    "/{agent_id}/activate",
    response_model=AgentResponse,
    summary="Activate agent",
    description="Transition an agent to ACTIVE status.",
)
async def activate_agent(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Activate an agent."""
    return agent_service.activate_agent(db=db, agent_id=agent_id)


@router.post(
    "/{agent_id}/deactivate",
    response_model=AgentResponse,
    summary="Deactivate agent",
    description="Transition an agent to INACTIVE status.",
)
async def deactivate_agent(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Deactivate an agent."""
    return agent_service.deactivate_agent(db=db, agent_id=agent_id)


@router.post(
    "/{agent_id}/suspend",
    response_model=AgentResponse,
    summary="Suspend agent",
    description="Suspend an agent and mark it UNAVAILABLE.",
)
async def suspend_agent(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Suspend an agent."""
    return agent_service.suspend_agent(db=db, agent_id=agent_id)


@router.post(
    "/{agent_id}/restore",
    response_model=AgentResponse,
    summary="Restore agent",
    description="Restore a failed, suspended, or blocked agent back to healthy ACTIVE state.",
)
async def restore_agent(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Restore an agent to active state."""
    return agent_service.restore_agent(db=db, agent_id=agent_id)
