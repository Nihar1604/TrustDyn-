"""Main entry point and argument parsing dispatcher for the CLI."""

import argparse
import json
import sys
import traceback
from typing import List, Optional

from app.cli import __version__
from app.cli.commands.adaptive_commands import register_adaptive_commands
from app.cli.commands.agent_commands import register_agent_commands
from app.cli.commands.consensus_commands import register_consensus_commands
from app.cli.commands.decision_commands import register_decision_commands
from app.cli.commands.demo_commands import register_demo_commands
from app.cli.commands.execution_commands import register_execution_commands
from app.cli.commands.experiment_commands import register_experiment_commands
from app.cli.commands.ml_commands import register_ml_commands
from app.cli.commands.observability_commands import register_observability_commands
from app.cli.commands.provider_commands import register_provider_commands
from app.cli.commands.recovery_commands import register_recovery_commands
from app.cli.commands.risk_commands import register_risk_commands
from app.cli.commands.security_commands import register_security_commands
from app.cli.commands.system_commands import register_system_commands
from app.cli.commands.task_commands import register_task_commands
from app.cli.commands.telemetry_commands import register_telemetry_commands
from app.cli.commands.trust_commands import register_trust_commands
from app.cli.commands.workflow_commands import register_workflow_commands
from app.cli.display import print_error
from app.cli.interactive import register_interactive_commands, run_interactive_mode
from app.core.exceptions import (
    AgentNotFoundException,
    AppException,
    ResourceNotFoundException,
    ValidationException,
)
from app.orchestration.exceptions import (
    InvalidStateTransitionException,
    NoEligibleAgentException,
    WorkflowExecutionException,
    WorkflowNotFoundException,
    WorkflowStepNotFoundException,
)
from sqlalchemy.exc import OperationalError, SQLAlchemyError


def build_parser() -> argparse.ArgumentParser:
    """Construct the primary top-level CLI argument parser with all subcommands."""
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="Trust-Aware Dynamic Multi-Agent Orchestration Platform CLI (Version 1.0)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python -m app.cli system status\n"
            "  python -m app.cli agents list\n"
            "  python -m app.cli tasks create --description 'Analyze sales data'\n"
            "  python -m app.cli workflows dag <workflow_id>\n"
            "  python -m app.cli execute task <task_id>\n"
            "  python -m app.cli trust show <agent_id>\n"
            "  python -m app.cli consensus evaluate --agents A1,A2,A3 --verdicts APPROVE,APPROVE,REJECT\n"
            "  python -m app.cli interactive\n"
        ),
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="Display version number",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable full Python traceback on uncaught errors",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output",
    )

    subparsers = parser.add_subparsers(dest="command", help="Platform subsystem commands")

    # Register modular subcommands
    register_system_commands(subparsers)
    register_agent_commands(subparsers)
    register_task_commands(subparsers)
    register_workflow_commands(subparsers)
    register_execution_commands(subparsers)
    register_trust_commands(subparsers)
    register_risk_commands(subparsers)
    register_security_commands(subparsers)
    register_decision_commands(subparsers)
    register_consensus_commands(subparsers)
    register_observability_commands(subparsers)
    register_adaptive_commands(subparsers)
    register_recovery_commands(subparsers)
    register_telemetry_commands(subparsers)
    register_experiment_commands(subparsers)
    register_ml_commands(subparsers)
    register_provider_commands(subparsers)
    register_demo_commands(subparsers)
    register_interactive_commands(subparsers)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Main CLI entry point with safe exception handling and user-friendly diagnostics."""
    # Ensure Windows console handles UTF-8 box characters and icons cleanly
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if argv is None:
        argv = sys.argv[1:]

    # If invoked with no arguments, launch interactive mode if terminal is an interactive TTY
    if len(argv) == 0:
        if sys.stdin and hasattr(sys.stdin, "isatty") and sys.stdin.isatty():
            return run_interactive_mode()
        parser = build_parser()
        parser.print_help()
        return 0

    parser = build_parser()
    args = parser.parse_args(argv)

    if not hasattr(args, "func"):
        parser.print_help()
        return 0

    def _emit_error(error_type: str, message: str, details: Optional[dict] = None) -> int:
        if getattr(args, "json", False):
            payload = {"status": "error", "error_type": error_type, "message": message}
            if details:
                payload["details"] = details
            print(json.dumps(payload, indent=2))
        else:
            print_error(message, details=details)
            if getattr(args, "debug", False):
                traceback.print_exc()
        return 1

    try:
        return args.func(args) or 0
    except (
        AgentNotFoundException,
        WorkflowNotFoundException,
        WorkflowStepNotFoundException,
        ResourceNotFoundException,
    ) as exc:
        return _emit_error(type(exc).__name__, f"Requested entity was not found: {exc}", {"message": str(exc)})
    except NoEligibleAgentException as exc:
        return _emit_error(
            "NoEligibleAgentException",
            "Execution could not proceed: "
            "No eligible agent satisfied the required capability and security constraints.",
            {
                "reason": exc.message if hasattr(exc, "message") else str(exc),
                "details": getattr(exc, "details", {}),
            },
        )
    except (InvalidStateTransitionException, WorkflowExecutionException, ValidationException) as exc:
        return _emit_error(
            type(exc).__name__, f"Invalid workflow or validation operation: {exc}", {"message": str(exc)}
        )
    except AppException as exc:
        return _emit_error(
            type(exc).__name__,
            f"Application exception occurred: {exc.message if hasattr(exc, 'message') else str(exc)}",
            getattr(exc, "details", None),
        )
    except (OperationalError, SQLAlchemyError) as exc:
        return _emit_error(
            "DatabaseConnectionError",
            "Database connection failed or transaction error occurred.",
            {
                "hint": "Verify your database is running and configuration is correct.",
                "recovery": "Run 'python -m app.cli system setup' to inspect and bootstrap the database.",
                "technical_details": str(exc) if getattr(args, "debug", False) else "Database unreachable",
            },
        )
    except Exception as exc:
        return _emit_error(
            type(exc).__name__,
            f"Command failed: {exc}",
            {"hint": "Run with --debug flag to inspect full technical stack trace."},
        )


if __name__ == "__main__":
    sys.exit(main())
