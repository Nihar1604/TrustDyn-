"""Security and Risk assessment database models for the multi-agent platform."""

import enum
from datetime import datetime, timezone

from app.models.base import BaseModel
from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import relationship


class SecurityEventType(str, enum.Enum):
    """Classification taxonomy for security events and threat indicators."""

    PROMPT_INJECTION = "PROMPT_INJECTION"
    UNAUTHORIZED_ACTION = "UNAUTHORIZED_ACTION"
    UNAUTHORIZED_TOOL = "UNAUTHORIZED_TOOL"
    SUSPICIOUS_TOOL_CALL = "SUSPICIOUS_TOOL_CALL"
    ABNORMAL_BEHAVIOR = "ABNORMAL_BEHAVIOR"
    SECURITY_WARNING = "SECURITY_WARNING"
    SECURITY_VIOLATION = "SECURITY_VIOLATION"
    RESOURCE_ANOMALY = "RESOURCE_ANOMALY"
    IDENTITY_VIOLATION = "IDENTITY_VIOLATION"


class SecuritySeverity(str, enum.Enum):
    """Categorical severity levels for security events."""

    INFO = "INFO"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SecurityActionTaken(str, enum.Enum):
    """Response action executed by the security monitor."""

    ALLOW = "ALLOW"
    MONITOR = "MONITOR"
    WARN = "WARN"
    BLOCK_EXECUTION = "BLOCK_EXECUTION"
    TERMINATE_AND_REPLACE = "TERMINATE_AND_REPLACE"


class RiskLevel(str, enum.Enum):
    """Standardized categorical risk tiers."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SecurityEvent(BaseModel):
    """Persistent audit log of observed security violations, warnings, and threat indicators."""

    __tablename__ = "security_events"

    # Associations
    agent_id = Column(String(36), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(String(36), ForeignKey("workflows.id", ondelete="SET NULL"), nullable=True, index=True)
    workflow_step_id = Column(
        String(36), ForeignKey("workflow_steps.id", ondelete="SET NULL"), nullable=True, index=True
    )
    attempt_id = Column(
        String(36), ForeignKey("workflow_step_attempts.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Event Attributes
    event_type = Column(String(50), nullable=False, index=True)
    severity = Column(String(20), nullable=False, default=SecuritySeverity.INFO.value, index=True)
    risk_score = Column(Float, nullable=False, default=0.0)
    description = Column(Text, nullable=False)
    evidence = Column(JSON, nullable=False, default=dict)
    action_taken = Column(String(50), nullable=False, default=SecurityActionTaken.ALLOW.value)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    # Relationships
    agent = relationship("Agent", backref="security_events")
    workflow = relationship("Workflow", backref="security_events")
    workflow_step = relationship("WorkflowStep", backref="security_events")
    attempt = relationship("WorkflowStepAttempt", backref="security_events")

    __table_args__ = (
        CheckConstraint("risk_score >= 0.0 AND risk_score <= 1.0", name="chk_security_event_risk_score_range"),
        Index("idx_security_events_agent_severity", "agent_id", "severity"),
        Index("idx_security_events_workflow_step", "workflow_id", "workflow_step_id"),
    )


class AgentRiskAssessment(BaseModel):
    """Historical snapshot of an agent's multi-factor risk assessment."""

    __tablename__ = "agent_risk_assessments"

    agent_id = Column(String(36), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(String(36), ForeignKey("workflows.id", ondelete="SET NULL"), nullable=True, index=True)
    workflow_step_id = Column(
        String(36), ForeignKey("workflow_steps.id", ondelete="SET NULL"), nullable=True, index=True
    )

    risk_score = Column(Float, nullable=False)
    risk_level = Column(String(20), nullable=False, index=True)
    factors = Column(JSON, nullable=False, default=dict)
    reasons = Column(JSON, nullable=False, default=list)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    agent = relationship("Agent", backref="risk_assessments")

    __table_args__ = (
        CheckConstraint("risk_score >= 0.0 AND risk_score <= 1.0", name="chk_agent_risk_score_range"),
        Index("idx_agent_risk_assessments_agent_created", "agent_id", "created_at"),
    )
