"""Base declarative models and timestamp mixins."""

import uuid
from datetime import datetime, timezone

from app.core.database import Base
from sqlalchemy import Column, DateTime, String
from sqlalchemy.sql import func


def generate_uuid() -> str:
    """Generate a string representation of a UUID4."""
    return str(uuid.uuid4())


class TimestampMixin:
    """Mixin adding created_at and updated_at timestamps to models."""

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class BaseModel(Base, TimestampMixin):
    """Abstract base model with UUID primary key and timestamp tracking."""

    __abstract__ = True

    id = Column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True,
    )
