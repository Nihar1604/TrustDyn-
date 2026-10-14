"""Execution telemetry and empirical metrics commands."""

import argparse
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_table
from app.models.agent import Agent
from app.services.metrics_service import MetricsService


def handle_telemetry_system(args: argparse.Namespace) -> int:
    """Show platform-wide execution telemetry and resilience metrics."""
    with get_cli_db() as db:
        metrics = MetricsService.get_system_metrics(db=db)
        fields: List[Tuple[str, str]] = [
            ("Total Executions Logged", str(metrics.total_executions)),
            ("Successful Executions", str(metrics.successful_executions)),
            ("Failed Executions", str(metrics.failed_executions)),
            ("Empirical Success Rate", f"{metrics.success_rate * 100:.1f}%"),
            ("Failure Rate", f"{metrics.failure_rate * 100:.1f}%"),
            ("Average Execution Latency", f"{metrics.average_latency_ms:.1f} ms"),
            ("Total Retries", f"{metrics.retry_count} (Rate: {metrics.retry_rate * 100:.1f}%)"),
            ("Agent Replacements", f"{metrics.replacement_count} (Rate: {metrics.replacement_rate * 100:.1f}%)"),
            (
                "Security Violations",
                f"{metrics.security_violation_count} (Rate: {metrics.security_violation_rate * 100:.1f}%)",
            ),
            ("Recovery Attempts", str(metrics.recovery_attempts)),
            ("Successful Self-Heals", f"{metrics.successful_recoveries} ({metrics.recovery_success_rate * 100:.1f}%)"),
        ]
        print_card("System Execution Telemetry", fields)
    return 0


def handle_telemetry_agent(args: argparse.Namespace) -> int:
    """Show granular execution telemetry for an individual agent."""
    with get_cli_db() as db:
        agent = db.query(Agent).filter((Agent.id == args.agent_id) | (Agent.id.startswith(args.agent_id))).first()
        if not agent:
            print_error(f"Agent with ID '{args.agent_id}' not found.")
            return 1

        m = MetricsService.get_agent_metrics(db=db, agent_id=agent.id)
        fields: List[Tuple[str, str]] = [
            ("Agent ID", m.agent_id),
            ("Agent Name", m.agent_name),
            ("Agent Type", m.agent_type),
            ("Total Executions", str(m.execution_count)),
            ("Success / Failure", f"{m.success_count} / {m.failure_count}"),
            ("Empirical Success Rate", f"{m.success_rate * 100:.1f}%"),
            ("Average Execution Latency", f"{m.average_latency_ms:.1f} ms"),
            ("Retries / Replacements", f"{m.retry_count} / {m.replacement_count}"),
            ("Security Violations Intercepted", str(m.security_violation_count)),
            ("Current Trust Score", f"{m.current_trust_score:.4f}" if m.current_trust_score else "—"),
            ("Current Risk Score", f"{m.current_risk_score:.4f}" if m.current_risk_score else "—"),
        ]
        print_card(f"Agent Telemetry: {agent.name}", fields)
    return 0


def handle_telemetry_fleet(args: argparse.Namespace) -> int:
    """Show tabular execution telemetry across the entire agent fleet."""
    print_header("FLEET EXECUTION TELEMETRY", "Empirical execution statistics for all registered agents")
    with get_cli_db() as db:
        metrics_list = MetricsService.get_all_agents_metrics(db=db)
        headers = ["Agent Name", "Type", "Executions", "Success Rate", "Avg Latency", "Retries", "Trust", "Risk"]
        rows = []
        for m in metrics_list:
            rows.append(
                [
                    m.agent_name,
                    m.agent_type,
                    str(m.execution_count),
                    f"{m.success_rate * 100:.1f}%",
                    f"{m.average_latency_ms:.1f}ms",
                    str(m.retry_count),
                    f"{m.current_trust_score:.3f}" if m.current_trust_score is not None else "—",
                    f"{m.current_risk_score:.3f}" if m.current_risk_score is not None else "—",
                ]
            )
        print_table(headers, rows)
    return 0


def register_telemetry_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'telemetry' subcommand and options."""
    parser = subparsers.add_parser("telemetry", help="Empirical execution telemetry and resilience metrics")
    tele_subs = parser.add_subparsers(dest="telemetry_command", required=True)

    # system
    sys_p = tele_subs.add_parser("system", help="Show platform-wide execution telemetry")
    sys_p.set_defaults(func=handle_telemetry_system)

    # agent
    ag_p = tele_subs.add_parser("agent", help="Show empirical telemetry for an individual agent")
    ag_p.add_argument("agent_id", help="Agent UUID or prefix")
    ag_p.set_defaults(func=handle_telemetry_agent)

    # fleet
    fl_p = tele_subs.add_parser("fleet", help="Show tabular telemetry for all registered agents")
    fl_p.set_defaults(func=handle_telemetry_fleet)
