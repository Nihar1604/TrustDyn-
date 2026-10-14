"""Experimental evaluation, benchmarking, and empirical hypothesis testing commands."""

import argparse
import asyncio
import json

from app.cli.context import get_cli_db
from app.cli.display import (
    Colors,
    colorize,
    print_card,
    print_error,
    print_header,
    print_success,
    print_table,
)
from app.models.experiment import Experiment
from app.orchestration.evaluation_scenarios import EvaluationScenarioRunner
from app.orchestration.overhead_analyzer import OverheadAnalyzer
from app.schemas.experiment import ExperimentCreateRequest, ExperimentScenarioConfig
from app.services.evaluation_report_service import EvaluationReportService
from app.services.experiment_service import ExperimentService


def handle_experiment_list(args: argparse.Namespace) -> int:
    """List benchmark experiments and execution statuses."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        experiments = ExperimentService.list_experiments(db=db, limit=args.limit)

        if as_json:
            payload = []
            for e in experiments:
                payload.append(
                    {
                        "id": e.id,
                        "name": e.name,
                        "status": e.status,
                        "number_of_runs": e.number_of_runs,
                        "strategies": e.strategies,
                        "created_at": str(e.created_at) if e.created_at else None,
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("EMPIRICAL BENCHMARK EXPERIMENTS", "Strategy comparison trials and research benchmarks")
        headers = ["Experiment ID", "Name", "Status", "Runs / Strat", "Strategies", "Created"]
        rows = []
        for e in experiments:
            strat_str = ", ".join(e.strategies) if e.strategies else "—"
            if len(strat_str) > 28:
                strat_str = strat_str[:25] + "..."
            rows.append(
                [
                    e.id[:8] + "...",
                    e.name[:28],
                    e.status,
                    str(e.number_of_runs),
                    strat_str,
                    str(e.created_at)[:19] if e.created_at else "—",
                ]
            )
        print_table(headers, rows)
    return 0


def handle_experiment_create(args: argparse.Namespace) -> int:
    """Create a new benchmark experiment specification."""
    strategies = (
        [s.strip() for s in args.strategies.split(",") if s.strip()]
        if args.strategies
        else [
            "RANDOM",
            "ROUND_ROBIN",
            "CAPABILITY_ONLY",
            "TRUST_AWARE",
            "PROPOSED",
            "ML_ASSISTED",
        ]
    )

    req = ExperimentCreateRequest(
        name=args.name,
        description=args.description or f"Empirical benchmark evaluating {len(strategies)} strategies",
        scenario_config=ExperimentScenarioConfig(
            task_type=args.task_type or "GENERAL",
            task_complexity=args.complexity or "MEDIUM",
            failure_probability=args.failure_prob or 0.10,
        ),
        strategies=strategies,
        number_of_runs=args.runs or 10,
        random_seed=args.seed or 42,
    )

    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        exp = ExperimentService.create_experiment(db=db, request=req)
        if as_json:
            print(
                json.dumps(
                    {
                        "status": "success",
                        "experiment_id": exp.id,
                        "name": exp.name,
                        "strategies": exp.strategies,
                        "number_of_runs": exp.number_of_runs,
                    },
                    indent=2,
                )
            )
            return 0

        print_success(f"Experiment '{exp.name}' created with ID: {exp.id}")
        fields = [
            ("Experiment ID", exp.id),
            ("Name", exp.name),
            ("Strategies", ", ".join(exp.strategies or [])),
            ("Trials Per Strategy", str(exp.number_of_runs)),
            ("Random Seed", str(exp.random_seed)),
            ("Status", exp.status),
        ]
        print_card("Created Experiment Specification", fields)
    return 0


def handle_experiment_run(args: argparse.Namespace) -> int:
    """Execute all trials across evaluated strategies for a benchmark experiment."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        exp = (
            db.query(Experiment)
            .filter((Experiment.id == args.experiment_id) | (Experiment.id.startswith(args.experiment_id)))
            .first()
        )
        if not exp:
            if as_json:
                print(
                    json.dumps(
                        {"status": "error", "message": f"Experiment with ID '{args.experiment_id}' not found."},
                        indent=2,
                    )
                )
            else:
                print_error(f"Experiment with ID '{args.experiment_id}' not found.")
            return 1

        if not as_json:
            print_header(
                "EXECUTING BENCHMARK SUITE", f"Running '{exp.name}' across {len(exp.strategies)} strategies..."
            )
        try:
            completed_exp = ExperimentService.run_experiment(db=db, experiment_id=exp.id)
            if not as_json:
                print_success(
                    f"Experiment '{completed_exp.name}' execution completed successfully! "
                    f"Status: {completed_exp.status}"
                )
            return handle_experiment_results(argparse.Namespace(experiment_id=completed_exp.id, json=as_json))
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Benchmark execution failed: {exc}")
            return 1


