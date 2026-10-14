"""create execution_telemetry table

Revision ID: 010_create_execution_telemetry_tables
Revises: 009_create_recovery_tables
Create Date: 2026-08-31 21:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "010_create_execution_telemetry_tables"
down_revision: Union[str, None] = "009_create_recovery_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create execution_telemetry table
    op.create_table(
        "execution_telemetry",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("task_id", sa.String(length=36), nullable=True),
        sa.Column("subtask_id", sa.String(length=36), nullable=True),
        sa.Column("agent_id", sa.String(length=36), nullable=True),
        sa.Column("replacement_agent_id", sa.String(length=36), nullable=True),
        sa.Column("security_event_id", sa.String(length=36), nullable=True),
        sa.Column("recovery_event_id", sa.String(length=36), nullable=True),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="STARTED"),
        sa.Column("outcome", sa.String(length=50), nullable=False, server_default="PENDING"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("trust_score_at_execution", sa.Float(), nullable=True),
        sa.Column("trust_confidence_at_execution", sa.Float(), nullable=True),
        sa.Column("risk_score_at_execution", sa.Float(), nullable=True),
        sa.Column("risk_level_at_execution", sa.String(length=50), nullable=True),
        sa.Column("selected_agent_reason", sa.Text(), nullable=True),
        sa.Column("selection_utility", sa.Float(), nullable=True),
        sa.Column("selection_snapshot", sa.JSON(), nullable=True),
        sa.Column("was_retry", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("was_replacement", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("replacement_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("security_checked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("security_violation_detected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("failure_type", sa.String(length=50), nullable=True),
        sa.Column("recovery_strategy", sa.String(length=50), nullable=True),
        sa.Column("recovery_status", sa.String(length=50), nullable=True),
        sa.Column("cpu_usage", sa.Float(), nullable=True),
        sa.Column("memory_usage", sa.Float(), nullable=True),
        sa.Column("token_usage", sa.Integer(), nullable=True),
        sa.Column("input_size", sa.Integer(), nullable=True),
        sa.Column("output_size", sa.Integer(), nullable=True),
        sa.Column("error_type", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("telemetry_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_step_id"], ["workflow_steps.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subtask_id"], ["subtasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["replacement_agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["security_event_id"], ["security_events.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recovery_event_id"], ["recovery_events.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_execution_telemetry_workflow_id"), "execution_telemetry", ["workflow_id"], unique=False)
    op.create_index(op.f("ix_execution_telemetry_workflow_step_id"), "execution_telemetry", ["workflow_step_id"], unique=False)
    op.create_index(op.f("ix_execution_telemetry_task_id"), "execution_telemetry", ["task_id"], unique=False)
    op.create_index(op.f("ix_execution_telemetry_subtask_id"), "execution_telemetry", ["subtask_id"], unique=False)
    op.create_index(op.f("ix_execution_telemetry_agent_id"), "execution_telemetry", ["agent_id"], unique=False)
    op.create_index(op.f("ix_execution_telemetry_replacement_agent_id"), "execution_telemetry", ["replacement_agent_id"], unique=False)
    op.create_index(op.f("ix_execution_telemetry_status"), "execution_telemetry", ["status"], unique=False)
    op.create_index(op.f("ix_execution_telemetry_outcome"), "execution_telemetry", ["outcome"], unique=False)
    op.create_index(op.f("ix_execution_telemetry_started_at"), "execution_telemetry", ["started_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_execution_telemetry_started_at"), table_name="execution_telemetry")
    op.drop_index(op.f("ix_execution_telemetry_outcome"), table_name="execution_telemetry")
    op.drop_index(op.f("ix_execution_telemetry_status"), table_name="execution_telemetry")
    op.drop_index(op.f("ix_execution_telemetry_replacement_agent_id"), table_name="execution_telemetry")
    op.drop_index(op.f("ix_execution_telemetry_agent_id"), table_name="execution_telemetry")
    op.drop_index(op.f("ix_execution_telemetry_subtask_id"), table_name="execution_telemetry")
    op.drop_index(op.f("ix_execution_telemetry_task_id"), table_name="execution_telemetry")
    op.drop_index(op.f("ix_execution_telemetry_workflow_step_id"), table_name="execution_telemetry")
    op.drop_index(op.f("ix_execution_telemetry_workflow_id"), table_name="execution_telemetry")
    op.drop_table("execution_telemetry")
