"""REST API router for Unified Observability, Explainability, and Runtime Execution Tracing."""

from datetime import datetime
from typing import List, Optional

from app.core.database import get_db
from app.schemas.observability import (
    AgentExecutionHistoryResponse,
    ExecutionTraceResponse,
    ExecutionTraceSummaryResponse,
    ObservabilityStatisticsResponse,
    TraceEventResponse,
)
from app.services.observability_service import ObservabilityService
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

router = APIRouter(prefix="/observability", tags=["Observability & Explainability"])


@router.get("/health", summary="Observability engine health check")
def observability_health() -> dict:
    """Verify that the Unified Observability & Explainability Engine is online and operational."""
    return {
        "status": "healthy",
        "service": "Unified Observability & Explainability Engine",
        "version": "1.0.0",
    }


@router.get(
    "/traces",
    response_model=List[ExecutionTraceResponse],
    summary="List execution traces with filtering",
)
def list_execution_traces(
    agent_id: Optional[str] = Query(None, description="Filter traces by selected agent UUID"),
    workflow_id: Optional[str] = Query(None, description="Filter traces by Workflow UUID"),
    task_id: Optional[str] = Query(None, description="Filter traces by Task UUID"),
    status: Optional[str] = Query(None, description="Filter by status (STARTED, COMPLETED, FAILED, etc.)"),
    final_outcome: Optional[str] = Query(None, description="Filter by final outcome (SUCCESS, FAILURE, etc.)"),
    limit: int = Query(50, ge=1, le=200, description="Max traces to retrieve"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    db: Session = Depends(get_db),
) -> List[ExecutionTraceResponse]:
    """Retrieve historical execution traces filtered by agent, workflow, task, or outcome."""
    traces = ObservabilityService.get_traces(
        db=db,
        agent_id=agent_id,
        workflow_id=workflow_id,
        task_id=task_id,
        status=status,
        final_outcome=final_outcome,
        limit=limit,
        offset=offset,
    )
    return [ExecutionTraceResponse.model_validate(t) for t in traces]


@router.get(
    "/traces/{trace_id}",
    response_model=ExecutionTraceResponse,
    summary="Retrieve an execution trace by UUID",
)
def get_execution_trace(
    trace_id: str,
    db: Session = Depends(get_db),
) -> ExecutionTraceResponse:
    """Fetch complete raw execution trace record by its unique identifier."""
    trace = ObservabilityService.get_trace(db=db, trace_id=trace_id)
    return ExecutionTraceResponse.model_validate(trace)


@router.get(
    "/traces/{trace_id}/events",
    response_model=List[TraceEventResponse],
    summary="Get ordered event timeline for an execution trace",
)
def get_trace_events(
    trace_id: str,
    event_type: Optional[str] = Query(None, description="Filter by event taxonomy type"),
    severity: Optional[str] = Query(None, description="Filter by event severity"),
    limit: int = Query(100, ge=1, le=500, description="Max events to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    db: Session = Depends(get_db),
) -> List[TraceEventResponse]:
    """Retrieve ordered time-series events illustrating the lifecycle and state transitions of a trace."""
    events = ObservabilityService.get_trace_events(
        db=db,
        trace_id=trace_id,
        event_type=event_type,
        severity=severity,
        limit=limit,
        offset=offset,
    )
    return [TraceEventResponse.model_validate(e) for e in events]


@router.get(
    "/traces/{trace_id}/summary",
    response_model=ExecutionTraceSummaryResponse,
    summary="Get comprehensive explainable trace summary",
)
def get_trace_summary(
    trace_id: str,
    db: Session = Depends(get_db),
) -> ExecutionTraceSummaryResponse:
    """Retrieve an explainable execution summary synthesizing selection rationale, risk, trust,
    and full event timeline.
    """
    return ObservabilityService.get_trace_summary(db=db, trace_id=trace_id)


@router.get(
    "/agents/{agent_id}/history",
    response_model=AgentExecutionHistoryResponse,
    summary="Get execution trace history for an agent",
)
def get_agent_history(
    agent_id: str,
    limit: int = Query(50, ge=1, le=100, description="Max recent traces to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    db: Session = Depends(get_db),
) -> AgentExecutionHistoryResponse:
    """Retrieve aggregated execution metrics and recent execution traces for a specific agent."""
    return ObservabilityService.get_agent_execution_history(
        db=db,
        agent_id=agent_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/statistics",
    response_model=ObservabilityStatisticsResponse,
    summary="Retrieve system-wide observability statistics",
)
def get_observability_statistics(
    start_time: Optional[datetime] = Query(None, description="Optional window start timestamp"),
    end_time: Optional[datetime] = Query(None, description="Optional window end timestamp"),
    db: Session = Depends(get_db),
) -> ObservabilityStatisticsResponse:
    """Compute system-wide aggregated execution rates, success ratio, replacement frequency, and latency averages."""
    return ObservabilityService.get_observability_statistics(
        db=db,
        start_time=start_time,
        end_time=end_time,
    )
