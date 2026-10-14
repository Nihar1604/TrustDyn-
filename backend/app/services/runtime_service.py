"""Service layer coordinating Trust-Aware Runtime Step Execution and Execution Attempts History."""

from typing import TYPE_CHECKING, List, Optional

from app.core.logging import get_logger
from app.models.workflow import WorkflowStep
from app.models.workflow_attempt import WorkflowStepAttempt
from app.orchestration.exceptions import WorkflowStepNotFoundException
from app.schemas.runtime import (
    StepExecutionAttemptResponse,
    StepExecutionRequest,
    StepExecutionResult,
)
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    from app.orchestration.runtime_orchestrator import RuntimeOrchestrator

logger = get_logger("runtime_service")


class RuntimeService:
    """Business logic service for executing workflow steps, coordinating dynamic selection,
    recording telemetry, updating trust, and querying attempt audit logs."""

    def __init__(self, orchestrator: Optional["RuntimeOrchestrator"] = None):
        self._orchestrator = orchestrator

    @property
    def orchestrator(self):
        if self._orchestrator is None:
            from app.orchestration.runtime_orchestrator import runtime_orchestrator

            return runtime_orchestrator
        return self._orchestrator

    def execute_workflow_step(
        self,
        db: Session,
        workflow_id: str,
        step_id: str,
        request: Optional[StepExecutionRequest] = None,
    ) -> StepExecutionResult:
        """Execute a workflow step via the Trust-Aware Runtime Orchestrator."""
        return self.orchestrator.execute_step(
            db=db,
            workflow_id=workflow_id,
            step_id=step_id,
            request=request,
        )

    def get_step_attempts(
        self,
        db: Session,
        workflow_id: str,
        step_id: str,
    ) -> List[StepExecutionAttemptResponse]:
        """Retrieve the historical list of execution attempts and telemetry snapshots for a step."""
        step = (
            db.query(WorkflowStep).filter(WorkflowStep.id == step_id, WorkflowStep.workflow_id == workflow_id).first()
        )
        if not step:
            raise WorkflowStepNotFoundException(step_id=step_id, workflow_id=workflow_id)

        attempts = (
            db.query(WorkflowStepAttempt)
            .filter(
                WorkflowStepAttempt.workflow_step_id == step_id,
                WorkflowStepAttempt.workflow_id == workflow_id,
            )
            .order_by(WorkflowStepAttempt.attempt_number.asc())
            .all()
        )

        return [
            StepExecutionAttemptResponse(
                id=a.id,
                workflow_id=a.workflow_id,
                workflow_step_id=a.workflow_step_id,
                agent_id=a.agent_id,
                agent_name=a.agent.name if a.agent else None,
                attempt_number=a.attempt_number,
                status=a.status,
                started_at=a.started_at,
                completed_at=a.completed_at,
                execution_time_ms=a.execution_time_ms,
                trust_score_before=a.trust_score_before,
                trust_score_after=a.trust_score_after,
                error=a.error,
                output=a.output,
                selection_snapshot=a.selection_snapshot,
            )
            for a in attempts
        ]


# Global singleton service instance
runtime_service = RuntimeService()
