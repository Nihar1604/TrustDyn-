"""Database models for Agent Trust Profiles and auditable Trust Transition Events."""

import enum

from app.models.base import BaseModel
from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import backref, relationship


class TrustLevel(str, enum.Enum):
    """Categorical tiers of agent trustworthiness."""

    CRITICAL = "CRITICAL"  # 0.00 - 0.29
    LOW = "LOW"  # 0.30 - 0.49
    MODERATE = "MODERATE"  # 0.50 - 0.69
    HIGH = "HIGH"  # 0.70 - 0.84
    VERY_HIGH = "VERY_HIGH"  # 0.85 - 1.00


class TrustEventType(str, enum.Enum):
    """Taxonomy of events triggering trust profile updates and audit log entries."""

    TASK_SUCCESS = "TASK_SUCCESS"
    TASK_FAILURE = "TASK_FAILURE"
    TASK_TIMEOUT = "TASK_TIMEOUT"
    HIGH_LATENCY = "HIGH_LATENCY"
    SECURITY_VIOLATION = "SECURITY_VIOLATION"
    SECURITY_WARNING = "SECURITY_WARNING"
    CONSISTENT_SUCCESS = "CONSISTENT_SUCCESS"
    INCONSISTENT_RESULT = "INCONSISTENT_RESULT"
    RESOURCE_OVERUSE = "RESOURCE_OVERUSE"
    AGENT_RECOVERY = "AGENT_RECOVERY"
    MANUAL_ADJUSTMENT = "MANUAL_ADJUSTMENT"
    TRUST_DECAY = "TRUST_DECAY"


class AgentTrustProfile(BaseModel):
    """SQLAlchemy model representing the persistent multi-factor trust rating of an agent."""

    __tablename__ = "agent_trust_profiles"

    agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    current_score = Column(Float, nullable=False, default=0.70)
    task_success_score = Column(Float, nullable=False, default=1.0)
    reliability_score = Column(Float, nullable=False, default=1.0)
    consistency_score = Column(Float, nullable=False, default=1.0)
    latency_score = Column(Float, nullable=False, default=1.0)
    security_score = Column(Float, nullable=False, default=1.0)
    resource_score = Column(Float, nullable=False, default=1.0)
    confidence = Column(Float, nullable=False, default=0.0)
    sample_count = Column(Integer, nullable=False, default=0)
    last_updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    agent = relationship(
        "Agent",
        backref=backref("trust_profile", uselist=False, cascade="all, delete-orphan"),
    )

    __table_args__ = (
        CheckConstraint("current_score >= 0.0 AND current_score <= 1.0", name="check_current_score_bounds"),
        CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="check_confidence_bounds"),
    )

    def __repr__(self) -> str:
        return (
            f"<AgentTrustProfile(agent_id={self.agent_id}, current_score={self.current_score:.3f}, "
            f"confidence={self.confidence:.3f}, samples={self.sample_count})>"
        )


class AgentTrustEvent(BaseModel):
    """SQLAlchemy model representing an immutable audit log entry for every trust transition."""

    __tablename__ = "agent_trust_events"

    agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workflow_id = Column(
        String(36),
        ForeignKey("workflows.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    workflow_step_id = Column(
        String(36),
        ForeignKey("workflow_steps.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_type = Column(String(50), nullable=False, index=True)
    previous_score = Column(Float, nullable=False)
    new_score = Column(Float, nullable=False)
    score_delta = Column(Float, nullable=False)
    reason = Column(Text, nullable=True)
    metrics = Column(JSON, nullable=False, default=dict)
    severity = Column(String(50), nullable=False, default="INFO")

    # Relationships
    agent = relationship("Agent", backref="trust_events")
    workflow = relationship("Workflow", backref="trust_events")
    workflow_step = relationship("WorkflowStep", backref="trust_events")

    def __repr__(self) -> str:
        return (
            f"<AgentTrustEvent(id={self.id}, agent_id={self.agent_id}, event={self.event_type}, "
            f"delta={self.score_delta:+.3f}, new_score={self.new_score:.3f})>"
        )
