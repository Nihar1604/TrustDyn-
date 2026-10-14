"""REST API endpoints for Multi-Agent Consensus, Cross-Verification, and Byzantine Fault Tolerance."""

from typing import Any, Dict, List

from app.core.database import get_db
from app.orchestration.runtime_orchestrator import runtime_orchestrator
from app.schemas.consensus import (
    ConsensusEvaluationRequest,
    ConsensusEvaluationResponse,
    ConsensusSessionResponse,
    ConsensusVoteResponse,
)
from app.services.consensus_service import ConsensusService
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

router = APIRouter(prefix="", tags=["Multi-Agent Consensus & Verification"])


@router.get("/health", response_model=Dict[str, Any])
def check_consensus_health() -> Dict[str, Any]:
    """Check operational health of the Multi-Agent Consensus & Verification Engine."""
    return {
        "status": "healthy",
        "engine": "MultiAgentConsensusEngine",
        "protocols_supported": [
            "MAJORITY_VOTE",
            "TRUST_WEIGHTED",
            "UNANIMOUS",
            "BYZANTINE_FAULT_TOLERANT",
        ],
        "byzantine_fault_tolerance": True,
    }


@router.post("/evaluate", response_model=ConsensusEvaluationResponse, status_code=status.HTTP_201_CREATED)
def evaluate_consensus(
    request: ConsensusEvaluationRequest,
    db: Session = Depends(get_db),
) -> ConsensusEvaluationResponse:
    """Evaluate multi-agent consensus across candidate outputs, identify Byzantine dissenters, and adjust trust."""
    return ConsensusService.evaluate_consensus(db=db, request=request)


@router.get("/sessions", response_model=List[ConsensusSessionResponse])
def list_consensus_sessions(
    limit: int = Query(50, ge=1, le=100, description="Page limit"),
    offset: int = Query(0, ge=0, description="Page offset"),
    db: Session = Depends(get_db),
) -> List[ConsensusSessionResponse]:
    """List historical consensus verification sessions."""
    sessions = ConsensusService.list_sessions(db=db, limit=limit, offset=offset)
    return [
        ConsensusSessionResponse(
            id=s.id,
            workflow_id=s.workflow_id,
            workflow_step_id=s.workflow_step_id,
            trace_id=s.trace_id,
            protocol=s.protocol,
            status=s.status,
            consensus_reached=s.consensus_reached,
            consensus_score=s.consensus_score,
            threshold=s.threshold,
            total_participants=s.total_participants,
            winning_verdict=s.winning_verdict,
            synthesized_output=s.synthesized_output,
            agreement_matrix=s.agreement_matrix,
            byzantine_agent_ids=s.byzantine_agent_ids,
            started_at=s.started_at,
            completed_at=s.completed_at,
            votes=[
                ConsensusVoteResponse(
                    id=v.id,
                    session_id=v.session_id,
                    agent_id=v.agent_id,
                    agent_name=v.agent.name if v.agent else v.agent_id,
                    verdict=v.verdict,
                    confidence=v.confidence,
                    trust_weight=v.trust_weight,
                    similarity_to_consensus=v.similarity_to_consensus,
                    is_byzantine=v.is_byzantine,
                    output_payload=v.output_payload,
                    vote_timestamp=v.vote_timestamp,
                )
                for v in s.votes
            ],
        )
        for s in sessions
    ]


@router.get("/sessions/{session_id}", response_model=ConsensusSessionResponse)
def get_consensus_session(
    session_id: str,
    db: Session = Depends(get_db),
) -> ConsensusSessionResponse:
    """Retrieve detailed consensus session with committee breakdown and agreement matrix."""
    session = ConsensusService.get_session(db=db, session_id=session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Consensus session '{session_id}' not found",
        )

    return ConsensusSessionResponse(
        id=session.id,
        workflow_id=session.workflow_id,
        workflow_step_id=session.workflow_step_id,
        trace_id=session.trace_id,
        protocol=session.protocol,
        status=session.status,
        consensus_reached=session.consensus_reached,
        consensus_score=session.consensus_score,
        threshold=session.threshold,
        total_participants=session.total_participants,
        winning_verdict=session.winning_verdict,
        synthesized_output=session.synthesized_output,
        agreement_matrix=session.agreement_matrix,
        byzantine_agent_ids=session.byzantine_agent_ids,
        started_at=session.started_at,
        completed_at=session.completed_at,
        votes=[
            ConsensusVoteResponse(
                id=v.id,
                session_id=v.session_id,
                agent_id=v.agent_id,
                agent_name=v.agent.name if v.agent else v.agent_id,
                verdict=v.verdict,
                confidence=v.confidence,
                trust_weight=v.trust_weight,
                similarity_to_consensus=v.similarity_to_consensus,
                is_byzantine=v.is_byzantine,
                output_payload=v.output_payload,
                vote_timestamp=v.vote_timestamp,
            )
            for v in session.votes
        ],
    )


@router.get("/sessions/{session_id}/votes", response_model=List[ConsensusVoteResponse])
def get_session_votes(
    session_id: str,
    db: Session = Depends(get_db),
) -> List[ConsensusVoteResponse]:
    """Retrieve all individual agent votes recorded for a consensus session."""
    session = ConsensusService.get_session(db=db, session_id=session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Consensus session '{session_id}' not found",
        )

    votes = ConsensusService.get_session_votes(db=db, session_id=session_id)
    return [
        ConsensusVoteResponse(
            id=v.id,
            session_id=v.session_id,
            agent_id=v.agent_id,
            agent_name=v.agent.name if v.agent else v.agent_id,
            verdict=v.verdict,
            confidence=v.confidence,
            trust_weight=v.trust_weight,
            similarity_to_consensus=v.similarity_to_consensus,
            is_byzantine=v.is_byzantine,
            output_payload=v.output_payload,
            vote_timestamp=v.vote_timestamp,
        )
        for v in votes
    ]


@router.post("/workflows/{workflow_id}/execute", response_model=Dict[str, Any])
def execute_workflow_autonomous(
    workflow_id: str,
    max_steps: int = Query(50, ge=1, le=200, description="Max steps to execute"),
    enable_consensus_on_critical: bool = Query(
        True, description="Enable multi-agent consensus for CRITICAL complexity steps"
    ),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Execute an entire workflow DAG end-to-end through topological batches autonomously."""
    return runtime_orchestrator.execute_workflow(
        db=db,
        workflow_id=workflow_id,
        max_steps=max_steps,
        enable_consensus_on_critical=enable_consensus_on_critical,
    )
