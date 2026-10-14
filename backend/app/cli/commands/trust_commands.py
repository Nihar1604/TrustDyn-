"""Trust Engine inspection, ranking, and decay recalculation commands."""

import argparse
import json
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_success, print_table
from app.models.agent import Agent
from app.models.trust import AgentTrustProfile
from app.services.trust_service import TrustService


def handle_trust_show(args: argparse.Namespace) -> int:
    """Show detailed mathematical Bayesian trust components and confidence."""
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
            profile = TrustService.get_trust_profile(db=db, agent_id=agent.id)
            c = profile.components

            if as_json:
                payload = {
                    "agent_id": agent.id,
                    "agent_name": agent.name,
                    "trust_score": profile.trust_score,
                    "trust_level": profile.trust_level,
                    "confidence": profile.confidence,
                    "sample_count": profile.sample_count,
                    "components": {
                        "task_success": c.task_success,
                        "reliability": c.reliability,
                        "consistency": c.consistency,
                        "latency": c.latency,
                        "security": c.security,
                        "resource_efficiency": c.resource_efficiency,
                    },
                    "last_updated_at": str(profile.last_updated_at),
                }
                print(json.dumps(payload, indent=2))
                return 0

            fields: List[Tuple[str, str]] = [
                ("Agent ID", agent.id),
                ("Agent Name", agent.name),
                ("Current Trust Score", f"{profile.trust_score:.4f}"),
                ("Trust Classification", profile.trust_level),
                ("Statistical Confidence", f"{profile.confidence:.3f} (Samples: {profile.sample_count})"),
                ("Task Success Component", f"{c.task_success:.4f}"),
                ("Reliability Component", f"{c.reliability:.4f}"),
                ("Consistency Component", f"{c.consistency:.4f}"),
                ("Latency Component", f"{c.latency:.4f}"),
                ("Security Component", f"{c.security:.4f}"),
                ("Resource Efficiency", f"{c.resource_efficiency:.4f}"),
                ("Last Evaluated", str(profile.last_updated_at)),
            ]
            print_card(f"Bayesian Trust Profile: {agent.name}", fields)
            return 0
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Failed to fetch trust profile: {exc}")
            return 1


def handle_trust_history(args: argparse.Namespace) -> int:
    """Show chronological audit log of trust events and score changes."""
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

        events = TrustService.get_trust_history(db=db, agent_id=agent.id, limit=args.limit)

        if as_json:
            payload = []
            for e in events:
                payload.append(
                    {
                        "event_type": e.event_type,
                        "previous_score": e.previous_score,
                        "new_score": e.new_score,
                        "score_delta": e.score_delta,
                        "severity": e.severity,
                        "reason": e.reason,
                        "created_at": str(e.created_at) if e.created_at else None,
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("TRUST EVENT AUDIT TRAIL", f"Recent score transitions for {agent.name}")
        headers = ["Timestamp", "Event Type", "Prev Score", "New Score", "Delta", "Severity", "Reason"]
        rows = []
        for e in events:
            sign = "+" if e.score_delta >= 0 else ""
            delta_str = f"{sign}{e.score_delta:.4f}"
            rows.append(
                [
                    str(e.created_at)[:19] if e.created_at else "—",
                    e.event_type,
                    f"{e.previous_score:.3f}",
                    f"{e.new_score:.3f}",
                    delta_str,
                    e.severity,
                    e.reason[:30] + "..." if len(e.reason) > 30 else e.reason,
                ]
            )
        print_table(headers, rows)
    return 0


def handle_trust_decay(args: argparse.Namespace) -> int:
    """Recalculate trust applying inactivity exponential time-decay."""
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
            update = TrustService.recalculate_trust(db=db, agent_id=agent.id)
            if as_json:
                payload = {
                    "agent_id": agent.id,
                    "agent_name": agent.name,
                    "previous_score": update.explanation.previous_score,
                    "new_score": update.explanation.new_score,
                    "time_decay_applied": update.explanation.time_decay_applied,
                }
                print(json.dumps(payload, indent=2))
                return 0

            print_success(
                f"Trust recalculated for '{agent.name}': {update.explanation.previous_score:.4f} → "
                f"{update.explanation.new_score:.4f} (Decay: -{update.explanation.time_decay_applied:.4f})"
            )
            return 0
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Failed to recalculate trust decay: {exc}")
            return 1


def handle_trust_ranking(args: argparse.Namespace) -> int:
    """Rank all registered agents by their current Bayesian trust score."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        agents = db.query(Agent).order_by(Agent.trust_score.desc()).all()

        ranking_data = []
        for rank, a in enumerate(agents, start=1):
            profile = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == a.id).first()
            current_score = profile.current_score if profile else a.trust_score
            confidence = profile.confidence if profile else 0.0
            sample_count = profile.sample_count if profile else a.total_tasks
            trust_level = "VERY_HIGH" if current_score >= 0.85 else ("HIGH" if current_score >= 0.70 else "MEDIUM")

            ranking_data.append(
                {
                    "rank": rank,
                    "agent_id": a.id,
                    "name": a.name,
                    "agent_type": a.agent_type,
                    "trust_score": round(current_score, 4),
                    "confidence": round(confidence, 4),
                    "sample_count": sample_count,
                    "trust_level": trust_level,
                    "status": a.status,
                }
            )

        if as_json:
            print(json.dumps(ranking_data, indent=2))
            return 0

        print_header("FLEET BAYESIAN TRUST LEADERBOARD", "Agents ordered by descending Dirichlet-Laplace trust")
        headers = ["Rank", "Agent Name", "Type", "Trust Score", "Confidence", "Samples", "Level", "Status"]
        rows = []
        for r in ranking_data:
            rows.append(
                [
                    f"#{r['rank']}",
                    r["name"],
                    r["agent_type"],
                    f"{r['trust_score']:.4f}",
                    f"{r['confidence']:.2f}",
                    str(r["sample_count"]),
                    r["trust_level"],
                    r["status"],
                ]
            )
        print_table(headers, rows)
    return 0


def register_trust_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'trust' subcommand and options."""
    parser = subparsers.add_parser("trust", help="Inspect trust profiles, rankings, decay, and event history")
    trust_subs = parser.add_subparsers(dest="trust_command", required=True)

    # show
    show_p = trust_subs.add_parser("show", help="Show agent Bayesian trust breakdown")
    show_p.add_argument("agent_id", help="Agent UUID or prefix")
    show_p.add_argument("--json", action="store_true", help="Output trust profile in JSON format")
    show_p.set_defaults(func=handle_trust_show)

    # history
    hist_p = trust_subs.add_parser("history", help="Show chronological trust update audit trail")
    hist_p.add_argument("agent_id", help="Agent UUID or prefix")
    hist_p.add_argument("--limit", type=int, default=25, help="Maximum events to display")
    hist_p.add_argument("--json", action="store_true", help="Output audit history in JSON format")
    hist_p.set_defaults(func=handle_trust_history)

    # decay
    decay_p = trust_subs.add_parser("decay", help="Recalculate trust applying inactivity time decay")
    decay_p.add_argument("agent_id", help="Agent UUID or prefix")
    decay_p.add_argument("--json", action="store_true", help="Output decay result in JSON format")
    decay_p.set_defaults(func=handle_trust_decay)

    # ranking
    rank_p = trust_subs.add_parser("ranking", help="Rank all agents by Bayesian trust score")
    rank_p.add_argument("--json", action="store_true", help="Output leaderboard in JSON format")
    rank_p.set_defaults(func=handle_trust_ranking)
