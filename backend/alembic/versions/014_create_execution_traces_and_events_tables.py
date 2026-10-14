"""create execution_traces and execution_trace_events tables

Revision ID: 014_create_execution_traces_and_events_tables
Revises: 013_add_decision_enforcement_and_feedback
Create Date: 2026-09-02 10:31:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "014_create_execution_traces_and_events_tables"
down_revision: Union[str, None] = "013_add_decision_enforcement_and_feedback"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create execution_traces table
    op.create_table(
        "execution_traces",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("task_id", sa.String(length=36), nullable=True),
        sa.Column("subtask_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("selected_agent_id", sa.String(length=36), nullable=True),
        sa.Column("initial_agent_id", sa.String(length=36), nullable=True),
        sa.Column("decision_record_id", sa.String(length=36), nullable=True),
        sa.Column("telemetry_id", sa.String(length=36), nullable=True),
        sa.Column("recovery_event_id", sa.String(length=36), nullable=True),
        sa.Column("security_event_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="STARTED"),
        sa.Column("final_outcome", sa.String(length=32), nullable=True),
        sa.Column("enforced_action", sa.String(length=32), nullable=True),
        sa.Column("total_duration_ms", sa.Float(), nullable=True),
        sa.Column("execution_duration_ms", sa.Float(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("candidate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("eligible_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejection_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("replacement_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("trust_score_before", sa.Float(), nullable=True),
        sa.Column("trust_score_after", sa.Float(), nullable=True),
        sa.Column("trust_delta", sa.Float(), nullable=True),
        sa.Column("risk_score", sa.Float(), nullable=True),
        sa.Column("risk_level", sa.String(length=32), nullable=True),
        sa.Column("adaptive_performance_score", sa.Float(), nullable=True),
        sa.Column("explanation_summary", sa.Text(), nullable=True),
        sa.Column("explanation_details", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("trace_metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subtask_id"], ["subtasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_step_id"], ["workflow_steps.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["selected_agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["initial_agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["decision_record_id"], ["agent_decision_records.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["telemetry_id"], ["execution_telemetry.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recovery_event_id"], ["recovery_events.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["security_event_id"], ["security_events.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    # Indexes for execution_traces
    op.create_index("ix_execution_traces_task_id", "execution_traces", ["task_id"], unique=False)
    op.create_index("ix_execution_traces_subtask_id", "execution_traces", ["subtask_id"], unique=False)
    op.create_index("ix_execution_traces_workflow_id", "execution_traces", ["workflow_id"], unique=False)
    op.create_index("ix_execution_traces_workflow_step_id", "execution_traces", ["workflow_step_id"], unique=False)
    op.create_index("ix_execution_traces_selected_agent_id", "execution_traces", ["selected_agent_id"], unique=False)
    op.create_index("ix_execution_traces_initial_agent_id", "execution_traces", ["initial_agent_id"], unique=False)
    op.create_index("ix_execution_traces_decision_record_id", "execution_traces", ["decision_record_id"], unique=False)
    op.create_index("ix_execution_traces_telemetry_id", "execution_traces", ["telemetry_id"], unique=False)
    op.create_index("ix_execution_traces_recovery_event_id", "execution_traces", ["recovery_event_id"], unique=False)
    op.create_index("ix_execution_traces_security_event_id", "execution_traces", ["security_event_id"], unique=False)
    op.create_index("ix_execution_traces_status", "execution_traces", ["status"], unique=False)
    op.create_index("ix_execution_traces_final_outcome", "execution_traces", ["final_outcome"], unique=False)
    op.create_index("ix_execution_traces_enforced_action", "execution_traces", ["enforced_action"], unique=False)
    op.create_index("ix_execution_traces_started_at", "execution_traces", ["started_at"], unique=False)

    # 2. Create execution_trace_events table
    op.create_table(
        "execution_trace_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trace_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="INFO"),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("agent_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("task_id", sa.String(length=36), nullable=True),
        sa.Column("decision_record_id", sa.String(length=36), nullable=True),
        sa.Column("event_message", sa.Text(), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("event_metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["trace_id"], ["execution_traces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_step_id"], ["workflow_steps.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["decision_record_id"], ["agent_decision_records.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    # Indexes for execution_trace_events
    op.create_index("ix_execution_trace_events_trace_id", "execution_trace_events", ["trace_id"], unique=False)
    op.create_index("ix_execution_trace_events_event_type", "execution_trace_events", ["event_type"], unique=False)
    op.create_index("ix_execution_trace_events_severity", "execution_trace_events", ["severity"], unique=False)
    op.create_index("ix_execution_trace_events_timestamp", "execution_trace_events", ["timestamp"], unique=False)
    op.create_index("ix_execution_trace_events_agent_id", "execution_trace_events", ["agent_id"], unique=False)
    op.create_index("ix_execution_trace_events_workflow_id", "execution_trace_events", ["workflow_id"], unique=False)
    op.create_index("ix_execution_trace_events_workflow_step_id", "execution_trace_events", ["workflow_step_id"], unique=False)
    op.create_index("ix_execution_trace_events_task_id", "execution_trace_events", ["task_id"], unique=False)


def downgrade() -> None:
    # 1. Drop execution_trace_events table and indexes
    op.drop_index("ix_execution_trace_events_task_id", table_name="execution_trace_events")
    op.drop_index("ix_execution_trace_events_workflow_step_id", table_name="execution_trace_events")
    op.drop_index("ix_execution_trace_events_workflow_id", table_name="execution_trace_events")
    op.drop_index("ix_execution_trace_events_agent_id", table_name="execution_trace_events")
    op.drop_index("ix_execution_trace_events_timestamp", table_name="execution_trace_events")
    op.drop_index("ix_execution_trace_events_severity", table_name="execution_trace_events")
    op.drop_index("ix_execution_trace_events_event_type", table_name="execution_trace_events")
    op.drop_index("ix_execution_trace_events_trace_id", table_name="execution_trace_events")
    op.drop_table("execution_trace_events")

    # 2. Drop execution_traces table and indexes
    op.drop_index("ix_execution_traces_started_at", table_name="execution_traces")
    op.drop_index("ix_execution_traces_enforced_action", table_name="execution_traces")
    op.drop_index("ix_execution_traces_final_outcome", table_name="execution_traces")
    op.drop_index("ix_execution_traces_status", table_name="execution_traces")
    op.drop_index("ix_execution_traces_security_event_id", table_name="execution_traces")
    op.drop_index("ix_execution_traces_recovery_event_id", table_name="execution_traces")
    op.drop_index("ix_execution_traces_telemetry_id", table_name="execution_traces")
    op.drop_index("ix_execution_traces_decision_record_id", table_name="execution_traces")
    op.drop_index("ix_execution_traces_initial_agent_id", table_name="execution_traces")
    op.drop_index("ix_execution_traces_selected_agent_id", table_name="execution_traces")
    op.drop_index("ix_execution_traces_workflow_step_id", table_name="execution_traces")
    op.drop_index("ix_execution_traces_workflow_id", table_name="execution_traces")
    op.drop_index("ix_execution_traces_subtask_id", table_name="execution_traces")
    op.drop_index("ix_execution_traces_task_id", table_name="execution_traces")
    op.drop_table("execution_traces")
