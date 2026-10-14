"""Service layer managing granular Execution Telemetry lifecycle, snapshots, and query operations."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.core.logging import logger
from app.models.telemetry import ExecutionTelemetry
from app.schemas.telemetry import TelemetryFilterParams
from sqlalchemy import desc
from sqlalchemy.orm import Session


class TelemetryService:
    """Service providing robust execution telemetry recording, persistence, and filtering."""

    @staticmethod
    def start_execution(
        db: Session,
        workflow_id: Optional[str],
        workflow_step_id: Optional[str],
        task_id: Optional[str],
        subtask_id: Optional[str],
        agent_id: Optional[str],
        attempt_number: int = 1,
        trust_score: Optional[float] = None,
        trust_confidence: Optional[float] = None,
        risk_score: Optional[float] = None,
        risk_level: Optional[str] = None,
        selected_agent_reason: Optional[str] = None,
        selection_utility: Optional[float] = None,
        selection_snapshot: Optional[Dict[str, Any]] = None,
        input_payload: Optional[Any] = None,
        was_retry: bool = False,
        was_replacement: bool = False,
        replacement_count: int = 0,
        decision_record_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ExecutionTelemetry:
        """Initialize an execution telemetry record at the onset of an agent execution attempt."""
        input_size = len(str(input_payload)) if input_payload is not None else 0
        started_at = datetime.now(timezone.utc)

        telemetry = ExecutionTelemetry(
            workflow_id=workflow_id,
            workflow_step_id=workflow_step_id,
            task_id=task_id,
            subtask_id=subtask_id,
            agent_id=agent_id,
            attempt_number=attempt_number,
            status="RUNNING",
            outcome="PENDING",
            started_at=started_at,
            trust_score_at_execution=trust_score,
            trust_confidence_at_execution=trust_confidence,
            risk_score_at_execution=risk_score,
            risk_level_at_execution=risk_level,
            selected_agent_reason=selected_agent_reason,
            selection_utility=selection_utility,
            selection_snapshot=selection_snapshot or {},
            input_size=input_size,
            was_retry=was_retry,
            was_replacement=was_replacement,
            replacement_count=replacement_count,
            decision_record_id=decision_record_id,
            telemetry_metadata=metadata or {},
        )

        db.add(telemetry)
        db.commit()
        db.refresh(telemetry)

        logger.debug(
            f"Started execution telemetry '{telemetry.id}' for step '{workflow_step_id}' "
            f"agent '{agent_id}' attempt {attempt_number}"
        )
        return telemetry

    @staticmethod
    def complete_execution(
        db: Session,
        telemetry_id: str,
        duration_ms: float,
        output_payload: Optional[Any] = None,
        cpu_usage: Optional[float] = None,
        memory_usage: Optional[float] = None,
        token_usage: Optional[int] = None,
        security_checked: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[ExecutionTelemetry]:
        """Finalize a successful execution telemetry record with duration and output size."""
        telemetry = db.query(ExecutionTelemetry).filter(ExecutionTelemetry.id == telemetry_id).first()
        if not telemetry:
            logger.warning(f"Execution telemetry record '{telemetry_id}' not found for completion")
            return None

        output_size = len(str(output_payload)) if output_payload is not None else 0
        completed_at = datetime.now(timezone.utc)

        telemetry.status = "SUCCESS"
        telemetry.outcome = "SUCCESS"
        telemetry.completed_at = completed_at
        telemetry.duration_ms = duration_ms
        telemetry.output_size = output_size
        telemetry.security_checked = security_checked
        telemetry.security_violation_detected = False

        if cpu_usage is not None:
            telemetry.cpu_usage = cpu_usage
        if memory_usage is not None:
            telemetry.memory_usage = memory_usage
        if token_usage is not None:
            telemetry.token_usage = token_usage
        if metadata:
            updated_meta = dict(telemetry.telemetry_metadata or {})
            updated_meta.update(metadata)
            telemetry.telemetry_metadata = updated_meta

        db.commit()
        db.refresh(telemetry)
        logger.debug(f"Completed execution telemetry '{telemetry_id}' in {duration_ms:.2f}ms")
        return telemetry

    @staticmethod
    def fail_execution(
        db: Session,
        telemetry_id: str,
        duration_ms: float,
        error_message: Optional[str] = None,
        error_type: Optional[str] = None,
        status: str = "FAILED",
        outcome: str = "FAILURE",
        failure_type: Optional[str] = None,
        security_checked: bool = True,
        security_violation_detected: bool = False,
        security_event_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[ExecutionTelemetry]:
        """Record an execution failure, security violation, or timeout in the telemetry record."""
        telemetry = db.query(ExecutionTelemetry).filter(ExecutionTelemetry.id == telemetry_id).first()
        if not telemetry:
            logger.warning(f"Execution telemetry record '{telemetry_id}' not found for failure recording")
            return None

        completed_at = datetime.now(timezone.utc)
        telemetry.status = status
        telemetry.outcome = outcome
        telemetry.completed_at = completed_at
        telemetry.duration_ms = duration_ms
        telemetry.error_message = error_message
        telemetry.error_type = error_type or ("SecurityViolation" if security_violation_detected else "ExecutionError")
        telemetry.failure_type = failure_type
        telemetry.security_checked = security_checked
        telemetry.security_violation_detected = security_violation_detected
        if security_event_id:
            telemetry.security_event_id = security_event_id

        if metadata:
            updated_meta = dict(telemetry.telemetry_metadata or {})
            updated_meta.update(metadata)
            telemetry.telemetry_metadata = updated_meta

        db.commit()
        db.refresh(telemetry)
        logger.debug(f"Failed execution telemetry '{telemetry_id}' with status='{status}' outcome='{outcome}'")
        return telemetry

    @staticmethod
    def record_recovery(
        db: Session,
        telemetry_id: str,
        recovery_strategy: Optional[str] = None,
        recovery_status: Optional[str] = None,
        recovery_event_id: Optional[str] = None,
        replacement_agent_id: Optional[str] = None,
        was_retry: Optional[bool] = None,
        was_replacement: Optional[bool] = None,
        replacement_count: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[ExecutionTelemetry]:
        """Augment telemetry record with recovery decision and resolution details."""
        telemetry = db.query(ExecutionTelemetry).filter(ExecutionTelemetry.id == telemetry_id).first()
        if not telemetry:
            return None

        if recovery_strategy:
            telemetry.recovery_strategy = recovery_strategy
        if recovery_status:
            telemetry.recovery_status = recovery_status
        if recovery_event_id:
            telemetry.recovery_event_id = recovery_event_id
        if replacement_agent_id:
            telemetry.replacement_agent_id = replacement_agent_id
        if was_retry is not None:
            telemetry.was_retry = was_retry
        if was_replacement is not None:
            telemetry.was_replacement = was_replacement
        if replacement_count is not None:
            telemetry.replacement_count = replacement_count

        if metadata:
            updated_meta = dict(telemetry.telemetry_metadata or {})
            updated_meta.update(metadata)
            telemetry.telemetry_metadata = updated_meta

        db.commit()
        db.refresh(telemetry)
        return telemetry

    @staticmethod
    def get_telemetry_by_id(db: Session, telemetry_id: str) -> Optional[ExecutionTelemetry]:
        """Fetch execution telemetry by primary key."""
        return db.query(ExecutionTelemetry).filter(ExecutionTelemetry.id == telemetry_id).first()

    @staticmethod
    def list_telemetry(
        db: Session,
        filters: TelemetryFilterParams,
    ) -> Tuple[List[ExecutionTelemetry], int]:
        """Query paginated execution telemetry matching multi-factor filter criteria."""
        query = db.query(ExecutionTelemetry)

        if filters.agent_id:
            query = query.filter(ExecutionTelemetry.agent_id == filters.agent_id)
        if filters.workflow_id:
            query = query.filter(ExecutionTelemetry.workflow_id == filters.workflow_id)
        if filters.workflow_step_id:
            query = query.filter(ExecutionTelemetry.workflow_step_id == filters.workflow_step_id)
        if filters.status:
            query = query.filter(ExecutionTelemetry.status == filters.status)
        if filters.outcome:
            query = query.filter(ExecutionTelemetry.outcome == filters.outcome)
        if filters.failure_type:
            query = query.filter(ExecutionTelemetry.failure_type == filters.failure_type)
        if filters.was_retry is not None:
            query = query.filter(ExecutionTelemetry.was_retry == filters.was_retry)
        if filters.was_replacement is not None:
            query = query.filter(ExecutionTelemetry.was_replacement == filters.was_replacement)
        if filters.security_violation_detected is not None:
            query = query.filter(ExecutionTelemetry.security_violation_detected == filters.security_violation_detected)
        if filters.start_time:
            query = query.filter(ExecutionTelemetry.started_at >= filters.start_time)
        if filters.end_time:
            query = query.filter(ExecutionTelemetry.started_at <= filters.end_time)

        total = query.count()
        items = query.order_by(desc(ExecutionTelemetry.started_at)).offset(filters.offset).limit(filters.limit).all()
        return items, total

    @staticmethod
    def get_telemetry_for_workflow(db: Session, workflow_id: str) -> List[ExecutionTelemetry]:
        """Retrieve all chronological execution telemetry entries for a workflow."""
        return (
            db.query(ExecutionTelemetry)
            .filter(ExecutionTelemetry.workflow_id == workflow_id)
            .order_by(ExecutionTelemetry.started_at.asc())
            .all()
        )

    @staticmethod
    def get_telemetry_for_agent(db: Session, agent_id: str, limit: int = 100) -> List[ExecutionTelemetry]:
        """Retrieve latest execution telemetry entries assigned to a specific agent."""
        return (
            db.query(ExecutionTelemetry)
            .filter(ExecutionTelemetry.agent_id == agent_id)
            .order_by(desc(ExecutionTelemetry.started_at))
            .limit(limit)
            .all()
        )
