"""create agent_decision_records table

Revision ID: 012_create_agent_decision_records_table
Revises: 011_create_agent_performance_profiles_tables
Create Date: 2026-08-31 23:28:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "012_create_agent_decision_records_table"
down_revision: Union[str, None] = "011_create_agent_performance_profiles_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create agent_decision_records table
    op.create_table(
        "agent_decision_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("task_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("selected_agent_id", sa.String(length=36), nullable=True),
        sa.Column("decision", sa.String(length=32), nullable=False, server_default="APPROVE"),
        sa.Column("policy_status", sa.String(length=32), nullable=False, server_default="COMPLIANT"),
        sa.Column("decision_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("candidate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("eligible_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("candidate_snapshot", sa.JSON(), nullable=False),
        sa.Column("rejected_snapshot", sa.JSON(), nullable=False),
        sa.Column("alternatives_snapshot", sa.JSON(), nullable=False),
        sa.Column("reason_codes", sa.JSON(), nullable=False),
        sa.Column("component_scores", sa.JSON(), nullable=False),
        sa.Column("policy_snapshot", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_step_id"], ["workflow_steps.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["selected_agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    # 2. Indexes
    op.create_index(
        "ix_agent_decision_records_task_id",
        "agent_decision_records",
        ["task_id"],
        unique=False,
    )
    op.create_index(
        "ix_agent_decision_records_workflow_id",
        "agent_decision_records",
        ["workflow_id"],
        unique=False,
    )
    op.create_index(
        "ix_agent_decision_records_workflow_step_id",
        "agent_decision_records",
        ["workflow_step_id"],
        unique=False,
    )
    op.create_index(
        "ix_agent_decision_records_selected_agent_id",
        "agent_decision_records",
        ["selected_agent_id"],
        unique=False,
    )
    op.create_index(
        "ix_agent_decision_records_decision",
        "agent_decision_records",
        ["decision"],
        unique=False,
    )
    op.create_index(
        "ix_agent_decision_records_policy_status",
        "agent_decision_records",
        ["policy_status"],
        unique=False,
    )
    op.create_index(
        "ix_agent_decision_records_created_at",
        "agent_decision_records",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_agent_decision_records_created_at", table_name="agent_decision_records")
    op.drop_index("ix_agent_decision_records_policy_status", table_name="agent_decision_records")
    op.drop_index("ix_agent_decision_records_decision", table_name="agent_decision_records")
    op.drop_index("ix_agent_decision_records_selected_agent_id", table_name="agent_decision_records")
    op.drop_index("ix_agent_decision_records_workflow_step_id", table_name="agent_decision_records")
    op.drop_index("ix_agent_decision_records_workflow_id", table_name="agent_decision_records")
    op.drop_index("ix_agent_decision_records_task_id", table_name="agent_decision_records")
    op.drop_table("agent_decision_records")
