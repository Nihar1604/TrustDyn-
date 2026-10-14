"""SQLAlchemy ORM model for recording granular execution telemetry and observability metrics."""

from datetime import datetime, timezone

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


class ExecutionTelemetry(BaseModel):
    """Immutable audit & telemetry entity recording comprehensive observations of an execution attempt."""

    __tablename__ = "execution_telemetry"

    # Foreign key references to workflow, task, agent, security, and recovery entities
    workflow_id = Column(
        String(36),
        ForeignKey("workflows.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        doc="Foreign key to the parent workflow",
    )
    workflow_step_id = Column(
        String(36),
        ForeignKey("workflow_steps.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        doc="Foreign key to the target workflow step",
    )
    task_id = Column(
        String(36),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        doc="Foreign key to the parent task",
    )
    subtask_id = Column(
        String(36),
        ForeignKey("subtasks.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        doc="Foreign key to the specific subtask being executed",
    )
    agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        doc="Foreign key to the executing agent",
    )
    replacement_agent_id = Column(
        String(36),
        ForeignKey("agents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="Foreign key to the replacement agent if replacement occurred",
    )
    security_event_id = Column(
        String(36),
        ForeignKey("security_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="Foreign key to associated security event if security threat was detected",
    )
    recovery_event_id = Column(
        String(36),
        ForeignKey("recovery_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="Foreign key to associated recovery event if failure recovery occurred",
    )
    decision_record_id = Column(
        String(36),
        ForeignKey("agent_decision_records.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        doc="Foreign key to the agent decision record that authorized this execution",
    )

    # Execution attempt lifecycle & state
    attempt_number = Column(
        Integer,
        nullable=False,
        default=1,
        doc="Sequential attempt number for this step execution",
    )
    status = Column(
        String(50),
        nullable=False,
        default="STARTED",
        index=True,
        doc="Execution lifecycle status: STARTED, RUNNING, SUCCESS, FAILED, TIMEOUT, SECURITY_VIOLATION",
    )
    outcome = Column(
        String(50),
        nullable=False,
        default="PENDING",
        index=True,
        doc="Final outcome classification: PENDING, SUCCESS, FAILURE, SECURITY_VIOLATION, TIMEOUT",
    )
    started_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
        doc="Timestamp when execution invocation began",
    )
    completed_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when execution finished",
    )
    duration_ms = Column(
        Float,
        nullable=False,
        default=0.0,
        doc="Measured wall-clock execution duration in milliseconds",
    )

    # Historical state snapshots at moment of execution
    trust_score_at_execution = Column(
        Float,
        nullable=True,
        doc="Agent effective trust score snapshot at time of execution",
    )
    trust_confidence_at_execution = Column(
        Float,
        nullable=True,
        doc="Agent statistical confidence score snapshot at time of execution",
    )
    risk_score_at_execution = Column(
        Float,
        nullable=True,
        doc="Agent risk score snapshot at time of execution",
    )
    risk_level_at_execution = Column(
        String(50),
        nullable=True,
        doc="Agent risk level (LOW, MEDIUM, HIGH, CRITICAL) at time of execution",
    )

    # Dynamic selection rationale snapshot
    selected_agent_reason = Column(
        Text,
        nullable=True,
        doc="Human-readable rationale explaining why this agent was selected",
    )
    selection_utility = Column(
        Float,
        nullable=True,
        doc="Evaluated multi-factor utility score for the winning candidate",
    )
    selection_snapshot = Column(
        JSON,
        nullable=False,
        default=dict,
        doc="Complete multi-candidate evaluation and score breakdown snapshot",
    )

    # Resilience, retry, and replacement indicators
    was_retry = Column(
        Boolean,
        nullable=False,
        default=False,
        doc="Flag indicating if this execution attempt was a retry of the same agent",
    )
    was_replacement = Column(
        Boolean,
        nullable=False,
        default=False,
        doc="Flag indicating if this execution attempt was performed by a replacement agent",
    )
    replacement_count = Column(
        Integer,
        nullable=False,
        default=0,
        doc="Cumulative number of agent replacements for this step",
    )

    # Security monitoring observations
    security_checked = Column(
        Boolean,
        nullable=False,
        default=False,
        doc="Flag indicating whether security screening was performed",
    )
    security_violation_detected = Column(
        Boolean,
        nullable=False,
        default=False,
        doc="Flag indicating whether a security threat or malicious payload was detected",
    )

    # Recovery observation details
    failure_type = Column(
        String(50),
        nullable=True,
        doc="Categorical failure classification if execution failed",
    )
    recovery_strategy = Column(
        String(50),
        nullable=True,
        doc="Recovery strategy applied (RETRY_SAME_AGENT, REPLACE_AGENT, FAIL_WORKFLOW)",
    )
    recovery_status = Column(
        String(50),
        nullable=True,
        doc="Recovery status (SUCCESS, FAILED, EXHAUSTED)",
    )

    # Computational and payload diagnostics
    cpu_usage = Column(
        Float,
        nullable=True,
        doc="Observed CPU utilization percentage during execution",
    )
    memory_usage = Column(
        Float,
        nullable=True,
        doc="Observed memory utilization in MB during execution",
    )
    token_usage = Column(
        Integer,
        nullable=True,
        doc="Estimated or reported token count for LLM invocation",
    )
    input_size = Column(
        Integer,
        nullable=True,
        doc="Size of input context payload in characters or bytes",
    )
    output_size = Column(
        Integer,
        nullable=True,
        doc="Size of output result payload in characters or bytes",
    )

    # Error diagnostics
    error_type = Column(
        String(100),
        nullable=True,
        doc="Exception class name or high-level error classification",
    )
    error_message = Column(
        Text,
        nullable=True,
        doc="Detailed error message or stack trace snippet if execution failed",
    )

    # Extensible diagnostic metadata
    telemetry_metadata = Column(
        JSON,
        nullable=False,
        default=dict,
        doc="Arbitrary structured metadata, diagnostic attributes, and environment metrics",
    )

    # Relationships
    workflow = relationship("Workflow", backref="execution_telemetry_records")
    workflow_step = relationship("WorkflowStep", backref="execution_telemetry_records")
    task = relationship("Task", backref="execution_telemetry_records")
    subtask = relationship("SubTask", backref="execution_telemetry_records")
    agent = relationship("Agent", foreign_keys=[agent_id], backref="telemetry_executions")
    replacement_agent = relationship("Agent", foreign_keys=[replacement_agent_id])
    security_event = relationship("SecurityEvent", backref="telemetry_records")
    recovery_event = relationship("RecoveryEvent", backref="telemetry_records")
    decision_record = relationship("AgentDecisionRecord", backref="telemetry_records")

    def __repr__(self) -> str:
        return (
            f"<ExecutionTelemetry(id='{self.id}', step_id='{self.workflow_step_id}', "
            f"agent_id='{self.agent_id}', status='{self.status}', duration={self.duration_ms}ms)>"
        )
