"""Agent management commands exposing the Agent Registry service."""

import argparse
import json
from typing import Dict, List, Tuple

from app.cli.context import get_cli_db
from app.cli.display import print_card, print_error, print_header, print_success, print_table
from app.core.exceptions import AgentNotFoundException
from app.models.agent import Agent
from app.models.trust import AgentTrustProfile
from app.schemas.agent import AgentCreate
from app.services.agent_service import AgentService


def handle_agents_list(args: argparse.Namespace) -> int:
    """List registered agents with optional filters."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        agents = AgentService.list_agents(
            db=db,
            skip=0,
            limit=args.limit,
            status=args.status,
            agent_type=args.type,
        )

        if as_json:
            payload = []
            for a in agents:
                caps = a.capabilities if isinstance(a.capabilities, list) else [str(a.capabilities or "")]
                payload.append(
                    {
                        "id": a.id,
                        "name": a.name,
                        "agent_type": a.agent_type,
                        "status": a.status,
                        "availability": a.availability,
                        "security_status": a.security_status,
                        "trust_score": round(a.trust_score, 4),
                        "success_rate": round(a.success_rate, 4),
                        "successful_tasks": a.successful_tasks,
                        "total_tasks": a.total_tasks,
                        "capabilities": caps,
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("AGENT REGISTRY FLEET", "All registered autonomous agents")
        headers = ["ID", "Name", "Type", "Status", "Trust", "Success Rate", "Tasks", "Capabilities"]
        rows = []
        for a in agents:
            caps = ", ".join(a.capabilities) if isinstance(a.capabilities, list) else str(a.capabilities or "")
            if len(caps) > 28:
                caps = caps[:25] + "..."
            rows.append(
                [
                    a.id[:8] + "...",
                    a.name,
                    a.agent_type,
                    a.status,
                    f"{a.trust_score:.2f}",
                    f"{a.success_rate * 100:.0f}%",
                    f"{a.successful_tasks}/{a.total_tasks}",
                    caps,
                ]
            )

        print_table(headers, rows)
    return 0


def handle_agents_show(args: argparse.Namespace) -> int:
    """Show detailed metadata and profile for a specific agent."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        agent = db.query(Agent).filter((Agent.id == args.agent_id) | (Agent.id.startswith(args.agent_id))).first()
        if not agent:
            if as_json:
                print(
                    json.dumps({"status": "error", "message": f"Agent with ID '{args.agent_id}' not found."}, indent=2)
                )
            else:
                print_error(f"Agent with ID '{args.agent_id}' not found.")
            return 1

        trust_profile = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == agent.id).first()
        trust_score = trust_profile.current_score if trust_profile else agent.trust_score
        confidence = trust_profile.confidence if trust_profile else 0.0

        caps = agent.capabilities if isinstance(agent.capabilities, list) else [str(agent.capabilities)]

        if as_json:
            payload = {
                "id": agent.id,
                "name": agent.name,
                "agent_type": agent.agent_type,
                "provider": agent.provider,
                "model_name": agent.model_name,
                "model_version": agent.model_version,
                "status": agent.status,
                "availability": agent.availability,
                "security_status": agent.security_status,
                "trust_score": round(trust_score, 4),
                "confidence": round(confidence, 4),
                "success_rate": round(agent.success_rate, 4),
                "successful_tasks": agent.successful_tasks,
                "total_tasks": agent.total_tasks,
                "average_latency_ms": round(agent.average_latency, 2),
                "capabilities": caps,
                "description": agent.description,
                "last_heartbeat": str(agent.last_heartbeat) if agent.last_heartbeat else None,
            }
            print(json.dumps(payload, indent=2))
            return 0

        caps_str = ", ".join(caps)
        fields: List[Tuple[str, str]] = [
            ("Agent ID", agent.id),
            ("Name", agent.name),
            ("Agent Type", agent.agent_type),
            ("Provider / Model", f"{agent.provider} ({agent.model_name or 'default'})"),
            ("Status", agent.status),
            ("Availability", agent.availability),
            ("Security Status", agent.security_status),
            ("Current Trust Score", f"{trust_score:.3f} (Confidence: {confidence:.2f})"),
            ("Success Rate", f"{agent.success_rate * 100:.1f}% ({agent.successful_tasks}/{agent.total_tasks} tasks)"),
            ("Average Latency", f"{agent.average_latency:.1f} ms"),
            ("Capabilities", caps_str),
            ("Description", agent.description or "—"),
            ("Last Heartbeat", str(agent.last_heartbeat) if agent.last_heartbeat else "Never"),
        ]
        print_card(f"Agent Profile: {agent.name}", fields)
    return 0


