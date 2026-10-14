"""Service layer managing Workflow lifecycle, DAG batch execution planning, and state transitions."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core.logging import logger
from app.models.task import SubTask, SubTaskStatus, Task
from app.models.workflow import (
    Workflow,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepStatus,
)
from app.orchestration.context_propagation import build_subtask_input_context
from app.orchestration.exceptions import (
    WorkflowExecutionException,
    WorkflowNotFoundException,
    WorkflowStepNotFoundException,
)
from app.orchestration.workflow_planner import workflow_planner
from app.orchestration.workflow_state import (
    WorkflowStateMachine,
    WorkflowStepStateMachine,
)
from app.schemas.workflow import (
    WorkflowAdvanceResponse,
    WorkflowStepResponse,
)
from app.services.task_service import TaskNotFoundException
from app.services.telemetry_event_bus import telemetry_event_bus
from sqlalchemy.orm import Session


class WorkflowService:
    """Service encapsulating workflow execution plan generation, state progression, and step transitions."""

    @staticmethod
    def create_workflow(db: Session, task_id: str) -> Workflow:
        """Generate an execution plan and persist a new Workflow with linked WorkflowSteps."""
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise TaskNotFoundException(task_id=task_id)

        subtasks = db.query(SubTask).filter(SubTask.task_id == task_id).order_by(SubTask.created_at).all()
        if not subtasks:
            raise WorkflowExecutionException(
                message=f"Cannot create workflow for task '{task_id}': Task has no subtasks. Decompose task first."
            )

        # Generate topological execution plan
        plan = workflow_planner.create_plan(task_id=task.id, subtasks=subtasks)

        # Create Workflow DB record
        workflow = Workflow(
            task_id=task.id,
            status=WorkflowStatus.PLANNED.value,
            current_batch=1,
            total_batches=plan.total_batches,
            execution_plan=plan.model_dump(),
            context=dict(task.context or {}),
        )
        db.add(workflow)
        db.flush()

        # Map subtasks to workflow steps
        subtask_map = {st.id: st for st in subtasks}
        alias_to_subtask = {f"S{i+1}": st for i, st in enumerate(subtasks)}

        for batch in plan.batches:
            for batch_subtask in batch.subtasks:
                st = subtask_map.get(batch_subtask.subtask_id) or alias_to_subtask.get(batch_subtask.subtask_alias)
                st_id = st.id if st else batch_subtask.subtask_id

                step = WorkflowStep(
                    workflow_id=workflow.id,
                    subtask_id=st_id,
                    subtask_alias=batch_subtask.subtask_alias,
                    batch_number=batch.batch_number,
                    status=WorkflowStepStatus.PENDING.value,
                    input_context=dict(st.input_context or {}) if st else {},
                    output_context={},
                    artifacts=[],
                )
                db.add(step)

        db.commit()
        db.refresh(workflow)
        telemetry_event_bus.publish_sync(
            event_type="workflow.created",
            workflow_id=workflow.id,
            task_id=task.id,
            payload={"status": workflow.status, "total_batches": workflow.total_batches},
        )
        logger.info(
            "Workflow created successfully: workflow_id=%s task_id=%s total_batches=%d",
            workflow.id,
            task.id,
            workflow.total_batches,
        )
        return workflow

    @staticmethod
    def get_workflow(db: Session, workflow_id: str) -> Optional[Workflow]:
        """Retrieve workflow by ID."""
        return db.query(Workflow).filter(Workflow.id == workflow_id).first()

    @staticmethod
    def get_workflow_or_404(db: Session, workflow_id: str) -> Workflow:
        """Retrieve workflow by ID or raise 404."""
        workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
        if not workflow:
            raise WorkflowNotFoundException(workflow_id=workflow_id)
        return workflow

    @staticmethod
    def get_step_or_404(db: Session, workflow_id: str, step_id: str) -> WorkflowStep:
        """Retrieve workflow step by ID or raise 404."""
        step = (
            db.query(WorkflowStep).filter(WorkflowStep.workflow_id == workflow_id, WorkflowStep.id == step_id).first()
        )
        if not step:
            raise WorkflowStepNotFoundException(step_id=step_id, workflow_id=workflow_id)
        return step

    @staticmethod
    def start_workflow(db: Session, workflow_id: str) -> Workflow:
        """Start workflow execution and mark initial root subtasks READY."""
        workflow = WorkflowService.get_workflow_or_404(db=db, workflow_id=workflow_id)

        # Validate workflow transition
        current_status = WorkflowStatus(workflow.status)
        WorkflowStateMachine.validate_transition(current_status, WorkflowStatus.RUNNING)

        workflow.status = WorkflowStatus.RUNNING.value
        workflow.started_at = datetime.now(timezone.utc)
        workflow.current_batch = 1

        # Mark all batch 1 (root) steps as READY
        for step in workflow.steps:
            if step.batch_number == 1 and step.status == WorkflowStepStatus.PENDING.value:
                WorkflowStepStateMachine.validate_transition(WorkflowStepStatus(step.status), WorkflowStepStatus.READY)
                step.status = WorkflowStepStatus.READY.value
                if step.subtask:
                    step.subtask.status = SubTaskStatus.READY.value

        db.commit()
        db.refresh(workflow)
        telemetry_event_bus.publish_sync(
            event_type="workflow.started",
            workflow_id=workflow_id,
            task_id=workflow.task_id,
            payload={"status": workflow.status, "current_batch": workflow.current_batch},
        )
        logger.info("Workflow started: workflow_id=%s", workflow_id)
        return workflow

    @staticmethod
    def pause_workflow(db: Session, workflow_id: str) -> Workflow:
        """Pause a currently running workflow."""
        workflow = WorkflowService.get_workflow_or_404(db=db, workflow_id=workflow_id)
        current_status = WorkflowStatus(workflow.status)
        WorkflowStateMachine.validate_transition(current_status, WorkflowStatus.PAUSED)

        workflow.status = WorkflowStatus.PAUSED.value
        db.commit()
        db.refresh(workflow)
        logger.info("Workflow paused: workflow_id=%s", workflow_id)
        return workflow

    @staticmethod
    def resume_workflow(db: Session, workflow_id: str) -> Workflow:
        """Resume a paused workflow back to RUNNING."""
        workflow = WorkflowService.get_workflow_or_404(db=db, workflow_id=workflow_id)
        current_status = WorkflowStatus(workflow.status)
        WorkflowStateMachine.validate_transition(current_status, WorkflowStatus.RUNNING)

        workflow.status = WorkflowStatus.RUNNING.value
        db.commit()
        db.refresh(workflow)
        logger.info("Workflow resumed: workflow_id=%s", workflow_id)
        return workflow

    @staticmethod
    def cancel_workflow(db: Session, workflow_id: str) -> Workflow:
        """Cancel a workflow and mark all non-terminal steps SKIPPED."""
        workflow = WorkflowService.get_workflow_or_404(db=db, workflow_id=workflow_id)
        current_status = WorkflowStatus(workflow.status)
        WorkflowStateMachine.validate_transition(current_status, WorkflowStatus.CANCELLED)

        workflow.status = WorkflowStatus.CANCELLED.value
        workflow.completed_at = datetime.now(timezone.utc)

        for step in workflow.steps:
            if step.status in [
                WorkflowStepStatus.PENDING.value,
                WorkflowStepStatus.READY.value,
                WorkflowStepStatus.RUNNING.value,
                WorkflowStepStatus.BLOCKED.value,
            ]:
                step.status = WorkflowStepStatus.SKIPPED.value
                if step.subtask:
                    step.subtask.status = SubTaskStatus.SKIPPED.value

        db.commit()
        db.refresh(workflow)
        telemetry_event_bus.publish_sync(
            event_type="workflow.cancelled",
            workflow_id=workflow_id,
            task_id=workflow.task_id,
            payload={"status": workflow.status},
        )
        logger.info("Workflow cancelled: workflow_id=%s", workflow_id)
        return workflow

    @staticmethod
    def start_step(
        db: Session,
        workflow_id: str,
        step_id: str,
        agent_id: Optional[str] = None,
    ) -> WorkflowStep:
        """Transition a step from READY to RUNNING."""
        workflow = WorkflowService.get_workflow_or_404(db=db, workflow_id=workflow_id)
        if workflow.status != WorkflowStatus.RUNNING.value:
            raise WorkflowExecutionException(
                message=f"Cannot execute step: Workflow '{workflow_id}' is currently in state '{workflow.status}'."
            )

        step = WorkflowService.get_step_or_404(db=db, workflow_id=workflow_id, step_id=step_id)
        current_step_status = WorkflowStepStatus(step.status)
        WorkflowStepStateMachine.validate_transition(current_step_status, WorkflowStepStatus.RUNNING)

        step.status = WorkflowStepStatus.RUNNING.value
        step.started_at = datetime.now(timezone.utc)
        if agent_id:
            step.selected_agent_id = agent_id
        if step.subtask:
            step.subtask.status = SubTaskStatus.RUNNING.value

        db.commit()
        db.refresh(step)
        telemetry_event_bus.publish_sync(
            event_type="task.started",
            workflow_id=workflow_id,
            task_id=step.subtask_id,
            agent_id=step.selected_agent_id,
            payload={"step_id": step.id, "subtask_alias": step.subtask_alias, "batch_number": step.batch_number},
        )
        logger.info("Workflow step started: step_id=%s workflow_id=%s", step_id, workflow_id)
        return step

    @staticmethod
    def complete_step(
        db: Session,
        workflow_id: str,
        step_id: str,
        output_context: Optional[Dict[str, Any]] = None,
        artifacts: Optional[List[Dict[str, Any]]] = None,
    ) -> WorkflowStep:
        """Transition a step from RUNNING to COMPLETED and persist execution results."""
        WorkflowService.get_workflow_or_404(db=db, workflow_id=workflow_id)
        step = WorkflowService.get_step_or_404(db=db, workflow_id=workflow_id, step_id=step_id)

        current_step_status = WorkflowStepStatus(step.status)
        WorkflowStepStateMachine.validate_transition(current_step_status, WorkflowStepStatus.COMPLETED)

        step.status = WorkflowStepStatus.COMPLETED.value
        step.output_context = dict(output_context or {})
        step.artifacts = list(artifacts or [])
        step.completed_at = datetime.now(timezone.utc)

        if step.subtask:
            step.subtask.status = SubTaskStatus.COMPLETED.value
            step.subtask.expected_output = step.output_context

        db.commit()
        db.refresh(step)
        telemetry_event_bus.publish_sync(
            event_type="task.completed",
            workflow_id=workflow_id,
            task_id=step.subtask_id,
            agent_id=step.selected_agent_id,
            payload={"step_id": step.id, "subtask_alias": step.subtask_alias, "status": step.status},
        )
        logger.info("Workflow step completed: step_id=%s workflow_id=%s", step_id, workflow_id)
        return step

    @staticmethod
    def fail_step(
        db: Session,
        workflow_id: str,
        step_id: str,
        error: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> WorkflowStep:
        """Transition a step from RUNNING to FAILED, cascade BLOCKED status to downstream steps."""
        workflow = WorkflowService.get_workflow_or_404(db=db, workflow_id=workflow_id)
        step = WorkflowService.get_step_or_404(db=db, workflow_id=workflow_id, step_id=step_id)

        current_step_status = WorkflowStepStatus(step.status)
        WorkflowStepStateMachine.validate_transition(current_step_status, WorkflowStepStatus.FAILED)

        step.status = WorkflowStepStatus.FAILED.value
        step.error = error
        step.completed_at = datetime.now(timezone.utc)

        if step.subtask:
            step.subtask.status = SubTaskStatus.FAILED.value

        # Transitive cascade BLOCKED status to downstream dependent steps
        failed_alias = step.subtask_alias or step.subtask_id
        blocked_keys = {step.subtask_id, step.id}
        if step.subtask_alias:
            blocked_keys.add(step.subtask_alias)

        changed = True
        while changed:
            changed = False
            for other_step in workflow.steps:
                if other_step.status in [WorkflowStepStatus.PENDING.value, WorkflowStepStatus.READY.value]:
                    st_deps = other_step.subtask.dependencies if other_step.subtask else []
                    if any(dep in blocked_keys for dep in st_deps):
                        other_step.status = WorkflowStepStatus.BLOCKED.value
                        if other_step.subtask:
                            other_step.subtask.status = SubTaskStatus.BLOCKED.value
                        blocked_keys.add(other_step.subtask_id)
                        blocked_keys.add(other_step.id)
                        if other_step.subtask_alias:
                            blocked_keys.add(other_step.subtask_alias)
                        changed = True

        # Check if workflow has any runnable steps remaining
        has_running_or_ready = any(
            s.status in [WorkflowStepStatus.RUNNING.value, WorkflowStepStatus.READY.value] for s in workflow.steps
        )
        if not has_running_or_ready:
            workflow.status = WorkflowStatus.FAILED.value
            workflow.failure_reason = f"Step '{failed_alias}' failed: {error}"
            workflow.completed_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(step)
        telemetry_event_bus.publish_sync(
            event_type="task.failed",
            workflow_id=workflow_id,
            task_id=step.subtask_id,
            agent_id=step.selected_agent_id,
            payload={"step_id": step.id, "subtask_alias": step.subtask_alias, "error": error},
        )
        logger.warning(
            "Workflow step failed: step_id=%s error='%s'. Downstream steps marked BLOCKED.",
            step_id,
            error,
        )
        return step

    @staticmethod
    def advance_workflow(db: Session, workflow_id: str) -> WorkflowAdvanceResponse:
        """Evaluate dependencies across all steps, advance eligible steps to READY, and update workflow status."""
        workflow = WorkflowService.get_workflow_or_404(db=db, workflow_id=workflow_id)

        if workflow.status not in [WorkflowStatus.RUNNING.value, WorkflowStatus.READY.value]:
            raise WorkflowExecutionException(
                message=f"Cannot advance workflow: Workflow '{workflow_id}' is in state '{workflow.status}'."
            )

        # Build mapping of completed steps by alias and UUID
        completed_map: Dict[str, WorkflowStep] = {}
        failed_or_blocked_keys: set = set()

        for s in workflow.steps:
            if s.status == WorkflowStepStatus.COMPLETED.value:
                if s.subtask_alias:
                    completed_map[s.subtask_alias] = s
                completed_map[s.subtask_id] = s
                completed_map[s.id] = s
            elif s.status in [WorkflowStepStatus.FAILED.value, WorkflowStepStatus.BLOCKED.value]:
                if s.subtask_alias:
                    failed_or_blocked_keys.add(s.subtask_alias)
                failed_or_blocked_keys.add(s.subtask_id)
                failed_or_blocked_keys.add(s.id)

        ready_steps: List[WorkflowStep] = []
        blocked_steps: List[WorkflowStep] = []

        # Transitive evaluation of PENDING steps
        changed = True
        while changed:
            changed = False
            for step in workflow.steps:
                if step.status == WorkflowStepStatus.PENDING.value:
                    deps = step.subtask.dependencies if step.subtask else []

                    # If any dependency failed/blocked, mark this step BLOCKED
                    if any(dep in failed_or_blocked_keys for dep in deps):
                        step.status = WorkflowStepStatus.BLOCKED.value
                        if step.subtask:
                            step.subtask.status = SubTaskStatus.BLOCKED.value
                        if step.subtask_alias:
                            failed_or_blocked_keys.add(step.subtask_alias)
                        failed_or_blocked_keys.add(step.subtask_id)
                        failed_or_blocked_keys.add(step.id)
                        blocked_steps.append(step)
                        changed = True
                    # If all dependencies are COMPLETED, advance to READY and propagate context
                    elif all(dep in completed_map for dep in deps):
                        WorkflowStepStateMachine.validate_transition(
                            WorkflowStepStatus.PENDING, WorkflowStepStatus.READY
                        )
                        step.status = WorkflowStepStatus.READY.value
                        if step.subtask:
                            step.subtask.status = SubTaskStatus.READY.value
                            step.input_context = build_subtask_input_context(
                                subtask=step.subtask,
                                completed_steps_by_id_or_alias=completed_map,
                            )
                        ready_steps.append(step)
                        changed = True

        # Determine current batch level based on active steps
        active_batch_numbers = [
            s.batch_number
            for s in workflow.steps
            if s.status in [WorkflowStepStatus.READY.value, WorkflowStepStatus.RUNNING.value]
        ]
        if active_batch_numbers:
            workflow.current_batch = min(active_batch_numbers)

        # Check overall workflow completion / failure
        all_completed = all(s.status == WorkflowStepStatus.COMPLETED.value for s in workflow.steps)
        has_active_steps = any(
            s.status in [WorkflowStepStatus.READY.value, WorkflowStepStatus.RUNNING.value] for s in workflow.steps
        )
        has_failed = any(
            s.status in [WorkflowStepStatus.FAILED.value, WorkflowStepStatus.BLOCKED.value] for s in workflow.steps
        )

        is_completed = False
        is_failed = False

        if all_completed:
            workflow.status = WorkflowStatus.COMPLETED.value
            workflow.completed_at = datetime.now(timezone.utc)
            is_completed = True
            if workflow.task:
                workflow.task.status = "COMPLETED"
        elif not has_active_steps and has_failed:
            workflow.status = WorkflowStatus.FAILED.value
            workflow.failure_reason = "Workflow stalled due to failed/blocked dependencies."
            workflow.completed_at = datetime.now(timezone.utc)
            is_failed = True
            if workflow.task:
                workflow.task.status = "FAILED"

        db.commit()
        db.refresh(workflow)

        completed_steps_list = [s for s in workflow.steps if s.status == WorkflowStepStatus.COMPLETED.value]
        blocked_steps_list = [s for s in workflow.steps if s.status == WorkflowStepStatus.BLOCKED.value]

        if is_completed:
            telemetry_event_bus.publish_sync(
                event_type="workflow.completed",
                workflow_id=workflow.id,
                task_id=workflow.task_id,
                payload={"status": workflow.status, "completed_steps": len(completed_steps_list)},
            )
        elif is_failed:
            telemetry_event_bus.publish_sync(
                event_type="workflow.failed",
                workflow_id=workflow.id,
                task_id=workflow.task_id,
                payload={"status": workflow.status, "failure_reason": workflow.failure_reason},
            )

        return WorkflowAdvanceResponse(
            workflow_id=workflow.id,
            status=workflow.status,
            current_batch=workflow.current_batch,
            total_batches=workflow.total_batches,
            ready_steps=[WorkflowStepResponse.model_validate(s) for s in ready_steps],
            completed_steps=[WorkflowStepResponse.model_validate(s) for s in completed_steps_list],
            blocked_steps=[WorkflowStepResponse.model_validate(s) for s in blocked_steps_list],
            is_completed=is_completed,
            is_failed=is_failed,
        )

    @staticmethod
    def list_workflows(
        db: Session,
        task_id: Optional[str] = None,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Workflow]:
        """List workflows with optional filtering by task_id and status, ordered by creation time descending."""
        query = db.query(Workflow)
        if task_id:
            query = query.filter(Workflow.task_id == task_id)
        if status:
            query = query.filter(Workflow.status == status)
        return query.order_by(Workflow.created_at.desc()).offset(skip).limit(limit).all()


workflow_service = WorkflowService()
