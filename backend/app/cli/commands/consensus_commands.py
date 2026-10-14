"""Multi-Agent Consensus & Byzantine Fault Tolerance commands."""

import argparse
import json
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_success, print_table
from app.models.agent import Agent
from app.models.consensus import ConsensusProtocol, ConsensusSession
from app.schemas.consensus import ConsensusEvaluationRequest, ConsensusVotePayload
from app.services.consensus_service import ConsensusService


def handle_consensus_sessions(args: argparse.Namespace) -> int:
    """List historical multi-agent consensus verification sessions."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        sessions = ConsensusService.list_sessions(db=db, limit=args.limit)

        if as_json:
            payload = []
            for s in sessions:
                byz_count = len(s.byzantine_agent_ids) if s.byzantine_agent_ids else 0
                payload.append(
                    {
                        "id": s.id,
                        "protocol": s.protocol,
                        "status": s.status,
                        "consensus_score": round(s.consensus_score, 4) if s.consensus_score is not None else None,
                        "threshold": round(s.threshold, 4) if s.threshold is not None else None,
                        "winning_verdict": s.winning_verdict,
                        "total_participants": s.total_participants,
                        "byzantine_count": byz_count,
                        "created_at": str(s.created_at) if s.created_at else None,
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("MULTI-AGENT CONSENSUS SESSIONS", "Cross-verification sessions and Byzantine detection logs")
        headers = [
            "Session ID",
            "Protocol",
            "Status",
            "Consensus Score",
            "Threshold",
            "Verdict",
            "Dissenters",
            "Participants",
        ]
        rows = []
        for s in sessions:
            byz_count = len(s.byzantine_agent_ids) if s.byzantine_agent_ids else 0
            rows.append(
                [
                    s.id[:8] + "...",
                    s.protocol,
                    s.status,
                    f"{s.consensus_score:.3f}" if s.consensus_score is not None else "—",
                    f"{s.threshold:.3f}" if s.threshold is not None else "—",
                    s.winning_verdict or "None",
                    str(byz_count),
                    str(s.total_participants),
                ]
            )
        print_table(headers, rows)
    return 0


def handle_consensus_show(args: argparse.Namespace) -> int:
    """Show detailed consensus verification breakdown, BFT flags, and agreement matrix."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        session = (
            db.query(ConsensusSession)
            .filter((ConsensusSession.id == args.session_id) | (ConsensusSession.id.startswith(args.session_id)))
            .first()
        )
        if not session:
            if as_json:
                print(
                    json.dumps(
                        {"status": "error", "message": f"Consensus session with ID '{args.session_id}' not found."},
                        indent=2,
                    )
                )
            else:
                print_error(f"Consensus session with ID '{args.session_id}' not found.")
            return 1

        byz_list = session.byzantine_agent_ids or []
        votes = ConsensusService.get_session_votes(db=db, session_id=session.id)

        if as_json:
            votes_payload = []
            for v in votes:
                votes_payload.append(
                    {
                        "agent_id": v.agent_id,
                        "verdict": v.verdict,
                        "confidence": round(v.confidence, 4),
                        "trust_weight": round(v.trust_weight, 4),
                        "similarity_to_consensus": (
                            round(v.similarity_to_consensus, 4) if v.similarity_to_consensus is not None else None
                        ),
                        "is_byzantine": v.is_byzantine,
                    }
                )
            payload = {
                "id": session.id,
                "protocol": session.protocol,
                "status": session.status,
                "consensus_reached": session.consensus_reached,
                "consensus_score": round(session.consensus_score, 4) if session.consensus_score is not None else None,
                "threshold": round(session.threshold, 4) if session.threshold is not None else None,
                "winning_verdict": session.winning_verdict,
                "total_participants": session.total_participants,
                "byzantine_dissenters": byz_list,
                "agreement_matrix": session.agreement_matrix,
                "votes": votes_payload,
                "completed_at": str(session.completed_at) if session.completed_at else None,
            }
            print(json.dumps(payload, indent=2))
            return 0

        fields: List[Tuple[str, str]] = [
            ("Session ID", session.id),
            ("Protocol", session.protocol),
            ("Session Status", session.status),
            ("Consensus Reached", "YES" if session.consensus_reached else "NO"),
            ("Consensus Score", f"{session.consensus_score:.4f}" if session.consensus_score else "—"),
            ("Required Threshold", f"{session.threshold:.4f}" if session.threshold else "—"),
            ("Winning Verdict", session.winning_verdict or "DEADLOCK"),
            ("Total Participants", str(session.total_participants)),
            ("Byzantine Outliers", ", ".join(byz_list) if byz_list else "None detected (Zero Byzantine Faults)"),
            ("Workflow Step ID", session.workflow_step_id or "—"),
            ("Trace ID", session.trace_id or "—"),
            ("Completed At", str(session.completed_at) if session.completed_at else "—"),
        ]
        print_card(f"Consensus Session: {session.id[:8]}", fields)

        # Show agreement matrix if available
        if session.agreement_matrix:
            print_header("Pairwise Agreement Matrix (A_ij)")
            matrix = session.agreement_matrix
            headers = ["Agent"] + list(matrix.keys())
            rows = []
            for agent_i, scores in matrix.items():
                row = [agent_i[:8] + "..."]
                for agent_j in matrix.keys():
                    val = scores.get(agent_j, 0.0)
                    row.append(f"{val:.2f}")
                rows.append(row)
            print_table(headers, rows)

        # Show votes
        if votes:
            print_header("Committee Member Votes & Trust Weights")
            v_headers = ["Agent ID", "Verdict", "Confidence", "Trust Weight", "Similarity", "Byzantine Flag"]
            v_rows = []
            for v in votes:
                byz_str = "BYZANTINE OUTLIER" if v.is_byzantine else "NORMAL"
                v_rows.append(
                    [
                        v.agent_id[:8] + "...",
                        v.verdict,
                        f"{v.confidence:.2f}",
                        f"{v.trust_weight:.3f}",
                        f"{v.similarity_to_consensus:.2f}" if v.similarity_to_consensus is not None else "—",
                        byz_str,
                    ]
                )
            print_table(v_headers, v_rows)

    return 0


