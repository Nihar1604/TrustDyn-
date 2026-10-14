"""create recovery_events table

Revision ID: 009_create_recovery_tables
Revises: 008_create_security_and_risk_tables
Create Date: 2026-08-29 10:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "009_create_recovery_tables"
down_revision: Union[str, None] = "008_create_security_and_risk_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create recovery_events table
    op.create_table(
        "recovery_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=False),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=False),
        sa.Column("failed_agent_id", sa.String(length=36), nullable=True),
        sa.Column("replacement_agent_id", sa.String(length=36), nullable=True),
        sa.Column("failure_type", sa.String(length=50), nullable=False),
        sa.Column("recovery_strategy", sa.String(length=50), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="IN_PROGRESS"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("context_snapshot", sa.JSON(), nullable=True),
        sa.Column("recovery_metadata", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_step_id"], ["workflow_steps.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["failed_agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["replacement_agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_recovery_events_workflow_id"), "recovery_events", ["workflow_id"], unique=False)
    op.create_index(op.f("ix_recovery_events_workflow_step_id"), "recovery_events", ["workflow_step_id"], unique=False)
    op.create_index(op.f("ix_recovery_events_failed_agent_id"), "recovery_events", ["failed_agent_id"], unique=False)
    op.create_index(op.f("ix_recovery_events_replacement_agent_id"), "recovery_events", ["replacement_agent_id"], unique=False)
    op.create_index(op.f("ix_recovery_events_failure_type"), "recovery_events", ["failure_type"], unique=False)
    op.create_index(op.f("ix_recovery_events_recovery_strategy"), "recovery_events", ["recovery_strategy"], unique=False)
    op.create_index(op.f("ix_recovery_events_status"), "recovery_events", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_recovery_events_status"), table_name="recovery_events")
    op.drop_index(op.f("ix_recovery_events_recovery_strategy"), table_name="recovery_events")
    op.drop_index(op.f("ix_recovery_events_failure_type"), table_name="recovery_events")
    op.drop_index(op.f("ix_recovery_events_replacement_agent_id"), table_name="recovery_events")
    op.drop_index(op.f("ix_recovery_events_failed_agent_id"), table_name="recovery_events")
    op.drop_index(op.f("ix_recovery_events_workflow_step_id"), table_name="recovery_events")
    op.drop_index(op.f("ix_recovery_events_workflow_id"), table_name="recovery_events")
    op.drop_table("recovery_events")
