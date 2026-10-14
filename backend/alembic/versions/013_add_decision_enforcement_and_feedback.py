"""add decision enforcement and feedback columns

Revision ID: 013_add_decision_enforcement_and_feedback
Revises: 012_create_agent_decision_records_table
Create Date: 2026-08-31 23:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "013_add_decision_enforcement_and_feedback"
down_revision: Union[str, None] = "012_create_agent_decision_records_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add enforcement and feedback columns to agent_decision_records
    op.add_column(
        "agent_decision_records",
        sa.Column("enforced_action", sa.String(length=32), nullable=True, server_default="EXECUTE"),
    )
    op.add_column(
        "agent_decision_records",
        sa.Column("execution_outcome", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "agent_decision_records",
        sa.Column("actual_duration_ms", sa.Float(), nullable=True),
    )
    op.add_column(
        "agent_decision_records",
        sa.Column("feedback_recorded", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.add_column(
        "agent_decision_records",
        sa.Column("feedback_recorded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "agent_decision_records",
        sa.Column("feedback_metadata", sa.JSON(), nullable=False, server_default="{}"),
    )

    # 2. Indexes for agent_decision_records
    op.create_index(
        "ix_agent_decision_records_enforced_action",
        "agent_decision_records",
        ["enforced_action"],
        unique=False,
    )
    op.create_index(
        "ix_agent_decision_records_execution_outcome",
        "agent_decision_records",
        ["execution_outcome"],
        unique=False,
    )
    op.create_index(
        "ix_agent_decision_records_feedback_recorded",
        "agent_decision_records",
        ["feedback_recorded"],
        unique=False,
    )

    # 3. Add decision_record_id foreign key to execution_telemetry
    op.add_column(
        "execution_telemetry",
        sa.Column("decision_record_id", sa.String(length=36), nullable=True),
    )
    op.create_foreign_key(
        "fk_execution_telemetry_decision_record_id",
        "execution_telemetry",
        "agent_decision_records",
        ["decision_record_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_execution_telemetry_decision_record_id",
        "execution_telemetry",
        ["decision_record_id"],
        unique=False,
    )


def downgrade() -> None:
    # 1. Drop foreign key and index from execution_telemetry
    op.drop_constraint("fk_execution_telemetry_decision_record_id", "execution_telemetry", type_="foreignkey")
    op.drop_index("ix_execution_telemetry_decision_record_id", table_name="execution_telemetry")
    op.drop_column("execution_telemetry", "decision_record_id")

    # 2. Drop indexes and columns from agent_decision_records
    op.drop_index("ix_agent_decision_records_feedback_recorded", table_name="agent_decision_records")
    op.drop_index("ix_agent_decision_records_execution_outcome", table_name="agent_decision_records")
    op.drop_index("ix_agent_decision_records_enforced_action", table_name="agent_decision_records")
    op.drop_column("agent_decision_records", "feedback_metadata")
    op.drop_column("agent_decision_records", "feedback_recorded_at")
    op.drop_column("agent_decision_records", "feedback_recorded")
    op.drop_column("agent_decision_records", "actual_duration_ms")
    op.drop_column("agent_decision_records", "execution_outcome")
    op.drop_column("agent_decision_records", "enforced_action")
