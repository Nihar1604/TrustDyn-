import asyncio
from datetime import datetime, timezone
from typing import List, Optional

from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundException
from app.schemas.telemetry import (
    AgentMetricsResponse,
    ExecutionTelemetryResponse,
    PaginatedTelemetryResponse,
    SystemMetricsResponse,
    TelemetryFilterParams,
)
from app.schemas.telemetry_stream import TelemetryStreamEvent
from app.services.metrics_service import MetricsService
from app.services.telemetry_event_bus import telemetry_event_bus
from app.services.telemetry_service import TelemetryService
from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

router = APIRouter()


@router.get(
    "/executions",
    response_model=PaginatedTelemetryResponse,
    status_code=status.HTTP_200_OK,
    summary="List execution telemetry records with multi-factor filtering and pagination",
)
def list_execution_telemetry(
    agent_id: Optional[str] = Query(None, description="Filter by agent UUID"),
    workflow_id: Optional[str] = Query(None, description="Filter by workflow UUID"),
    workflow_step_id: Optional[str] = Query(None, description="Filter by workflow step UUID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status"),
    outcome: Optional[str] = Query(None, description="Filter by outcome classification"),
    failure_type: Optional[str] = Query(None, description="Filter by failure type"),
    was_retry: Optional[bool] = Query(None, description="Filter by retry flag"),
    was_replacement: Optional[bool] = Query(None, description="Filter by replacement flag"),
    security_violation_detected: Optional[bool] = Query(None, description="Filter by security breach flag"),
    start_time: Optional[datetime] = Query(None, description="Filter start timestamp (ISO 8601)"),
    end_time: Optional[datetime] = Query(None, description="Filter end timestamp (ISO 8601)"),
    limit: int = Query(50, ge=1, le=500, description="Page limit"),
    offset: int = Query(0, ge=0, description="Page offset"),
    db: Session = Depends(get_db),
) -> PaginatedTelemetryResponse:
    """Retrieve paginated execution telemetry matching query criteria."""
    filters = TelemetryFilterParams(
        agent_id=agent_id,
        workflow_id=workflow_id,
        workflow_step_id=workflow_step_id,
        status=status_filter,
        outcome=outcome,
        failure_type=failure_type,
        was_retry=was_retry,
        was_replacement=was_replacement,
        security_violation_detected=security_violation_detected,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
        offset=offset,
    )
    items, total = TelemetryService.list_telemetry(db=db, filters=filters)
    return PaginatedTelemetryResponse(
        total=total,
        items=[ExecutionTelemetryResponse.model_validate(item) for item in items],
        limit=limit,
        offset=offset,
    )


@router.get(
    "/executions/{execution_id}",
    response_model=ExecutionTelemetryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get single execution telemetry record by UUID",
)
def get_execution_telemetry(
    execution_id: str,
    db: Session = Depends(get_db),
) -> ExecutionTelemetryResponse:
    """Retrieve specific execution telemetry details."""
    telemetry = TelemetryService.get_telemetry_by_id(db=db, telemetry_id=execution_id)
    if not telemetry:
        raise ResourceNotFoundException(
            resource_type="ExecutionTelemetry",
            resource_id=execution_id,
            message=f"Execution telemetry record '{execution_id}' not found",
        )
    return ExecutionTelemetryResponse.model_validate(telemetry)


@router.get(
    "/workflows/{workflow_id}",
    response_model=List[ExecutionTelemetryResponse],
    status_code=status.HTTP_200_OK,
    summary="Get all execution telemetry entries for a workflow",
)
def get_workflow_telemetry(
    workflow_id: str,
    db: Session = Depends(get_db),
) -> List[ExecutionTelemetryResponse]:
    """Retrieve chronological execution telemetry history for a specific workflow."""
    records = TelemetryService.get_telemetry_for_workflow(db=db, workflow_id=workflow_id)
    return [ExecutionTelemetryResponse.model_validate(r) for r in records]


