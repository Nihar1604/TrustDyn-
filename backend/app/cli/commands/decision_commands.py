"""Unified Intelligent Decision & Policy Engine commands."""

import argparse
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_table
from app.models.agent import Agent
from app.models.decision import AgentDecisionRecord
from app.schemas.decision import DecisionEvaluationRequest
from app.services.decision_service import DecisionService


def handle_decision_evaluate(args: argparse.Namespace) -> int:
    """Evaluate candidate agents against unified policy and display score breakdown."""
    with get_cli_db() as db:
        caps = [c.strip() for c in args.capabilities.split(",") if c.strip()] if args.capabilities else ["general"]
        req = DecisionEvaluationRequest(
            task_type=args.task_type or "GENERAL",
            task_complexity=args.complexity or "MEDIUM",
            required_capabilities=caps,
            security_required=not args.no_security,
            persist_trace=True,
        )

        try:
            res = DecisionService.evaluate_decision(db=db, request=req)
            agent_name = "None"
            if res.selected_agent_id:
                ag = db.query(Agent).filter(Agent.id == res.selected_agent_id).first()
                if ag:
                    agent_name = ag.name

            fields: List[Tuple[str, str]] = [
                ("Unified Decision State", res.decision),
                ("Policy Compliance", res.policy_status),
                ("Selected Candidate", f"{agent_name} ({res.selected_agent_id})"),
                ("Final Decision Utility", f"{res.decision_score:.4f}"),
                ("Statistical Confidence", f"{res.confidence:.3f}"),
                ("Candidate Agents Evaluated", f"{res.eligible_count} eligible / {res.candidate_count} total"),
                ("Reason Codes", ", ".join(res.reason_codes)),
                ("Warnings", ", ".join(res.warnings) if res.warnings else "None"),
                ("Explanation", "; ".join(res.reasons)),
            ]
            print_card("Unified Decision Engine Result", fields)

            # Show components if available
            if res.component_scores:
                cs = res.component_scores
                comp_rows = [
                    ["Trust Contribution", f"{cs.trust_contribution:.4f}"],
                    ["Adaptive Performance", f"{cs.performance_contribution:.4f}"],
                    ["Capability Match", f"{cs.capability_match:.4f}"],
                    ["Latency Efficacy", f"{cs.latency_score:.4f}"],
                    ["Recovery Feasibility", f"{cs.recovery_score:.4f}"],
                    ["Risk Penalty", f"-{cs.risk_penalty:.4f}"],
                    ["Degradation Penalty", f"-{cs.degradation_penalty:.4f}"],
                    ["Composite Utility", f"{cs.utility_score:.4f}"],
                ]
                print_header("Mathematical Score Attribution Breakdown")
                print_table(["Evaluation Metric / Signal", "Weight / Contribution"], comp_rows)

            return 0
        except Exception as exc:
            print_error(f"Decision evaluation failed: {exc}")
            return 1


def handle_decision_records(args: argparse.Namespace) -> int:
    """List historical policy decisions and outcomes."""
    print_header("DECISION TRACE AUDIT TRAIL", "Historical policy evaluations and feedback")
    with get_cli_db() as db:
        records = DecisionService.get_decision_records(db=db, limit=args.limit)

        headers = ["Record ID", "Timestamp", "Decision", "Policy", "Utility", "Conf", "Selected Agent", "Outcome"]
        rows = []
        for r in records:
            agent_ref = r.selected_agent_id[:8] + "..." if r.selected_agent_id else "None"
            outcome_str = r.execution_outcome or "Pending"
            rows.append(
                [
                    r.id[:8] + "...",
                    str(r.created_at)[:19] if r.created_at else "—",
                    r.decision,
                    r.policy_status,
                    f"{r.decision_score:.3f}",
                    f"{r.confidence:.2f}",
                    agent_ref,
                    outcome_str,
                ]
            )
        print_table(headers, rows)
    return 0


