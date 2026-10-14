"""create agent_trust_profiles and agent_trust_events tables

Revision ID: 005_create_agent_trust_tables
Revises: 004_create_workflows_and_workflow_steps_tables
Create Date: 2026-08-24 20:10:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "005_create_agent_trust_tables"
down_revision: Union[str, None] = "004_create_workflows_and_workflow_steps_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create agent_trust_profiles table
    op.create_table(
        "agent_trust_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("current_score", sa.Float(), nullable=False, server_default="0.70"),
        sa.Column("task_success_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("reliability_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("consistency_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("latency_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("security_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("resource_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("sample_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "last_updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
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
        sa.CheckConstraint("current_score >= 0.0 AND current_score <= 1.0", name="check_current_score_bounds"),
        sa.CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="check_confidence_bounds"),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("agent_id"),
    )
    op.create_index(op.f("ix_agent_trust_profiles_id"), "agent_trust_profiles", ["id"], unique=False)
    op.create_index(op.f("ix_agent_trust_profiles_agent_id"), "agent_trust_profiles", ["agent_id"], unique=True)

    # Create agent_trust_events table
    op.create_table(
        "agent_trust_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("previous_score", sa.Float(), nullable=False),
        sa.Column("new_score", sa.Float(), nullable=False),
        sa.Column("score_delta", sa.Float(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("severity", sa.String(length=50), nullable=False, server_default="INFO"),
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
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_step_id"], ["workflow_steps.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_agent_trust_events_id"), "agent_trust_events", ["id"], unique=False)
    op.create_index(op.f("ix_agent_trust_events_agent_id"), "agent_trust_events", ["agent_id"], unique=False)
    op.create_index(op.f("ix_agent_trust_events_workflow_id"), "agent_trust_events", ["workflow_id"], unique=False)
    op.create_index(op.f("ix_agent_trust_events_workflow_step_id"), "agent_trust_events", ["workflow_step_id"], unique=False)
    op.create_index(op.f("ix_agent_trust_events_event_type"), "agent_trust_events", ["event_type"], unique=False)
    op.create_index(op.f("ix_agent_trust_events_created_at"), "agent_trust_events", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_agent_trust_events_created_at"), table_name="agent_trust_events")
    op.drop_index(op.f("ix_agent_trust_events_event_type"), table_name="agent_trust_events")
    op.drop_index(op.f("ix_agent_trust_events_workflow_step_id"), table_name="agent_trust_events")
    op.drop_index(op.f("ix_agent_trust_events_workflow_id"), table_name="agent_trust_events")
    op.drop_index(op.f("ix_agent_trust_events_agent_id"), table_name="agent_trust_events")
    op.drop_index(op.f("ix_agent_trust_events_id"), table_name="agent_trust_events")
    op.drop_table("agent_trust_events")

    op.drop_index(op.f("ix_agent_trust_profiles_agent_id"), table_name="agent_trust_profiles")
    op.drop_index(op.f("ix_agent_trust_profiles_id"), table_name="agent_trust_profiles")
    op.drop_table("agent_trust_profiles")
