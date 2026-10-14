"""create workflow_step_attempts table

Revision ID: 007_create_workflow_step_attempts
Revises: 006_create_agent_selection_events
Create Date: 2026-08-27 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "007_create_workflow_step_attempts"
down_revision: Union[str, None] = "006_create_agent_selection_events"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workflow_step_attempts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=False),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="SUCCESS"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("execution_time_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("trust_score_before", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("trust_score_after", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("output", sa.JSON(), nullable=False),
        sa.Column("selection_snapshot", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_step_id"], ["workflow_steps.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_workflow_step_attempts_id"), "workflow_step_attempts", ["id"], unique=False)
    op.create_index(op.f("ix_workflow_step_attempts_workflow_id"), "workflow_step_attempts", ["workflow_id"], unique=False)
    op.create_index(op.f("ix_workflow_step_attempts_workflow_step_id"), "workflow_step_attempts", ["workflow_step_id"], unique=False)
    op.create_index(op.f("ix_workflow_step_attempts_agent_id"), "workflow_step_attempts", ["agent_id"], unique=False)
    op.create_index(op.f("ix_workflow_step_attempts_status"), "workflow_step_attempts", ["status"], unique=False)
    op.create_index(op.f("ix_workflow_step_attempts_created_at"), "workflow_step_attempts", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_workflow_step_attempts_created_at"), table_name="workflow_step_attempts")
    op.drop_index(op.f("ix_workflow_step_attempts_status"), table_name="workflow_step_attempts")
    op.drop_index(op.f("ix_workflow_step_attempts_agent_id"), table_name="workflow_step_attempts")
    op.drop_index(op.f("ix_workflow_step_attempts_workflow_step_id"), table_name="workflow_step_attempts")
    op.drop_index(op.f("ix_workflow_step_attempts_workflow_id"), table_name="workflow_step_attempts")
    op.drop_index(op.f("ix_workflow_step_attempts_id"), table_name="workflow_step_attempts")
    op.drop_table("workflow_step_attempts")
