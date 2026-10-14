"""create agent_selection_events table

Revision ID: 006_create_agent_selection_events
Revises: 005_create_agent_trust_tables
Create Date: 2026-08-24 20:50:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "006_create_agent_selection_events"
down_revision: Union[str, None] = "005_create_agent_trust_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_selection_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("selected_agent_id", sa.String(length=36), nullable=False),
        sa.Column("selection_reason", sa.Text(), nullable=True),
        sa.Column("candidate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("selected_score", sa.Float(), nullable=False),
        sa.Column("ranking_snapshot", sa.JSON(), nullable=False),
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
        sa.ForeignKeyConstraint(["agent_id" if False else "selected_agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_step_id"], ["workflow_steps.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_agent_selection_events_id"), "agent_selection_events", ["id"], unique=False)
    op.create_index(op.f("ix_agent_selection_events_workflow_id"), "agent_selection_events", ["workflow_id"], unique=False)
    op.create_index(op.f("ix_agent_selection_events_workflow_step_id"), "agent_selection_events", ["workflow_step_id"], unique=False)
    op.create_index(op.f("ix_agent_selection_events_selected_agent_id"), "agent_selection_events", ["selected_agent_id"], unique=False)
    op.create_index(op.f("ix_agent_selection_events_created_at"), "agent_selection_events", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_agent_selection_events_created_at"), table_name="agent_selection_events")
    op.drop_index(op.f("ix_agent_selection_events_selected_agent_id"), table_name="agent_selection_events")
    op.drop_index(op.f("ix_agent_selection_events_workflow_step_id"), table_name="agent_selection_events")
    op.drop_index(op.f("ix_agent_selection_events_workflow_id"), table_name="agent_selection_events")
    op.drop_index(op.f("ix_agent_selection_events_id"), table_name="agent_selection_events")
    op.drop_table("agent_selection_events")