@router.get(
    "/agents/{agent_id}",
    response_model=List[ExecutionTelemetryResponse],
    status_code=status.HTTP_200_OK,
    summary="Get latest execution telemetry entries for an agent",
)
def get_agent_telemetry(
    agent_id: str,
    limit: int = Query(100, ge=1, le=500, description="Max telemetry entries"),
    db: Session = Depends(get_db),
) -> List[ExecutionTelemetryResponse]:
    """Retrieve recent execution telemetry entries associated with an agent."""
    records = TelemetryService.get_telemetry_for_agent(db=db, agent_id=agent_id, limit=limit)
    return [ExecutionTelemetryResponse.model_validate(r) for r in records]


@router.get(
    "/metrics",
    response_model=SystemMetricsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get system-wide aggregate execution, resilience, and reliability metrics",
)
def get_system_metrics(
    start_time: Optional[datetime] = Query(None, description="Start timestamp filter (ISO 8601)"),
    end_time: Optional[datetime] = Query(None, description="End timestamp filter (ISO 8601)"),
    db: Session = Depends(get_db),
) -> SystemMetricsResponse:
    """Compute platform-wide execution success rates, failure rates, latencies, and recovery metrics."""
    return MetricsService.get_system_metrics(db=db, start_time=start_time, end_time=end_time)


@router.get(
    "/agents/{agent_id}/metrics",
    response_model=AgentMetricsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get performance, reliability, and security metrics for an individual agent",
)
def get_agent_metrics(
    agent_id: str,
    start_time: Optional[datetime] = Query(None, description="Start timestamp filter (ISO 8601)"),
    end_time: Optional[datetime] = Query(None, description="End timestamp filter (ISO 8601)"),
    db: Session = Depends(get_db),
) -> AgentMetricsResponse:
    """Compute empirical execution performance, latency, trust, and risk metrics for a specific agent."""
    return MetricsService.get_agent_metrics(db=db, agent_id=agent_id, start_time=start_time, end_time=end_time)


@router.get(
    "/health",
    status_code=status.HTTP_200_OK,
    summary="Observability subsystem health check",
)
def get_telemetry_health():
    """Verify operational health and responsiveness of the observability subsystem."""
    return {
        "status": "healthy",
        "subsystem": "execution_telemetry_and_metrics",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get(
    "/stream",
    summary="Real-time Server-Sent Events (SSE) stream for live workflow telemetry",
    status_code=status.HTTP_200_OK,
    response_class=StreamingResponse,
)
async def stream_telemetry(
    request: Request,
    last_event_id: Optional[str] = Query(None, description="Optional ID of last received event for replay"),
):
    """Server-Sent Events endpoint streaming genuine execution, workflow, security, and recovery events.

    Supports:
    - Bounded subscriber queue with drop-oldest backpressure.
    - Automatic ping keep-alive heartbeats every 15s.
    - Event replay upon reconnect via `last_event_id` or `Last-Event-ID` header.
    - Client disconnect detection and prompt unsubscription to prevent leaks.
    """
    effective_last_id = last_event_id or request.headers.get("Last-Event-ID")

    async def event_generator():
        queue = await telemetry_event_bus.register_subscriber(last_event_id=effective_last_id)
        try:
            # Yield initial connection handshake comment
            yield ": connected\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event: TelemetryStreamEvent = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield event.to_sse_message()
                except asyncio.TimeoutError:
                    # Keep-alive heartbeat comment
                    yield f": ping {datetime.now(timezone.utc).isoformat()}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            await telemetry_event_bus.unregister_subscriber(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/stream/status",
    status_code=status.HTTP_200_OK,
    summary="Retrieve telemetry event bus status and recent event buffer count",
)
def get_stream_status():
    """Diagnostic endpoint reporting active SSE connections, transport health, and ring buffer depth."""
    status_meta = telemetry_event_bus.get_status()
    return {
        "active_subscribers": telemetry_event_bus.subscriber_count,
        "history_buffer_depth": len(telemetry_event_bus.get_history(limit=0)),
        "max_history": telemetry_event_bus.max_history,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **status_meta,
    }


@router.post(
    "/stream/publish",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Publish a test or external event to the live telemetry stream",
)
def publish_telemetry_event(event: TelemetryStreamEvent):
    """Publish an event to all connected dashboard SSE streams."""
    telemetry_event_bus.publish(event)
    return {
        "status": "published",
        "event_id": event.event_id,
        "event_type": event.event_type,
        "subscribers_notified": telemetry_event_bus.subscriber_count,
    }
