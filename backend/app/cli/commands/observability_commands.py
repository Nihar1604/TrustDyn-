"""Observability, trace inspection, and lifecycle timeline commands."""

import argparse
import json
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_success, print_table
from app.models.agent import Agent
from app.models.observability import ExecutionTrace
from app.services.observability_service import ObservabilityService


def handle_observe_traces(args: argparse.Namespace) -> int:
    """List recent execution traces across tasks and workflows."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        traces = ObservabilityService.get_traces(
            db=db,
            agent_id=args.agent_id,
            workflow_id=args.workflow_id,
            status=args.status,
            final_outcome=args.outcome,
            limit=args.limit,
        )

        if as_json:
            payload = []
            for t in traces:
                ag_name = (
                    t.selected_agent.name
                    if t.selected_agent
                    else (t.selected_agent_id if t.selected_agent_id else None)
                )
                payload.append(
                    {
                        "trace_id": t.id,
                        "workflow_id": t.workflow_id,
                        "workflow_step_id": t.workflow_step_id,
                        "selected_agent_id": t.selected_agent_id,
                        "selected_agent_name": ag_name,
                        "status": t.status,
                        "final_outcome": t.final_outcome,
                        "total_duration_ms": t.total_duration_ms,
                        "trust_delta": t.trust_delta,
                        "started_at": str(t.started_at) if t.started_at else None,
                        "completed_at": str(t.completed_at) if t.completed_at else None,
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("UNIFIED OBSERVABILITY TRACES", "Distributed trace execution lifecycles")
        headers = ["Trace ID", "Workflow Step", "Selected Agent", "Outcome", "Duration", "Trust Shift", "Started"]
        rows = []
        for t in traces:
            ag_name = (
                t.selected_agent.name
                if t.selected_agent
                else (t.selected_agent_id[:8] + "..." if t.selected_agent_id else "None")
            )
            step_ref = t.workflow_step_id[:8] + "..." if t.workflow_step_id else "—"
            dur_str = f"{t.total_duration_ms:.1f}ms" if t.total_duration_ms else "—"

            delta_str = "—"
            if t.trust_delta is not None:
                sign = "+" if t.trust_delta >= 0 else ""
                delta_str = f"{sign}{t.trust_delta:.3f}"

            rows.append(
                [
                    t.id[:8] + "...",
                    step_ref,
                    ag_name,
                    t.final_outcome or t.status,
                    dur_str,
                    delta_str,
                    str(t.started_at)[:19] if t.started_at else "—",
                ]
            )
        print_table(headers, rows)
    return 0


def handle_observe_trace(args: argparse.Namespace) -> int:
    """Display comprehensive trace summary card and optionally export to disk."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        trace = (
            db.query(ExecutionTrace)
            .filter((ExecutionTrace.id == args.trace_id) | (ExecutionTrace.id.startswith(args.trace_id)))
            .first()
        )
        if not trace:
            if as_json:
                print(
                    json.dumps({"status": "error", "message": f"Trace with ID '{args.trace_id}' not found."}, indent=2)
                )
            else:
                print_error(f"Trace with ID '{args.trace_id}' not found.")
            return 1

        summary = ObservabilityService.get_trace_summary(db=db, trace_id=trace.id)
        summary_dict = summary.model_dump(mode="json")

        output_file = getattr(args, "output", None)
        if output_file:
            try:
                with open(output_file, "w", encoding="utf-8") as f:
                    json.dump(summary_dict, f, indent=2)
                if not as_json:
                    print_success(f"Trace summary exported successfully to: {output_file}")
            except Exception as exc:
                if as_json:
                    print(
                        json.dumps({"status": "error", "message": f"Failed to write to {output_file}: {exc}"}, indent=2)
                    )
                else:
                    print_error(f"Failed to export trace summary to {output_file}: {exc}")
                return 1

        if as_json:
            print(json.dumps(summary_dict, indent=2))
            return 0

        ag_name = summary.selected_agent_name or "None"
        fields: List[Tuple[str, str]] = [
            ("Trace ID", summary.trace_id),
            ("Workflow ID", summary.workflow_id or "—"),
            ("Workflow Step ID", summary.workflow_step_id or "—"),
            ("Trace Status", summary.status),
            ("Final Execution Outcome", summary.final_outcome or "IN_PROGRESS"),
            ("Total Duration", f"{summary.total_duration_ms:.1f} ms" if summary.total_duration_ms else "—"),
            ("Selected Agent", f"{ag_name} ({summary.selected_agent_id})"),
            ("Candidates Considered", f"{summary.candidate_count} (Rejections: {summary.rejection_count})"),
            ("Replacements Triggered", str(summary.replacement_count)),
            ("Policy Decision State", summary.decision_state or "—"),
            ("Enforced Policy Action", summary.enforced_action or "—"),
            (
                "Trust Score Evolution",
                f"{summary.trust_score_before or 0.0:.3f} → {summary.trust_score_after or 0.0:.3f} "
                f"(Δ: {summary.trust_delta or 0.0:+.3f})",
            ),
            ("Risk Level", f"{summary.risk_level or 'LOW'} (Score: {summary.risk_score or 0.0:.3f})"),
            ("Security Violations", str(summary.security_event_count)),
            ("Explanation Summary", summary.explanation_summary or "—"),
        ]
        print_card(f"Trace: {summary.trace_id[:8]}", fields)
    return 0