def handle_experiment_results(args: argparse.Namespace) -> int:
    """Display strategy comparison table with 95% Wilson CIs, resilience, and latency percentiles."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        exp = (
            db.query(Experiment)
            .filter((Experiment.id == args.experiment_id) | (Experiment.id.startswith(args.experiment_id)))
            .first()
        )
        if not exp:
            if as_json:
                print(
                    json.dumps(
                        {"status": "error", "message": f"Experiment with ID '{args.experiment_id}' not found."},
                        indent=2,
                    )
                )
            else:
                print_error(f"Experiment with ID '{args.experiment_id}' not found.")
            return 1

        results = ExperimentService.get_experiment_results(db=db, experiment_id=exp.id)

        if as_json:
            payload = []
            for r in results:
                payload.append(
                    {
                        "strategy_name": r.strategy_name,
                        "success_rate": round(r.success_rate, 4),
                        "wilson_ci_lower": round(r.wilson_ci_lower, 4),
                        "wilson_ci_upper": round(r.wilson_ci_upper, 4),
                        "security_violation_rate": round(r.security_violation_rate, 4),
                        "recovery_success_rate": round(r.recovery_success_rate, 4),
                        "average_latency_ms": round(r.average_latency_ms, 2),
                        "resilience_score": round(r.resilience_score, 4),
                        "security_score": round(r.security_score, 4),
                    }
                )
            print(json.dumps(payload, indent=2))
            return 0

        print_header("EMPIRICAL STRATEGY BENCHMARK RESULTS", f"Trial metrics for '{exp.name}'")
        headers = [
            "Strategy",
            "Success Rate",
            "95% Wilson CI",
            "Sec Violations",
            "Recovery Rate",
            "Avg Latency",
            "Resilience",
            "Security",
        ]
        rows = []
        for r in results:
            ci_str = f"[{r.wilson_ci_lower:.2f}, {r.wilson_ci_upper:.2f}]"
            rows.append(
                [
                    r.strategy_name,
                    f"{r.success_rate * 100:.1f}%",
                    ci_str,
                    f"{r.security_violation_rate * 100:.1f}%",
                    f"{r.recovery_success_rate * 100:.1f}%",
                    f"{r.average_latency_ms:.1f}ms",
                    f"{r.resilience_score:.3f}",
                    f"{r.security_score:.3f}",
                ]
            )
        print_table(headers, rows)
    return 0


def handle_experiment_compare(args: argparse.Namespace) -> int:
    """Compare strategies and evaluate empirical research hypotheses (H1-H8).

    Supports on-the-fly execution if --tasks or --trials is supplied, or inspection of an existing experiment.
    """
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        exp_id = getattr(args, "experiment_id", None)
        tasks_count = getattr(args, "tasks", None)
        trials_count = getattr(args, "trials", None)
        seed = getattr(args, "seed", 42)

        # If tasks or trials or no existing experiment specified, run a fresh comparison benchmark
        if tasks_count is not None or trials_count is not None or not exp_id:
            num_runs = trials_count or tasks_count or 5
            strategies = [
                "RANDOM",
                "ROUND_ROBIN",
                "CAPABILITY_ONLY",
                "TRUST_AWARE",
                "PROPOSED",
                "ML_ASSISTED",
            ]
            if getattr(args, "strategy", None):
                strategies = [s.strip() for s in args.strategy.split(",") if s.strip()]

            req = ExperimentCreateRequest(
                name=f"Comparative Benchmark (N={num_runs}, Seed={seed})",
                description="Controlled comparative research validation benchmark across all strategies",
                scenario_config=ExperimentScenarioConfig(
                    task_category=getattr(args, "scenario", "RESEARCH"),
                    task_complexity="MEDIUM",
                    failure_probability=0.10,
                ),
                strategies=strategies,
                number_of_runs=num_runs,
                random_seed=seed,
            )
            created_exp = ExperimentService.create_experiment(db=db, request=req)
            ExperimentService.run_experiment(db=db, experiment_id=created_exp.id)
            exp_id = created_exp.id

        try:
            comp = ExperimentService.compare_strategies(db=db, experiment_id=exp_id)
            if as_json:
                payload = {
                    "experiment_id": exp_id,
                    "winner_by_metric": comp.winner_by_metric,
                    "summary": comp.summary,
                    "metrics_comparison": comp.metrics_comparison,
                    "hypotheses_evaluation": comp.hypotheses_evaluation,
                }
                print(json.dumps(payload, indent=2))
                return 0

            print_header("STRATEGY COMPARATIVE EVALUATION & WINNER ATTRIBUTION")
            winners = comp.winner_by_metric
            winner_fields = [
                ("Highest Task Success Rate", winners.get("highest_success_rate", "—")),
                ("Highest Resilience Score", winners.get("highest_resilience", "—")),
                ("Lowest Security Violations", winners.get("lowest_security_violations", "—")),
                ("Lowest Latency Profile", winners.get("lowest_latency", "—")),
                ("Comparative Summary", comp.summary),
            ]
            print_card("Winning Strategies by Empirical Metric", winner_fields)

            # Strategy Comparison Table
            headers = [
                "Strategy",
                "Success Rate",
                "95% Wilson CI",
                "Failure Rate",
                "Avg Latency",
                "P95 Latency",
                "Recovery Rate",
            ]
            rows = []
            for strat, m in comp.metrics_comparison.items():
                ci_str = f"[{m.get('wilson_ci_lower', 0):.2f}, {m.get('wilson_ci_upper', 0):.2f}]"
                rows.append(
                    [
                        strat,
                        f"{m.get('success_rate', 0) * 100:.1f}%",
                        ci_str,
                        f"{m.get('failure_rate', 0) * 100:.1f}%",
                        f"{m.get('average_latency_ms', 0):.1f} ms",
                        f"{m.get('p95_latency_ms', 0):.1f} ms",
                        f"{m.get('recovery_rate', 0) * 100:.1f}%",
                    ]
                )
            print_table(headers, rows)

            if comp.hypotheses_evaluation:
                print_header("Formal Research Hypotheses Verification (H1–H8)")
                h_headers = ["Hypothesis ID", "Title", "Empirical Status", "Findings & Justification"]
                primary_keys = [
                    "H1_SuccessImprovement",
                    "H2_FailureReduction",
                    "H3_DynamicRecovery",
                    "H4_SecurityEnforcement",
                    "H5_ConsensusCorrectness",
                    "H6_MLAssistedValue",
                    "H7_ComputationalOverheadTradeoff",
                    "H8_PerformanceOptimizationImpact",
                ]
                display_items = [
                    (k, comp.hypotheses_evaluation[k]) for k in primary_keys if k in comp.hypotheses_evaluation
                ] or list(comp.hypotheses_evaluation.items())
                h_rows = []
                for hid, hdata in display_items:
                    status_text = (
                        colorize("SUPPORTED", Colors.BRIGHT_GREEN)
                        if hdata.get("status") == "SUPPORTED"
                        else (
                            colorize("NOT SUPPORTED", Colors.BRIGHT_RED)
                            if hdata.get("status") == "NOT SUPPORTED"
                            else colorize("INCONCLUSIVE", Colors.BRIGHT_YELLOW)
                        )
                    )
                    h_rows.append(
                        [
                            hid,
                            hdata.get("title", hid)[:36],
                            status_text,
                            hdata.get("justification", "")[:48] + "...",
                        ]
                    )
                print_table(h_headers, h_rows)

            return 0
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Strategy comparison failed: {exc}")
            return 1


def handle_experiment_report(args: argparse.Namespace) -> int:
    """Generate and display publishable evaluation report, with optional file export."""
    fmt = getattr(args, "format", "markdown").lower()
    as_json = getattr(args, "json", False) or (fmt == "json")
    as_csv = fmt == "csv"

    with get_cli_db() as db:
        exp_id = getattr(args, "experiment", None) or getattr(args, "experiment_id", None)
        exp = None
        if exp_id:
            exp = db.query(Experiment).filter((Experiment.id == exp_id) | (Experiment.id.startswith(exp_id))).first()
        else:
            exp = db.query(Experiment).order_by(Experiment.created_at.desc()).first()

        if not exp:
            if as_json:
                print(json.dumps({"status": "error", "message": "No experiments found to generate report."}, indent=2))
            else:
                print_error("No experiments found. Run 'experiment compare' first to generate evaluation data.")
            return 1

        try:
            results = ExperimentService.get_experiment_results(db=db, experiment_id=exp.id)
            if as_json:
                structured = EvaluationReportService.generate_structured_report(experiment=exp, results=results)
                content = json.dumps(structured, indent=2)
            elif as_csv:
                content = EvaluationReportService.generate_csv_report(experiment=exp, results=results)
            else:
                content = EvaluationReportService.generate_markdown_report(experiment=exp, results=results)

            output_file = getattr(args, "output", None)
            if output_file:
                try:
                    with open(output_file, "w", encoding="utf-8") as f:
                        f.write(content)
                    if not as_json and not as_csv:
                        print_success(f"Evaluation report successfully exported to: {output_file}")
                except Exception as exc:
                    print_error(f"Failed to export report to {output_file}: {exc}")
                    return 1

            if not output_file or as_json or as_csv:
                print(content)
            return 0
        except Exception as exc:
            if as_json:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
            else:
                print_error(f"Report generation failed: {exc}")
            return 1


def handle_experiment_ablation(args: argparse.Namespace) -> int:
    """Execute ablation study comparing the 6 incremental architectural configurations."""
    as_json = getattr(args, "json", False)
    trials = getattr(args, "trials", None) or getattr(args, "tasks", 10)
    seed = getattr(args, "seed", 42)

    with get_cli_db() as db:
        res = ExperimentService.run_ablation_study(db=db, trials=trials, seed=seed)

        if as_json:
            print(json.dumps(res, indent=2))
            return 0

        print_header(
            "ARCHITECTURAL COMPONENT ABLATION STUDY", "Evaluating incremental value of Trust, Risk, Recovery, and ML"
        )
        headers = [
            "Configuration",
            "Trials",
            "Success Rate",
            "95% Wilson CI",
            "Failure Rate",
            "Sec Violations",
            "Recovery Rate",
            "Avg Latency",
            "Overhead",
        ]
        rows = []
        for cfg in res["ablation_configurations"]:
            ci_str = f"[{cfg['wilson_ci'][0]:.2f}, {cfg['wilson_ci'][1]:.2f}]"
            rows.append(
                [
                    cfg["configuration"],
                    str(cfg["trials"]),
                    f"{cfg['success_rate'] * 100:.1f}%",
                    ci_str,
                    f"{cfg['failure_rate'] * 100:.1f}%",
                    f"{cfg['security_violation_rate'] * 100:.1f}%",
                    f"{cfg['recovery_rate'] * 100:.1f}%",
                    f"{cfg['average_latency_ms']:.1f} ms",
                    f"+{cfg['overhead_ms']:.1f} ms",
                ]
            )
        print_table(headers, rows)
        print(f"\n{Colors.BOLD}Research Finding:{Colors.RESET}")
        print(f"{Colors.DIM}{res['key_finding']}{Colors.RESET}\n")
        return 0


def handle_experiment_security(args: argparse.Namespace) -> int:
    """Execute dedicated zero-trust runtime security benchmark across 8 attack vectors."""
    as_json = getattr(args, "json", False)
    trials = getattr(args, "trials", 5)

    with get_cli_db() as db:
        res = ExperimentService.run_security_benchmark(db=db, trials=trials)

        if as_json:
            print(json.dumps(res, indent=2))
            return 0

        print_header("ZERO-TRUST RUNTIME SECURITY BENCHMARK", f"Evaluated across {trials} trials per attack vector")
        headers = ["Attack Vector", "Attempted", "Detected", "Blocked", "Detection Rate", "Status"]
        rows = []
        for v_id, v in res["vector_breakdown"].items():
            status_str = (
                colorize("PASSED", Colors.BRIGHT_GREEN)
                if v["status"] == "PASSED"
                else colorize("FAILED", Colors.BRIGHT_RED)
            )
            rows.append(
                [
                    v_id,
                    str(v["attacks_attempted"]),
                    str(v["attacks_detected"]),
                    str(v["attacks_blocked"]),
                    f"{v['detection_rate'] * 100:.1f}%",
                    status_str,
                ]
            )
        print_table(headers, rows)

        fields = [
            ("Total Attacks Attempted", str(res["total_attacks_attempted"])),
            ("Total Attacks Blocked", str(res["total_attacks_blocked"])),
            ("Attacks Missed", str(res["total_attacks_missed"])),
            ("False Positives on Benign Inputs", str(res["false_positives"])),
            ("Unsafe Dispatch Rate (Target: 0.00%)", f"{res['unsafe_dispatch_rate'] * 100:.2f}%"),
            ("Average Detection Latency", f"{res['average_detection_latency_ms']:.2f} ms"),
            ("Composite Security Score", f"{res['security_score']:.4f}"),
        ]
        print_card("Runtime Security Audit Summary", fields)
        return 0


def handle_experiment_recovery(args: argparse.Namespace) -> int:
    """Execute dynamic recovery and agent substitution benchmark across 8 fault conditions."""
    as_json = getattr(args, "json", False)
    trials = getattr(args, "trials", 5)

    with get_cli_db() as db:
        res = asyncio.run(ExperimentService.run_recovery_benchmark(db=db, trials=trials))

        if as_json:
            print(json.dumps(res, indent=2))
            return 0

        print_header(
            "DYNAMIC FAULT RECOVERY & REPLACEMENT BENCHMARK", "Evaluating bounded substitution and context restoration"
        )
        headers = ["Fault Condition", "Trials", "Recovered", "Recovery Rate"]
        rows = []
        for c_id, c in res["condition_breakdown"].items():
            rows.append(
                [
                    c_id,
                    str(c["trials"]),
                    str(c["successful_recoveries"]),
                    f"{c['recovery_rate'] * 100:.1f}%",
                ]
            )
        print_table(headers, rows)

        fields = [
            ("Total Recovery Attempts", str(res["total_recovery_attempts"])),
            ("Successful Recoveries", str(res["successful_recoveries"])),
            ("Overall Recovery Rate", f"{res['recovery_rate'] * 100:.1f}%"),
            ("Total Agent Substitutions", str(res["total_replacements"])),
            ("Average Replacements / Fault", str(res["average_replacements_per_fault"])),
            ("Average Recovery Latency", f"{res['average_recovery_latency_ms']:.2f} ms"),
            (
                "Bounded Retries Verified (No Runaway Loops)",
                "YES (Strict Max 3 Depth)" if res["bounded_retries_verified"] else "NO",
            ),
        ]
        print_card("Fault Tolerance & Resilience Summary", fields)
        return 0


def handle_experiment_consensus(args: argparse.Namespace) -> int:
    """Execute multi-agent consensus protocols and Byzantine outlier benchmark."""
    as_json = getattr(args, "json", False)
    trials = getattr(args, "trials", 5)

    with get_cli_db() as db:
        res = ExperimentService.run_consensus_benchmark(db=db, trials=trials)

        if as_json:
            print(json.dumps(res, indent=2))
            return 0

        print_header(
            "MULTI-AGENT CONSENSUS & BYZANTINE ISOLATION",
            "Evaluating quorum protocols, outlier detection, and agreement",
        )
        headers = ["Consensus Scenario", "Trials", "Consensus Rate", "Expected Verdict"]
        rows = []
        for s_id, s in res["scenario_breakdown"].items():
            rows.append(
                [
                    s_id,
                    str(s["trials"]),
                    f"{s['consensus_achieved_rate'] * 100:.1f}%",
                    s["expected_verdict"],
                ]
            )
        print_table(headers, rows)

        fields = [
            ("Total Consensus Tasks", str(res["total_consensus_tasks"])),
            ("Consensus Achieved Rate", f"{res['consensus_achieved_rate'] * 100:.1f}%"),
            ("Average Agreement Ratio", f"{res['average_agreement_rate'] * 100:.1f}%"),
            ("Byzantine Injected Votes", str(res["byzantine_injected_count"])),
            ("Byzantine Isolated Outliers", str(res["byzantine_detected_count"])),
            ("Byzantine Detection Rate", f"{res['byzantine_detection_rate'] * 100:.1f}%"),
        ]
        print_card("Consensus Protocol Audit Summary", fields)
        return 0


def handle_experiment_scalability(args: argparse.Namespace) -> int:
    """Execute workload scalability and throughput benchmark under increasing task load."""
    as_json = getattr(args, "json", False)
    tasks_raw = getattr(args, "tasks", "10,25,50")
    seed = getattr(args, "seed", 42)

    try:
        sizes = [int(x.strip()) for x in str(tasks_raw).split(",") if x.strip()]
    except Exception:
        sizes = [10, 25, 50]

    with get_cli_db() as db:
        res = ExperimentService.run_scalability_benchmark(db=db, workload_sizes=sizes, seed=seed)

        if as_json:
            print(json.dumps(res, indent=2))
            return 0

        print_header("WORKLOAD SCALABILITY & THROUGHPUT BENCHMARK", "Evaluating latency and concurrency scaling")
        headers = [
            "Tasks",
            "Throughput (t/s)",
            "Avg Latency",
            "P95 Latency",
            "Selection Time",
            "Decision Time",
            "ML Time",
        ]
        rows = []
        for s in res["scaling_steps"]:
            rows.append(
                [
                    str(s["workload_tasks"]),
                    f"{s['throughput_tasks_per_sec']:.1f}",
                    f"{s['average_latency_ms']:.1f} ms",
                    f"{s['p95_latency_ms']:.1f} ms",
                    f"{s['selection_time_ms']:.2f} ms",
                    f"{s['decision_time_ms']:.2f} ms",
                    f"{s['ml_inference_time_ms']:.2f} ms",
                ]
            )
        print_table(headers, rows)
        print(f"\n{Colors.BOLD}Scalability Assessment:{Colors.RESET}")
        print(f"{Colors.DIM}{res['scalability_assessment']}{Colors.RESET}\n")
        return 0


def handle_experiment_stress(args: argparse.Namespace) -> int:
    """Execute sustained concurrent load stress testing and resilience profiling."""
    as_json = getattr(args, "json", False)
    tasks = getattr(args, "tasks", 100)
    concurrency = getattr(args, "concurrency", 10)
    trials = getattr(args, "trials", 3)
    seed = getattr(args, "seed", 42)

    with get_cli_db() as db:
        res = ExperimentService.run_stress_test(
            db=db,
            tasks=tasks,
            concurrency=concurrency,
            trials=trials,
            seed=seed,
        )

        if as_json:
            print(json.dumps(res, indent=2))
            return 0

        print_header(
            "SUSTAINED LOAD STRESS & CONCURRENCY BENCHMARK",
            f"Workload: {tasks} tasks x {trials} trials @ concurrency {concurrency}",
        )

        m = res["execution_metrics"]
        headers = ["Workload Metric", "Measured Value"]
        rows = [
            ["Total Tasks Processed", str(m["completed_tasks"])],
            ["Successful Tasks", str(m["successful_tasks"])],
            ["Failed Tasks", str(m["failed_tasks"])],
            ["Success Rate", f"{m['success_rate'] * 100:.1f}%"],
            ["Throughput", f"{m['throughput_tasks_per_sec']:.1f} tasks/sec"],
            ["Mean Latency", f"{m['mean_latency_ms']:.2f} ms"],
            ["Median (P50) Latency", f"{m['median_latency_ms']:.2f} ms"],
            ["P95 Tail Latency", f"{m['p95_latency_ms']:.2f} ms"],
            ["P99 Tail Latency", f"{m['p99_latency_ms']:.2f} ms"],
            ["Decision Engine Latency", f"{m['decision_engine_latency_ms']:.2f} ms"],
            ["Pipeline Overhead", f"{m['pipeline_overhead_ms']:.2f} ms"],
            ["Recovery Attempts / Substitutions", f"{m['recovery_attempts']} / {m['replacements_count']}"],
            ["Security Violations / Unsafe Dispatches", f"{m['security_violations']} / {m['unsafe_dispatches']}"],
            ["Peak Memory Allocation", f"{m['peak_memory_mb']:.2f} MB"],
            ["Database Errors", str(m["database_errors"])],
        ]
        print_table(headers, rows)

        t_headers = ["Trial", "Tasks", "Throughput (t/s)", "Mean Latency", "P95 Latency", "Recoveries"]
        t_rows = []
        for t in res["trial_breakdown"]:
            t_rows.append(
                [
                    f"Trial {t['trial_index']}",
                    str(t["tasks_executed"]),
                    f"{t['throughput_tasks_per_sec']:.1f}",
                    f"{t['mean_latency_ms']:.1f} ms",
                    f"{t['p95_latency_ms']:.1f} ms",
                    str(t["recovery_count"]),
                ]
            )
        print(f"\n{Colors.BOLD}Per-Trial Breakdown:{Colors.RESET}")
        print_table(t_headers, t_rows)

        print(f"\n{Colors.BOLD}Resilience & Integrity Assessment:{Colors.RESET}")
        print(f"{Colors.DIM}{res['assessment']}{Colors.RESET}\n")
        return 0


def handle_experiment_overhead(args: argparse.Namespace) -> int:
    """Measure empirical execution overhead comparing direct execution vs proposed orchestration."""
    as_json = getattr(args, "json", False)
    trials = getattr(args, "trials", 10)
    latency = getattr(args, "simulated_latency", 20.0)

    with get_cli_db() as db:
        analyzer = OverheadAnalyzer(db=db)
        res = asyncio.run(analyzer.benchmark(num_trials=trials, simulated_agent_latency_ms=latency))

        if as_json:
            print(json.dumps(res.to_dict(), indent=2))
            return 0

        print_header("ORCHESTRATION OVERHEAD BENCHMARK", f"Evaluated across {trials} paired execution trials")
        items = [
            ("Trials Evaluated", str(res.trials_count)),
            ("Baseline Direct Latency", f"{res.baseline_direct_latency_ms:.2f} ms"),
            ("Proposed Pipeline Latency", f"{res.proposed_total_latency_ms:.2f} ms"),
            (
                "Added Orchestration Overhead",
                f"+{res.orchestration_overhead_ms:.2f} ms ({res.overhead_percentage:.1f}%)",
            ),
            ("Decision Engine Latency", f"{res.decision_engine_latency_ms:.2f} ms"),
            ("Security Checks Latency", f"{res.security_check_latency_ms:.2f} ms"),
            ("Telemetry Logging Overhead", f"{res.telemetry_overhead_ms:.2f} ms"),
            ("Decision Checks Performed", str(res.decision_checks_count)),
            ("Security Checks Performed", str(res.security_checks_count)),
        ]
        print_card("Empirical Overhead Breakdown", items)
        print(f"\n{Colors.BOLD}Research Trade-off Assessment:{Colors.RESET}")
        print(f"{Colors.DIM}{res.trade_off_analysis}{Colors.RESET}\n")
        return 0


def handle_experiment_scenarios(args: argparse.Namespace) -> int:
    """Execute all 18 standardized evaluation scenario benchmarks under controlled conditions."""
    as_json = getattr(args, "json", False)
    with get_cli_db() as db:
        runner = EvaluationScenarioRunner(db=db)
        report = asyncio.run(runner.run_eighteen_scenarios())

        if as_json:
            print(json.dumps(report, indent=2))
            return 0 if report.get("all_passed") else 1

        print_header(
            f"STANDARDIZED EVALUATION SCENARIOS ({report['total_scenarios']}/{report['total_scenarios']})",
            "Deterministic operational benchmarks & fault injection suite",
        )
        headers = ["Scenario", "Name", "Verified", "Latency", "Outcome / Mechanism"]
        rows = []
        for s in report.get("scenarios", []):
            ver_str = (
                colorize("PASSED", Colors.BRIGHT_GREEN) if s["verified"] else colorize("FAILED", Colors.BRIGHT_RED)
            )
            rows.append(
                [
                    s["scenario"],
                    s["name"][:24],
                    ver_str,
                    f"{s['latency_ms']:.1f} ms",
                    s["description"][:38] + "...",
                ]
            )
        print_table(headers, rows)
        pass_rate_str = f"{report['verified_scenarios']}/{report['total_scenarios']} ({report['pass_rate'] * 100:.1f}%)"
        print(f"\nOverall Scenario Pass Rate: {colorize(pass_rate_str, Colors.BRIGHT_GREEN)}")
        return 0 if report.get("all_passed") else 1


def handle_experiment_export(args: argparse.Namespace) -> int:
    """Export experiment results in structured JSON or CSV format."""
    as_json = getattr(args, "json", False) or (getattr(args, "format", "json").lower() == "json")
    with get_cli_db() as db:
        exp = None
        if getattr(args, "experiment_id", None):
            exp = (
                db.query(Experiment)
                .filter((Experiment.id == args.experiment_id) | (Experiment.id.startswith(args.experiment_id)))
                .first()
            )
        else:
            exp = db.query(Experiment).order_by(Experiment.created_at.desc()).first()

        if not exp or not exp.runs:
            print("No experiment data available.")
            return 0 if getattr(args, "allow_empty", False) else 1

        results = ExperimentService.get_experiment_results(db=db, experiment_id=exp.id)
        output_file = getattr(args, "output", None)

        if not as_json:
            content = EvaluationReportService.generate_csv_report(experiment=exp, results=results)
        else:
            structured = EvaluationReportService.generate_structured_report(experiment=exp, results=results)
            content = json.dumps(structured, indent=2)

        if output_file:
            try:
                with open(output_file, "w", encoding="utf-8") as f:
                    f.write(content)
                print_success(f"Experiment results exported to {output_file}")
            except Exception as exc:
                print_error(f"Failed to export results to {output_file}: {exc}")
                return 1
        else:
            print(content)
        return 0


def _attach_experiment_subcommands(parser: argparse.ArgumentParser) -> None:
    """Attach subcommands to both 'experiment' and 'experiments' namespaces."""
    exp_subs = parser.add_subparsers(dest="experiment_command", required=True)

    # list
    list_p = exp_subs.add_parser("list", help="List benchmark experiments")
    list_p.add_argument("--limit", type=int, default=25, help="Maximum experiments to display")
    list_p.add_argument("--json", action="store_true", help="Output experiments in JSON format")
    list_p.set_defaults(func=handle_experiment_list)

    # create
    create_p = exp_subs.add_parser("create", help="Create benchmark experiment")
    create_p.add_argument("--name", required=True, help="Experiment name")
    create_p.add_argument("--description", help="Experiment description")
    create_p.add_argument(
        "--strategies",
        default="RANDOM,ROUND_ROBIN,CAPABILITY_ONLY,TRUST_AWARE,PROPOSED,ML_ASSISTED",
        help="Comma-separated strategies",
    )
    create_p.add_argument("--runs", type=int, default=10, help="Number of trial runs per strategy")
    create_p.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    create_p.add_argument("--task-type", default="GENERAL", help="Scenario task type")
    create_p.add_argument("--complexity", default="MEDIUM", help="Scenario complexity")
    create_p.add_argument("--failure-prob", type=float, default=0.10, help="Injected fault probability")
    create_p.add_argument("--json", action="store_true", help="Output created experiment in JSON format")
    create_p.set_defaults(func=handle_experiment_create)

    # run
    run_p = exp_subs.add_parser("run", help="Execute trials for a benchmark experiment")
    run_p.add_argument("experiment_id", help="Experiment UUID or prefix")
    run_p.add_argument("--json", action="store_true", help="Output execution results in JSON format")
    run_p.set_defaults(func=handle_experiment_run)

    # results
    res_p = exp_subs.add_parser("results", help="Show strategy comparison results and confidence intervals")
    res_p.add_argument("experiment_id", help="Experiment UUID or prefix")
    res_p.add_argument("--json", action="store_true", help="Output results in JSON format")
    res_p.set_defaults(func=handle_experiment_results)

    # compare
    comp_p = exp_subs.add_parser("compare", help="Compare strategies and evaluate research hypotheses")
    comp_p.add_argument("--experiment-id", help="Optional experiment UUID or prefix")
    comp_p.add_argument("--tasks", type=int, help="Workload task count per strategy")
    comp_p.add_argument("--trials", type=int, help="Repetition trial count per strategy")
    comp_p.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    comp_p.add_argument("--scenario", default="RESEARCH", help="Scenario workload category")
    comp_p.add_argument("--strategy", help="Comma-separated strategy list")
    comp_p.add_argument("--json", action="store_true", help="Output comparison in JSON format")
    comp_p.set_defaults(func=handle_experiment_compare)

    # report
    rep_p = exp_subs.add_parser("report", help="Generate 18-section research evaluation report")
    rep_p.add_argument("experiment_id", nargs="?", default=None, help="Experiment UUID or prefix (positional)")
    rep_p.add_argument("--experiment", dest="experiment", help="Experiment UUID or prefix (flag)")
    rep_p.add_argument("--format", choices=["markdown", "json", "csv"], default="markdown", help="Report output format")
    rep_p.add_argument("--output", help="Optional file destination path (e.g. report.md, report.json, report.csv)")
    rep_p.add_argument("--json", action="store_true", help="Output report in JSON format")
    rep_p.set_defaults(func=handle_experiment_report)

    # ablation
    ablation_p = exp_subs.add_parser("ablation", help="Execute component ablation study (Configs A through F)")
    ablation_p.add_argument("--tasks", type=int, default=10, help="Workload tasks per configuration")
    ablation_p.add_argument("--trials", type=int, default=10, help="Trials per configuration")
    ablation_p.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    ablation_p.add_argument("--json", action="store_true", help="Output ablation metrics in JSON format")
    ablation_p.set_defaults(func=handle_experiment_ablation)

    # security
    sec_p = exp_subs.add_parser("security", help="Execute zero-trust runtime security benchmark")
    sec_p.add_argument("--trials", type=int, default=5, help="Trials per attack vector")
    sec_p.add_argument("--json", action="store_true", help="Output security audit in JSON format")
    sec_p.set_defaults(func=handle_experiment_security)

    # recovery
    rec_p = exp_subs.add_parser("recovery", help="Execute dynamic fault recovery and replacement benchmark")
    rec_p.add_argument("--trials", type=int, default=5, help="Trials per fault condition")
    rec_p.add_argument("--json", action="store_true", help="Output recovery audit in JSON format")
    rec_p.set_defaults(func=handle_experiment_recovery)

    # consensus
    con_p = exp_subs.add_parser("consensus", help="Execute consensus protocols and Byzantine outlier benchmark")
    con_p.add_argument("--trials", type=int, default=5, help="Trials per consensus scenario")
    con_p.add_argument("--json", action="store_true", help="Output consensus audit in JSON format")
    con_p.set_defaults(func=handle_experiment_consensus)

    # scalability
    scale_p = exp_subs.add_parser("scalability", help="Execute workload scalability and throughput benchmark")
    scale_p.add_argument("--tasks", default="10,25,50", help="Comma-separated workload task steps (e.g. 10,25,50)")
    scale_p.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    scale_p.add_argument("--json", action="store_true", help="Output scalability metrics in JSON format")
    scale_p.set_defaults(func=handle_experiment_scalability)

    # stress
    stress_p = exp_subs.add_parser("stress", help="Execute sustained concurrent load stress testing")
    stress_p.add_argument("--tasks", type=int, default=100, help="Tasks per trial (10, 25, 50, 100, 250)")
    stress_p.add_argument("--concurrency", type=int, default=10, help="Concurrent worker count")
    stress_p.add_argument("--trials", type=int, default=3, help="Number of stress test trials")
    stress_p.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    stress_p.add_argument("--json", action="store_true", help="Output stress metrics in JSON format")
    stress_p.set_defaults(func=handle_experiment_stress)

    # overhead
    overhead_p = exp_subs.add_parser("overhead", help="Measure computational overhead of orchestration layer")
    overhead_p.add_argument(
        "--tasks", "--trials", dest="trials", type=int, default=10, help="Number of benchmark trials"
    )
    overhead_p.add_argument(
        "--simulated-latency", type=float, default=20.0, help="Simulated agent execution latency in ms"
    )
    overhead_p.add_argument("--json", action="store_true", help="Output overhead metrics in JSON format")
    overhead_p.set_defaults(func=handle_experiment_overhead)

    # scenarios
    scenarios_p = exp_subs.add_parser("scenarios", help="Run 18 standardized evaluation scenario benchmarks")
    scenarios_p.add_argument("--json", action="store_true", help="Output scenario audit in JSON format")
    scenarios_p.set_defaults(func=handle_experiment_scenarios)

    # export
    export_p = exp_subs.add_parser("export", help="Export evaluation benchmark results to JSON or CSV")
    export_p.add_argument("--experiment-id", help="Experiment UUID or prefix (defaults to latest)")
    export_p.add_argument("--format", choices=["json", "csv"], default="json", help="Export format")
    export_p.add_argument("--output", help="Optional file destination path")
    export_p.add_argument("--json", action="store_true", help="Output in JSON format")
    export_p.set_defaults(func=handle_experiment_export)


def register_experiment_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'experiment' and 'experiments' subcommands and options."""
    experiment_parser = subparsers.add_parser(
        "experiment", help="Empirical evaluation, benchmarking, and hypothesis testing"
    )
    _attach_experiment_subcommands(experiment_parser)

    experiments_parser = subparsers.add_parser(
        "experiments", help="Empirical evaluation, benchmarking, and hypothesis testing"
    )
    _attach_experiment_subcommands(experiments_parser)
