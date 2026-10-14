"""Pydantic schemas for Multi-Agent Consensus, Cross-Verification, and Byzantine Fault Tolerance."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from app.models.consensus import ConsensusProtocol
from pydantic import BaseModel, ConfigDict, Field


class ConsensusVotePayload(BaseModel):
    """Input payload representing an individual agent's vote or candidate output."""

    agent_id: str = Field(..., description="Agent UUID")
    verdict: str = Field(..., description="Categorical or discrete verdict claim (e.g. 'VALID', 'APPROVE')")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Self-reported agent confidence")
    output_payload: Dict[str, Any] = Field(default_factory=dict, description="Structured artifact or output payload")


class ConsensusEvaluationRequest(BaseModel):
    """Request to evaluate multi-agent consensus across candidate agent outputs."""

    workflow_id: Optional[str] = Field(None, description="Optional associated workflow UUID")
    workflow_step_id: Optional[str] = Field(None, description="Optional associated workflow step UUID")
    trace_id: Optional[str] = Field(None, description="Optional correlation trace UUID")
    protocol: ConsensusProtocol = Field(
        default=ConsensusProtocol.TRUST_WEIGHTED,
        description="Consensus aggregation protocol to apply",
    )
    threshold: float = Field(default=0.60, ge=0.0, le=1.0, description="Required consensus weight threshold")
    byzantine_deviation_threshold: float = Field(
        default=0.50, ge=0.0, le=1.0, description="Deviation threshold above which an agent is deemed Byzantine"
    )
    candidate_votes: List[ConsensusVotePayload] = Field(
        ..., min_length=1, description="List of participant agent outputs/votes"
    )

    model_config = ConfigDict(from_attributes=True)


class ConsensusVoteResponse(BaseModel):
    """Output representation of an individual committee vote and Byzantine classification."""

    id: str
    session_id: str
    agent_id: str
    agent_name: Optional[str] = None
    verdict: str
    confidence: float
    trust_weight: float
    similarity_to_consensus: float
    is_byzantine: bool
    output_payload: Dict[str, Any]
    vote_timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class ConsensusSessionResponse(BaseModel):
    """Output representation of a consensus evaluation session."""

    id: str
    workflow_id: Optional[str] = None
    workflow_step_id: Optional[str] = None
    trace_id: Optional[str] = None
    protocol: str
    status: str
    consensus_reached: bool
    consensus_score: float
    threshold: float
    total_participants: int
    winning_verdict: Optional[str] = None
    synthesized_output: Dict[str, Any]
    agreement_matrix: Dict[str, Any]
    byzantine_agent_ids: List[str]
    started_at: datetime
    completed_at: Optional[datetime] = None
    votes: List[ConsensusVoteResponse] = []

    model_config = ConfigDict(from_attributes=True)


class ConsensusEvaluationResponse(BaseModel):
    """Comprehensive consensus result with summary narrative and trust adjustments."""

    session_id: str
    protocol: str
    status: str
    consensus_reached: bool
    consensus_score: float
    winning_verdict: Optional[str] = None
    synthesized_output: Dict[str, Any]
    total_participants: int
    byzantine_dissenters: List[str]
    agreement_matrix: Dict[str, Any]
    trust_adjustments: Dict[str, float] = Field(
        default_factory=dict, description="Trust delta applied to each participant agent (+reward / -penalty)"
    )
    summary: str

    model_config = ConfigDict(from_attributes=True)