def handle_observe_events(args: argparse.Namespace) -> int:
    """Display chronological timeline of lifecycle events within a trace."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        trace = (
            db.query(ExecutionTrace)
            .filter((ExecutionTrace.id == args.trace_id) | (ExecutionTrace.id.startswith(args.trace_id)))
            .first()
        )
        if not trace:
            if as_json:
                print(
                    json.dumps({"status": "error", "message": f"Trace with ID '{args.trace_id}' not found."}, indent=2)
                )
            else:
                print_error(f"Trace with ID '{args.trace_id}' not found.")
            return 1

        events = ObservabilityService.get_trace_events(db=db, trace_id=trace.id, limit=args.limit)

        if as_json:
            payload = []
            for e in events:
                payload.append(
                    {
                        "event_type": e.event_type,
                        "severity": e.severity,
                        "event_message": e.event_message,
                        "timestamp": str(e.timestamp) if e.timestamp else None,
                        "details": e.event_details,
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("CHRONOLOGICAL EXECUTION TIMELINE", f"Events for Trace {trace.id[:8]}")
        headers = ["Timestamp", "Lifecycle Event Type", "Severity", "Message"]
        rows = []
        for e in events:
            rows.append(
                [
                    str(e.timestamp)[11:19] if e.timestamp else "—",
                    e.event_type,
                    e.severity,
                    e.event_message[:48] + "..." if len(e.event_message) > 48 else e.event_message,
                ]
            )
        print_table(headers, rows)
    return 0


def handle_observe_agent(args: argparse.Namespace) -> int:
    """Show execution history and trace statistics for an individual agent."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        agent = (
            db.query(Agent)
            .filter((Agent.id == args.agent_id) | (Agent.id.startswith(args.agent_id)) | (Agent.name == args.agent_id))
            .first()
        )
        if not agent:
            if as_json:
                print(
                    json.dumps({"status": "error", "message": f"Agent with ID '{args.agent_id}' not found."}, indent=2)
                )
            else:
                print_error(f"Agent with ID '{args.agent_id}' not found.")
            return 1

        hist = ObservabilityService.get_agent_execution_history(db=db, agent_id=agent.id, limit=args.limit)

        if as_json:
            payload = {
                "agent_id": hist.agent_id,
                "agent_name": hist.agent_name,
                "total_traces": hist.total_traces,
                "successful_executions": hist.successful_executions,
                "failed_executions": hist.failed_executions,
                "average_duration_ms": hist.average_duration_ms,
            }
            print(json.dumps(payload, indent=2))
            return 0

        fields: List[Tuple[str, str]] = [
            ("Agent ID", hist.agent_id),
            ("Agent Name", hist.agent_name),
            ("Total Traces Logged", str(hist.total_traces)),
            ("Successful Executions", str(hist.successful_executions)),
            ("Failed Executions", str(hist.failed_executions)),
            ("Average Execution Duration", f"{hist.average_duration_ms:.1f} ms"),
        ]
        print_card(f"Agent Trace Telemetry: {agent.name}", fields)
    return 0


