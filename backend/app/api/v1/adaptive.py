"""REST API endpoints for Adaptive Learning, Historical Intelligence profiling, and Recommendations."""

from datetime import datetime, timezone
from typing import List

from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundException
from app.models.adaptive import AgentPerformanceProfile
from app.schemas.adaptive import (
    AdaptiveRecommendationRequest,
    AdaptiveRecommendationResponse,
    AgentTaskPerformanceResponse,
    AgentTrendResponse,
    LeaderboardResponse,
    PerformanceProfileResponse,
)
from app.services.adaptive_service import AdaptiveService
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.get(
    "/agents/{agent_id}/performance",
    response_model=PerformanceProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get aggregated historical performance profile for an agent in a specific domain",
)
def get_agent_performance_profile(
    agent_id: str,
    task_category: str = Query("OVERALL", description="Task category domain ('OVERALL', 'RESEARCH', etc.)"),
    capability: str = Query("OVERALL", description="Specific capability domain ('OVERALL', 'coding', etc.)"),
    db: Session = Depends(get_db),
) -> PerformanceProfileResponse:
    """Retrieve an agent's time-weighted historical performance profile."""
    profile = AdaptiveService.get_agent_performance(
        db=db,
        agent_id=agent_id,
        task_category=task_category,
        capability=capability,
    )
    if not profile:
        raise ResourceNotFoundException(
            resource_type="AgentPerformanceProfile",
            resource_id=f"{agent_id}:{task_category}:{capability}",
            message=f"Performance profile for agent '{agent_id}' in domain '{task_category}:{capability}' not found",
        )
    return PerformanceProfileResponse.model_validate(profile)


@router.get(
    "/agents/{agent_id}/history",
    response_model=List[PerformanceProfileResponse],
    status_code=status.HTTP_200_OK,
    summary="Get all historical performance profiles for an agent across all domains",
)
def get_agent_all_profiles(
    agent_id: str,
    db: Session = Depends(get_db),
) -> List[PerformanceProfileResponse]:
    """Retrieve all category and capability performance profile breakdowns for an agent."""
    profiles = (
        db.query(AgentPerformanceProfile)
        .filter(AgentPerformanceProfile.agent_id == agent_id)
        .order_by(AgentPerformanceProfile.task_category.asc(), AgentPerformanceProfile.capability.asc())
        .all()
    )
    return [PerformanceProfileResponse.model_validate(p) for p in profiles]


@router.get(
    "/agents/{agent_id}/trend",
    response_model=AgentTrendResponse,
    status_code=status.HTTP_200_OK,
    summary="Get trajectory trend, delta, and degradation diagnosis for an agent",
)
def get_agent_trend(
    agent_id: str,
    db: Session = Depends(get_db),
) -> AgentTrendResponse:
    """Evaluate whether an agent is improving, stable, degrading, or severely degrading."""
    return AdaptiveService.get_agent_trend(db=db, agent_id=agent_id)


@router.get(
    "/agents/{agent_id}/task-performance",
    response_model=AgentTaskPerformanceResponse,
    status_code=status.HTTP_200_OK,
    summary="Get task category breakdown of an agent's historical performance",
)
def get_agent_task_performance(
    agent_id: str,
    db: Session = Depends(get_db),
) -> AgentTaskPerformanceResponse:
    """Retrieve performance scores across individual task categories (RESEARCH, CODING, etc.)."""
    return AdaptiveService.get_task_specific_performance(db=db, agent_id=agent_id)


@router.post(
    "/recommend",
    response_model=AdaptiveRecommendationResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate explainable agent recommendations blending trust, risk, and historical intelligence",
)
def recommend_agents(
    request: AdaptiveRecommendationRequest,
    db: Session = Depends(get_db),
) -> AdaptiveRecommendationResponse:
    """Evaluate candidate agents and provide prioritized, explainable recommendations."""
    return AdaptiveService.recommend_agents(db=db, request=request)


@router.get(
    "/leaderboard",
    response_model=LeaderboardResponse,
    status_code=status.HTTP_200_OK,
    summary="Get top-ranked agents by historical performance score in a category",
)
def get_leaderboard(
    task_category: str = Query("OVERALL", description="Task category filter ('OVERALL', 'RESEARCH', 'CODING', etc.)"),
    limit: int = Query(10, ge=1, le=100, description="Max agents to return"),
    db: Session = Depends(get_db),
) -> LeaderboardResponse:
    """Retrieve domain-specific agent leaderboard ranked by historical performance."""
    return AdaptiveService.get_leaderboard(db=db, task_category=task_category, limit=limit)


@router.get(
    "/health",
    status_code=status.HTTP_200_OK,
    summary="Adaptive learning subsystem health check",
)
def get_adaptive_health():
    """Verify operational health and responsiveness of the adaptive intelligence engine."""
    return {
        "status": "healthy",
        "subsystem": "adaptive_learning_and_historical_intelligence",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
