"""Workflow and DAG management commands exposing Workflow planning and state machines."""

import argparse
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import (
    print_card,
    print_dag,
    print_error,
    print_header,
    print_success,
    print_table,
)
from app.models.task import Task
from app.models.workflow import Workflow
from app.services.workflow_service import WorkflowService


def handle_workflows_list(args: argparse.Namespace) -> int:
    """List persisted workflows with status and batch progression."""
    print_header("DAG WORKFLOW STATE MACHINE", "Persisted workflows and execution plans")
    with get_cli_db() as db:
        workflows = db.query(Workflow).order_by(Workflow.created_at.desc()).limit(args.limit).all()

        headers = ["ID", "Task ID", "Status", "Current Batch", "Total Batches", "Steps", "Created"]
        rows = []
        for w in workflows:
            task_ref = w.task_id[:8] + "..." if w.task_id else "—"
            step_count = len(w.steps) if hasattr(w, "steps") and w.steps else 0
            rows.append(
                [
                    w.id[:8] + "...",
                    task_ref,
                    w.status,
                    f"{w.current_batch}/{w.total_batches}",
                    str(w.total_batches),
                    str(step_count),
                    str(w.created_at)[:19] if w.created_at else "—",
                ]
            )

        print_table(headers, rows)
    return 0


def handle_workflows_show(args: argparse.Namespace) -> int:
    """Show workflow execution details, steps, and artifacts."""
    with get_cli_db() as db:
        wf = (
            db.query(Workflow)
            .filter((Workflow.id == args.workflow_id) | (Workflow.id.startswith(args.workflow_id)))
            .first()
        )
        if not wf:
            print_error(f"Workflow with ID '{args.workflow_id}' not found.")
            return 1

        fields: List[Tuple[str, str]] = [
            ("Workflow ID", wf.id),
            ("Linked Task ID", wf.task_id or "—"),
            ("Status", wf.status),
            ("Current Batch", str(wf.current_batch)),
            ("Total Batches", str(wf.total_batches)),
            ("Total Steps", str(len(wf.steps))),
            ("Started At", str(wf.started_at) if wf.started_at else "Not started"),
            ("Completed At", str(wf.completed_at) if wf.completed_at else "Incomplete"),
            ("Failure Reason", wf.failure_reason or "None"),
        ]
        print_card(f"Workflow: {wf.id[:8]}", fields)

        # Show steps table
        if wf.steps:
            print_header("Workflow Execution Steps", f"Topological execution schedule for {wf.id[:8]}")
            headers = ["Step ID", "Alias", "Batch", "Status", "Assigned Agent", "Started", "Execution Time"]
            rows = []
            for s in wf.steps:
                dur = getattr(s, "execution_time_ms", None)
                if dur is None and s.started_at and s.completed_at:
                    dur = (s.completed_at - s.started_at).total_seconds() * 1000.0
                time_str = f"{dur:.1f}ms" if dur is not None else "—"
                agent = s.selected_agent_id[:8] + "..." if s.selected_agent_id else "Unassigned"
                rows.append(
                    [
                        s.id[:8] + "...",
                        s.subtask_alias or "—",
                        str(s.batch_number),
                        s.status,
                        agent,
                        str(s.started_at)[:19] if s.started_at else "—",
                        time_str,
                    ]
                )
            print_table(headers, rows)
    return 0


def handle_workflows_dag(args: argparse.Namespace) -> int:
    """Render graphical ASCII representation of the workflow DAG."""
    with get_cli_db() as db:
        wf = (
            db.query(Workflow)
            .filter((Workflow.id == args.workflow_id) | (Workflow.id.startswith(args.workflow_id)))
            .first()
        )
        if not wf:
            print_error(f"Workflow with ID '{args.workflow_id}' not found.")
            return 1

        print_dag(
            workflow_id=wf.id,
            status=wf.status,
            total_batches=wf.total_batches,
            current_batch=wf.current_batch,
            steps=wf.steps,
        )
    return 0


