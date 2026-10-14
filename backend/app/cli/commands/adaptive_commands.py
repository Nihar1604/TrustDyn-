"""Adaptive Learning & Historical Intelligence commands."""

import argparse
from typing import List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_table
from app.models.agent import Agent
from app.schemas.adaptive import AdaptiveRecommendationRequest
from app.services.adaptive_service import AdaptiveService


def handle_adaptive_performance(args: argparse.Namespace) -> int:
    """Show agent multi-dimensional performance scores and degradation status."""
    with get_cli_db() as db:
        agent = db.query(Agent).filter((Agent.id == args.agent_id) | (Agent.id.startswith(args.agent_id))).first()
        if not agent:
            print_error(f"Agent with ID '{args.agent_id}' not found.")
            return 1

        prof = AdaptiveService.get_agent_performance(db=db, agent_id=agent.id, task_category=args.category or "OVERALL")
        if not prof:
            # Fallback to general overall
            prof = AdaptiveService.get_agent_performance(db=db, agent_id=agent.id, task_category="OVERALL")

        if not prof:
            fields = [
                ("Agent ID", agent.id),
                ("Agent Name", agent.name),
                ("Status", "Cold Start (No execution history accumulated)"),
                ("Prior Efficacy Score", "0.500"),
            ]
            print_card(f"Adaptive Profile: {agent.name}", fields)
            return 0

        fields = [
            ("Agent ID", agent.id),
            ("Agent Name", agent.name),
            ("Task Category Scope", prof.task_category),
            ("Adjusted Performance Score", f"{prof.performance_score:.4f}"),
            ("Historical Success Rate", f"{prof.historical_success_rate * 100:.1f}%"),
            ("Historical Security Rate", f"{prof.historical_security_rate * 100:.1f}%"),
            ("Historical Recovery Rate", f"{prof.historical_recovery_rate * 100:.1f}%"),
            ("Average Execution Latency", f"{prof.average_latency_ms:.1f} ms"),
            ("Trend Velocity Status", prof.trend_status),
            ("Trend Score (Δ)", f"{prof.trend_score:+.4f}"),
            ("Total Executions Analyzed", str(prof.total_executions)),
            ("Confidence Weight", f"{prof.confidence:.3f}"),
            ("Last Execution", str(prof.last_execution_at) if prof.last_execution_at else "—"),
        ]
        print_card(f"Adaptive Intelligence: {agent.name}", fields)
        return 0


def handle_adaptive_trend(args: argparse.Namespace) -> int:
    """Show moving-window performance trend and degradation alerts."""
    with get_cli_db() as db:
        agent = db.query(Agent).filter((Agent.id == args.agent_id) | (Agent.id.startswith(args.agent_id))).first()
        if not agent:
            print_error(f"Agent with ID '{args.agent_id}' not found.")
            return 1

        try:
            trend = AdaptiveService.get_agent_trend(db=db, agent_id=agent.id)
            fields: List[Tuple[str, str]] = [
                ("Agent ID", trend.agent_id),
                ("Agent Name", trend.agent_name),
                ("Overall Performance Score", f"{trend.overall_performance_score:.4f}"),
                ("Historical Confidence", f"{trend.historical_confidence:.3f}"),
                ("Trend Velocity Score", f"{trend.trend_score:+.4f}"),
                ("Trend Trajectory Status", trend.trend_status),
                ("Recent Executions Window", str(trend.recent_executions_count)),
                ("Recent Success Rate", f"{trend.recent_success_rate * 100:.1f}%"),
                ("Recent Average Latency", f"{trend.recent_average_latency_ms:.1f} ms"),
                ("Historical Baseline Score", f"{trend.historical_baseline_score:.4f}"),
                ("Trend Explanation", trend.explanation),
            ]
            print_card(f"Performance Trend: {agent.name}", fields)
            return 0
        except Exception as exc:
            print_error(f"Failed to fetch trend: {exc}")
            return 1


def handle_adaptive_task_performance(args: argparse.Namespace) -> int:
    """Show agent performance breakdown across distinct task domains."""
    with get_cli_db() as db:
        agent = db.query(Agent).filter((Agent.id == args.agent_id) | (Agent.id.startswith(args.agent_id))).first()
        if not agent:
            print_error(f"Agent with ID '{args.agent_id}' not found.")
            return 1

        res = AdaptiveService.get_task_specific_performance(db=db, agent_id=agent.id)
        print_header("DOMAIN-SPECIFIC PERFORMANCE BREAKDOWN", f"Category efficacy for {agent.name}")

        headers = ["Category", "Performance Score", "Success Rate", "Executions", "Avg Latency", "Confidence"]
        rows = []
        for c in res.categories:
            rows.append(
                [
                    c.task_category,
                    f"{c.performance_score:.3f}",
                    f"{c.success_rate * 100:.0f}%",
                    str(c.total_executions),
                    f"{c.average_latency_ms:.1f}ms",
                    f"{c.confidence:.2f}",
                ]
            )
        print_table(headers, rows)
        return 0


