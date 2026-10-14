"""SQLAlchemy ORM models for Multi-Agent Consensus, Cross-Verification, and Byzantine Fault Tolerance."""

import enum

from app.models.base import BaseModel
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import relationship


class ConsensusProtocol(str, enum.Enum):
    """Voting and consensus aggregation protocols."""

    MAJORITY_VOTE = "MAJORITY_VOTE"
    TRUST_WEIGHTED = "TRUST_WEIGHTED"
    UNANIMOUS = "UNANIMOUS"
    BYZANTINE_FAULT_TOLERANT = "BYZANTINE_FAULT_TOLERANT"


class ConsensusStatus(str, enum.Enum):
    """Lifecycle state of a consensus evaluation session."""

    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    DEADLOCK = "DEADLOCK"


class ConsensusSession(BaseModel):
    """Persistent entity tracking a multi-agent consensus verification session for a task or workflow step."""

    __tablename__ = "consensus_sessions"

    workflow_id = Column(
        String(36),
        ForeignKey("workflows.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    workflow_step_id = Column(
        String(36),
        ForeignKey("workflow_steps.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    trace_id = Column(String(36), nullable=True, index=True)
    protocol = Column(
        String(50),
        nullable=False,
        default=ConsensusProtocol.TRUST_WEIGHTED.value,
        index=True,
    )
    status = Column(
        String(50),
        nullable=False,
        default=ConsensusStatus.PENDING.value,
        index=True,
    )
    consensus_reached = Column(Boolean, nullable=False, default=False, index=True)
    consensus_score = Column(Float, nullable=False, default=0.0)
    threshold = Column(Float, nullable=False, default=0.60)
    total_participants = Column(Integer, nullable=False, default=0)
    winning_verdict = Column(String(100), nullable=True)
    synthesized_output = Column(JSON, nullable=False, default=dict)
    agreement_matrix = Column(JSON, nullable=False, default=dict)
    byzantine_agent_ids = Column(JSON, nullable=False, default=list)
    started_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    votes = relationship(
        "ConsensusVote",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ConsensusVote.vote_timestamp",
    )

    def __repr__(self) -> str:
        return (
            f"<ConsensusSession(id={self.id}, protocol={self.protocol}, status={self.status}, "
            f"reached={self.consensus_reached}, score={self.consensus_score:.3f})>"
        )


class ConsensusVote(BaseModel):
    """Individual committee member vote, candidate output, and deviation assessment."""

    __tablename__ = "consensus_votes"

    session_id = Column(
        String(36),
        ForeignKey("consensus_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    verdict = Column(String(100), nullable=False)
    confidence = Column(Float, nullable=False, default=1.0)
    trust_weight = Column(Float, nullable=False, default=0.0)
    similarity_to_consensus = Column(Float, nullable=False, default=1.0)
    is_byzantine = Column(Boolean, nullable=False, default=False, index=True)
    output_payload = Column(JSON, nullable=False, default=dict)
    vote_timestamp = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    session = relationship("ConsensusSession", back_populates="votes")
    agent = relationship("Agent")

    def __repr__(self) -> str:
        return (
            f"<ConsensusVote(id={self.id}, agent_id={self.agent_id}, verdict={self.verdict}, "
            f"weight={self.trust_weight:.3f}, byzantine={self.is_byzantine})>"
        )
