"""LLM Provider inspection, health diagnostics, and connectivity commands."""

import argparse
import asyncio
import json

from app.agents.providers.registry import ProviderRegistry
from app.agents.real_agent_adapter import RealAgentAdapter
from app.cli.display import (
    Colors,
    colorize,
    print_card,
    print_error,
    print_header,
    print_table,
)
from app.core.config import get_settings


def handle_providers_list(args: argparse.Namespace) -> int:
    """List all supported LLM providers and their active configuration state."""
    providers = ProviderRegistry.list_providers()
    as_json = getattr(args, "json", False)

    if as_json:
        print(json.dumps(providers, indent=2))
        return 0

    print_header("SUPPORTED LLM PROVIDERS", "Provider-independent AI integration abstraction")
    headers = ["Provider", "Backing Model", "API Base", "Configured", "API Key Status"]
    rows = []
    for p in providers:
        status_str = colorize("YES", Colors.BRIGHT_GREEN) if p["configured"] else colorize("NO", Colors.BRIGHT_RED)
        rows.append(
            [
                p["provider_name"],
                p["model_name"] or "—",
                p["api_base"],
                status_str,
                p["masked_key"],
            ]
        )
    print_table(headers, rows)
    return 0


def handle_providers_status(args: argparse.Namespace) -> int:
    """Display active provider configuration, timeout, and diagnostic health check."""
    settings = get_settings()
    target_provider = args.provider or settings.llm_provider or "mock"
    as_json = getattr(args, "json", False)

    try:
        prov = ProviderRegistry.get_provider(target_provider, fallback_to_mock=False)
        health = asyncio.run(prov.health_check())
        configured = prov.is_configured()
        info = prov.get_info()
    except Exception as exc:
        health = {"status": "error", "error": str(exc)}
        configured = False
        info = {
            "provider_name": target_provider,
            "model_name": settings.llm_model,
            "api_base": settings.llm_api_base or "[DEFAULT]",
            "masked_key": "[NOT CONFIGURED]",
            "timeout_seconds": settings.llm_timeout_seconds,
            "max_retries": settings.llm_max_retries,
        }

    payload = {
        "active_provider": target_provider,
        "configured": configured,
        "real_agents_enabled": settings.real_agent_enabled,
        "model": info.get("model_name"),
        "api_base": info.get("api_base"),
        "masked_key": info.get("masked_key"),
        "timeout_seconds": info.get("timeout_seconds"),
        "health": health,
    }

    if as_json:
        print(json.dumps(payload, indent=2))
        return 0

    print_header("PROVIDER STATUS & HEALTH CHECK", f"Active Provider: {target_provider}")
    status_label = (
        colorize("ONLINE", Colors.BRIGHT_GREEN)
        if configured
        else colorize("OFFLINE / UNCONFIGURED", Colors.BRIGHT_YELLOW)
    )
    items = [
        ("Provider Identifier", target_provider),
        ("Configured", status_label),
        ("Real Agents Mode", "ENABLED" if settings.real_agent_enabled else "OFFLINE FALLBACK ONLY"),
        ("Target Model", str(info.get("model_name"))),
        ("API Base URL", str(info.get("api_base"))),
        ("API Key", str(info.get("masked_key"))),
        ("Timeout (sec)", f"{info.get('timeout_seconds')}s"),
        ("Health Diagnostic", json.dumps(health)),
    ]
    print_card("Provider Diagnostic Summary", items)
    return 0


def handle_providers_test(args: argparse.Namespace) -> int:
    """Execute test prompt through provider/real agent adapter with normalized telemetry."""
    settings = get_settings()
    provider_name = args.provider or settings.llm_provider or "mock"
    model_name = args.model or settings.llm_model or "mock-model"
    prompt = args.prompt or "Write a python function to reverse a string."
    as_json = getattr(args, "json", False)

    try:
        adapter = RealAgentAdapter(
            agent_id="cli-test-agent",
            name=f"Test-{provider_name}",
            agent_type="coding" if "code" in prompt.lower() or "python" in prompt.lower() else "research",
            provider=provider_name,
            model_name=model_name,
        )
        task = {"id": "test-prompt-1", "specification": prompt}
        response = asyncio.run(adapter.execute(task=task))

        if as_json:
            print(json.dumps(response, indent=2))
            return 0 if response.get("status") == "success" else 1

        print_header("REAL AGENT / PROVIDER TEST", f"Provider: {provider_name} | Model: {model_name}")
        status_color = Colors.BRIGHT_GREEN if response.get("status") == "success" else Colors.BRIGHT_RED
        print(f"Status       : {colorize(response.get('status', 'unknown'), status_color)}")
        print(f"Agent        : {response.get('agent')} ({response.get('agent_type')})")
        print(f"Provider     : {response.get('provider')} ({response.get('model_name')})")
        print(f"Execution Latency : {response.get('execution_time_ms')} ms")
        if response.get("token_usage"):
            tu = response["token_usage"]
            prompt_tok = tu.get("prompt_tokens", 0)
            comp_tok = tu.get("completion_tokens", 0)
            print(f"Token Usage  : {tu.get('total_tokens')} total ({prompt_tok} prompt, {comp_tok} completion)")

        if response.get("error"):
            print_error(f"Execution Error: {response['error']}")

        print("\n" + "─" * 60)
        print("NORMALIZED AGENT OUTPUT")
        print("─" * 60)
        res_output = response.get("result")
        if isinstance(res_output, dict) and "code" in res_output:
            print(colorize(res_output["code"], Colors.BRIGHT_GREEN))
        elif isinstance(res_output, dict):
            print(colorize(json.dumps(res_output, indent=2), Colors.BRIGHT_CYAN))
        else:
            print(f"  {res_output}")
        print("─" * 60 + "\n")

        return 0 if response.get("status") == "success" else 1

    except Exception as exc:
        if as_json:
            print(json.dumps({"status": "error", "error": str(exc)}, indent=2))
        else:
            print_error(f"Provider test execution failed: {exc}")
        return 1


def _attach_provider_subcommands(parser: argparse.ArgumentParser) -> None:
    """Attach subcommands to 'providers' and 'provider'."""
    sub = parser.add_subparsers(dest="provider_command", required=True)

    # list
    list_p = sub.add_parser("list", help="List supported LLM providers and configuration status")
    list_p.add_argument("--json", action="store_true", help="Output in JSON format")
    list_p.set_defaults(func=handle_providers_list)

    # status
    status_p = sub.add_parser("status", help="Inspect provider credentials and health diagnostics")
    status_p.add_argument("--provider", help="Provider name to check (mock, openai, anthropic, groq, ollama)")
    status_p.add_argument("--json", action="store_true", help="Output in JSON format")
    status_p.set_defaults(func=handle_providers_status)

    # test
    test_p = sub.add_parser("test", help="Execute test prompt through provider adapter")
    test_p.add_argument("--provider", help="Provider name (mock, openai, anthropic, groq, ollama)")
    test_p.add_argument("--model", help="Target model identifier")
    test_p.add_argument("--prompt", help="Prompt text to synthesize")
    test_p.add_argument("--json", action="store_true", help="Output in JSON format")
    test_p.set_defaults(func=handle_providers_test)


def register_provider_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'providers' and 'provider' CLI namespaces."""
    providers_p = subparsers.add_parser("providers", help="LLM Provider management and connectivity diagnostics")
    _attach_provider_subcommands(providers_p)

    provider_p = subparsers.add_parser("provider", help="LLM Provider management and connectivity diagnostics")
    _attach_provider_subcommands(provider_p)
