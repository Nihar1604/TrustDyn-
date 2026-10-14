"""Security monitor inspection, audit, and event commands."""

import argparse
import json
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_table
from app.models.agent import Agent
from app.schemas.security import SecurityCheckRequest
from app.services.security_service import security_service


def handle_security_events(args: argparse.Namespace) -> int:
    """List recorded runtime security events and threats (Audit log)."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        agent_id = None
        if args.agent_id:
            agent = (
                db.query(Agent)
                .filter(
                    (Agent.id == args.agent_id) | (Agent.id.startswith(args.agent_id)) | (Agent.name == args.agent_id)
                )
                .first()
            )
            if agent:
                agent_id = agent.id

        events = security_service.list_security_events(
            db=db,
            agent_id=agent_id,
            severity=args.severity,
            limit=args.limit,
        )

        if as_json:
            payload = []
            for e in events:
                payload.append(
                    {
                        "id": e.id,
                        "agent_id": e.agent_id,
                        "event_type": e.event_type,
                        "severity": e.severity,
                        "risk_score": round(e.risk_score, 4),
                        "action_taken": e.action_taken,
                        "description": e.description,
                        "created_at": str(e.created_at) if e.created_at else None,
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("SECURITY MONITOR EVENT AUDIT", "Zero-trust prompt injection and policy violations")
        headers = ["Timestamp", "Agent ID", "Event Type", "Severity", "Risk Impact", "Action Taken", "Description"]
        rows = []
        for e in events:
            rows.append(
                [
                    str(e.created_at)[:19] if e.created_at else "—",
                    e.agent_id[:8] + "...",
                    e.event_type,
                    e.severity,
                    f"{e.risk_score:.2f}",
                    e.action_taken,
                    e.description[:32] + "..." if len(e.description) > 32 else e.description,
                ]
            )
        print_table(headers, rows)
    return 0


def handle_security_check(args: argparse.Namespace) -> int:
    """Run interactive security screening against an agent with a test prompt."""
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

        req = SecurityCheckRequest(
            agent_id=agent.id,
            prompt_text=args.prompt,
        )

        res = security_service.inspect_and_enforce(db=db, request=req, persist_threats=False)

        status_str = "PASSED" if res.passed else "BLOCKED"
        action_str = res.action_taken.value if hasattr(res.action_taken, "value") else str(res.action_taken)
        sev_str = res.highest_severity.value if hasattr(res.highest_severity, "value") else str(res.highest_severity)

        if as_json:
            threats_payload = []
            for t in res.threats:
                t_type = t.threat_type.value if hasattr(t.threat_type, "value") else str(t.threat_type)
                t_sev = t.severity.value if hasattr(t.severity, "value") else str(t.severity)
                threats_payload.append(
                    {
                        "threat_type": t_type,
                        "severity": t_sev,
                        "description": t.description,
                        "evidence": t.evidence,
                    }
                )
            payload = {
                "agent_id": agent.id,
                "agent_name": agent.name,
                "passed": res.passed,
                "action_taken": action_str,
                "risk_contribution": round(res.risk_contribution, 4),
                "highest_severity": sev_str,
                "threat_count": len(res.threats),
                "threats": threats_payload,
                "reasons": res.reasons,
            }
            print(json.dumps(payload, indent=2))
            return 0 if res.passed else 1

        fields: List[Tuple[str, str]] = [
            ("Screening Outcome", status_str),
            ("Action Taken", action_str),
            ("Risk Contribution", f"{res.risk_contribution:.3f}"),
            ("Highest Severity", sev_str),
            ("Threats Detected", str(len(res.threats))),
            ("Reasons", "; ".join(res.reasons) if res.reasons else "Clean input payload"),
        ]
        print_card(f"Security Inspection: {agent.name}", fields)

        if res.threats:
            headers = ["Threat Type", "Severity", "Description", "Evidence"]
            rows = []
            for t in res.threats:
                t_type = t.threat_type.value if hasattr(t.threat_type, "value") else str(t.threat_type)
                t_sev = t.severity.value if hasattr(t.severity, "value") else str(t.severity)
                rows.append([t_type, t_sev, t.description, t.evidence or "—"])
            print_table(headers, rows)

    return 0 if res.passed else 1


def register_security_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'security' subcommand and options."""
    parser = subparsers.add_parser("security", help="Runtime security monitoring, screening, and audit")
    sec_subs = parser.add_subparsers(dest="security_command", required=True)

    # events
    ev_p = sec_subs.add_parser("events", help="List security violation events")
    ev_p.add_argument("--agent-id", help="Filter by Agent UUID, prefix, or name")
    ev_p.add_argument("--severity", choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"], help="Filter by threat severity")
    ev_p.add_argument("--limit", type=int, default=50, help="Maximum events to display")
    ev_p.add_argument("--json", action="store_true", help="Output security events in JSON format")
    ev_p.set_defaults(func=handle_security_events)

    # audit (alias to events)
    aud_p = sec_subs.add_parser("audit", help="Audit security violation logs (alias to events)")
    aud_p.add_argument("--agent-id", help="Filter by Agent UUID, prefix, or name")
    aud_p.add_argument("--severity", choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"], help="Filter by threat severity")
    aud_p.add_argument("--limit", type=int, default=50, help="Maximum events to display")
    aud_p.add_argument("--json", action="store_true", help="Output audit events in JSON format")
    aud_p.set_defaults(func=handle_security_events)

    # check
    chk_p = sec_subs.add_parser("check", help="Screen a prompt against the security monitor")
    chk_p.add_argument("agent_id", help="Agent UUID, prefix, or name")
    chk_p.add_argument("--prompt", required=True, help="Prompt text to inspect for threats")
    chk_p.add_argument("--json", action="store_true", help="Output check results in JSON format")
    chk_p.set_defaults(func=handle_security_check)

    # inspect (alias to check)
    insp_p = sec_subs.add_parser("inspect", help="Inspect a prompt against the security monitor (alias to check)")
    insp_p.add_argument("agent_id", help="Agent UUID, prefix, or name")
    insp_p.add_argument("--prompt", required=True, help="Prompt text to inspect for threats")
    insp_p.add_argument("--json", action="store_true", help="Output inspection results in JSON format")
    insp_p.set_defaults(func=handle_security_check)
