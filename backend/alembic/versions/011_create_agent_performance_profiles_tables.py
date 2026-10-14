"""create agent_performance_profiles table

Revision ID: 011_create_agent_performance_profiles_tables
Revises: 010_create_execution_telemetry_tables
Create Date: 2026-08-31 23:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "011_create_agent_performance_profiles_tables"
down_revision: Union[str, None] = "010_create_execution_telemetry_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create agent_performance_profiles table
    op.create_table(
        "agent_performance_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("task_category", sa.String(length=50), nullable=False, server_default="OVERALL"),
        sa.Column("capability", sa.String(length=100), nullable=False, server_default="OVERALL"),
        sa.Column("total_executions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("successful_executions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_executions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("timeout_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("security_violation_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("replacement_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("average_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("historical_success_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("historical_failure_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("historical_security_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("historical_recovery_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("historical_efficiency_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("performance_score", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("trend_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("trend_status", sa.String(length=30), nullable=False, server_default="STABLE"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("last_execution_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("agent_id", "task_category", "capability", name="uq_agent_perf_dim"),
        sa.CheckConstraint("performance_score >= 0.0 AND performance_score <= 1.0", name="chk_perf_score_range"),
        sa.CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="chk_perf_confidence_range"),
    )

    # 2. Indexes
    op.create_index(
        "ix_agent_performance_profiles_agent_id",
        "agent_performance_profiles",
        ["agent_id"],
        unique=False,
    )
    op.create_index(
        "ix_agent_performance_profiles_task_category",
        "agent_performance_profiles",
        ["task_category"],
        unique=False,
    )
    op.create_index(
        "ix_agent_performance_profiles_capability",
        "agent_performance_profiles",
        ["capability"],
        unique=False,
    )
    op.create_index(
        "idx_agent_perf_agent_score",
        "agent_performance_profiles",
        ["agent_id", "performance_score"],
        unique=False,
    )
    op.create_index(
        "idx_agent_perf_cat_score",
        "agent_performance_profiles",
        ["task_category", "performance_score"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_agent_perf_cat_score", table_name="agent_performance_profiles")
    op.drop_index("idx_agent_perf_agent_score", table_name="agent_performance_profiles")
    op.drop_index("ix_agent_performance_profiles_capability", table_name="agent_performance_profiles")
    op.drop_index("ix_agent_performance_profiles_task_category", table_name="agent_performance_profiles")
    op.drop_index("ix_agent_performance_profiles_agent_id", table_name="agent_performance_profiles")
    op.drop_table("agent_performance_profiles")
