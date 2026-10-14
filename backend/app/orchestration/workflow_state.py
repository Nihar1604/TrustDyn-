"""Workflow and WorkflowStep state machines managing deterministic execution state transitions."""

from typing import Dict, Set

from app.models.workflow import WorkflowStatus, WorkflowStepStatus
from app.orchestration.exceptions import InvalidStateTransitionException


class WorkflowStateMachine:
    """State machine governing high-level workflow execution lifecycles."""

    VALID_TRANSITIONS: Dict[WorkflowStatus, Set[WorkflowStatus]] = {
        WorkflowStatus.CREATED: {
            WorkflowStatus.PLANNED,
            WorkflowStatus.CANCELLED,
        },
        WorkflowStatus.PLANNED: {
            WorkflowStatus.READY,
            WorkflowStatus.RUNNING,
            WorkflowStatus.CANCELLED,
        },
        WorkflowStatus.READY: {
            WorkflowStatus.RUNNING,
            WorkflowStatus.PAUSED,
            WorkflowStatus.CANCELLED,
        },
        WorkflowStatus.RUNNING: {
            WorkflowStatus.PAUSED,
            WorkflowStatus.COMPLETED,
            WorkflowStatus.FAILED,
            WorkflowStatus.CANCELLED,
        },
        WorkflowStatus.PAUSED: {
            WorkflowStatus.RUNNING,
            WorkflowStatus.CANCELLED,
        },
        WorkflowStatus.COMPLETED: set(),  # Terminal state
        WorkflowStatus.FAILED: set(),  # Terminal state
        WorkflowStatus.CANCELLED: set(),  # Terminal state
    }

    @classmethod
    def validate_transition(
        cls,
        current_status: WorkflowStatus,
        target_status: WorkflowStatus,
    ) -> None:
        """Validate if a transition from current_status to target_status is permitted."""
        if current_status == target_status:
            return

        allowed = cls.VALID_TRANSITIONS.get(current_status, set())
        if target_status not in allowed:
            raise InvalidStateTransitionException(
                entity_type="Workflow",
                current_state=current_status.value if hasattr(current_status, "value") else str(current_status),
                target_state=target_status.value if hasattr(target_status, "value") else str(target_status),
                message=(
                    f"Invalid workflow state transition from '{current_status}' to '{target_status}'. "
                    f"Allowed target states: {[s.value for s in allowed]}"
                ),
            )


class WorkflowStepStateMachine:
    """State machine governing individual subtask step execution lifecycles."""

    VALID_TRANSITIONS: Dict[WorkflowStepStatus, Set[WorkflowStepStatus]] = {
        WorkflowStepStatus.PENDING: {
            WorkflowStepStatus.READY,
            WorkflowStepStatus.SKIPPED,
            WorkflowStepStatus.BLOCKED,
        },
        WorkflowStepStatus.READY: {
            WorkflowStepStatus.RUNNING,
            WorkflowStepStatus.PENDING,
            WorkflowStepStatus.SKIPPED,
            WorkflowStepStatus.BLOCKED,
        },
        WorkflowStepStatus.RUNNING: {
            WorkflowStepStatus.COMPLETED,
            WorkflowStepStatus.FAILED,
        },
        WorkflowStepStatus.COMPLETED: set(),  # Terminal
        WorkflowStepStatus.FAILED: {
            WorkflowStepStatus.READY,
            WorkflowStepStatus.RUNNING,
        },  # Recoverable via RecoveryManager
        WorkflowStepStatus.SKIPPED: set(),  # Terminal
        WorkflowStepStatus.BLOCKED: {
            WorkflowStepStatus.PENDING,
            WorkflowStepStatus.READY,
            WorkflowStepStatus.SKIPPED,
        },
    }

    @classmethod
    def validate_transition(
        cls,
        current_status: WorkflowStepStatus,
        target_status: WorkflowStepStatus,
    ) -> None:
        """Validate if a transition from current_status to target_status is permitted."""
        if current_status == target_status:
            return

        allowed = cls.VALID_TRANSITIONS.get(current_status, set())
        if target_status not in allowed:
            raise InvalidStateTransitionException(
                entity_type="WorkflowStep",
                current_state=current_status.value if hasattr(current_status, "value") else str(current_status),
                target_state=target_status.value if hasattr(target_status, "value") else str(target_status),
                message=(
                    f"Invalid workflow step transition from '{current_status}' to '{target_status}'. "
                    f"Allowed target states: {[s.value for s in allowed]}"
                ),
            )
