"""Unit tests for Workflow Planner, DAG scheduling algorithms, State Machines, and Context Propagation."""

import pytest
from app.models.task import SubTask
from app.models.workflow import WorkflowStatus, WorkflowStep, WorkflowStepStatus
from app.orchestration.context_propagation import build_subtask_input_context
from app.orchestration.exceptions import (
    CyclicDependencyException,
    InvalidStateTransitionException,
    TaskDecompositionException,
)
from app.orchestration.workflow_planner import workflow_planner
from app.orchestration.workflow_state import (
    WorkflowStateMachine,
    WorkflowStepStateMachine,
)
from app.schemas.task import SubTaskCreate


def test_workflow_planner_linear_dag():
    """Test planning a sequential DAG: S1 -> S2 -> S3."""
    subtasks = [
        SubTaskCreate(id="S1", title="Step 1", dependencies=[]),
        SubTaskCreate(id="S2", title="Step 2", dependencies=["S1"]),
        SubTaskCreate(id="S3", title="Step 3", dependencies=["S2"]),
    ]
    plan = workflow_planner.create_plan(task_id="task-123", subtasks=subtasks)

    assert plan.total_batches == 3
    assert len(plan.batches) == 3
    assert [st.subtask_id for st in plan.batches[0].subtasks] == ["S1"]
    assert [st.subtask_id for st in plan.batches[1].subtasks] == ["S2"]
    assert [st.subtask_id for st in plan.batches[2].subtasks] == ["S3"]


def test_workflow_planner_parallel_diamond_dag():
    """Test planning a diamond DAG with parallel execution branches: S1 -> [S2, S3] -> S4."""
    subtasks = [
        SubTaskCreate(id="S1", title="Init", dependencies=[]),
        SubTaskCreate(id="S2", title="Data Processing", dependencies=["S1"]),
        SubTaskCreate(id="S3", title="Security Audit", dependencies=["S1"]),
        SubTaskCreate(id="S4", title="Joint Verification", dependencies=["S2", "S3"]),
    ]
    plan = workflow_planner.create_plan(task_id="task-456", subtasks=subtasks)

    assert plan.total_batches == 3
    # Batch 1: Root [S1]
    assert [st.subtask_id for st in plan.batches[0].subtasks] == ["S1"]
    # Batch 2: Parallel [S2, S3]
    batch_2_ids = {st.subtask_id for st in plan.batches[1].subtasks}
    assert batch_2_ids == {"S2", "S3"}
    # Batch 3: Join [S4]
    assert [st.subtask_id for st in plan.batches[2].subtasks] == ["S4"]


def test_workflow_planner_multi_level_dag():
    """Test planning a 5-node graph: S1 -> [S2, S3] -> S4 -> S5."""
    subtasks = [
        SubTaskCreate(id="S1", title="Start", dependencies=[]),
        SubTaskCreate(id="S2", title="Branch A", dependencies=["S1"]),
        SubTaskCreate(id="S3", title="Branch B", dependencies=["S1"]),
        SubTaskCreate(id="S4", title="Join", dependencies=["S2", "S3"]),
        SubTaskCreate(id="S5", title="Finalize", dependencies=["S4"]),
    ]
    plan = workflow_planner.create_plan(task_id="task-789", subtasks=subtasks)

    assert plan.total_batches == 4
    assert [st.subtask_id for st in plan.batches[0].subtasks] == ["S1"]
    assert {st.subtask_id for st in plan.batches[1].subtasks} == {"S2", "S3"}
    assert [st.subtask_id for st in plan.batches[2].subtasks] == ["S4"]
    assert [st.subtask_id for st in plan.batches[3].subtasks] == ["S5"]


def test_workflow_planner_cyclic_dag_rejection():
    """Verify planner rejects cyclic dependencies."""
    cyclic_subtasks = [
        SubTaskCreate(id="S1", title="Step 1", dependencies=["S2"]),
        SubTaskCreate(id="S2", title="Step 2", dependencies=["S1"]),
    ]
    with pytest.raises(CyclicDependencyException):
        workflow_planner.create_plan(task_id="task-cyclic", subtasks=cyclic_subtasks)


def test_workflow_planner_unknown_dependency_rejection():
    """Verify planner rejects missing/unknown dependency references."""
    broken_subtasks = [
        SubTaskCreate(id="S1", title="Step 1", dependencies=["S99"]),
    ]
    with pytest.raises(TaskDecompositionException):
        workflow_planner.create_plan(task_id="task-broken", subtasks=broken_subtasks)