def handle_agents_capabilities(args: argparse.Namespace) -> int:
    """List all unique agent capabilities and capability coverage in the registry."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        agents = db.query(Agent).all()
        cap_map: Dict[str, List[str]] = {}
        for a in agents:
            caps = a.capabilities if isinstance(a.capabilities, list) else []
            for c in caps:
                cap_name = c.strip()
                if cap_name:
                    if cap_name not in cap_map:
                        cap_map[cap_name] = []
                    cap_map[cap_name].append(a.name)

        if as_json:
            payload = [
                {"capability": cap, "provider_count": len(ags), "agents": ags} for cap, ags in sorted(cap_map.items())
            ]
            print(json.dumps(payload, indent=2))
            return 0

        print_header("AGENT CAPABILITY COVERAGE", "Fleet skills and distribution matrix")
        headers = ["Capability", "Active Providers", "Provider Agents"]
        rows = []
        for cap, ags in sorted(cap_map.items()):
            rows.append([cap, str(len(ags)), ", ".join(ags)])
        print_table(headers, rows)
    return 0


def handle_agents_register(args: argparse.Namespace) -> int:
    """Register a new autonomous AI agent in the platform registry."""
    capabilities = [c.strip() for c in args.capabilities.split(",") if c.strip()] if args.capabilities else ["general"]
    agent_in = AgentCreate(
        name=args.name,
        description=args.description or f"Autonomous {args.type} agent",
        agent_type=args.type,
        capabilities=capabilities,
        provider=args.provider,
        model_name=args.model,
        model_version=args.version or "1.0",
    )

    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        agent = AgentService.register_agent(db=db, agent_in=agent_in)
        if as_json:
            print(
                json.dumps(
                    {
                        "status": "success",
                        "message": f"Agent '{agent.name}' registered successfully.",
                        "agent_id": agent.id,
                    },
                    indent=2,
                )
            )
            return 0
        print_success(f"Agent '{agent.name}' registered successfully with ID: {agent.id}")
        handle_agents_show(argparse.Namespace(agent_id=agent.id, json=False))
    return 0


def handle_agents_activate(args: argparse.Namespace) -> int:
    """Activate an agent in the registry."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        try:
            agent = AgentService.activate_agent(db=db, agent_id=args.agent_id)
            if as_json:
                print(json.dumps({"status": "success", "agent_id": agent.id, "new_status": agent.status}, indent=2))
                return 0
            print_success(f"Agent '{agent.name}' ({agent.id}) status transitioned to ACTIVE.")
        except AgentNotFoundException:
            agent = db.query(Agent).filter(Agent.id.startswith(args.agent_id)).first()
            if agent:
                agent = AgentService.activate_agent(db=db, agent_id=agent.id)
                if as_json:
                    print(json.dumps({"status": "success", "agent_id": agent.id, "new_status": agent.status}, indent=2))
                    return 0
                print_success(f"Agent '{agent.name}' ({agent.id}) status transitioned to ACTIVE.")
            else:
                if as_json:
                    print(
                        json.dumps(
                            {"status": "error", "message": f"Agent with ID '{args.agent_id}' not found."}, indent=2
                        )
                    )
                else:
                    print_error(f"Agent with ID '{args.agent_id}' not found.")
                return 1
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Failed to activate agent: {exc}")
            return 1
    return 0


