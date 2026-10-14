"""Failure recovery, self-healing, and resilient agent replacement commands."""

import argparse
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_table
from app.models.recovery import RecoveryEvent
from app.orchestration.recovery_manager import recovery_manager
from app.schemas.recovery import WorkflowStepRecoveryRequest
from app.services.recovery_service import recovery_service


def handle_recovery_status(args: argparse.Namespace) -> int:
    """Show recovery engine status, fault classification taxonomy, and retry limits."""
    cfg = recovery_manager.config
    fields: List[Tuple[str, str]] = [
        ("Recovery Manager Engine", "HEALTHY (Active)"),
        ("Max Retries (Same Agent)", str(cfg.max_retries_per_agent)),
        ("Max Replacements (Per Step)", str(cfg.max_replacements_per_step)),
        ("Retry Backoff Duration", f"{cfg.retry_backoff_ms:.0f} ms"),
        ("Critical Risk Threshold", f"{cfg.critical_risk_threshold:.2f}"),
        ("Timeout Threshold", f"{cfg.timeout_threshold_ms:.0f} ms"),
        ("Replacement Enabled", "YES" if cfg.replacement_enabled else "NO"),
        ("Fault Taxonomy", "AGENT_FAILURE, TIMEOUT, SECURITY_VIOLATION, AGENT_UNAVAILABLE, TOOL_FAILURE"),
    ]
    print_card("Resilient Recovery Engine Status", fields)
    return 0


def handle_recovery_history(args: argparse.Namespace) -> int:
    """List historical recovery events, classifications, and strategies."""
    print_header("RESILIENT RECOVERY AUDIT LOG", "Self-healing and replacement records")
    with get_cli_db() as db:
        events = recovery_service.list_recovery_events(
            db=db,
            workflow_id=args.workflow_id,
            limit=args.limit,
        )

        headers = ["Event ID", "Workflow Step", "Failure Type", "Strategy", "Status", "Replacement Agent", "Reason"]
        rows = []
        for e in events:
            repl_str = e.replacement_agent_id[:8] + "..." if e.replacement_agent_id else "—"
            step_ref = e.workflow_step_id[:8] + "..." if e.workflow_step_id else "—"
            rows.append(
                [
                    e.id[:8] + "...",
                    step_ref,
                    e.failure_type,
                    e.strategy,
                    e.status,
                    repl_str,
                    e.reason[:30] + "..." if e.reason and len(e.reason) > 30 else (e.reason or "—"),
                ]
            )
        print_table(headers, rows)
    return 0


def handle_recovery_inspect(args: argparse.Namespace) -> int:
    """Show details of a specific recovery event."""
    with get_cli_db() as db:
        event = (
            db.query(RecoveryEvent)
            .filter((RecoveryEvent.id == args.event_id) | (RecoveryEvent.id.startswith(args.event_id)))
            .first()
        )
        if not event:
            print_error(f"Recovery event with ID '{args.event_id}' not found.")
            return 1

        fields: List[Tuple[str, str]] = [
            ("Recovery Event ID", event.id),
            ("Workflow ID", event.workflow_id or "—"),
            ("Workflow Step ID", event.workflow_step_id or "—"),
            ("Failed Agent ID", event.failed_agent_id or "—"),
            ("Classified Failure Type", event.failure_type),
            ("Enforced Strategy", event.strategy),
            ("Recovery Status", event.status),
            ("Attempt Number", str(event.attempt_number)),
            ("Replacement Agent ID", event.replacement_agent_id or "None"),
            ("Resolution Reason", event.reason or "—"),
            ("Logged At", str(event.created_at)),
        ]
        print_card(f"Recovery Event: {event.id[:8]}", fields)
    return 0


def handle_recovery_trigger(args: argparse.Namespace) -> int:
    """Manually trigger recovery and re-execution of a failed step."""
    with get_cli_db() as db:
        req = WorkflowStepRecoveryRequest(
            force_replacement=args.force_replacement,
        )

        try:
            res = recovery_service.recover_workflow_step(
                db=db,
                workflow_id=args.workflow_id,
                step_id=args.step_id,
                request=req,
            )

            status_str = "SUCCESS" if res.recovered else "FAILED"
            repl_name = res.replacement_agent_name or res.replacement_agent_id or "None"
            fields: List[Tuple[str, str]] = [
                ("Recovery Outcome", status_str),
                ("Strategy Executed", str(res.recovery_strategy)),
                ("Previous Agent ID", res.previous_agent_id or "—"),
                ("Replacement Agent", repl_name),
                ("Total Attempts Taken", str(res.total_attempts)),
                ("Final Step Status", res.status),
                ("Error Message", res.error or "None"),
                ("Recovery Event Log ID", res.recovery_event_id or "—"),
            ]
            print_card("Manual Recovery Result", fields)
            return 0 if res.recovered else 1
        except Exception as exc:
            print_error(f"Recovery triggering failed: {exc}")
            return 1


def register_recovery_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'recovery' subcommand and options."""
    parser = subparsers.add_parser("recovery", help="Failure classification and self-healing recovery")
    rec_subs = parser.add_subparsers(dest="recovery_command", required=True)

    # status
    stat_p = rec_subs.add_parser("status", help="Show recovery engine configuration and fault taxonomy")
    stat_p.set_defaults(func=handle_recovery_status)

    # history
    hist_p = rec_subs.add_parser("history", help="List recovery event audit logs")
    hist_p.add_argument("--workflow-id", help="Filter by Workflow UUID")
    hist_p.add_argument("--limit", type=int, default=25, help="Maximum events to display")
    hist_p.set_defaults(func=handle_recovery_history)

    # inspect
    insp_p = rec_subs.add_parser("inspect", help="Inspect a specific recovery event")
    insp_p.add_argument("event_id", help="Recovery Event UUID or prefix")
    insp_p.set_defaults(func=handle_recovery_inspect)

    # trigger
    trig_p = rec_subs.add_parser("trigger", help="Trigger recovery on a workflow step")
    trig_p.add_argument("workflow_id", help="Workflow UUID or prefix")
    trig_p.add_argument("step_id", help="Workflow Step UUID or prefix")
    trig_p.add_argument("--force-replacement", action="store_true", help="Force selection of a replacement agent")
    trig_p.set_defaults(func=handle_recovery_trigger)
