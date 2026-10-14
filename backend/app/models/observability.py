"""SQLAlchemy ORM models for Unified Observability, Explainability, and Execution Tracing."""

import enum
from datetime import datetime, timezone

from app.models.base import BaseModel
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship


class TraceStatus(str, enum.Enum):
    """Lifecycle status of an execution trace."""

    STARTED = "STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    DEFERRED = "DEFERRED"
    REJECTED = "REJECTED"


class TraceEventType(str, enum.Enum):
    """Granular taxonomy of orchestration lifecycle events recorded in execution traces."""

    TASK_CREATED = "TASK_CREATED"
    TASK_ANALYZED = "TASK_ANALYZED"
    TASK_DECOMPOSED = "TASK_DECOMPOSED"
    WORKFLOW_CREATED = "WORKFLOW_CREATED"
    AGENT_CANDIDATES_IDENTIFIED = "AGENT_CANDIDATES_IDENTIFIED"
    AGENT_RANKED = "AGENT_RANKED"
    AGENT_SELECTED = "AGENT_SELECTED"
    AGENT_REJECTED = "AGENT_REJECTED"
    TRUST_EVALUATED = "TRUST_EVALUATED"
    RISK_EVALUATED = "RISK_EVALUATED"
    SECURITY_CHECKED = "SECURITY_CHECKED"
    DECISION_MADE = "DECISION_MADE"
    DECISION_ENFORCED = "DECISION_ENFORCED"
    AGENT_EXECUTION_STARTED = "AGENT_EXECUTION_STARTED"
    AGENT_EXECUTION_COMPLETED = "AGENT_EXECUTION_COMPLETED"
    AGENT_EXECUTION_FAILED = "AGENT_EXECUTION_FAILED"
    AGENT_TIMEOUT = "AGENT_TIMEOUT"
    SECURITY_VIOLATION = "SECURITY_VIOLATION"
    REPLACEMENT_TRIGGERED = "REPLACEMENT_TRIGGERED"
    AGENT_REPLACED = "AGENT_REPLACED"
    TELEMETRY_RECORDED = "TELEMETRY_RECORDED"
    FEEDBACK_RECORDED = "FEEDBACK_RECORDED"
    TRUST_UPDATED = "TRUST_UPDATED"
    RISK_UPDATED = "RISK_UPDATED"
    ADAPTIVE_PROFILE_UPDATED = "ADAPTIVE_PROFILE_UPDATED"
    WORKFLOW_COMPLETED = "WORKFLOW_COMPLETED"
    WORKFLOW_FAILED = "WORKFLOW_FAILED"


