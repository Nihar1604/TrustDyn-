"""Service layer managing failure recovery operations, agent replacement orchestration, and recovery audit trails."""

import logging
from typing import List, Optional

from app.models.recovery import (
    FailureType,
    RecoveryEvent,
    RecoveryStatus,
    RecoveryStrategy,
)
from app.models.workflow import (
    WorkflowStep,
    WorkflowStepStatus,
)
from app.orchestration.exceptions import (
    WorkflowStepNotFoundException,
)
from app.orchestration.recovery_manager import recovery_manager
from app.schemas.recovery import (
    RecoveryEventResponse,
    StepRecoveryHistoryResponse,
    WorkflowStepRecoveryRequest,
    WorkflowStepRecoveryResult,
)
from app.schemas.runtime import StepExecutionRequest
from sqlalchemy.orm import Session

logger = logging.getLogger("trust_orchestrator.recovery_service")


class RecoveryService:
    """Service managing execution recovery workflows, agent replacement triggers, and audit logging."""

    @staticmethod
    def list_recovery_events(
        db: Session,
        workflow_id: Optional[str] = None,
        workflow_step_id: Optional[str] = None,
        failed_agent_id: Optional[str] = None,
        failure_type: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[RecoveryEvent]:
        """Query recovery events with optional filtering by workflow, step, agent, failure type, or status."""
        query = db.query(RecoveryEvent)
        if workflow_id:
            query = query.filter(RecoveryEvent.workflow_id == workflow_id)
        if workflow_step_id:
            query = query.filter(RecoveryEvent.workflow_step_id == workflow_step_id)
        if failed_agent_id:
            query = query.filter(RecoveryEvent.failed_agent_id == failed_agent_id)
        if failure_type:
            query = query.filter(RecoveryEvent.failure_type == failure_type.upper())
        if status:
            query = query.filter(RecoveryEvent.status == status.upper())

        return query.order_by(RecoveryEvent.created_at.desc()).limit(limit).all()

    @staticmethod
    def get_step_recovery_history(db: Session, step_id: str) -> StepRecoveryHistoryResponse:
        """Retrieve the complete recovery event history for a specific workflow step."""
        step = db.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
        if not step:
            raise WorkflowStepNotFoundException(step_id=step_id)

        events = (
            db.query(RecoveryEvent)
            .filter(RecoveryEvent.workflow_step_id == step_id)
            .order_by(RecoveryEvent.created_at.asc())
            .all()
        )

        return StepRecoveryHistoryResponse(
            workflow_step_id=step.id,
            workflow_id=step.workflow_id,
            total_events=len(events),
            events=[RecoveryEventResponse.model_validate(e) for e in events],
        )

    @staticmethod
    def get_agent_recovery_history(db: Session, agent_id: str, limit: int = 50) -> List[RecoveryEventResponse]:
        """Retrieve recovery events associated with a specific agent as failed or replacement."""
        events = (
            db.query(RecoveryEvent)
            .filter((RecoveryEvent.failed_agent_id == agent_id) | (RecoveryEvent.replacement_agent_id == agent_id))
            .order_by(RecoveryEvent.created_at.desc())
            .limit(limit)
            .all()
        )
        return [RecoveryEventResponse.model_validate(e) for e in events]

    @staticmethod
    def recover_workflow_step(
        db: Session,
        workflow_id: str,
        step_id: str,
        request: Optional[WorkflowStepRecoveryRequest] = None,
    ) -> WorkflowStepRecoveryResult:
        """Manually or programmatically trigger resilient recovery and re-execution for a workflow step."""
        step = (
            db.query(WorkflowStep).filter(WorkflowStep.id == step_id, WorkflowStep.workflow_id == workflow_id).first()
        )
        if not step:
            raise WorkflowStepNotFoundException(step_id=step_id, workflow_id=workflow_id)

        # Import runtime orchestrator to execute recovery step
        from app.orchestration.runtime_orchestrator import runtime_orchestrator

        req = request or WorkflowStepRecoveryRequest()
        excluded = list(req.excluded_agent_ids or [])
        if req.force_replacement and step.selected_agent_id and step.selected_agent_id not in excluded:
            excluded.append(step.selected_agent_id)

        previous_agent_id = step.selected_agent_id

        # Record manual recovery attempt event
        rec_event = recovery_manager.create_recovery_event(
            db=db,
            workflow_id=workflow_id,
            workflow_step_id=step_id,
            failed_agent_id=previous_agent_id,
            failure_type=FailureType.AGENT_FAILURE,
            strategy=RecoveryStrategy.REPLACE_AGENT if req.force_replacement else RecoveryStrategy.RETRY_SAME_AGENT,
            attempt_number=(len(step.attempts) + 1 if hasattr(step, "attempts") and step.attempts else 1),
            reason=f"Recovery triggered via RecoveryService API (force_replacement={req.force_replacement})",
            context_snapshot=step.input_context or {},
            metadata={"manual_trigger": True, "excluded_agents": excluded},
            status=RecoveryStatus.IN_PROGRESS,
        )

        exec_req = StepExecutionRequest(
            policy=req.policy,
            max_retries=(req.max_retries if req.max_retries is not None else 2),
            excluded_agent_ids=excluded,
        )

        try:
            exec_result = runtime_orchestrator.execute_step(
                db=db,
                workflow_id=workflow_id,
                step_id=step_id,
                request=exec_req,
            )

            is_success = exec_result.status == WorkflowStepStatus.COMPLETED.value
            recovery_status = RecoveryStatus.SUCCESS if is_success else RecoveryStatus.FAILED

            recovery_manager.resolve_recovery_event(
                db=db,
                event=rec_event,
                status=recovery_status,
                replacement_agent_id=exec_result.selected_agent_id,
                reason=f"Step execution resulted in status: {exec_result.status}",
            )

            rec_strategy = (
                RecoveryStrategy.REPLACE_AGENT if req.force_replacement else RecoveryStrategy.RETRY_SAME_AGENT
            )

            return WorkflowStepRecoveryResult(
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                recovered=is_success,
                previous_agent_id=previous_agent_id,
                replacement_agent_id=exec_result.selected_agent_id,
                replacement_agent_name=exec_result.selected_agent_name,
                recovery_strategy=rec_strategy,
                total_attempts=exec_result.total_attempts,
                status=exec_result.status,
                error=exec_result.error,
                output=exec_result.output,
                recovery_event_id=rec_event.id,
            )

        except Exception as exc:
            logger.exception(f"Exception during step recovery '{step_id}': {exc}")
            recovery_manager.resolve_recovery_event(
                db=db,
                event=rec_event,
                status=RecoveryStatus.FAILED,
                replacement_agent_id=None,
                reason=f"Recovery exception: {str(exc)}",
            )
            return WorkflowStepRecoveryResult(
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                recovered=False,
                previous_agent_id=previous_agent_id,
                replacement_agent_id=None,
                replacement_agent_name=None,
                recovery_strategy=RecoveryStrategy.FAIL_WORKFLOW,
                total_attempts=1,
                status=WorkflowStepStatus.FAILED.value,
                error=str(exc),
                output=None,
                recovery_event_id=rec_event.id,
            )


# Global singleton instance
recovery_service = RecoveryService()