def handle_consensus_evaluate(args: argparse.Namespace) -> int:
    """Execute dynamic consensus evaluation across candidate agents and verdicts."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        agent_strs = [a.strip() for a in args.agents.split(",") if a.strip()]
        verdict_strs = [v.strip() for v in args.verdicts.split(",") if v.strip()]

        if len(agent_strs) != len(verdict_strs):
            if as_json:
                print(
                    json.dumps(
                        {"status": "error", "message": "Count of --agents must exactly match count of --verdicts."},
                        indent=2,
                    )
                )
            else:
                print_error("Count of --agents must exactly match count of --verdicts.")
            return 1

        # Resolve agents by UUID, prefix, or name
        matched_agents = []
        for a_str in agent_strs:
            ag = (
                db.query(Agent)
                .filter((Agent.id == a_str) | (Agent.id.startswith(a_str)) | (Agent.name == a_str))
                .first()
            )
            if not ag:
                if as_json:
                    print(json.dumps({"status": "error", "message": f"Agent '{a_str}' not found."}, indent=2))
                else:
                    print_error(f"Agent '{a_str}' not found.")
                return 1
            matched_agents.append(ag)

        candidate_votes = []
        for idx, ag in enumerate(matched_agents):
            v_val = verdict_strs[idx]
            candidate_votes.append(
                ConsensusVotePayload(
                    agent_id=ag.id,
                    verdict=v_val,
                    confidence=0.90,
                    output_payload={"verdict": v_val, "agent": ag.name},
                )
            )

        protocol_enum = ConsensusProtocol.TRUST_WEIGHTED
        try:
            protocol_enum = ConsensusProtocol(args.protocol)
        except Exception:
            protocol_enum = ConsensusProtocol.TRUST_WEIGHTED

        req = ConsensusEvaluationRequest(
            protocol=protocol_enum,
            threshold=args.threshold
            or (0.667 if protocol_enum == ConsensusProtocol.BYZANTINE_FAULT_TOLERANT else 0.60),
            candidate_votes=candidate_votes,
        )

        try:
            res = ConsensusService.evaluate_consensus(db=db, request=req)
            if as_json:
                return handle_consensus_show(argparse.Namespace(session_id=res.session_id, json=True))

            print_success(f"Consensus evaluation completed! Session ID: {res.session_id}")
            handle_consensus_show(argparse.Namespace(session_id=res.session_id, json=False))
            return 0
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Consensus evaluation failed: {exc}")
            return 1


def register_consensus_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'consensus' subcommand and options."""
    parser = subparsers.add_parser("consensus", help="Multi-Agent Consensus & Byzantine Fault Tolerance")
    cons_subs = parser.add_subparsers(dest="consensus_command", required=True)

    # sessions
    sess_p = cons_subs.add_parser("sessions", help="List historical consensus sessions")
    sess_p.add_argument("--limit", type=int, default=25, help="Maximum sessions to display")
    sess_p.add_argument("--json", action="store_true", help="Output sessions in JSON format")
    sess_p.set_defaults(func=handle_consensus_sessions)

    # show
    show_p = cons_subs.add_parser("show", help="Show consensus session details, agreement matrix, and dissenters")
    show_p.add_argument("session_id", help="Consensus Session UUID or prefix")
    show_p.add_argument("--json", action="store_true", help="Output session details in JSON format")
    show_p.set_defaults(func=handle_consensus_show)

    # evaluate
    eval_p = cons_subs.add_parser("evaluate", help="Evaluate consensus across agent votes")
    eval_p.add_argument("--agents", required=True, help="Comma-separated agent names, UUIDs, or prefixes")
    eval_p.add_argument(
        "--verdicts", required=True, help="Comma-separated candidate verdicts (e.g., APPROVE,APPROVE,REJECT)"
    )
    eval_p.add_argument(
        "--protocol",
        default="BYZANTINE_FAULT_TOLERANT",
        choices=["TRUST_WEIGHTED", "MAJORITY_VOTE", "UNANIMOUS", "BYZANTINE_FAULT_TOLERANT"],
        help="Consensus protocol",
    )
    eval_p.add_argument("--threshold", type=float, help="Consensus threshold (default: 0.667 for BFT)")
    eval_p.add_argument("--json", action="store_true", help="Output evaluation in JSON format")
    eval_p.set_defaults(func=handle_consensus_evaluate)
