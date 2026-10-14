"""Task management commands exposing Task analysis, decomposition, and lifecycle."""

import argparse
import json
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_success, print_table
from app.models.task import SubTask, Task, TaskPriority
from app.schemas.task import TaskCreateRequest
from app.services.task_service import TaskService


def handle_tasks_list(args: argparse.Namespace) -> int:
    """List persisted tasks with optional filters."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        tasks = TaskService.list_tasks(
            db=db,
            skip=0,
            limit=args.limit,
            status=args.status,
            task_type=args.type,
        )

        if as_json:
            payload = []
            for t in tasks:
                subtask_count = len(t.subtasks) if hasattr(t, "subtasks") and t.subtasks else 0
                payload.append(
                    {
                        "id": t.id,
                        "description": t.description,
                        "task_type": t.task_type,
                        "priority": t.priority,
                        "complexity": t.complexity,
                        "status": t.status,
                        "subtask_count": subtask_count,
                        "created_at": str(t.created_at) if t.created_at else None,
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("TASK MANAGEMENT LIFECYCLE", "Active and archived orchestration tasks")
        headers = ["ID", "Description", "Type", "Priority", "Complexity", "Status", "Subtasks"]
        rows = []
        for t in tasks:
            desc = t.description[:36] + "..." if len(t.description) > 36 else t.description
            subtask_count = len(t.subtasks) if hasattr(t, "subtasks") and t.subtasks else 0
            rows.append(
                [
                    t.id[:8] + "...",
                    desc,
                    t.task_type,
                    t.priority,
                    t.complexity,
                    t.status,
                    str(subtask_count),
                ]
            )

        print_table(headers, rows)
    return 0


def handle_tasks_show(args: argparse.Namespace) -> int:
    """Show detailed task metadata, capabilities, and subtask breakdown."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        task = db.query(Task).filter((Task.id == args.task_id) | (Task.id.startswith(args.task_id))).first()
        if not task:
            if as_json:
                print(json.dumps({"status": "error", "message": f"Task with ID '{args.task_id}' not found."}, indent=2))
            else:
                print_error(f"Task with ID '{args.task_id}' not found.")
            return 1

        subtasks = db.query(SubTask).filter(SubTask.task_id == task.id).order_by(SubTask.created_at).all()
        caps = task.required_capabilities or []

        if as_json:
            st_list = []
            for st in subtasks:
                st_list.append(
                    {
                        "id": st.id,
                        "title": st.title,
                        "status": st.status,
                        "complexity": st.estimated_complexity,
                        "priority": st.priority,
                        "dependencies": st.dependencies,
                        "required_capabilities": st.required_capabilities,
                    }
                )
            payload = {
                "id": task.id,
                "description": task.description,
                "task_type": task.task_type,
                "complexity": task.complexity,
                "priority": task.priority,
                "status": task.status,
                "required_capabilities": caps,
                "requires_decomposition": task.requires_decomposition,
                "created_at": str(task.created_at) if task.created_at else None,
                "subtasks": st_list,
            }
            print(json.dumps(payload, indent=2))
            return 0

        fields: List[Tuple[str, str]] = [
            ("Task ID", task.id),
            ("Description", task.description),
            ("Task Type", task.task_type),
            ("Complexity", task.complexity),
            ("Priority", task.priority),
            ("Status", task.status),
            ("Required Capabilities", ", ".join(caps) if caps else "None specified"),
            ("Requires Decomposition", "YES" if task.requires_decomposition else "NO"),
            ("Created At", str(task.created_at)),
            ("Total Subtasks", str(len(subtasks))),
        ]
        print_card(f"Task Details: {task.id[:8]}", fields)

        if subtasks:
            print_header("Decomposed Subtask Execution Units", f"DAG units for Task {task.id[:8]}")
            headers = ["#", "Title", "Complexity", "Priority", "Status", "Dependencies", "Capabilities"]
            rows = []
            for idx, st in enumerate(subtasks):
                deps = ", ".join(st.dependencies) if st.dependencies else "None"
                st_caps = ", ".join(st.required_capabilities or [])
                rows.append(
                    [
                        f"S{idx+1}",
                        st.title[:28],
                        st.estimated_complexity,
                        st.priority,
                        st.status,
                        deps,
                        st_caps[:20],
                    ]
                )
            print_table(headers, rows)
    return 0


def handle_tasks_create(args: argparse.Namespace) -> int:
    """Create, analyze, and decompose a new task into the database."""
    as_json = getattr(args, "json", False)
    context_data = {}
    if args.context:
        try:
            context_data = json.loads(args.context)
        except Exception:
            context_data = {"raw_context": args.context}

    priority_enum = TaskPriority.MEDIUM
    if args.priority:
        try:
            priority_enum = TaskPriority(args.priority.upper())
        except Exception:
            priority_enum = TaskPriority.MEDIUM

    task_in = TaskCreateRequest(
        description=args.description,
        priority=priority_enum,
        context=context_data,
    )

    with get_cli_db() as db:
        task = TaskService.create_task_with_decomposition(db=db, task_in=task_in)
        if as_json:
            return handle_tasks_show(argparse.Namespace(task_id=task.id, json=True))
        print_success(f"Task created and decomposed successfully with ID: {task.id}")
        handle_tasks_show(argparse.Namespace(task_id=task.id, json=False))
    return 0


