"""Terminal display and rich formatting utilities for the CLI."""

from typing import Any, Dict, List, Optional, Tuple


class Colors:
    """ANSI color codes for terminal formatting."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDERLINE = "\033[4m"

    # Foreground
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    # Bright foreground
    BRIGHT_BLACK = "\033[90m"
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"


def colorize(text: str, color: str) -> str:
    """Wrap text in ANSI color escape sequence."""
    return f"{color}{text}{Colors.RESET}"


def print_banner() -> None:
    """Print the primary platform banner."""
    banner = (
        f"{Colors.BOLD}{Colors.BRIGHT_CYAN}"
        "╔════════════════════════════════════════════════════════════════════════════════════╗\n"
        "║            TRUST-AWARE DYNAMIC MULTI-AGENT ORCHESTRATION PLATFORM                  ║\n"
        "║     Secure, Resilient, Adaptive & Byzantine Fault-Tolerant AI Agent Systems       ║\n"
        "╚════════════════════════════════════════════════════════════════════════════════════╝"
        f"{Colors.RESET}"
    )
    print(banner)


def print_header(title: str, subtitle: Optional[str] = None) -> None:
    """Print a section header with clean border."""
    width = max(len(title) + 6, 60)
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_BLUE}{'─' * width}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BRIGHT_WHITE}  {title}{Colors.RESET}")
    if subtitle:
        print(f"{Colors.DIM}  {subtitle}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BRIGHT_BLUE}{'─' * width}{Colors.RESET}")


def print_success(message: str) -> None:
    """Print a success message with green checkmark."""
    print(f"{Colors.BRIGHT_GREEN}✓{Colors.RESET} {message}")


def print_warning(message: str) -> None:
    """Print a warning message with yellow warning mark."""
    print(f"{Colors.BRIGHT_YELLOW}⚠{Colors.RESET} {message}")


def print_error(message: str, details: Optional[Dict[str, Any]] = None) -> None:
    """Print an error message with red cross and optional details."""
    print(f"\n{Colors.BRIGHT_RED}✗ Error:{Colors.RESET} {message}")
    if details:
        print(f"{Colors.DIM}Details:{Colors.RESET}")
        for k, v in details.items():
            print(f"  {Colors.DIM}• {k}:{Colors.RESET} {v}")


def print_info(message: str) -> None:
    """Print an informational message."""
    print(f"{Colors.BRIGHT_CYAN}ℹ{Colors.RESET} {message}")


def print_table(headers: List[str], rows: List[List[Any]]) -> None:
    """Print a formatted ASCII table with dynamic column width calculation."""
    if not headers and not rows:
        print(f"{Colors.DIM}(No data to display){Colors.RESET}")
        return

    # Convert all cells to strings
    str_rows = [[str(cell) if cell is not None else "—" for cell in row] for row in rows]

    # Calculate max column widths
    col_widths = [len(h) for h in headers]
    for row in str_rows:
        for idx, cell in enumerate(row):
            if idx < len(col_widths):
                col_widths[idx] = max(col_widths[idx], len(cell))
            else:
                col_widths.append(len(cell))

    # Pad headers if fewer than row elements
    while len(headers) < len(col_widths):
        headers.append("")

    # Construct borders
    top_border = "┌─" + "─┬─".join("─" * w for w in col_widths) + "─┐"
    header_sep = "├─" + "─┼─".join("─" * w for w in col_widths) + "─┤"
    bottom_border = "└─" + "─┴─".join("─" * w for w in col_widths) + "─┘"

    # Format header line
    header_line = (
        "│ "
        + " │ ".join(
            f"{Colors.BOLD}{Colors.BRIGHT_WHITE}{h.ljust(col_widths[i])}{Colors.RESET}" for i, h in enumerate(headers)
        )
        + " │"
    )

    print(f"{Colors.DIM}{top_border}{Colors.RESET}")
    print(header_line)
    print(f"{Colors.DIM}{header_sep}{Colors.RESET}")

    if not str_rows:
        empty_msg = "(No records found)"
        total_width = sum(col_widths) + (3 * len(col_widths)) - 1
        print(f"│ {Colors.DIM}{empty_msg.center(total_width)}{Colors.RESET} │")
    else:
        for row in str_rows:
            padded_cells = []
            for i, cell in enumerate(row):
                w = col_widths[i]
                # Colorize common status terms
                colored_cell = cell
                if cell in ["ACTIVE", "SUCCESS", "COMPLETED", "APPROVE", "HEALTHY", "PASSED"]:
                    colored_cell = colorize(cell, Colors.BRIGHT_GREEN)
                elif cell in ["FAILED", "REJECT", "BLOCKED", "COMPROMISED", "CRITICAL", "UNHEALTHY"]:
                    colored_cell = colorize(cell, Colors.BRIGHT_RED)
                elif cell in ["PENDING", "READY", "PAUSED", "APPROVE_WITH_WARNING", "SUSPENDED", "HIGH"]:
                    colored_cell = colorize(cell, Colors.BRIGHT_YELLOW)
                elif cell in ["RUNNING", "IN_PROGRESS", "NORMAL", "MEDIUM"]:
                    colored_cell = colorize(cell, Colors.BRIGHT_CYAN)

                # Maintain spacing width despite ANSI codes
                pad_needed = w - len(cell)
                padded_cells.append(colored_cell + (" " * max(0, pad_needed)))

            print("│ " + " │ ".join(padded_cells) + " │")

    print(f"{Colors.DIM}{bottom_border}{Colors.RESET}")


def print_card(title: str, fields: List[Tuple[str, Any]]) -> None:
    """Print an item card with key-value pairs."""
    width = max(len(title) + 8, 64)
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_CYAN}╭─ {title} {'─' * (width - len(title) - 5)}╮{Colors.RESET}")
    for key, value in fields:
        val_str = str(value) if value is not None else "—"
        if val_str in ["ACTIVE", "SUCCESS", "COMPLETED", "APPROVE", "HEALTHY", "PASSED"]:
            val_str = colorize(val_str, Colors.BRIGHT_GREEN)
        elif val_str in ["FAILED", "REJECT", "BLOCKED", "COMPROMISED", "CRITICAL"]:
            val_str = colorize(val_str, Colors.BRIGHT_RED)
        elif val_str in ["PENDING", "READY", "APPROVE_WITH_WARNING", "HIGH"]:
            val_str = colorize(val_str, Colors.BRIGHT_YELLOW)
        elif val_str in ["RUNNING", "NORMAL", "MEDIUM"]:
            val_str = colorize(val_str, Colors.BRIGHT_CYAN)

        print(f"│ {Colors.BOLD}{key:<26}{Colors.RESET}: {val_str}")
    print(f"{Colors.BOLD}{Colors.BRIGHT_CYAN}╰{'─' * (width - 1)}╯{Colors.RESET}")


def print_dag(workflow_id: str, status: str, total_batches: int, current_batch: int, steps: List[Any]) -> None:
    """Render a clean textual ASCII DAG representation of workflow execution batches."""
    status_colored = status
    if status == "COMPLETED":
        status_colored = colorize(status, Colors.BRIGHT_GREEN)
    elif status == "FAILED":
        status_colored = colorize(status, Colors.BRIGHT_RED)
    elif status == "RUNNING":
        status_colored = colorize(status, Colors.BRIGHT_CYAN)

    print(f"\n{Colors.BOLD}{Colors.BRIGHT_WHITE}Workflow DAG Architecture{Colors.RESET}")
    print(f"ID: {Colors.CYAN}{workflow_id}{Colors.RESET} | Status: {status_colored}")
    print(f"Total Topological Batches: {total_batches} | Current Active Batch: {current_batch}\n")

    # Group steps by batch number
    batches: Dict[int, List[Any]] = {}
    for s in steps:
        b_num = getattr(s, "batch_number", 1)
        batches.setdefault(b_num, []).append(s)

    sorted_batch_numbers = sorted(batches.keys())
    for idx, b_num in enumerate(sorted_batch_numbers):
        batch_steps = batches[b_num]
        batch_label = f"Batch {b_num}" + (" (Root Steps)" if b_num == 1 else "")
        print(f"{Colors.BOLD}{Colors.BRIGHT_BLUE}┌─ {batch_label}{Colors.RESET}")

        for step in batch_steps:
            st_alias = getattr(step, "subtask_alias", None) or getattr(step, "id", "Step")[:8]
            st_status = getattr(step, "status", "UNKNOWN")
            st_agent = getattr(step, "selected_agent_id", None) or "Unassigned"

            # Status Icon
            if st_status == "COMPLETED":
                icon = colorize("✓ COMPLETED", Colors.BRIGHT_GREEN)
            elif st_status == "RUNNING":
                icon = colorize("⚙ RUNNING  ", Colors.BRIGHT_CYAN)
            elif st_status == "READY":
                icon = colorize("▶ READY    ", Colors.BRIGHT_YELLOW)
            elif st_status == "BLOCKED":
                icon = colorize("⛔ BLOCKED  ", Colors.BRIGHT_RED)
            elif st_status == "FAILED":
                icon = colorize("✗ FAILED   ", Colors.BRIGHT_RED)
            else:
                icon = colorize("⏳ PENDING  ", Colors.DIM)

            # Subtask title / description
            subtask_obj = getattr(step, "subtask", None)
            title = getattr(subtask_obj, "title", None) or getattr(step, "title", st_alias)

            deps = getattr(subtask_obj, "dependencies", []) if subtask_obj else []
            dep_str = f" (depends on: {', '.join(deps)})" if deps else ""

            agent_info = f" [Agent: {st_agent[:12]}]" if st_agent != "Unassigned" else ""
            print(f"│  [{icon}] Step {st_alias}: {title}{agent_info}{Colors.DIM}{dep_str}{Colors.RESET}")

        print("│")
        if idx < len(sorted_batch_numbers) - 1:
            print(f"↓ {Colors.DIM}(topological dependencies resolved){Colors.RESET}\n")
        else:
            print(f"└─ {Colors.DIM}(Terminal Batch Execution Sink){Colors.RESET}\n")


def print_pipeline_stage(step_num: int, total_steps: int, stage_name: str, status: str, details: str = "") -> None:
    """Display real-time visual progress through the 12-stage orchestration pipeline."""
    status_icon = "✓"
    color = Colors.BRIGHT_GREEN
    if status.upper() in ["FAILED", "REJECTED", "BLOCKED"]:
        status_icon = "✗"
        color = Colors.BRIGHT_RED
    elif status.upper() in ["WARNING", "REPLACED", "DEFERRED"]:
        status_icon = "⚠"
        color = Colors.BRIGHT_YELLOW
    elif status.upper() in ["SKIPPED"]:
        status_icon = "↷"
        color = Colors.DIM

    stage_line = (
        f"  {Colors.DIM}[{step_num:02d}/{total_steps:02d}]{Colors.RESET} "
        f"{color}{status_icon} {stage_name:<34}{Colors.RESET}"
    )
    if details:
        stage_line += f" {Colors.DIM}→ {details}{Colors.RESET}"
    print(stage_line)


def print_execution_summary(data: Dict[str, Any]) -> None:
    """Print a comprehensive Closed-Loop Execution Summary."""
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_CYAN}EXECUTION SUMMARY{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BRIGHT_CYAN}{'═' * 52}{Colors.RESET}")

    task_desc = data.get("task", "—")
    trace_id = data.get("trace_id", "—")
    print(f"Task:      {Colors.BOLD}{task_desc}{Colors.RESET}")
    print(f"Trace ID:  {Colors.CYAN}{trace_id}{Colors.RESET}\n")

    candidates = data.get("candidates", [])
    if candidates:
        print(f"{Colors.BOLD}Candidate Agents:{Colors.RESET}")
        for c in candidates:
            eligible = c.get("eligible", True)
            name = c.get("name", "Unknown")
            reason = c.get("reason", "")
            if eligible:
                print(f"  {Colors.BRIGHT_GREEN}✓{Colors.RESET} {name} (Utility: {c.get('utility', 0.0):.3f})")
            else:
                print(f"  {Colors.BRIGHT_RED}✗{Colors.RESET} {name} — {reason}")
        print()

    selected_agent = data.get("selected_agent", "—")
    print(f"Selected Agent:       {Colors.BOLD}{selected_agent}{Colors.RESET}")

    decision = data.get("decision", "—")
    dec_color = Colors.BRIGHT_GREEN if decision == "APPROVE" else Colors.BRIGHT_YELLOW
    print(f"Unified Decision:     {colorize(decision, dec_color)}")

    security = data.get("security", "—")
    sec_color = Colors.BRIGHT_GREEN if security == "PASSED" else Colors.BRIGHT_RED
    print(f"Security Clearance:   {colorize(security, sec_color)}")

    execution = data.get("execution", "—")
    exec_color = Colors.BRIGHT_GREEN if execution == "SUCCESS" else Colors.BRIGHT_RED
    print(f"Execution Outcome:    {colorize(execution, exec_color)}")

    latency_ms = data.get("latency_ms", 0.0)
    print(f"Execution Latency:    {latency_ms:.1f} ms")

    trust_before = data.get("trust_before", 0.0)
    trust_after = data.get("trust_after", 0.0)
    delta_t = trust_after - trust_before
    delta_str = f"+{delta_t:.3f}" if delta_t >= 0 else f"{delta_t:.3f}"
    delta_colored = colorize(delta_str, Colors.BRIGHT_GREEN if delta_t >= 0 else Colors.BRIGHT_RED)
    print(f"Trust Progression:    {trust_before:.3f} → {trust_after:.3f} (ΔT: {delta_colored})")

    recovery = data.get("recovery", "Not required")
    print(f"Recovery / Healing:   {recovery}")

    feedback = data.get("feedback", "Recorded")
    print(f"Closed-Loop Feedback: {feedback}")

    adaptive = data.get("adaptive", "Updated")
    print(f"Historical Profile:   {adaptive}")

    if data.get("consensus"):
        c = data["consensus"]
        print(f"\n{Colors.BOLD}Multi-Agent Consensus:{Colors.RESET}")
        print(f"  Protocol:           {c.get('protocol')}")
        print(f"  Consensus Score:    {c.get('score', 0.0):.3f} (Threshold: {c.get('threshold', 0.0):.3f})")
        print(f"  Winning Verdict:    {c.get('verdict')}")
        if c.get("dissenters"):
            print(f"  Byzantine Dissent:  {Colors.BRIGHT_RED}{', '.join(c['dissenters'])}{Colors.RESET}")

    print(f"{Colors.BOLD}{Colors.BRIGHT_CYAN}{'═' * 52}{Colors.RESET}\n")