def handle_decision_show(args: argparse.Namespace) -> int:
    """Inspect detailed mathematical breakdown for a historical decision record."""
    with get_cli_db() as db:
        record = (
            db.query(AgentDecisionRecord)
            .filter((AgentDecisionRecord.id == args.record_id) | (AgentDecisionRecord.id.startswith(args.record_id)))
            .first()
        )
        if not record:
            print_error(f"Decision record with ID '{args.record_id}' not found.")
            return 1

        fields: List[Tuple[str, str]] = [
            ("Decision Record ID", record.id),
            ("Decision State", record.decision),
            ("Policy Status", record.policy_status),
            ("Selected Agent ID", record.selected_agent_id or "None"),
            ("Enforced Action", record.enforced_action or "None"),
            ("Decision Utility Score", f"{record.decision_score:.4f}"),
            ("Confidence", f"{record.confidence:.3f}"),
            ("Execution Outcome", record.execution_outcome or "Pending feedback"),
            ("Actual Duration", f"{record.actual_duration_ms:.1f}ms" if record.actual_duration_ms else "—"),
            ("Reason Codes", ", ".join(record.reason_codes or [])),
            ("Explanation", record.explanation or "—"),
        ]
        print_card(f"Decision Record: {record.id[:8]}", fields)

        if record.component_scores:
            print_header("Component Score Attribution")
            rows = [
                [k.replace("_", " ").title(), f"{v:.4f}" if isinstance(v, (int, float)) else str(v)]
                for k, v in record.component_scores.items()
            ]
            print_table(["Component", "Value"], rows)
    return 0


def handle_decision_effectiveness(args: argparse.Namespace) -> int:
    """Display decision effectiveness, approval ratios, and predictive accuracy."""
    with get_cli_db() as db:
        eff = DecisionService.get_decision_effectiveness(db=db, time_window_hours=args.window)
        fields: List[Tuple[str, str]] = [
            ("Total Decisions Evaluated", str(eff.total_decisions)),
            ("Approved Decisions", f"{eff.approved_count} ({eff.approved_with_warning_count} with warning)"),
            ("Rejected / Deferred", f"{eff.rejected_count} rejected / {eff.deferred_count} deferred"),
            ("Replacements Triggered", str(eff.replacement_count)),
            ("Feedback Samples Ingested", str(eff.total_feedback_recorded)),
            ("Decision Predictive Accuracy", f"{eff.decision_success_rate * 100:.1f}%"),
            ("Successful Executions", str(eff.successful_outcomes)),
            ("Failed Executions", str(eff.failed_outcomes)),
            ("Security Violations Intercepted", str(eff.security_violation_outcomes)),
            ("Average Decision Utility", f"{eff.average_decision_score:.4f}"),
            ("Average Confidence", f"{eff.average_confidence:.3f}"),
        ]
        print_card("Decision Engine Predictive Effectiveness", fields)
    return 0


def register_decision_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'decision' subcommand and options."""
    parser = subparsers.add_parser("decision", help="Unified Intelligent Decision & Policy Engine")
    dec_subs = parser.add_subparsers(dest="decision_command", required=True)

    # evaluate
    eval_p = dec_subs.add_parser("evaluate", help="Evaluate candidates against unified policy")
    eval_p.add_argument("--task-type", default="GENERAL", help="Task category/type")
    eval_p.add_argument("--complexity", default="MEDIUM", help="Complexity level (LOW, MEDIUM, HIGH, CRITICAL)")
    eval_p.add_argument("--capabilities", default="general", help="Comma-separated required capabilities")
    eval_p.add_argument("--no-security", action="store_true", help="Disable zero-trust security gate")
    eval_p.set_defaults(func=handle_decision_evaluate)

    # records
    rec_p = dec_subs.add_parser("records", help="List historical decision traces")
    rec_p.add_argument("--limit", type=int, default=25, help="Maximum decision records to display")
    rec_p.set_defaults(func=handle_decision_records)

    # show
    show_p = dec_subs.add_parser("show", help="Show detailed breakdown for a decision trace")
    show_p.add_argument("record_id", help="Decision Record UUID or prefix")
    show_p.set_defaults(func=handle_decision_show)

    # effectiveness
    eff_p = dec_subs.add_parser("effectiveness", help="Display aggregate decision predictive accuracy")
    eff_p.add_argument("--window", type=float, help="Time window in hours")
    eff_p.set_defaults(func=handle_decision_effectiveness)
