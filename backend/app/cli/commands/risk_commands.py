"""Risk Engine evaluation, explanation, and history commands."""

import argparse
import json
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_table
from app.models.agent import Agent
from app.services.risk_service import risk_service


def handle_risk_assess(args: argparse.Namespace) -> int:
    """Evaluate multi-factor risk assessment for an agent."""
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

        try:
            res = risk_service.get_agent_risk_profile(
                db=db,
                agent_id=agent.id,
                task_type=args.task_type or "GENERAL",
                task_complexity=args.complexity or "LOW",
            )
            f = res.factors
            r_level = res.risk_level.value if hasattr(res.risk_level, "value") else str(res.risk_level)

            if as_json:
                payload = {
                    "agent_id": agent.id,
                    "agent_name": agent.name,
                    "overall_risk_score": round(res.risk_score, 4),
                    "risk_level": r_level,
                    "factors": {
                        "trust_risk": round(f.trust_risk, 4),
                        "security_risk": round(f.security_risk, 4),
                        "failure_risk": round(f.failure_risk, 4),
                        "behavior_risk": round(f.behavior_risk, 4),
                        "task_risk": round(f.task_risk, 4),
                    },
                    "reasons": res.reasons,
                }
                print(json.dumps(payload, indent=2))
                return 0

            fields: List[Tuple[str, str]] = [
                ("Agent ID", agent.id),
                ("Agent Name", agent.name),
                ("Overall Risk Score", f"{res.risk_score:.4f}"),
                ("Assigned Risk Level", r_level),
                ("Trust Risk Component", f"{f.trust_risk:.4f}"),
                ("Security Risk Component", f"{f.security_risk:.4f}"),
                ("Failure Risk Component", f"{f.failure_risk:.4f}"),
                ("Behavioral Anomaly Risk", f"{f.behavior_risk:.4f}"),
                ("Task Context Risk", f"{f.task_risk:.4f}"),
                ("Contributing Reasons", "; ".join(res.reasons) if res.reasons else "Normal baseline operations"),
            ]
            print_card(f"Risk Assessment: {agent.name}", fields)
            return 0
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Risk assessment failed: {exc}")
            return 1


def handle_risk_explain(args: argparse.Namespace) -> int:
    """Generate detailed mathematical explanation and policy compliance narrative for an agent's risk."""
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

        try:
            res = risk_service.get_agent_risk_profile(
                db=db,
                agent_id=agent.id,
                task_type=args.task_type or "GENERAL",
                task_complexity=args.complexity or "LOW",
            )
            f = res.factors
            r_level = res.risk_level.value if hasattr(res.risk_level, "value") else str(res.risk_level)

            reasons_str = "; ".join(res.reasons) if res.reasons else "All operational signals within baseline tolerance"
            is_zero_trust_eligible = res.risk_score < 0.85 and agent.security_status != "COMPROMISED"
            zt_status = (
                "APPROVED (Eligible for workflow assignment)"
                if is_zero_trust_eligible
                else "REJECTED (Hard filtered by Zero-Trust gateway)"
            )

            explanation = (
                f"Agent '{agent.name}' is evaluated with an overall risk score of {res.risk_score:.3f} ({r_level}). "
                f"Risk is synthesized from 5 multi-factor dimensions: Trust Risk ({f.trust_risk:.2f}), "
                f"Security Risk ({f.security_risk:.2f}), Failure Risk ({f.failure_risk:.2f}), "
                f"Behavioral Anomaly Risk ({f.behavior_risk:.2f}), and Contextual Task Risk ({f.task_risk:.2f}). "
                f"Key contributing factors: {reasons_str}. "
                f"Zero-Trust Policy Clearance: {zt_status}."
            )

            if as_json:
                payload = {
                    "agent_id": agent.id,
                    "agent_name": agent.name,
                    "risk_score": round(res.risk_score, 4),
                    "risk_level": r_level,
                    "zero_trust_eligible": is_zero_trust_eligible,
                    "factors": {
                        "trust_risk": round(f.trust_risk, 4),
                        "security_risk": round(f.security_risk, 4),
                        "failure_risk": round(f.failure_risk, 4),
                        "behavior_risk": round(f.behavior_risk, 4),
                        "task_risk": round(f.task_risk, 4),
                    },
                    "reasons": res.reasons,
                    "narrative_explanation": explanation,
                }
                print(json.dumps(payload, indent=2))
                return 0

            print_header(f"RISK EXPLAINABILITY & POLICY NARRATIVE: {agent.name}")
            fields = [
                ("Agent ID", agent.id),
                ("Agent Name", agent.name),
                ("Overall Risk Score", f"{res.risk_score:.4f}"),
                ("Risk Level", r_level),
                ("Zero-Trust Clearance", "APPROVED" if is_zero_trust_eligible else "REJECTED (Hard Filter)"),
                ("Primary Drivers", reasons_str),
                ("Explanation Narrative", explanation),
            ]
            print_card("Multi-Factor Risk Breakdown", fields)
            return 0
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Risk explanation failed: {exc}")
            return 1


