"""Pydantic schemas and serialization for real-time telemetry streaming (SSE)."""

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field


class TelemetryStreamEvent(BaseModel):
    """Versioned event schema for genuine runtime telemetry stream events."""

    schema_version: str = Field(default="1.0", description="Event schema specification version")
    event_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Globally unique identifier for the event",
    )
    event_type: str = Field(
        ...,
        description=(
            "Type of runtime event (e.g., 'workflow.created', 'workflow.started', "
            "'task.started', 'task.completed', 'agent.selected', 'trust.updated', "
            "'security.alert', 'recovery.started', 'recovery.completed')"
        ),
    )
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="ISO 8601 UTC timestamp of event generation",
    )
    workflow_id: Optional[str] = Field(default=None, description="Associated workflow UUID if applicable")
    task_id: Optional[str] = Field(default=None, description="Associated task/step UUID if applicable")
    agent_id: Optional[str] = Field(default=None, description="Associated agent UUID if applicable")
    correlation_id: Optional[str] = Field(default=None, description="Correlation or trace ID for cross-event tracking")
    payload: Dict[str, Any] = Field(
        default_factory=dict,
        description="Validated structured payload containing event-specific state details",
    )

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "example": {
                "schema_version": "1.0",
                "event_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
                "event_type": "workflow.started",
                "timestamp": "2026-10-11T01:10:00Z",
                "workflow_id": "wf-12345",
                "task_id": "step-1",
                "agent_id": "ag-expert-1",
                "payload": {"status": "RUNNING", "current_batch": 1},
            }
        },
    )

    def to_sse_message(self) -> str:
        """Format the event as a standard Server-Sent Event (SSE) block.

        Follows standard W3C Server-Sent Events protocol:
        id: <event_id>
        event: <event_type>
        data: <json_string>

        (followed by double newline)
        """
        data_json = json.dumps(self.model_dump(), separators=(",", ":"))
        return f"id: {self.event_id}\nevent: {self.event_type}\ndata: {data_json}\n\n"
