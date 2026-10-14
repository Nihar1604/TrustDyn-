"""SQLAlchemy ORM models and enums for Recovery Management and Resilient Agent Replacement."""

import enum
from datetime import datetime, timezone

from app.models.base import BaseModel
from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship


class FailureType(str, enum.Enum):
    """Taxonomy of failures that can occur during multi-agent workflow execution."""

    AGENT_FAILURE = "AGENT_FAILURE"
    TIMEOUT = "TIMEOUT"
    AGENT_UNAVAILABLE = "AGENT_UNAVAILABLE"
    HEALTH_FAILURE = "HEALTH_FAILURE"
    SECURITY_VIOLATION = "SECURITY_VIOLATION"
    HIGH_RISK = "HIGH_RISK"
    TOOL_FAILURE = "TOOL_FAILURE"
    RESOURCE_EXHAUSTION = "RESOURCE_EXHAUSTION"
    INFRASTRUCTURE_FAILURE = "INFRASTRUCTURE_FAILURE"
    UNKNOWN = "UNKNOWN"


class RecoveryStrategy(str, enum.Enum):
    """Taxonomy of deterministic recovery strategies."""

    RETRY_SAME_AGENT = "RETRY_SAME_AGENT"
    REPLACE_AGENT = "REPLACE_AGENT"
    REASSIGN_AND_RESUME = "REASSIGN_AND_RESUME"
    SKIP_STEP = "SKIP_STEP"
    FAIL_WORKFLOW = "FAIL_WORKFLOW"


class RecoveryStatus(str, enum.Enum):
    """Lifecycle status of a recovery event."""

    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    EXHAUSTED = "EXHAUSTED"
    ABORTED = "ABORTED"


class RecoveryEvent(BaseModel):
    """Persistent audit model recording a failure recovery decision, agent replacement, and resolution."""

    __tablename__ = "recovery_events"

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
        doc="Foreign key to the workflow step that required recovery",
    )
    failed_agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        doc="Foreign key to the agent that triggered the recovery",
    )
    replacement_agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="Foreign key to the newly selected replacement agent, if applicable",
    )
    failure_type = Column(
        String(50),
        nullable=False,
        index=True,
        doc="Categorical classification of the failure",
    )
    recovery_strategy = Column(
        String(50),
        nullable=False,
        index=True,
        doc="Selected recovery action (RETRY_SAME_AGENT, REPLACE_AGENT, etc.)",
    )
    attempt_number = Column(
        Integer,
        nullable=False,
        default=1,
        doc="Attempt index for this step during which recovery occurred",
    )
    status = Column(
        String(50),
        nullable=False,
        default=RecoveryStatus.IN_PROGRESS.value,
        index=True,
        doc="Lifecycle status of this recovery attempt",
    )
    reason = Column(
        Text,
        nullable=True,
        doc="Detailed human-readable explanation and justification for the recovery decision",
    )
    context_snapshot = Column(
        JSON,
        nullable=True,
        default=dict,
        doc="Preserved execution context payload provided to replacement agent",
    )
    recovery_metadata = Column(
        JSON,
        nullable=True,
        default=dict,
        doc="Additional diagnostic metadata including excluded agent IDs, trust scores, and risk values",
    )
    started_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        doc="Timestamp when recovery operation began",
    )
    completed_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when recovery resolved (success or failure)",
    )

    # ORM Relationships
    workflow = relationship("Workflow", backref="recovery_events")
    workflow_step = relationship("WorkflowStep", backref="recovery_events")
    failed_agent = relationship("Agent", foreign_keys=[failed_agent_id])
    replacement_agent = relationship("Agent", foreign_keys=[replacement_agent_id])
