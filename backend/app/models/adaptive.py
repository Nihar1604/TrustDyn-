"""SQLAlchemy ORM model for storing aggregated historical agent performance profiles."""

import enum

from app.models.base import BaseModel
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship


class TrendStatus(str, enum.Enum):
    """Categorical classification of agent performance trajectory."""

    IMPROVING = "IMPROVING"
    STABLE = "STABLE"
    DEGRADING = "DEGRADING"
    SEVERELY_DEGRADING = "SEVERELY_DEGRADING"


class AgentPerformanceProfile(BaseModel):
    """Aggregated historical performance profile for an agent across task categories and capabilities."""

    __tablename__ = "agent_performance_profiles"

    # Associations
    agent_id = Column(String(36), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)

    # Domain Dimensionality ('OVERALL' if aggregated across all categories/capabilities)
    task_category = Column(String(50), nullable=False, default="OVERALL", index=True)
    capability = Column(String(100), nullable=False, default="OVERALL", index=True)

    # Execution Counts
    total_executions = Column(Integer, nullable=False, default=0)
    successful_executions = Column(Integer, nullable=False, default=0)
    failed_executions = Column(Integer, nullable=False, default=0)
    timeout_count = Column(Integer, nullable=False, default=0)
    security_violation_count = Column(Integer, nullable=False, default=0)
    retry_count = Column(Integer, nullable=False, default=0)
    replacement_count = Column(Integer, nullable=False, default=0)

    # Performance & Latency Metrics
    average_latency_ms = Column(Float, nullable=False, default=0.0)
    historical_success_rate = Column(Float, nullable=False, default=0.0)
    historical_failure_rate = Column(Float, nullable=False, default=0.0)
    historical_security_rate = Column(Float, nullable=False, default=0.0)
    historical_recovery_rate = Column(Float, nullable=False, default=0.0)
    historical_efficiency_score = Column(Float, nullable=False, default=0.0)

    # Adaptive Scores & Trajectory
    performance_score = Column(Float, nullable=False, default=0.5)
    trend_score = Column(Float, nullable=False, default=0.0)
    trend_status = Column(String(30), nullable=False, default=TrendStatus.STABLE.value, index=True)
    confidence = Column(Float, nullable=False, default=0.0)

    # Timestamps
    last_execution_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    agent = relationship("Agent", backref="performance_profiles")

    __table_args__ = (
        UniqueConstraint("agent_id", "task_category", "capability", name="uq_agent_perf_dim"),
        CheckConstraint("performance_score >= 0.0 AND performance_score <= 1.0", name="chk_perf_score_range"),
        CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="chk_perf_confidence_range"),
        Index("idx_agent_perf_agent_score", "agent_id", "performance_score"),
        Index("idx_agent_perf_cat_score", "task_category", "performance_score"),
    )
