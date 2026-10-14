"""Agent database model with registry metadata and execution telemetry."""

import enum

from app.models.base import BaseModel
from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
)


class AgentStatus(str, enum.Enum):
    """Lifecycle statuses for AI agents."""

    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    WARNING = "WARNING"
    FAILED = "FAILED"
    SUSPENDED = "SUSPENDED"


class AgentSecurityStatus(str, enum.Enum):
    """Security and trust risk classifications for AI agents."""

    TRUSTED = "TRUSTED"
    NORMAL = "NORMAL"
    SUSPICIOUS = "SUSPICIOUS"
    COMPROMISED = "COMPROMISED"
    BLOCKED = "BLOCKED"


class AgentAvailability(str, enum.Enum):
    """Runtime availability states for AI agents."""

    AVAILABLE = "AVAILABLE"
    BUSY = "BUSY"
    UNAVAILABLE = "UNAVAILABLE"


class Agent(BaseModel):
    """SQLAlchemy model representing an AI agent in the platform registry."""

    __tablename__ = "agents"

    # Agent Identity
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    agent_type = Column(String(100), nullable=False, index=True)

    # Capabilities
    capabilities = Column(JSON, nullable=False, default=list)

    # Execution & Lifecycle Status
    status = Column(
        String(50),
        nullable=False,
        default=AgentStatus.ACTIVE.value,
        index=True,
    )
    availability = Column(
        String(50),
        nullable=False,
        default=AgentAvailability.AVAILABLE.value,
        index=True,
    )

    # Model Provider Information (Metadata only)
    provider = Column(String(100), nullable=False, default="mock", index=True)
    model_name = Column(String(100), nullable=False, default="mock-model")
    model_version = Column(String(50), nullable=True)

    # Performance & Task Telemetry
    average_latency = Column(Float, nullable=False, default=0.0)
    success_rate = Column(Float, nullable=False, default=0.0)
    total_tasks = Column(Integer, nullable=False, default=0)
    successful_tasks = Column(Integer, nullable=False, default=0)
    failed_tasks = Column(Integer, nullable=False, default=0)

    # Trust Score (Read-only via normal CRUD; initialized to 0.5 baseline)
    trust_score = Column(Float, nullable=False, default=0.5)

    # Security State
    security_status = Column(
        String(50),
        nullable=False,
        default=AgentSecurityStatus.NORMAL.value,
        index=True,
    )

    # Health & Heartbeat
    last_heartbeat = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "trust_score >= 0.0 AND trust_score <= 1.0",
            name="check_agent_trust_score_range",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Agent(id={self.id}, name={self.name}, type={self.agent_type}, "
            f"status={self.status}, availability={self.availability}, trust_score={self.trust_score})>"
        )
