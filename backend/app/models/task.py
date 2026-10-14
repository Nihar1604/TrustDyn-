"""Task and Subtask database models with workflow execution lifecycle states."""

import enum

from app.models.base import BaseModel
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    ForeignKey,
    String,
    Text,
)
from sqlalchemy.orm import relationship


class TaskType(str, enum.Enum):
    """Categorical classification of user tasks."""

    RESEARCH = "RESEARCH"
    CODING = "CODING"
    DATA_ANALYSIS = "DATA_ANALYSIS"
    SECURITY = "SECURITY"
    GENERAL = "GENERAL"
    MULTI_DOMAIN = "MULTI_DOMAIN"


class TaskComplexity(str, enum.Enum):
    """Complexity tiers estimated during task analysis."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class TaskPriority(str, enum.Enum):
    """Scheduling priority for task and subtask execution."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    URGENT = "URGENT"


class TaskStatus(str, enum.Enum):
    """High-level task orchestration status."""

    CREATED = "CREATED"
    ANALYZED = "ANALYZED"
    DECOMPOSED = "DECOMPOSED"
    PLANNED = "PLANNED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class SubTaskStatus(str, enum.Enum):
    """Lifecycle status for individual atomic subtasks in the DAG."""

    PENDING = "PENDING"
    READY = "READY"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    BLOCKED = "BLOCKED"


class Task(BaseModel):
    """SQLAlchemy model representing a top-level user task."""

    __tablename__ = "tasks"

    description = Column(Text, nullable=False)
    task_type = Column(
        String(50),
        nullable=False,
        default=TaskType.GENERAL.value,
        index=True,
    )
    complexity = Column(
        String(50),
        nullable=False,
        default=TaskComplexity.LOW.value,
        index=True,
    )
    priority = Column(
        String(50),
        nullable=False,
        default=TaskPriority.MEDIUM.value,
        index=True,
    )
    status = Column(
        String(50),
        nullable=False,
        default=TaskStatus.CREATED.value,
        index=True,
    )
    required_capabilities = Column(JSON, nullable=False, default=list)
    constraints = Column(JSON, nullable=False, default=dict)
    context = Column(JSON, nullable=False, default=dict)
    requires_decomposition = Column(Boolean, nullable=False, default=False)

    # Subtasks relationship with cascade deletion
    subtasks = relationship(
        "SubTask",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="SubTask.created_at",
    )

    def __repr__(self) -> str:
        return (
            f"<Task(id={self.id}, type={self.task_type}, complexity={self.complexity}, "
            f"status={self.status}, requires_decomposition={self.requires_decomposition})>"
        )


class SubTask(BaseModel):
    """SQLAlchemy model representing an atomic subtask within a decomposed task DAG."""

    __tablename__ = "subtasks"

    task_id = Column(
        String(36),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    required_capabilities = Column(JSON, nullable=False, default=list)
    priority = Column(
        String(50),
        nullable=False,
        default=TaskPriority.MEDIUM.value,
    )
    dependencies = Column(JSON, nullable=False, default=list)
    estimated_complexity = Column(
        String(50),
        nullable=False,
        default=TaskComplexity.LOW.value,
    )
    status = Column(
        String(50),
        nullable=False,
        default=SubTaskStatus.PENDING.value,
        index=True,
    )
    input_context = Column(JSON, nullable=False, default=dict)
    expected_output = Column(JSON, nullable=False, default=dict)

    # Parent task relationship
    task = relationship("Task", back_populates="subtasks")

    def __repr__(self) -> str:
        return (
            f"<SubTask(id={self.id}, task_id={self.task_id}, title='{self.title}', "
            f"status={self.status}, deps={self.dependencies})>"
        )