def handle_risk_history(args: argparse.Namespace) -> int:
    """List historical risk assessment records for an agent."""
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

        history = risk_service.get_agent_risk_history(db=db, agent_id=agent.id, limit=args.limit)

        if as_json:
            payload = []
            for r in history.assessments:
                payload.append(
                    {
                        "risk_score": r.risk_score,
                        "risk_level": r.risk_level.value if hasattr(r.risk_level, "value") else str(r.risk_level),
                        "reasons": r.reasons,
                        "created_at": str(r.created_at) if r.created_at else None,
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("RISK ASSESSMENT AUDIT LOG", f"Historical risk states for {agent.name}")
        headers = ["Timestamp", "Risk Score", "Risk Level", "Reasons"]
        rows = []
        for r in history.assessments:
            rows.append(
                [
                    str(r.created_at)[:19] if r.created_at else "—",
                    f"{r.risk_score:.3f}",
                    r.risk_level.value if hasattr(r.risk_level, "value") else str(r.risk_level),
                    "; ".join(r.reasons)[:40] if r.reasons else "Normal",
                ]
            )
        print_table(headers, rows)
    return 0


def register_risk_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'risk' subcommand and options."""
    parser = subparsers.add_parser("risk", help="Assess agent risk, explain factors, and view history")
    risk_subs = parser.add_subparsers(dest="risk_command", required=True)

    # assess
    assess_p = risk_subs.add_parser("assess", help="Evaluate current risk profile for an agent")
    assess_p.add_argument("agent_id", help="Agent UUID or prefix")
    assess_p.add_argument("--task-type", default="GENERAL", help="Task type context")
    assess_p.add_argument("--complexity", default="LOW", help="Task complexity context")
    assess_p.add_argument("--json", action="store_true", help="Output assessment in JSON format")
    assess_p.set_defaults(func=handle_risk_assess)

    # evaluate (alias to assess)
    eval_p = risk_subs.add_parser("evaluate", help="Evaluate current risk profile (alias to assess)")
    eval_p.add_argument("agent_id", help="Agent UUID or prefix")
    eval_p.add_argument("--task-type", default="GENERAL", help="Task type context")
    eval_p.add_argument("--complexity", default="LOW", help="Task complexity context")
    eval_p.add_argument("--json", action="store_true", help="Output assessment in JSON format")
    eval_p.set_defaults(func=handle_risk_assess)

    # explain
    explain_p = risk_subs.add_parser("explain", help="Generate detailed risk narrative and Zero-Trust analysis")
    explain_p.add_argument("agent_id", help="Agent UUID or prefix")
    explain_p.add_argument("--task-type", default="GENERAL", help="Task type context")
    explain_p.add_argument("--complexity", default="LOW", help="Task complexity context")
    explain_p.add_argument("--json", action="store_true", help="Output explanation in JSON format")
    explain_p.set_defaults(func=handle_risk_explain)

    # history
    hist_p = risk_subs.add_parser("history", help="Show chronological risk assessment history")
    hist_p.add_argument("agent_id", help="Agent UUID or prefix")
    hist_p.add_argument("--limit", type=int, default=25, help="Maximum records to display")
    hist_p.add_argument("--json", action="store_true", help="Output history in JSON format")
    hist_p.set_defaults(func=handle_risk_history)
