"""Service layer for Unified Observability, Explainability, and Execution Traces."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core.exceptions import ResourceNotFoundException
from app.core.logging import logger
from app.models.agent import Agent
from app.models.observability import (
    ExecutionTrace,
    ExecutionTraceEvent,
    TraceEventSeverity,
    TraceEventType,
    TraceStatus,
)
from app.orchestration.explainability_engine import ExplainabilityEngine
from app.schemas.observability import (
    AgentExecutionHistoryResponse,
    ExecutionTraceResponse,
    ExecutionTraceSummaryResponse,
    ObservabilityStatisticsResponse,
    TraceEventResponse,
)
from sqlalchemy import desc, func
from sqlalchemy.orm import Session


class ObservabilityService:
    """Centralized service managing execution trace lifecycles, structured events, explainability, and analytics."""

    @classmethod
    def create_trace(
        cls,
        db: Session,
        workflow_id: Optional[str] = None,
        workflow_step_id: Optional[str] = None,
        task_id: Optional[str] = None,
        subtask_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ExecutionTrace:
        """Initialize a new execution trace entity with fault-isolation."""
        tid = trace_id or str(uuid.uuid4())
        try:
            trace = ExecutionTrace(
                id=tid,
                workflow_id=workflow_id,
                workflow_step_id=workflow_step_id,
                task_id=task_id,
                subtask_id=subtask_id,
                status=TraceStatus.STARTED.value,
                started_at=datetime.now(timezone.utc),
                trace_metadata=metadata or {},
            )
            db.add(trace)
            db.commit()
            db.refresh(trace)
            return trace
        except Exception as exc:
            db.rollback()
            logger.warning("Failed to persist ExecutionTrace '%s': %s", tid, str(exc))
            return ExecutionTrace(
                id=tid,
                workflow_id=workflow_id,
                workflow_step_id=workflow_step_id,
                task_id=task_id,
                subtask_id=subtask_id,
                status=TraceStatus.STARTED.value,
            )

    @classmethod
    def record_event(
        cls,
        db: Session,
        trace_id: str,
        event_type: str,
        message: str,
        severity: str = TraceEventSeverity.INFO.value,
        agent_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        workflow_step_id: Optional[str] = None,
        task_id: Optional[str] = None,
        decision_record_id: Optional[str] = None,
        duration_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[ExecutionTraceEvent]:
        """Record an immutable, chronological event entry within a trace."""
        try:
            event = ExecutionTraceEvent(
                trace_id=trace_id,
                event_type=event_type,
                severity=severity,
                event_message=message,
                agent_id=agent_id,
                workflow_id=workflow_id,
                workflow_step_id=workflow_step_id,
                task_id=task_id,
                decision_record_id=decision_record_id,
                duration_ms=duration_ms,
                event_metadata=metadata or {},
                timestamp=datetime.now(timezone.utc),
            )
            db.add(event)
            db.commit()
            db.refresh(event)
            return event
        except Exception as exc:
            db.rollback()
            logger.warning("Failed to record ExecutionTraceEvent for trace '%s': %s", trace_id, str(exc))
            return None

    @classmethod
    def update_trace(
        cls,
        db: Session,
        trace_id: str,
        **kwargs: Any,
    ) -> Optional[ExecutionTrace]:
        """Update trace metrics, candidate snapshots, and references safely."""
        try:
            trace = db.query(ExecutionTrace).filter(ExecutionTrace.id == trace_id).first()
            if not trace:
                return None

            for key, value in kwargs.items():
                if hasattr(trace, key) and value is not None:
                    setattr(trace, key, value)

            db.commit()
            db.refresh(trace)
            return trace
        except Exception as exc:
            db.rollback()
            logger.warning("Failed to update ExecutionTrace '%s': %s", trace_id, str(exc))
            return None

    @classmethod
    def complete_trace(
        cls,
        db: Session,
        trace_id: str,
        final_outcome: str,
        status: str = TraceStatus.COMPLETED.value,
        total_duration_ms: Optional[float] = None,
        execution_duration_ms: Optional[float] = None,
        trust_score_after: Optional[float] = None,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[ExecutionTrace]:
        """Finalize an execution trace with outcome, duration, trust shift, and explainability narrative."""
        try:
            trace = db.query(ExecutionTrace).filter(ExecutionTrace.id == trace_id).first()
            if not trace:
                return None

            trace.final_outcome = final_outcome
            trace.status = status
            trace.completed_at = datetime.now(timezone.utc)
            if total_duration_ms is not None:
                trace.total_duration_ms = total_duration_ms
            if execution_duration_ms is not None:
                trace.execution_duration_ms = execution_duration_ms
            if trust_score_after is not None:
                trace.trust_score_after = trust_score_after
                if trace.trust_score_before is not None:
                    trace.trust_delta = round(trust_score_after - trace.trust_score_before, 4)

            meta = dict(trace.trace_metadata or {})
            if metadata:
                meta.update(metadata)
            if error_message:
                meta["error_message"] = error_message
            trace.trace_metadata = meta

            # Generate narrative if not already provided
            agent_name = trace.selected_agent.name if trace.selected_agent else None
            if not trace.explanation_summary:
                trace.explanation_summary = ExplainabilityEngine.generate_trace_narrative(
                    trace_id=trace.id,
                    workflow_step_id=trace.workflow_step_id,
                    selected_agent_name=agent_name,
                    final_outcome=final_outcome,
                    total_duration_ms=trace.total_duration_ms,
                    replacement_count=trace.replacement_count or 0,
                )

            db.commit()
            db.refresh(trace)
            return trace
        except Exception as exc:
            db.rollback()
            logger.warning("Failed to complete ExecutionTrace '%s': %s", trace_id, str(exc))
            return None

    @classmethod
    def get_trace(cls, db: Session, trace_id: str) -> ExecutionTrace:
        """Retrieve an execution trace entity by UUID."""
        trace = db.query(ExecutionTrace).filter(ExecutionTrace.id == trace_id).first()
        if not trace:
            raise ResourceNotFoundException(f"Execution trace with ID '{trace_id}' was not found.")
        return trace

    @classmethod
    def get_traces(
        cls,
        db: Session,
        agent_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        task_id: Optional[str] = None,
        status: Optional[str] = None,
        final_outcome: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ExecutionTrace]:
        """Query execution traces with flexible multi-attribute filters."""
        query = db.query(ExecutionTrace)
        if agent_id:
            query = query.filter(ExecutionTrace.selected_agent_id == agent_id)
        if workflow_id:
            query = query.filter(ExecutionTrace.workflow_id == workflow_id)
        if task_id:
            query = query.filter(ExecutionTrace.task_id == task_id)
        if status:
            query = query.filter(ExecutionTrace.status == status)
        if final_outcome:
            query = query.filter(ExecutionTrace.final_outcome == final_outcome)

        return query.order_by(desc(ExecutionTrace.started_at)).offset(offset).limit(limit).all()

    @classmethod
    def get_trace_events(
        cls,
        db: Session,
        trace_id: str,
        event_type: Optional[str] = None,
        severity: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[ExecutionTraceEvent]:
        """Retrieve ordered time-series events for a specific trace."""
        query = db.query(ExecutionTraceEvent).filter(ExecutionTraceEvent.trace_id == trace_id)
        if event_type:
            query = query.filter(ExecutionTraceEvent.event_type == event_type)
        if severity:
            query = query.filter(ExecutionTraceEvent.severity == severity)

        return query.order_by(ExecutionTraceEvent.timestamp.asc()).offset(offset).limit(limit).all()

    @classmethod
    def get_trace_summary(cls, db: Session, trace_id: str) -> ExecutionTraceSummaryResponse:
        """Construct an aggregated trace summary with ordered event timeline for UI / dashboard consumption."""
        trace = cls.get_trace(db=db, trace_id=trace_id)
        events = cls.get_trace_events(db=db, trace_id=trace_id, limit=200)

        agent_name = trace.selected_agent.name if trace.selected_agent else None
        dec_state = trace.decision_record.decision if trace.decision_record else None

        security_count = sum(1 for e in events if e.event_type == TraceEventType.SECURITY_VIOLATION.value)

        return ExecutionTraceSummaryResponse(
            trace_id=trace.id,
            task_id=trace.task_id,
            workflow_id=trace.workflow_id,
            workflow_step_id=trace.workflow_step_id,
            status=trace.status,
            final_outcome=trace.final_outcome,
            total_duration_ms=trace.total_duration_ms,
            selected_agent_id=trace.selected_agent_id,
            selected_agent_name=agent_name,
            candidate_count=trace.candidate_count or 0,
            rejection_count=trace.rejection_count or 0,
            replacement_count=trace.replacement_count or 0,
            decision_state=dec_state,
            enforced_action=trace.enforced_action,
            trust_score_before=trace.trust_score_before,
            trust_score_after=trace.trust_score_after,
            trust_delta=trace.trust_delta,
            risk_score=trace.risk_score,
            risk_level=trace.risk_level,
            adaptive_performance_score=trace.adaptive_performance_score,
            security_event_count=security_count,
            explanation_summary=trace.explanation_summary,
            explanation_details=trace.explanation_details or {},
            timeline=[TraceEventResponse.model_validate(e) for e in events],
        )

    @classmethod
    def get_agent_execution_history(
        cls,
        db: Session,
        agent_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> AgentExecutionHistoryResponse:
        """Aggregate execution trace statistics and return recent traces for a specific agent."""
        agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            raise ResourceNotFoundException(f"Agent with ID '{agent_id}' was not found.")

        query = db.query(ExecutionTrace).filter(ExecutionTrace.selected_agent_id == agent_id)
        traces = query.order_by(desc(ExecutionTrace.started_at)).offset(offset).limit(limit).all()

        total = query.count()
        successes = query.filter(ExecutionTrace.final_outcome == "SUCCESS").count()
        failures = query.filter(
            ExecutionTrace.final_outcome.in_(["FAILURE", "FAILED", "TIMEOUT", "SECURITY_VIOLATION"])
        ).count()

        durations = [
            t.execution_duration_ms or t.total_duration_ms
            for t in traces
            if (t.execution_duration_ms or t.total_duration_ms)
        ]
        avg_dur = round(sum(durations) / len(durations), 2) if durations else 0.0

        return AgentExecutionHistoryResponse(
            agent_id=agent.id,
            agent_name=agent.name,
            total_traces=total,
            successful_executions=successes,
            failed_executions=failures,
            average_duration_ms=avg_dur,
            recent_traces=[ExecutionTraceResponse.model_validate(t) for t in traces],
        )

    @classmethod
    def get_observability_statistics(
        cls,
        db: Session,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> ObservabilityStatisticsResponse:
        """Compute system-wide aggregated observability, trace execution, and decision accuracy statistics."""
        query = db.query(ExecutionTrace)
        if start_time:
            query = query.filter(ExecutionTrace.started_at >= start_time)
        if end_time:
            query = query.filter(ExecutionTrace.started_at <= end_time)

        total_traces = query.count()
        if total_traces == 0:
            return ObservabilityStatisticsResponse(
                total_traces=0,
                successful_executions=0,
                failed_executions=0,
                timeout_count=0,
                security_violation_count=0,
                replacement_count=0,
                average_execution_latency_ms=0.0,
                decision_approval_rate=0.0,
                decision_rejection_rate=0.0,
                decision_defer_rate=0.0,
                success_rate=0.0,
            )

        successes = query.filter(ExecutionTrace.final_outcome == "SUCCESS").count()
        failed = query.filter(ExecutionTrace.final_outcome.in_(["FAILURE", "FAILED"])).count()
        timeouts = query.filter(ExecutionTrace.final_outcome == "TIMEOUT").count()
        sec_violations = query.filter(ExecutionTrace.final_outcome == "SECURITY_VIOLATION").count()

        # Decision metrics
        approvals = query.filter(ExecutionTrace.enforced_action.in_(["EXECUTE", "EXECUTE_WITH_WARNING"])).count()
        rejections = query.filter(ExecutionTrace.enforced_action == "REJECT").count()
        defers = query.filter(ExecutionTrace.enforced_action == "DEFER").count()

        # Replacement count aggregate
        replacements = db.query(func.coalesce(func.sum(ExecutionTrace.replacement_count), 0)).scalar() or 0

        # Avg latency
        avg_lat = db.query(func.coalesce(func.avg(ExecutionTrace.total_duration_ms), 0.0)).scalar() or 0.0

        success_rate = round(successes / total_traces, 4) if total_traces > 0 else 0.0
        approval_rate = round(approvals / total_traces, 4) if total_traces > 0 else 0.0
        rejection_rate = round(rejections / total_traces, 4) if total_traces > 0 else 0.0
        defer_rate = round(defers / total_traces, 4) if total_traces > 0 else 0.0

        return ObservabilityStatisticsResponse(
            total_traces=total_traces,
            successful_executions=successes,
            failed_executions=failed,
            timeout_count=timeouts,
            security_violation_count=sec_violations,
            replacement_count=int(replacements),
            average_execution_latency_ms=round(float(avg_lat), 2),
            decision_approval_rate=approval_rate,
            decision_rejection_rate=rejection_rate,
            decision_defer_rate=defer_rate,
            success_rate=success_rate,
        )
