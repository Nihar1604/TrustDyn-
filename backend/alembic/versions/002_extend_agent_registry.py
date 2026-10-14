"""extend agent registry

Revision ID: 002_extend_agent_registry
Revises: 001_create_agents_table
Create Date: 2026-08-24 14:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "002_extend_agent_registry"
down_revision: Union[str, None] = "001_create_agents_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add new registry and telemetry columns
    op.add_column(
        "agents",
        sa.Column(
            "availability",
            sa.String(length=50),
            nullable=False,
            server_default="AVAILABLE",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "provider",
            sa.String(length=100),
            nullable=False,
            server_default="mock",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "model_name",
            sa.String(length=100),
            nullable=False,
            server_default="mock-model",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "model_version",
            sa.String(length=50),
            nullable=True,
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "average_latency",
            sa.Float(),
            nullable=False,
            server_default="0.0",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "success_rate",
            sa.Float(),
            nullable=False,
            server_default="0.0",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "total_tasks",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "successful_tasks",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "failed_tasks",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "security_status",
            sa.String(length=50),
            nullable=False,
            server_default="NORMAL",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "last_heartbeat",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    # Add indexes for efficient discovery and filtering
    op.create_index(op.f("ix_agents_availability"), "agents", ["availability"], unique=False)
    op.create_index(op.f("ix_agents_provider"), "agents", ["provider"], unique=False)
    op.create_index(op.f("ix_agents_security_status"), "agents", ["security_status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_agents_security_status"), table_name="agents")
    op.drop_index(op.f("ix_agents_provider"), table_name="agents")
    op.drop_index(op.f("ix_agents_availability"), table_name="agents")

    op.drop_column("agents", "last_heartbeat")
    op.drop_column("agents", "security_status")
    op.drop_column("agents", "failed_tasks")
    op.drop_column("agents", "successful_tasks")
    op.drop_column("agents", "total_tasks")
    op.drop_column("agents", "success_rate")
    op.drop_column("agents", "average_latency")
    op.drop_column("agents", "model_version")
    op.drop_column("agents", "model_name")
    op.drop_column("agents", "provider")
    op.drop_column("agents", "availability")