def handle_agents_deactivate(args: argparse.Namespace) -> int:
    """Deactivate an agent in the registry."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        try:
            agent = AgentService.deactivate_agent(db=db, agent_id=args.agent_id)
            if as_json:
                print(json.dumps({"status": "success", "agent_id": agent.id, "new_status": agent.status}, indent=2))
                return 0
            print_success(f"Agent '{agent.name}' ({agent.id}) status transitioned to INACTIVE.")
        except AgentNotFoundException:
            agent = db.query(Agent).filter(Agent.id.startswith(args.agent_id)).first()
            if agent:
                agent = AgentService.deactivate_agent(db=db, agent_id=agent.id)
                if as_json:
                    print(json.dumps({"status": "success", "agent_id": agent.id, "new_status": agent.status}, indent=2))
                    return 0
                print_success(f"Agent '{agent.name}' ({agent.id}) status transitioned to INACTIVE.")
            else:
                if as_json:
                    print(
                        json.dumps(
                            {"status": "error", "message": f"Agent with ID '{args.agent_id}' not found."}, indent=2
                        )
                    )
                else:
                    print_error(f"Agent with ID '{args.agent_id}' not found.")
                return 1
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Failed to deactivate agent: {exc}")
            return 1
    return 0


def handle_agents_health(args: argparse.Namespace) -> int:
    """Inspect agent health status."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        agent = db.query(Agent).filter((Agent.id == args.agent_id) | (Agent.id.startswith(args.agent_id))).first()
        if not agent:
            if as_json:
                print(
                    json.dumps({"status": "error", "message": f"Agent with ID '{args.agent_id}' not found."}, indent=2)
                )
            else:
                print_error(f"Agent with ID '{args.agent_id}' not found.")
            return 1
        health = AgentService.get_agent_health(db=db, agent_id=agent.id)
        if as_json:
            print(json.dumps(health, indent=2, default=str))
            return 0

        fields = [
            ("Agent ID", health["agent_id"]),
            ("Status", health["status"]),
            ("Availability", health["availability"]),
            ("Security Status", health["security_status"]),
            ("Healthy", "HEALTHY" if health["healthy"] else "UNHEALTHY"),
            ("Last Heartbeat", str(health["last_heartbeat"]) if health["last_heartbeat"] else "None"),
        ]
        print_card(f"Health Status: {agent.name}", fields)
    return 0


def register_agent_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'agents' subcommand and options."""
    parser = subparsers.add_parser("agents", help="Manage and inspect registered AI agents")
    agent_subs = parser.add_subparsers(dest="agent_command", required=True)

    # list
    list_p = agent_subs.add_parser("list", help="List registered agents")
    list_p.add_argument("--status", help="Filter by status (ACTIVE, INACTIVE, SUSPENDED, FAILED)")
    list_p.add_argument("--type", help="Filter by agent type (e.g. research, code_analysis)")
    list_p.add_argument("--limit", type=int, default=50, help="Maximum number of agents to display")
    list_p.add_argument("--json", action="store_true", help="Output agent list in JSON format")
    list_p.set_defaults(func=handle_agents_list)

    # show
    show_p = agent_subs.add_parser("show", help="Show detailed agent profile")
    show_p.add_argument("agent_id", help="Agent UUID or prefix")
    show_p.add_argument("--json", action="store_true", help="Output agent profile in JSON format")
    show_p.set_defaults(func=handle_agents_show)

    # capabilities
    cap_p = agent_subs.add_parser("capabilities", help="List all registered agent capabilities and fleet coverage")
    cap_p.add_argument("--json", action="store_true", help="Output capabilities in JSON format")
    cap_p.set_defaults(func=handle_agents_capabilities)

    # register
    reg_p = agent_subs.add_parser("register", help="Register a new agent in the registry")
    reg_p.add_argument("--name", required=True, help="Agent name")
    reg_p.add_argument("--type", required=True, help="Agent type (e.g., research, analysis, security)")
    reg_p.add_argument("--capabilities", required=True, help="Comma-separated capabilities (e.g., search,summarize)")
    reg_p.add_argument("--provider", default="mock", help="Model provider (e.g. openai, anthropic, mock)")
    reg_p.add_argument("--model", default="mock-model", help="Underlying LLM model name")
    reg_p.add_argument("--version", default="1.0", help="Model version")
    reg_p.add_argument("--description", help="Agent description")
    reg_p.add_argument("--json", action="store_true", help="Output registration in JSON format")
    reg_p.set_defaults(func=handle_agents_register)

    # activate
    act_p = agent_subs.add_parser("activate", help="Activate an agent")
    act_p.add_argument("agent_id", help="Agent UUID or prefix")
    act_p.add_argument("--json", action="store_true", help="Output activation result in JSON format")
    act_p.set_defaults(func=handle_agents_activate)

    # deactivate
    deact_p = agent_subs.add_parser("deactivate", help="Deactivate an agent")
    deact_p.add_argument("agent_id", help="Agent UUID or prefix")
    deact_p.add_argument("--json", action="store_true", help="Output deactivation result in JSON format")
    deact_p.set_defaults(func=handle_agents_deactivate)

    # health
    health_p = agent_subs.add_parser("health", help="Check agent health")
    health_p.add_argument("agent_id", help="Agent UUID or prefix")
    health_p.add_argument("--json", action="store_true", help="Output health result in JSON format")
    health_p.set_defaults(func=handle_agents_health)