class TraceEventSeverity(str, enum.Enum):
    """Severity classification for trace events."""

    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class ExecutionTrace(BaseModel):
    """Comprehensive, immutable audit trace capturing a complete orchestration lifecycle."""

    __tablename__ = "execution_traces"

    # Contextual foreign key linkages
    task_id = Column(
        String(36),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="Associated Task UUID",
    )
    subtask_id = Column(
        String(36),
        ForeignKey("subtasks.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="Associated SubTask UUID",
    )
    workflow_id = Column(
        String(36),
        ForeignKey("workflows.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="Associated Workflow UUID",
    )
    workflow_step_id = Column(
        String(36),
        ForeignKey("workflow_steps.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="Associated WorkflowStep UUID",
    )
    selected_agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="UUID of the selected winning agent",
    )
    initial_agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="UUID of the agent originally selected before any dynamic replacements",
    )
    decision_record_id = Column(
        String(36),
        ForeignKey("agent_decision_records.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="UUID of the AgentDecisionRecord authorizing this execution",
    )
    telemetry_id = Column(
        String(36),
        ForeignKey("execution_telemetry.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="UUID of the ExecutionTelemetry record",
    )
    recovery_event_id = Column(
        String(36),
        ForeignKey("recovery_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="UUID of recovery event if recovery occurred",
    )
    security_event_id = Column(
        String(36),
        ForeignKey("security_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="UUID of security event if threat detected",
    )

    # Lifecycle state & outcome
    status = Column(
        String(32),
        nullable=False,
        default=TraceStatus.STARTED.value,
        index=True,
        doc="Trace status: STARTED, IN_PROGRESS, COMPLETED, FAILED, DEFERRED, REJECTED",
    )
    final_outcome = Column(
        String(32),
        nullable=True,
        index=True,
        doc="Execution outcome: SUCCESS, FAILURE, TIMEOUT, SECURITY_VIOLATION, DEFERRED, REJECTED",
    )
    enforced_action = Column(
        String(32),
        nullable=True,
        index=True,
        doc="RuntimeAction enforced: EXECUTE, EXECUTE_WITH_WARNING, DEFER, REJECT, REPLACE",
    )

    # Durations & timing
    total_duration_ms = Column(
        Float,
        nullable=True,
        doc="Total orchestration latency from start to completion in ms",
    )
    execution_duration_ms = Column(
        Float,
        nullable=True,
        doc="Raw agent execution latency in ms",
    )
    started_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    completed_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Candidate evaluation metrics
    candidate_count = Column(
        Integer,
        nullable=False,
        default=0,
        doc="Total candidates evaluated",
    )
    eligible_count = Column(
        Integer,
        nullable=False,
        default=0,
        doc="Total candidates passing hard constraints",
    )
    rejection_count = Column(
        Integer,
        nullable=False,
        default=0,
        doc="Total candidates rejected",
    )
    replacement_count = Column(
        Integer,
        nullable=False,
        default=0,
        doc="Number of replacement attempts performed",
    )

    # Quantitative state snapshots before and after execution
    trust_score_before = Column(Float, nullable=True, doc="Agent trust score before execution")
    trust_score_after = Column(Float, nullable=True, doc="Agent trust score after feedback observation")
    trust_delta = Column(Float, nullable=True, doc="Delta shift in trust score")
    risk_score = Column(Float, nullable=True, doc="Assessed risk score (0.0 - 1.0)")
    risk_level = Column(String(32), nullable=True, doc="Assessed risk level: LOW, MEDIUM, HIGH, CRITICAL")
    adaptive_performance_score = Column(Float, nullable=True, doc="Agent's historical domain performance score")

    # Explainability summaries
    explanation_summary = Column(
        Text,
        nullable=True,
        doc="Natural-language summary explaining selection and execution outcome",
    )
    explanation_details = Column(
        JSON,
        nullable=False,
        default=dict,
        doc="Structured breakdown of selection factors, penalties, and rejection reasons",
    )
    trace_metadata = Column(
        JSON,
        nullable=False,
        default=dict,
        doc="Additional diagnostic metadata and task context",
    )

    # Relational mappings
    events = relationship(
        "ExecutionTraceEvent",
        back_populates="trace",
        cascade="all, delete-orphan",
        order_by="ExecutionTraceEvent.timestamp",
    )
    task = relationship("Task", foreign_keys=[task_id])
    subtask = relationship("SubTask", foreign_keys=[subtask_id])
    workflow = relationship("Workflow", foreign_keys=[workflow_id])
    workflow_step = relationship("WorkflowStep", foreign_keys=[workflow_step_id])
    selected_agent = relationship("Agent", foreign_keys=[selected_agent_id])
    initial_agent = relationship("Agent", foreign_keys=[initial_agent_id])
    decision_record = relationship("AgentDecisionRecord", foreign_keys=[decision_record_id])
    telemetry = relationship("ExecutionTelemetry", foreign_keys=[telemetry_id])
    recovery_event = relationship("RecoveryEvent", foreign_keys=[recovery_event_id])
    security_event = relationship("SecurityEvent", foreign_keys=[security_event_id])

    def __repr__(self) -> str:
        return (
            f"<ExecutionTrace(id={self.id}, step={self.workflow_step_id}, "
            f"agent={self.selected_agent_id}, status={self.status}, outcome={self.final_outcome})>"
        )


class ExecutionTraceEvent(BaseModel):
    """Immutable, chronological event entry within an execution trace."""

    __tablename__ = "execution_trace_events"

    trace_id = Column(
        String(36),
        ForeignKey("execution_traces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Foreign key referencing the parent execution trace",
    )
    event_type = Column(
        String(64),
        nullable=False,
        index=True,
        doc="Categorical event type from TraceEventType",
    )
    severity = Column(
        String(32),
        nullable=False,
        default=TraceEventSeverity.INFO.value,
        index=True,
        doc="Severity: INFO, WARNING, ERROR, CRITICAL",
    )
    timestamp = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="SET NULL"),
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
    task_id = Column(
        String(36),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    decision_record_id = Column(
        String(36),
        ForeignKey("agent_decision_records.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_message = Column(
        Text,
        nullable=False,
        doc="Human-readable event narrative",
    )
    duration_ms = Column(
        Float,
        nullable=True,
        doc="Optional duration in ms for timed events",
    )
    event_metadata = Column(
        JSON,
        nullable=False,
        default=dict,
        doc="Structured diagnostic payload for this event",
    )

    # Relationships
    trace = relationship("ExecutionTrace", back_populates="events")
    agent = relationship("Agent", foreign_keys=[agent_id])

    def __repr__(self) -> str:
        return (
            f"<ExecutionTraceEvent(id={self.id}, trace_id={self.trace_id}, "
            f"type={self.event_type}, severity={self.severity})>"
        )