def handle_observe_statistics(args: argparse.Namespace) -> int:
    """Display platform-wide aggregated observability statistics."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        stats = ObservabilityService.get_observability_statistics(db=db)

        if as_json:
            payload = {
                "total_traces": stats.total_traces,
                "success_rate": round(stats.success_rate, 4),
                "successful_executions": stats.successful_executions,
                "failed_executions": stats.failed_executions,
                "timeout_count": stats.timeout_count,
                "security_violation_count": stats.security_violation_count,
                "replacement_count": stats.replacement_count,
                "average_execution_latency_ms": round(stats.average_execution_latency_ms, 2),
                "decision_approval_rate": round(stats.decision_approval_rate, 4),
                "decision_rejection_rate": round(stats.decision_rejection_rate, 4),
            }
            print(json.dumps(payload, indent=2))
            return 0

        fields: List[Tuple[str, str]] = [
            ("Total Platform Traces", str(stats.total_traces)),
            ("Overall Success Rate", f"{stats.success_rate * 100:.1f}%"),
            ("Successful Dispatches", str(stats.successful_executions)),
            ("Failed Dispatches", str(stats.failed_executions)),
            ("Timeouts Intercepted", str(stats.timeout_count)),
            ("Security Violations Intercepted", str(stats.security_violation_count)),
            ("Resilient Replacements", str(stats.replacement_count)),
            ("Average Execution Latency", f"{stats.average_execution_latency_ms:.1f} ms"),
            ("Policy Approval Rate", f"{stats.decision_approval_rate * 100:.1f}%"),
            ("Policy Rejection Rate", f"{stats.decision_rejection_rate * 100:.1f}%"),
        ]
        print_card("Platform Observability Analytics", fields)
    return 0


def _attach_observability_subcommands(parser: argparse.ArgumentParser) -> None:
    """Attach subcommands to both 'observe' and 'observability' namespaces."""
    obs_subs = parser.add_subparsers(dest="observe_command", required=True)

    # traces
    tr_p = obs_subs.add_parser("traces", help="List execution traces")
    tr_p.add_argument("--agent-id", help="Filter by Agent UUID or prefix")
    tr_p.add_argument("--workflow-id", help="Filter by Workflow UUID")
    tr_p.add_argument("--status", help="Filter by trace status")
    tr_p.add_argument("--outcome", help="Filter by final outcome (SUCCESS, FAILURE, TIMEOUT)")
    tr_p.add_argument("--limit", type=int, default=25, help="Maximum traces to display")
    tr_p.add_argument("--json", action="store_true", help="Output traces in JSON format")
    tr_p.set_defaults(func=handle_observe_traces)

    # trace
    t_p = obs_subs.add_parser("trace", help="Show trace summary card and optional export")
    t_p.add_argument("trace_id", help="Trace UUID or prefix")
    t_p.add_argument("--output", help="Optional output JSON file path to export trace summary")
    t_p.add_argument("--json", action="store_true", help="Output trace summary in JSON format")
    t_p.set_defaults(func=handle_observe_trace)

    # show (alias to trace)
    s_p = obs_subs.add_parser("show", help="Show trace summary card (alias to trace)")
    s_p.add_argument("trace_id", help="Trace UUID or prefix")
    s_p.add_argument("--output", help="Optional output JSON file path to export trace summary")
    s_p.add_argument("--json", action="store_true", help="Output trace summary in JSON format")
    s_p.set_defaults(func=handle_observe_trace)

    # summary (alias to trace with explicit export focus)
    sum_p = obs_subs.add_parser("summary", help="Summary and export for a trace")
    sum_p.add_argument("trace_id", help="Trace UUID or prefix")
    sum_p.add_argument("--output", help="Optional output JSON file path to export trace summary")
    sum_p.add_argument("--json", action="store_true", help="Output trace summary in JSON format")
    sum_p.set_defaults(func=handle_observe_trace)

    # events
    ev_p = obs_subs.add_parser("events", help="Show chronological timeline of trace events")
    ev_p.add_argument("trace_id", help="Trace UUID or prefix")
    ev_p.add_argument("--limit", type=int, default=50, help="Maximum events to display")
    ev_p.add_argument("--json", action="store_true", help="Output events in JSON format")
    ev_p.set_defaults(func=handle_observe_events)

    # agent
    ag_p = obs_subs.add_parser("agent", help="Show trace execution history for an agent")
    ag_p.add_argument("agent_id", help="Agent UUID, prefix, or name")
    ag_p.add_argument("--limit", type=int, default=25, help="Maximum traces to display")
    ag_p.add_argument("--json", action="store_true", help="Output agent trace history in JSON format")
    ag_p.set_defaults(func=handle_observe_agent)

    # statistics
    stat_p = obs_subs.add_parser("statistics", help="Display platform-wide observability analytics")
    stat_p.add_argument("--json", action="store_true", help="Output statistics in JSON format")
    stat_p.set_defaults(func=handle_observe_statistics)


def register_observability_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'observe' and 'observability' subcommands and options."""
    observe_parser = subparsers.add_parser("observe", help="Inspect unified execution traces and lifecycle timelines")
    _attach_observability_subcommands(observe_parser)

    observability_parser = subparsers.add_parser("observability", help="Unified Observability and trace inspection")
    _attach_observability_subcommands(observability_parser)
