"""Workflow and WorkflowStep database models for orchestration execution planning and state tracking."""

import enum

from app.models.base import BaseModel
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship


class WorkflowStatus(str, enum.Enum):
    """Lifecycle status for a multi-agent orchestration workflow."""

    CREATED = "CREATED"
    PLANNED = "PLANNED"
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class WorkflowStepStatus(str, enum.Enum):
    """Execution status for an individual workflow step."""

    PENDING = "PENDING"
    READY = "READY"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    BLOCKED = "BLOCKED"


class Workflow(BaseModel):
    """SQLAlchemy model representing an execution workflow plan generated from a decomposed Task."""

    __tablename__ = "workflows"

    task_id = Column(
        String(36),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status = Column(
        String(50),
        nullable=False,
        default=WorkflowStatus.PLANNED.value,
        index=True,
    )
    current_batch = Column(Integer, nullable=False, default=1)
    total_batches = Column(Integer, nullable=False, default=1)
    execution_plan = Column(JSON, nullable=False, default=dict)
    context = Column(JSON, nullable=False, default=dict)
    failure_reason = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    task = relationship("Task", backref="workflows")
    steps = relationship(
        "WorkflowStep",
        back_populates="workflow",
        cascade="all, delete-orphan",
        order_by="WorkflowStep.batch_number, WorkflowStep.created_at",
    )

    def __repr__(self) -> str:
        return (
            f"<Workflow(id={self.id}, task_id={self.task_id}, status={self.status}, "
            f"current_batch={self.current_batch}/{self.total_batches})>"
        )


class WorkflowStep(BaseModel):
    """SQLAlchemy model representing an atomic step within a workflow execution plan."""

    __tablename__ = "workflow_steps"

    workflow_id = Column(
        String(36),
        ForeignKey("workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subtask_id = Column(
        String(36),
        ForeignKey("subtasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subtask_alias = Column(String(50), nullable=True)  # e.g. "S1", "S2"
    batch_number = Column(Integer, nullable=False, default=1, index=True)
    status = Column(
        String(50),
        nullable=False,
        default=WorkflowStepStatus.PENDING.value,
        index=True,
    )
    input_context = Column(JSON, nullable=False, default=dict)
    output_context = Column(JSON, nullable=False, default=dict)
    artifacts = Column(JSON, nullable=False, default=list)
    error = Column(Text, nullable=True)
    selected_agent_id = Column(String(36), nullable=True)  # Placeholder for future agent assignment
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    workflow = relationship("Workflow", back_populates="steps")
    subtask = relationship("SubTask", backref="workflow_steps")

    def __repr__(self) -> str:
        return (
            f"<WorkflowStep(id={self.id}, workflow_id={self.workflow_id}, "
            f"alias={self.subtask_alias}, batch={self.batch_number}, status={self.status})>"
        )
