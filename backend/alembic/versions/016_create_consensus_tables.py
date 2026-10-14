"""create consensus_sessions and consensus_votes tables

Revision ID: 016_create_consensus_tables
Revises: 015_create_experiment_tables
Create Date: 2026-09-04 01:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "016_create_consensus_tables"
down_revision: Union[str, None] = "015_create_experiment_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create consensus_sessions table
    op.create_table(
        "consensus_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_step_id", sa.String(length=36), nullable=True),
        sa.Column("trace_id", sa.String(length=36), nullable=True),
        sa.Column("protocol", sa.String(length=50), nullable=False, server_default="TRUST_WEIGHTED"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="PENDING"),
        sa.Column("consensus_reached", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("consensus_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("threshold", sa.Float(), nullable=False, server_default="0.60"),
        sa.Column("total_participants", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("winning_verdict", sa.String(length=100), nullable=True),
        sa.Column("synthesized_output", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("agreement_matrix", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("byzantine_agent_ids", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_step_id"], ["workflow_steps.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consensus_sessions_workflow_id", "consensus_sessions", ["workflow_id"])
    op.create_index("ix_consensus_sessions_workflow_step_id", "consensus_sessions", ["workflow_step_id"])
    op.create_index("ix_consensus_sessions_trace_id", "consensus_sessions", ["trace_id"])
    op.create_index("ix_consensus_sessions_protocol", "consensus_sessions", ["protocol"])
    op.create_index("ix_consensus_sessions_status", "consensus_sessions", ["status"])
    op.create_index("ix_consensus_sessions_consensus_reached", "consensus_sessions", ["consensus_reached"])

    # 2. Create consensus_votes table
    op.create_table(
        "consensus_votes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("session_id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("verdict", sa.String(length=100), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("trust_weight", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("similarity_to_consensus", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("is_byzantine", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("output_payload", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("vote_timestamp", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["session_id"], ["consensus_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consensus_votes_session_id", "consensus_votes", ["session_id"])
    op.create_index("ix_consensus_votes_agent_id", "consensus_votes", ["agent_id"])
    op.create_index("ix_consensus_votes_is_byzantine", "consensus_votes", ["is_byzantine"])


def downgrade() -> None:
    op.drop_index("ix_consensus_votes_is_byzantine", table_name="consensus_votes")
    op.drop_index("ix_consensus_votes_agent_id", table_name="consensus_votes")
    op.drop_index("ix_consensus_votes_session_id", table_name="consensus_votes")
    op.drop_table("consensus_votes")

    op.drop_index("ix_consensus_sessions_consensus_reached", table_name="consensus_sessions")
    op.drop_index("ix_consensus_sessions_status", table_name="consensus_sessions")
    op.drop_index("ix_consensus_sessions_protocol", table_name="consensus_sessions")
    op.drop_index("ix_consensus_sessions_trace_id", table_name="consensus_sessions")
    op.drop_index("ix_consensus_sessions_workflow_step_id", table_name="consensus_sessions")
    op.drop_index("ix_consensus_sessions_workflow_id", table_name="consensus_sessions")
    op.drop_table("consensus_sessions")
