"""create security_events and agent_risk_assessments tables

Revision ID: 008_create_security_and_risk_tables
Revises: 007_create_workflow_step_attempts
Create Date: 2026-08-27 20:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "008_create_security_and_risk_tables"
down_revision: Union[str, None] = "007_create_workflow_step_attempts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create security_events table
    op.create_table(
        "security_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("attempt_id", sa.String(length=36), nullable=True),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False, server_default="INFO"),
        sa.Column("risk_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("action_taken", sa.String(length=50), nullable=False, server_default="ALLOW"),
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
        sa.ForeignKeyConstraint(["attempt_id"], ["workflow_step_attempts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("risk_score >= 0.0 AND risk_score <= 1.0", name="chk_security_event_risk_score_range"),
    )
    op.create_index(op.f("ix_security_events_id"), "security_events", ["id"], unique=False)
    op.create_index(op.f("ix_security_events_agent_id"), "security_events", ["agent_id"], unique=False)
    op.create_index(op.f("ix_security_events_workflow_id"), "security_events", ["workflow_id"], unique=False)
    op.create_index(op.f("ix_security_events_workflow_step_id"), "security_events", ["workflow_step_id"], unique=False)
    op.create_index(op.f("ix_security_events_attempt_id"), "security_events", ["attempt_id"], unique=False)
    op.create_index(op.f("ix_security_events_event_type"), "security_events", ["event_type"], unique=False)
    op.create_index(op.f("ix_security_events_severity"), "security_events", ["severity"], unique=False)
    op.create_index(op.f("ix_security_events_created_at"), "security_events", ["created_at"], unique=False)
    op.create_index("idx_security_events_agent_severity", "security_events", ["agent_id", "severity"], unique=False)
    op.create_index("idx_security_events_workflow_step", "security_events", ["workflow_id", "workflow_step_id"], unique=False)

    # 2. Create agent_risk_assessments table
    op.create_table(
        "agent_risk_assessments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("risk_level", sa.String(length=20), nullable=False),
        sa.Column("factors", sa.JSON(), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=False),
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
        sa.CheckConstraint("risk_score >= 0.0 AND risk_score <= 1.0", name="chk_agent_risk_score_range"),
    )
    op.create_index(op.f("ix_agent_risk_assessments_id"), "agent_risk_assessments", ["id"], unique=False)
    op.create_index(op.f("ix_agent_risk_assessments_agent_id"), "agent_risk_assessments", ["agent_id"], unique=False)
    op.create_index(op.f("ix_agent_risk_assessments_risk_level"), "agent_risk_assessments", ["risk_level"], unique=False)
    op.create_index(op.f("ix_agent_risk_assessments_created_at"), "agent_risk_assessments", ["created_at"], unique=False)
    op.create_index("idx_agent_risk_assessments_agent_created", "agent_risk_assessments", ["agent_id", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("idx_agent_risk_assessments_agent_created", table_name="agent_risk_assessments")
    op.drop_index(op.f("ix_agent_risk_assessments_created_at"), table_name="agent_risk_assessments")
    op.drop_index(op.f("ix_agent_risk_assessments_risk_level"), table_name="agent_risk_assessments")
    op.drop_index(op.f("ix_agent_risk_assessments_agent_id"), table_name="agent_risk_assessments")
    op.drop_index(op.f("ix_agent_risk_assessments_id"), table_name="agent_risk_assessments")
    op.drop_table("agent_risk_assessments")

    op.drop_index("idx_security_events_workflow_step", table_name="security_events")
    op.drop_index("idx_security_events_agent_severity", table_name="security_events")
    op.drop_index(op.f("ix_security_events_created_at"), table_name="security_events")
    op.drop_index(op.f("ix_security_events_severity"), table_name="security_events")
    op.drop_index(op.f("ix_security_events_event_type"), table_name="security_events")
    op.drop_index(op.f("ix_security_events_attempt_id"), table_name="security_events")
    op.drop_index(op.f("ix_security_events_workflow_step_id"), table_name="security_events")
    op.drop_index(op.f("ix_security_events_workflow_id"), table_name="security_events")
    op.drop_index(op.f("ix_security_events_agent_id"), table_name="security_events")
    op.drop_index(op.f("ix_security_events_id"), table_name="security_events")
    op.drop_table("security_events")