def handle_adaptive_recommend(args: argparse.Namespace) -> int:
    """Recommend best agents for a task blending trust, risk, and historical efficacy."""
    with get_cli_db() as db:
        caps = [c.strip() for c in args.capabilities.split(",") if c.strip()] if args.capabilities else []
        req = AdaptiveRecommendationRequest(
            task_category=args.category or "GENERAL",
            required_capabilities=caps,
            limit=args.limit,
        )

        res = AdaptiveService.recommend_agents(db=db, request=req)
        print_header(
            "ADAPTIVE AGENT RECOMMENDATIONS",
            f"Optimized for category '{res.task_category}' (Capabilities: {', '.join(caps) or 'any'})",
        )

        headers = ["Rank", "Agent Name", "Tier", "Category Score", "Trust", "Risk", "Trend", "Success Rate", "Reason"]
        rows = []
        for idx, r in enumerate(res.recommendations, 1):
            rows.append(
                [
                    str(idx),
                    r.agent_name,
                    r.recommendation_tier,
                    f"{r.task_category_score:.3f}",
                    f"{r.current_trust:.3f}",
                    f"{r.current_risk:.3f}",
                    r.trend_status,
                    f"{r.success_rate * 100:.0f}%",
                    r.reason[:32] + "..." if len(r.reason) > 32 else r.reason,
                ]
            )
        print_table(headers, rows)
        return 0


def handle_adaptive_leaderboard(args: argparse.Namespace) -> int:
    """Show domain leaderboard of top-ranked agents by historical intelligence."""
    with get_cli_db() as db:
        res = AdaptiveService.get_leaderboard(db=db, task_category=args.category or "OVERALL", limit=args.limit)
        print_header("FLEET ADAPTIVE LEADERBOARD", f"Top agents ranked by performance in '{res.task_category}'")

        headers = [
            "Rank",
            "Agent Name",
            "Type",
            "Performance Score",
            "Success Rate",
            "Executions",
            "Avg Latency",
            "Trend",
        ]
        rows = []
        for e in res.entries:
            rows.append(
                [
                    f"#{e.rank}",
                    e.agent_name,
                    e.agent_type,
                    f"{e.performance_score:.4f}",
                    f"{e.success_rate * 100:.1f}%",
                    str(e.total_executions),
                    f"{e.average_latency_ms:.1f}ms",
                    e.trend_status,
                ]
            )
        print_table(headers, rows)
        return 0


def register_adaptive_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'adaptive' subcommand and options."""
    parser = subparsers.add_parser("adaptive", help="Historical intelligence, trends, and agent recommendations")
    adapt_subs = parser.add_subparsers(dest="adaptive_command", required=True)

    # performance
    perf_p = adapt_subs.add_parser("performance", help="Show agent historical performance profile")
    perf_p.add_argument("agent_id", help="Agent UUID or prefix")
    perf_p.add_argument("--category", default="OVERALL", help="Task category")
    perf_p.set_defaults(func=handle_adaptive_performance)

    # trend
    trend_p = adapt_subs.add_parser("trend", help="Show moving-window performance trend")
    trend_p.add_argument("agent_id", help="Agent UUID or prefix")
    trend_p.set_defaults(func=handle_adaptive_trend)

    # task-performance
    task_p = adapt_subs.add_parser("task-performance", help="Show domain-specific performance breakdown")
    task_p.add_argument("agent_id", help="Agent UUID or prefix")
    task_p.set_defaults(func=handle_adaptive_task_performance)

    # recommend
    rec_p = adapt_subs.add_parser("recommend", help="Recommend best agents using historical intelligence")
    rec_p.add_argument("--category", default="GENERAL", help="Task category")
    rec_p.add_argument("--capabilities", help="Comma-separated required capabilities")
    rec_p.add_argument("--limit", type=int, default=10, help="Maximum recommendations")
    rec_p.set_defaults(func=handle_adaptive_recommend)

    # leaderboard
    lead_p = adapt_subs.add_parser("leaderboard", help="Show domain agent leaderboard")
    lead_p.add_argument("--category", default="OVERALL", help="Task category (OVERALL, RESEARCH, etc.)")
    lead_p.add_argument("--limit", type=int, default=10, help="Maximum entries")
    lead_p.set_defaults(func=handle_adaptive_leaderboard)