def test_workflow_state_machine_valid_transitions():
    """Test standard valid workflow state lifecycle transitions."""
    # PLANNED -> RUNNING
    WorkflowStateMachine.validate_transition(WorkflowStatus.PLANNED, WorkflowStatus.RUNNING)
    # RUNNING -> PAUSED
    WorkflowStateMachine.validate_transition(WorkflowStatus.RUNNING, WorkflowStatus.PAUSED)
    # PAUSED -> RUNNING
    WorkflowStateMachine.validate_transition(WorkflowStatus.PAUSED, WorkflowStatus.RUNNING)
    # RUNNING -> COMPLETED
    WorkflowStateMachine.validate_transition(WorkflowStatus.RUNNING, WorkflowStatus.COMPLETED)


def test_workflow_state_machine_invalid_transitions():
    """Test rejection of illegal workflow transitions."""
    # COMPLETED is terminal, cannot transition to RUNNING
    with pytest.raises(InvalidStateTransitionException):
        WorkflowStateMachine.validate_transition(WorkflowStatus.COMPLETED, WorkflowStatus.RUNNING)

    # CANCELLED is terminal, cannot transition to RUNNING
    with pytest.raises(InvalidStateTransitionException):
        WorkflowStateMachine.validate_transition(WorkflowStatus.CANCELLED, WorkflowStatus.RUNNING)

    # FAILED is terminal
    with pytest.raises(InvalidStateTransitionException):
        WorkflowStateMachine.validate_transition(WorkflowStatus.FAILED, WorkflowStatus.READY)


def test_workflow_step_state_machine_transitions():
    """Test step state transitions including failure and blocking."""
    # PENDING -> READY -> RUNNING -> COMPLETED
    WorkflowStepStateMachine.validate_transition(WorkflowStepStatus.PENDING, WorkflowStepStatus.READY)
    WorkflowStepStateMachine.validate_transition(WorkflowStepStatus.READY, WorkflowStepStatus.RUNNING)
    WorkflowStepStateMachine.validate_transition(WorkflowStepStatus.RUNNING, WorkflowStepStatus.COMPLETED)

    # RUNNING -> FAILED
    WorkflowStepStateMachine.validate_transition(WorkflowStepStatus.RUNNING, WorkflowStepStatus.FAILED)

    # PENDING -> BLOCKED
    WorkflowStepStateMachine.validate_transition(WorkflowStepStatus.PENDING, WorkflowStepStatus.BLOCKED)

    # COMPLETED is terminal, cannot transition back to RUNNING
    with pytest.raises(InvalidStateTransitionException):
        WorkflowStepStateMachine.validate_transition(WorkflowStepStatus.COMPLETED, WorkflowStepStatus.RUNNING)


def test_context_and_artifact_propagation():
    """Test that context propagation utility aggregates results and artifacts from upstream dependencies."""
    st = SubTask(
        id="subtask-s3",
        task_id="task-1",
        title="Synthesize Results",
        dependencies=["S1", "S2"],
        input_context={"param_x": 42},
    )

    s1_step = WorkflowStep(
        id="step-1",
        subtask_alias="S1",
        subtask_id="subtask-s1",
        status=WorkflowStepStatus.COMPLETED.value,
        output_context={"dataset_records": 1000, "schema_valid": True},
        artifacts=[{"artifact_id": "art-1", "name": "cleaned_dataset.csv"}],
    )
    s2_step = WorkflowStep(
        id="step-2",
        subtask_alias="S2",
        subtask_id="subtask-s2",
        status=WorkflowStepStatus.COMPLETED.value,
        output_context={"vulnerabilities_found": 0, "security_score": 0.98},
        artifacts=[{"artifact_id": "art-2", "name": "audit_report.json"}],
    )

    completed_map = {
        "S1": s1_step,
        "S2": s2_step,
    }

    propagated = build_subtask_input_context(
        subtask=st,
        completed_steps_by_id_or_alias=completed_map,
    )

    assert propagated["param_x"] == 42
    assert "upstream_results" in propagated
    assert propagated["upstream_results"]["S1"]["dataset_records"] == 1000
    assert propagated["upstream_results"]["S2"]["security_score"] == 0.98
    assert len(propagated["upstream_artifacts"]) == 2
    assert propagated["upstream_artifacts"][0]["artifact_id"] == "art-1"
    assert propagated["upstream_artifacts"][1]["artifact_id"] == "art-2"
