"""SQLAlchemy ORM models for Experimental Evaluation, Benchmarking, and Research Validation."""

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


class ExperimentStatus(str, enum.Enum):
    """Lifecycle status of an evaluation experiment."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ExperimentStrategyType(str, enum.Enum):
    """Selection and orchestration strategies evaluated in benchmarks."""

    RANDOM = "RANDOM"
    ROUND_ROBIN = "ROUND_ROBIN"
    CAPABILITY_ONLY = "CAPABILITY_ONLY"
    TRUST_AWARE = "TRUST_AWARE"
    PROPOSED = "PROPOSED"
    ML_ASSISTED = "ML_ASSISTED"


class Experiment(BaseModel):
    """Persistent root entity representing an empirical experiment setup and execution."""

    __tablename__ = "experiments"

    name = Column(String(128), nullable=False, index=True)
    description = Column(Text, nullable=True)
    scenario_config = Column(JSON, nullable=False, default=dict)
    strategies = Column(JSON, nullable=False, default=list)
    random_seed = Column(Integer, nullable=False, default=42)
    number_of_runs = Column(Integer, nullable=False, default=10)
    status = Column(String(32), nullable=False, default=ExperimentStatus.PENDING.value, index=True)
    summary = Column(JSON, nullable=False, default=dict)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    runs = relationship("ExperimentRun", back_populates="experiment", cascade="all, delete-orphan")
    results = relationship("ExperimentResult", back_populates="experiment", cascade="all, delete-orphan")


class ExperimentRun(BaseModel):
    """Record of an individual trial execution within an experiment under a specific strategy."""

    __tablename__ = "experiment_runs"

    experiment_id = Column(String(36), ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False, index=True)
    run_index = Column(Integer, nullable=False)
    strategy_name = Column(String(64), nullable=False, index=True)
    trace_id = Column(String(36), ForeignKey("execution_traces.id", ondelete="SET NULL"), nullable=True, index=True)
    workflow_id = Column(String(36), nullable=True)
    workflow_step_id = Column(String(36), nullable=True)
    selected_agent_id = Column(String(36), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    initial_agent_id = Column(String(36), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(32), nullable=False, default="SUCCESS")
    duration_ms = Column(Float, nullable=False, default=0.0)
    total_replacements = Column(Integer, nullable=False, default=0)
    security_violations = Column(Integer, nullable=False, default=0)
    trust_before = Column(Float, nullable=True)
    trust_after = Column(Float, nullable=True)
    risk_score = Column(Float, nullable=True)
    failure_injected = Column(Boolean, nullable=False, default=False)
    failure_type = Column(String(64), nullable=True)
    explanation_present = Column(Boolean, nullable=False, default=True)
    metrics = Column(JSON, nullable=False, default=dict)

    # Relationships
    experiment = relationship("Experiment", back_populates="runs")
    trace = relationship("ExecutionTrace", foreign_keys=[trace_id])
    selected_agent = relationship("Agent", foreign_keys=[selected_agent_id])
    initial_agent = relationship("Agent", foreign_keys=[initial_agent_id])


class ExperimentResult(BaseModel):
    """Aggregated empirical benchmark metrics for a specific strategy within an experiment."""

    __tablename__ = "experiment_results"

    experiment_id = Column(String(36), ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False, index=True)
    strategy_name = Column(String(64), nullable=False, index=True)
    total_trials = Column(Integer, nullable=False, default=0)
    successful_trials = Column(Integer, nullable=False, default=0)
    failed_trials = Column(Integer, nullable=False, default=0)
    success_rate = Column(Float, nullable=False, default=0.0)
    wilson_ci_lower = Column(Float, nullable=False, default=0.0)
    wilson_ci_upper = Column(Float, nullable=False, default=0.0)
    security_violation_rate = Column(Float, nullable=False, default=0.0)
    recovery_success_rate = Column(Float, nullable=False, default=0.0)
    average_latency_ms = Column(Float, nullable=False, default=0.0)
    p50_latency_ms = Column(Float, nullable=False, default=0.0)
    p95_latency_ms = Column(Float, nullable=False, default=0.0)
    p99_latency_ms = Column(Float, nullable=False, default=0.0)
    average_replacements = Column(Float, nullable=False, default=0.0)
    explanation_coverage = Column(Float, nullable=False, default=1.0)
    resilience_score = Column(Float, nullable=False, default=0.0)
    security_score = Column(Float, nullable=False, default=0.0)
    decision_overhead_ms = Column(Float, nullable=False, default=0.0)
    aggregated_metrics = Column(JSON, nullable=False, default=dict)

    # Relationships
    experiment = relationship("Experiment", back_populates="results")
