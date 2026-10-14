"""SQLAlchemy ORM model for recording granular workflow step execution attempts and telemetry."""

from datetime import datetime, timezone
from typing import Any, Dict

from app.models.base import BaseModel
from sqlalchemy import JSON, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship


class WorkflowStepAttempt(BaseModel):
    """Immutable audit entity recording an individual execution attempt of a workflow step by an agent."""

    __tablename__ = "workflow_step_attempts"

    workflow_id = Column(
        String(36),
        ForeignKey("workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Foreign key to the parent workflow",
    )
    workflow_step_id = Column(
        String(36),
        ForeignKey("workflow_steps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Foreign key to the target workflow step",
    )
    agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Foreign key to the executing agent",
    )
    attempt_number = Column(
        Integer,
        nullable=False,
        default=1,
        doc="Sequential attempt number for this step (e.g. 1 for initial attempt, 2 for replacement retry)",
    )
    status = Column(
        String(50),
        nullable=False,
        default="SUCCESS",
        index=True,
        doc="Outcome of this attempt: SUCCESS, FAILED, TIMEOUT, SECURITY_VIOLATION",
    )
    started_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when execution invocation began",
    )
    completed_at = Column(
        DateTime(timezone=True),
        nullable=True,
        default=lambda: datetime.now(timezone.utc),
        doc="Timestamp when execution finished",
    )
    execution_time_ms = Column(
        Float,
        nullable=False,
        default=0.0,
        doc="Measured wall-clock execution duration in milliseconds",
    )
    trust_score_before = Column(
        Float,
        nullable=False,
        default=0.0,
        doc="Agent effective trust score prior to execution",
    )
    trust_score_after = Column(
        Float,
        nullable=False,
        default=0.0,
        doc="Agent effective trust score after processing execution observation",
    )
    error = Column(
        Text,
        nullable=True,
        doc="Error message or stack summary if the execution attempt failed",
    )
    output = Column(
        JSON,
        nullable=False,
        default=dict,
        doc="Structured result or output dictionary produced by the agent",
    )
    selection_snapshot = Column(
        JSON,
        nullable=False,
        default=dict,
        doc="Snapshot of the candidate evaluation and utility ranking rationale for this attempt",
    )

    # Relationships
    workflow = relationship("Workflow", backref="step_attempts")
    step = relationship("WorkflowStep", backref="execution_attempts")
    agent = relationship("Agent", backref="step_attempts")

    def to_dict(self) -> Dict[str, Any]:
        """Convert attempt record to dictionary representation."""
        return {
            "id": self.id,
            "workflow_id": self.workflow_id,
            "workflow_step_id": self.workflow_step_id,
            "agent_id": self.agent_id,
            "attempt_number": self.attempt_number,
            "status": self.status,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "execution_time_ms": self.execution_time_ms,
            "trust_score_before": self.trust_score_before,
            "trust_score_after": self.trust_score_after,
            "error": self.error,
            "output": self.output,
            "selection_snapshot": self.selection_snapshot,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return (
            f"<WorkflowStepAttempt(id='{self.id}', step_id='{self.workflow_step_id}', "
            f"agent_id='{self.agent_id}', attempt={self.attempt_number}, status='{self.status}')>"
        )
