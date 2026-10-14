"""Workflow Planner module generating topological execution plans and parallel subtask batches from DAGs."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Union

from app.models.task import SubTask
from app.orchestration.exceptions import CyclicDependencyException, TaskDecompositionException
from app.schemas.task import SubTaskCreate, SubTaskResponse
from app.schemas.workflow import (
    WorkflowBatch,
    WorkflowBatchSubtask,
    WorkflowExecutionPlan,
)


class BaseWorkflowPlanner(ABC):
    """Abstract interface for workflow planning and execution scheduling."""

    @abstractmethod
    def create_plan(
        self,
        task_id: str,
        subtasks: List[Union[SubTask, SubTaskCreate, SubTaskResponse]],
    ) -> WorkflowExecutionPlan:
        """Construct a deterministic execution plan with parallel batches from subtasks."""
        pass


class DAGWorkflowPlanner(BaseWorkflowPlanner):
    """Topological DAG workflow planner that schedules subtasks into parallel execution batches."""

    def create_plan(
        self,
        task_id: str,
        subtasks: List[Union[SubTask, SubTaskCreate, SubTaskResponse]],
    ) -> WorkflowExecutionPlan:
        """Construct a topological execution plan grouping independent subtasks into concurrent batches."""
        if not subtasks:
            return WorkflowExecutionPlan(task_id=task_id, total_batches=0, batches=[])

        # 1. Normalize subtask attributes and map identifiers
        nodes: Dict[str, Any] = {}
        alias_to_id: Dict[str, str] = {}

        for idx, st in enumerate(subtasks):
            st_id = getattr(st, "id", None) or f"S{idx+1}"
            nodes[st_id] = st
            alias_to_id[f"S{idx+1}"] = st_id
            alias_to_id[st_id] = st_id

        # 2. Build graph and in-degrees, resolving aliases
        adj_list: Dict[str, List[str]] = {node_id: [] for node_id in nodes}
        in_degree: Dict[str, int] = {node_id: 0 for node_id in nodes}
        resolved_deps: Dict[str, List[str]] = {node_id: [] for node_id in nodes}

        for node_id, st in nodes.items():
            raw_deps = getattr(st, "dependencies", []) or []
            for dep in raw_deps:
                resolved_dep = alias_to_id.get(dep, dep)
                if resolved_dep not in nodes:
                    raise TaskDecompositionException(
                        message=f"Subtask '{node_id}' references unknown dependency '{dep}'"
                    )
                adj_list[resolved_dep].append(node_id)
                in_degree[node_id] += 1
                resolved_deps[node_id].append(resolved_dep)

        # 3. Kahn's algorithm to verify acyclicity and compute topological ordering
        queue: List[str] = [node_id for node_id, deg in in_degree.items() if deg == 0]
        topo_order: List[str] = []

        in_degree_copy = dict(in_degree)
        while queue:
            curr = queue.pop(0)
            topo_order.append(curr)
            for neighbor in adj_list[curr]:
                in_degree_copy[neighbor] -= 1
                if in_degree_copy[neighbor] == 0:
                    queue.append(neighbor)

        if len(topo_order) != len(nodes):
            raise CyclicDependencyException(
                message=f"Cycle detected in workflow DAG. Processed {len(topo_order)} of {len(nodes)} subtasks."
            )

        # 4. Compute topological execution levels (batch numbers)
        # Level(u) = 1 if in_degree == 0 else 1 + max(Level(v) for v in dependencies(u))
        node_levels: Dict[str, int] = {}
        for node_id in topo_order:
            deps = resolved_deps[node_id]
            if not deps:
                node_levels[node_id] = 1
            else:
                node_levels[node_id] = 1 + max(node_levels[dep] for dep in deps)

        total_batches = max(node_levels.values()) if node_levels else 1

        # 5. Group subtasks by batch level
        batch_groups: Dict[int, List[WorkflowBatchSubtask]] = {lvl: [] for lvl in range(1, total_batches + 1)}

        for idx, (node_id, st) in enumerate(nodes.items()):
            level = node_levels[node_id]
            alias = f"S{idx+1}"
            caps = getattr(st, "required_capabilities", []) or []
            complexity = str(getattr(st, "estimated_complexity", "LOW"))
            if hasattr(getattr(st, "estimated_complexity", None), "value"):
                complexity = st.estimated_complexity.value
            priority = str(getattr(st, "priority", "MEDIUM"))
            if hasattr(getattr(st, "priority", None), "value"):
                priority = st.priority.value

            batch_subtask = WorkflowBatchSubtask(
                subtask_id=node_id,
                subtask_alias=alias,
                title=getattr(st, "title", f"Subtask {alias}"),
                required_capabilities=caps,
                dependencies=resolved_deps[node_id],
                complexity=complexity,
                priority=priority,
            )
            batch_groups[level].append(batch_subtask)

        # 6. Sort subtasks within each batch deterministically
        batches: List[WorkflowBatch] = []
        for lvl in range(1, total_batches + 1):
            sorted_subtasks = sorted(batch_groups[lvl], key=lambda item: (item.subtask_alias or "", item.subtask_id))
            batches.append(
                WorkflowBatch(
                    batch_number=lvl,
                    subtasks=sorted_subtasks,
                )
            )

        return WorkflowExecutionPlan(
            task_id=task_id,
            total_batches=total_batches,
            batches=batches,
        )


workflow_planner = DAGWorkflowPlanner()
