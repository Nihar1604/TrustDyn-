"""Database models for Agent Selection audit events and decision snapshots."""

from app.models.base import BaseModel
from sqlalchemy import (
    JSON,
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship


class AgentSelectionEvent(BaseModel):
    """SQLAlchemy model representing an immutable audit log entry for every agent selection decision."""

    __tablename__ = "agent_selection_events"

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
    selected_agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    selection_reason = Column(Text, nullable=True)
    candidate_count = Column(Integer, nullable=False, default=0)
    selected_score = Column(Float, nullable=False)
    ranking_snapshot = Column(JSON, nullable=False, default=list)  # Serialized candidate evaluations

    # Relationships
    agent = relationship("Agent", backref="selection_events")
    workflow = relationship("Workflow", backref="selection_events")
    workflow_step = relationship("WorkflowStep", backref="selection_events")

    def __repr__(self) -> str:
        return (
            f"<AgentSelectionEvent(id={self.id}, selected_agent_id={self.selected_agent_id}, "
            f"score={self.selected_score:.3f}, candidates={self.candidate_count})>"
        )