def handle_workflows_create(args: argparse.Namespace) -> int:
    """Create a new topological workflow plan for an existing decomposed task."""
    with get_cli_db() as db:
        task = db.query(Task).filter((Task.id == args.task_id) | (Task.id.startswith(args.task_id))).first()
        if not task:
            print_error(f"Task with ID '{args.task_id}' not found.")
            return 1

        try:
            wf = WorkflowService.create_workflow(db=db, task_id=task.id)
            print_success(f"Topological Workflow created successfully: {wf.id}")
            handle_workflows_dag(argparse.Namespace(workflow_id=wf.id))
        except Exception as exc:
            print_error(f"Failed to create workflow: {exc}")
            return 1
    return 0


def handle_workflows_advance(args: argparse.Namespace) -> int:
    """Advance workflow state machine by evaluating step dependencies and batches."""
    with get_cli_db() as db:
        wf = (
            db.query(Workflow)
            .filter((Workflow.id == args.workflow_id) | (Workflow.id.startswith(args.workflow_id)))
            .first()
        )
        if not wf:
            print_error(f"Workflow with ID '{args.workflow_id}' not found.")
            return 1

        try:
            res = WorkflowService.advance_workflow(db=db, workflow_id=wf.id)
            print_success(
                f"Workflow advanced! Status: {res.status} | Batch: {res.current_batch}/{res.total_batches} "
                f"| Ready Steps: {len(res.ready_steps)}"
            )
        except Exception as exc:
            print_error(f"Failed to advance workflow: {exc}")
            return 1
    return 0


def handle_workflows_cancel(args: argparse.Namespace) -> int:
    """Cancel a workflow and skip pending steps."""
    with get_cli_db() as db:
        wf = (
            db.query(Workflow)
            .filter((Workflow.id == args.workflow_id) | (Workflow.id.startswith(args.workflow_id)))
            .first()
        )
        if not wf:
            print_error(f"Workflow with ID '{args.workflow_id}' not found.")
            return 1

        try:
            wf = WorkflowService.cancel_workflow(db=db, workflow_id=wf.id)
            print_success(f"Workflow '{wf.id}' marked CANCELLED.")
        except Exception as exc:
            print_error(f"Failed to cancel workflow: {exc}")
            return 1
    return 0


def register_workflow_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'workflows' subcommand and options."""
    parser = subparsers.add_parser("workflows", help="Plan, visualize, and advance DAG workflows")
    wf_subs = parser.add_subparsers(dest="workflow_command", required=True)

    # list
    list_p = wf_subs.add_parser("list", help="List persisted workflows")
    list_p.add_argument("--limit", type=int, default=50, help="Maximum workflows to display")
    list_p.set_defaults(func=handle_workflows_list)

    # show
    show_p = wf_subs.add_parser("show", help="Show workflow metadata and steps")
    show_p.add_argument("workflow_id", help="Workflow UUID or prefix")
    show_p.set_defaults(func=handle_workflows_show)

    # dag
    dag_p = wf_subs.add_parser("dag", help="Render ASCII DAG representation of the workflow")
    dag_p.add_argument("workflow_id", help="Workflow UUID or prefix")
    dag_p.set_defaults(func=handle_workflows_dag)

    # create
    create_p = wf_subs.add_parser("create", help="Create execution plan for a decomposed task")
    create_p.add_argument("--task-id", required=True, help="Task UUID to generate workflow plan for")
    create_p.set_defaults(func=handle_workflows_create)

    # advance
    adv_p = wf_subs.add_parser("advance", help="Advance workflow state machine")
    adv_p.add_argument("workflow_id", help="Workflow UUID or prefix")
    adv_p.set_defaults(func=handle_workflows_advance)

    # cancel
    canc_p = wf_subs.add_parser("cancel", help="Cancel workflow")
    canc_p.add_argument("workflow_id", help="Workflow UUID or prefix")
    canc_p.set_defaults(func=handle_workflows_cancel)
