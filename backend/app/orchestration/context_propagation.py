"""Context and artifact propagation utilities for dependent subtasks across execution batches."""

from typing import Any, Dict, List

from app.models.task import SubTask
from app.models.workflow import WorkflowStep


def build_subtask_input_context(
    subtask: SubTask,
    completed_steps_by_id_or_alias: Dict[str, WorkflowStep],
) -> Dict[str, Any]:
    """Aggregate output contexts and artifact metadata from all completed upstream dependencies."""
    initial_input = dict(subtask.input_context or {})
    upstream_results: Dict[str, Any] = {}
    upstream_artifacts: List[Dict[str, Any]] = []

    deps = subtask.dependencies or []
    for dep in deps:
        step = completed_steps_by_id_or_alias.get(dep)
        if step:
            alias = step.subtask_alias or dep
            upstream_results[alias] = step.output_context or {}
            if step.artifacts:
                for art in step.artifacts:
                    if art not in upstream_artifacts:
                        upstream_artifacts.append(art)

    propagated_context: Dict[str, Any] = dict(initial_input)
    if upstream_results:
        propagated_context["upstream_results"] = upstream_results
    if upstream_artifacts:
        propagated_context["upstream_artifacts"] = upstream_artifacts

    return propagated_context
