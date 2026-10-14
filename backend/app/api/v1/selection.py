"""REST API endpoints for Dynamic Trust-Aware Agent Selection, Candidate Ranking, and Explanations."""

from app.core.database import get_db
from app.schemas.selection import (
    AgentRankingResponse,
    AgentScoreResponse,
    AgentSelectionExplanationResponse,
    AgentSelectionRequest,
    AgentSelectionResult,
    ResearchSelectionMetrics,
)
from app.services.agent_selection_service import agent_selection_service
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

router = APIRouter(prefix="/selection", tags=["Agent Selection"])


@router.post(
    "/select",
    response_model=AgentSelectionResult,
    status_code=status.HTTP_200_OK,
    summary="Select and assign optimal agent",
    description=(
        "Evaluate candidate agents using multi-factor utility scoring, select optimal candidate, "
        "and assign to workflow step."
    ),
)
def select_agent(
    request: AgentSelectionRequest,
    db: Session = Depends(get_db),
):
    """Select the best candidate agent and optionally update WorkflowStep.selected_agent_id."""
    return agent_selection_service.select_and_assign_agent(db=db, request=request)


@router.post(
    "/rank",
    response_model=AgentRankingResponse,
    status_code=status.HTTP_200_OK,
    summary="Rank candidate agents",
    description="Evaluate eligibility and compute multi-factor utility scores across agents without state mutation.",
)
def rank_candidates(
    request: AgentSelectionRequest,
    db: Session = Depends(get_db),
):
    """Rank candidate agents without assigning."""
    return agent_selection_service.rank_candidates(db=db, request=request)


@router.post(
    "/workflows/{workflow_id}/steps/{step_id}",
    response_model=AgentSelectionResult,
    status_code=status.HTTP_200_OK,
    summary="Select and assign agent to workflow step",
    description=(
        "Trigger dynamic agent selection specifically for a workflow step, automatically inheriting requirements."
    ),
)
def select_for_workflow_step(
    workflow_id: str,
    step_id: str,
    db: Session = Depends(get_db),
):
    """Select and assign optimal candidate agent directly for a workflow step."""
    return agent_selection_service.select_agent_for_step(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
    )


@router.get(
    "/workflows/{workflow_id}/steps/{step_id}",
    response_model=AgentSelectionResult,
    summary="Get workflow step selection decision",
    description="Retrieve recorded agent selection decision, utility score, and candidate snapshot for a step.",
)
def get_step_selection(
    workflow_id: str,
    step_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve the selection decision recorded for a specific workflow step."""
    result = agent_selection_service.get_step_selection_decision(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No agent selection decision found for step '{step_id}' in workflow '{workflow_id}'",
        )
    return result


@router.get(
    "/agents/{agent_id}/score",
    response_model=AgentScoreResponse,
    summary="Get agent selection score profile",
    description="Retrieve current normalized multi-factor metrics, effective trust, and availability for an agent.",
)
def get_agent_score(
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve current selection score profile for an agent."""
    return agent_selection_service.get_agent_selection_score(
        db=db,
        agent_id=agent_id,
    )


@router.post(
    "/agents/{agent_id}/explain",
    response_model=AgentSelectionExplanationResponse,
    status_code=status.HTTP_200_OK,
    summary="Explain agent selection evaluation",
    description="Evaluate an agent against specific task constraints and return an explainability report.",
)
def explain_agent_selection(
    agent_id: str,
    request: AgentSelectionRequest,
    db: Session = Depends(get_db),
):
    """Explain candidate suitability for a specific agent."""
    return agent_selection_service.explain_agent_selection(
        db=db,
        agent_id=agent_id,
        request=request,
    )


@router.get(
    "/metrics",
    response_model=ResearchSelectionMetrics,
    summary="Get research selection metrics",
    description="Retrieve aggregated research evaluation metrics across all recorded agent selection decisions.",
)
def get_selection_metrics(
    db: Session = Depends(get_db),
):
    """Retrieve aggregate research metrics for agent selection."""
    return agent_selection_service.get_research_selection_metrics(db=db)
