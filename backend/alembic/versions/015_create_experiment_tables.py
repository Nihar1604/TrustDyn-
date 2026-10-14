"""create experiments, experiment_runs, and experiment_results tables

Revision ID: 015_create_experiment_tables
Revises: 014_create_execution_traces_and_events_tables
Create Date: 2026-09-02 20:17:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "015_create_experiment_tables"
down_revision: Union[str, None] = "014_create_execution_traces_and_events_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create experiments table
    op.create_table(
        "experiments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("scenario_config", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("strategies", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("random_seed", sa.Integer(), nullable=False, server_default="42"),
        sa.Column("number_of_runs", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("summary", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_experiments_name", "experiments", ["name"])
    op.create_index("ix_experiments_status", "experiments", ["status"])

    # 2. Create experiment_runs table
    op.create_table(
        "experiment_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("experiment_id", sa.String(length=36), nullable=False),
        sa.Column("run_index", sa.Integer(), nullable=False),
        sa.Column("strategy_name", sa.String(length=64), nullable=False),
        sa.Column("trace_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("selected_agent_id", sa.String(length=36), nullable=True),
        sa.Column("initial_agent_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCESS"),
        sa.Column("duration_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("total_replacements", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("security_violations", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("trust_before", sa.Float(), nullable=True),
        sa.Column("trust_after", sa.Float(), nullable=True),
        sa.Column("risk_score", sa.Float(), nullable=True),
        sa.Column("failure_injected", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("failure_type", sa.String(length=64), nullable=True),
        sa.Column("explanation_present", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("metrics", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["experiment_id"], ["experiments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["trace_id"], ["execution_traces.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["selected_agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["initial_agent_id"], ["agents.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_experiment_runs_experiment_id", "experiment_runs", ["experiment_id"])
    op.create_index("ix_experiment_runs_strategy_name", "experiment_runs", ["strategy_name"])
    op.create_index("ix_experiment_runs_trace_id", "experiment_runs", ["trace_id"])

    # 3. Create experiment_results table
    op.create_table(
        "experiment_results",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("experiment_id", sa.String(length=36), nullable=False),
        sa.Column("strategy_name", sa.String(length=64), nullable=False),
        sa.Column("total_trials", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("successful_trials", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_trials", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("wilson_ci_lower", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("wilson_ci_upper", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("security_violation_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("recovery_success_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("average_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("p50_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("p95_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("p99_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("average_replacements", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("explanation_coverage", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("resilience_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("security_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("decision_overhead_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("aggregated_metrics", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["experiment_id"], ["experiments.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_experiment_results_experiment_id", "experiment_results", ["experiment_id"])
    op.create_index("ix_experiment_results_strategy_name", "experiment_results", ["strategy_name"])


def downgrade() -> None:
    op.drop_index("ix_experiment_results_strategy_name", table_name="experiment_results")
    op.drop_index("ix_experiment_results_experiment_id", table_name="experiment_results")
    op.drop_table("experiment_results")

    op.drop_index("ix_experiment_runs_trace_id", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_strategy_name", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_experiment_id", table_name="experiment_runs")
    op.drop_table("experiment_runs")

    op.drop_index("ix_experiments_status", table_name="experiments")
    op.drop_index("ix_experiments_name", table_name="experiments")
    op.drop_table("experiments")
