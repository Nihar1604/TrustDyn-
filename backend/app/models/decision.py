"""SQLAlchemy ORM model and enums for storing decision trace audit records."""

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
    Text,
)
from sqlalchemy.orm import relationship


class DecisionState(str, enum.Enum):
    """Deterministic outcome states for orchestration decisions."""

    APPROVE = "APPROVE"
    APPROVE_WITH_WARNING = "APPROVE_WITH_WARNING"
    DEFER = "DEFER"
    REJECT = "REJECT"
    REQUIRE_REPLACEMENT = "REQUIRE_REPLACEMENT"


class RuntimeAction(str, enum.Enum):
    """Actionable runtime enforcement directives produced from decision evaluation."""

    EXECUTE = "EXECUTE"
    EXECUTE_WITH_WARNING = "EXECUTE_WITH_WARNING"
    DEFER = "DEFER"
    REJECT = "REJECT"
    REPLACE = "REPLACE"


class PolicyStatus(str, enum.Enum):
    """Policy compliance status."""

    COMPLIANT = "COMPLIANT"
    WARNING = "WARNING"
    VIOLATION = "VIOLATION"
    CRITICAL = "CRITICAL"


class ReasonCode(str, enum.Enum):
    """Structured categorical codes explaining decision rationale."""

    HIGH_TRUST = "HIGH_TRUST"
    LOW_RISK = "LOW_RISK"
    CAPABILITY_MATCH = "CAPABILITY_MATCH"
    HIGH_HISTORICAL_PERFORMANCE = "HIGH_HISTORICAL_PERFORMANCE"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    HIGH_RISK = "HIGH_RISK"
    SECURITY_POLICY_VIOLATION = "SECURITY_POLICY_VIOLATION"
    AGENT_UNAVAILABLE = "AGENT_UNAVAILABLE"
    AGENT_INACTIVE = "AGENT_INACTIVE"
    SEVERE_DEGRADATION = "SEVERE_DEGRADATION"
    LATENCY_SLA_VIOLATION = "LATENCY_SLA_VIOLATION"
    TRUST_FLOOR_VIOLATION = "TRUST_FLOOR_VIOLATION"
    MISSING_CAPABILITY = "MISSING_CAPABILITY"
    EXCLUDED_AGENT = "EXCLUDED_AGENT"


class AgentDecisionRecord(BaseModel):
    """Immutable audit record capturing full context, mathematical breakdown, and closed-loop feedback."""

    __tablename__ = "agent_decision_records"

    task_id = Column(
        String(36),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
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
    selected_agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Decision Categorization
    decision = Column(String(32), nullable=False, default=DecisionState.APPROVE.value, index=True)
    policy_status = Column(String(32), nullable=False, default=PolicyStatus.COMPLIANT.value, index=True)
    decision_score = Column(Float, nullable=False, default=0.0)
    confidence = Column(Float, nullable=False, default=0.0)

    # Enforcement & Closed-Loop Feedback
    enforced_action = Column(String(32), nullable=True, default=RuntimeAction.EXECUTE.value, index=True)
    execution_outcome = Column(String(32), nullable=True, index=True)
    actual_duration_ms = Column(Float, nullable=True)
    feedback_recorded = Column(Boolean, nullable=False, default=False, index=True)
    feedback_recorded_at = Column(DateTime(timezone=True), nullable=True)
    feedback_metadata = Column(JSON, nullable=False, default=dict)

    # Candidate Snapshots & Audit Snapshots
    candidate_count = Column(Integer, nullable=False, default=0)
    eligible_count = Column(Integer, nullable=False, default=0)
    candidate_snapshot = Column(JSON, nullable=False, default=list)
    rejected_snapshot = Column(JSON, nullable=False, default=list)
    alternatives_snapshot = Column(JSON, nullable=False, default=list)
    reason_codes = Column(JSON, nullable=False, default=list)
    component_scores = Column(JSON, nullable=False, default=dict)
    policy_snapshot = Column(JSON, nullable=False, default=dict)
    warnings = Column(JSON, nullable=False, default=list)
    explanation = Column(Text, nullable=True)

    # Relationships
    agent = relationship("Agent", backref="decision_records")
    task = relationship("Task", backref="decision_records")
    workflow = relationship("Workflow", backref="decision_records")
    workflow_step = relationship("WorkflowStep", backref="decision_records")

    def __repr__(self) -> str:
        return (
            f"<AgentDecisionRecord(id={self.id}, decision={self.decision}, "
            f"action={self.enforced_action}, agent_id={self.selected_agent_id}, "
            f"outcome={self.execution_outcome})>"
        )