def handle_tasks_analyze(args: argparse.Namespace) -> int:
    """Perform static task intent and capability analysis without saving."""
    as_json = getattr(args, "json", False)
    result = TaskService.analyze_task(description=args.description)

    if as_json:
        payload = {
            "task_type": result.task_type.value,
            "complexity": result.complexity.value,
            "priority": result.priority.value,
            "requires_decomposition": result.requires_decomposition,
            "required_capabilities": result.required_capabilities,
            "reasoning": result.reasoning,
        }
        print(json.dumps(payload, indent=2))
        return 0

    fields = [
        ("Task Type", result.task_type.value),
        ("Complexity", result.complexity.value),
        ("Priority", result.priority.value),
        ("Requires Decomposition", "YES" if result.requires_decomposition else "NO"),
        ("Required Capabilities", ", ".join(result.required_capabilities)),
        ("Reasoning & Intent", result.reasoning or "Standard execution intent"),
    ]
    print_card("Task Domain Analysis Result", fields)
    return 0


def handle_tasks_decompose(args: argparse.Namespace) -> int:
    """Preview decomposition DAG of a task without writing to database."""
    as_json = getattr(args, "json", False)
    result = TaskService.decompose_task(description=args.description)

    if as_json:
        subtasks_payload = []
        for st in result.subtasks:
            subtasks_payload.append(
                {
                    "id": st.id,
                    "title": st.title,
                    "dependencies": st.dependencies,
                    "complexity": st.estimated_complexity,
                    "required_capabilities": st.required_capabilities,
                }
            )
        payload = {
            "total_subtasks": result.total_subtasks,
            "subtasks": subtasks_payload,
        }
        print(json.dumps(payload, indent=2))
        return 0

    print_header("PREVIEW: TASK DECOMPOSITION DAG", f"Generated {result.total_subtasks} subtasks")
    headers = ["Alias", "Title", "Dependencies", "Complexity", "Capabilities"]
    rows = []
    for st in result.subtasks:
        deps = ", ".join(st.dependencies) if st.dependencies else "—"
        caps = ", ".join(st.required_capabilities)
        rows.append([st.id, st.title, deps, st.estimated_complexity, caps])
    print_table(headers, rows)
    return 0


def register_task_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'tasks' subcommand and options."""
    parser = subparsers.add_parser("tasks", help="Analyze, decompose, and manage tasks")
    task_subs = parser.add_subparsers(dest="task_command", required=True)

    # list
    list_p = task_subs.add_parser("list", help="List persisted tasks")
    list_p.add_argument("--status", help="Filter by status (ANALYZED, DECOMPOSED, READY, COMPLETED, FAILED)")
    list_p.add_argument("--type", help="Filter by task type")
    list_p.add_argument("--limit", type=int, default=50, help="Maximum number of tasks to display")
    list_p.add_argument("--json", action="store_true", help="Output tasks in JSON format")
    list_p.set_defaults(func=handle_tasks_list)

    # show
    show_p = task_subs.add_parser("show", help="Show task details and subtasks")
    show_p.add_argument("task_id", help="Task UUID or prefix")
    show_p.add_argument("--json", action="store_true", help="Output task details in JSON format")
    show_p.set_defaults(func=handle_tasks_show)

    # create
    create_p = task_subs.add_parser("create", help="Create, analyze, and decompose a task")
    create_p.add_argument("--description", required=True, help="Task description text")
    create_p.add_argument("--priority", default="MEDIUM", choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"])
    create_p.add_argument("--context", help="JSON execution context string")
    create_p.add_argument("--json", action="store_true", help="Output created task in JSON format")
    create_p.set_defaults(func=handle_tasks_create)

    # analyze
    analyze_p = task_subs.add_parser("analyze", help="Analyze task intent and requirements without saving")
    analyze_p.add_argument("--description", required=True, help="Task description to analyze")
    analyze_p.add_argument("--json", action="store_true", help="Output analysis in JSON format")
    analyze_p.set_defaults(func=handle_tasks_analyze)

    # decompose
    decomp_p = task_subs.add_parser("decompose", help="Preview decomposition into subtasks without saving")
    decomp_p.add_argument("--description", required=True, help="Task description to decompose")
    decomp_p.add_argument("--json", action="store_true", help="Output decomposition in JSON format")
    decomp_p.set_defaults(func=handle_tasks_decompose)
