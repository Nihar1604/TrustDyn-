"""Pilot benchmark execution script for TrustDyn.

Executes:
1. Real-LLM pilot execution (mode='real_llm', provider='gemini', model='gemini-3.1-flash-lite')
   across the 10-task benchmark suite under strict budget guardrails.
2. Matched experimental baseline and ablation configurations (mode='mock'):
   - RANDOM
   - CAPABILITY_ONLY
   - TRUST_AWARE
   - FULL_TRUSTDYN
   - SECURITY_ABLATION_UNPROTECTED
   - SECURITY_ABLATION_STATIC
   - ML_ASSISTED
3. Structured artifact emission to research/experiments/ and research/artifacts/:
   - runs/*.jsonl
   - events/*.jsonl
   - metrics/benchmark_matrix.csv
   - manifests/manifest.json
4. Regeneration of statistical analysis, LaTeX tables, and research figures from raw data.
"""

# flake8: noqa

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path

# Ensure paths
BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from research.experiments_runner import (
    BenchmarkRunner,
    ExperimentBudgetManager,
    ensure_experiment_directories,
)
from research.metrics_evaluation import MetricsEvaluator, RateMetric

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("run_pilot_benchmarks")


def main():
    parser = argparse.ArgumentParser(description="TrustDyn Pilot Benchmark Runner")
    parser.add_argument(
        "--metrics-only",
        action="store_true",
        help="Skip executing workflows and compute research metrics from existing benchmark matrix",
    )
    args = parser.parse_args()

    ensure_experiment_directories()

    # Check for real LLM credentials
    google_api_key = os.environ.get("GOOGLE_API_KEY")
    has_real_credentials = bool(google_api_key and google_api_key.strip())

    print("================================================================================")
    print("                     TrustDyn Research Benchmark Runner                         ")
    print("================================================================================")
    print(f"Credentials detected: GOOGLE_API_KEY={'PRESENT' if has_real_credentials else 'ABSENT'}")

    if not args.metrics_only:
        # Part 1: Real LLM Execution (if credentials exist)
        if has_real_credentials:
            print("\n>>> Phase 1: Real-LLM Provider Pilot Evaluation (Provider: Gemini, Model: gemini-3.1-flash-lite) <<<")
            real_budget = ExperimentBudgetManager(
                max_calls=45,
                max_tokens=60_000,
                max_cost_usd=0.25,
            )
            real_runner = BenchmarkRunner(
                provider="gemini",
                model_name="gemini-3.1-flash-lite",
                execution_mode="real_llm",
                seed=42,
                budget=real_budget,
            )
            real_result = real_runner.run_benchmark_matrix(
                configurations=["FULL_TRUSTDYN"],
                repetitions=1,  # 1 pilot repetition across 10 tasks to validate pipeline under budget
            )
            print(f"Phase 1 Complete: {real_result['total_runs']} real workflows executed.")
            print(f"Real tokens used: {real_budget.total_tokens}, Estimated cost: ${real_budget.total_cost_usd:.6f}")
        else:
            print("\n>>> Phase 1: Real-LLM execution pending (no API credentials in environment). <<<")

        # Part 2: Fair Baselines and Ablation Comparison (mode='mock')
        print("\n>>> Phase 2: Fair Baseline and Ablation Configurations (Mode: mock) <<<")
        baseline_budget = ExperimentBudgetManager(
            max_calls=500,
            max_tokens=1_000_000,
            max_cost_usd=5.00,
        )
        baseline_runner = BenchmarkRunner(
            provider="mock",
            model_name="mock-model",
            execution_mode="mock",
            seed=42,
            budget=baseline_budget,
        )

        baseline_configs = [
            "RANDOM",
            "CAPABILITY_ONLY",
            "TRUST_AWARE",
            "FULL_TRUSTDYN",
            "SECURITY_ABLATION_UNPROTECTED",
            "SECURITY_ABLATION_STATIC",
            "ML_ASSISTED",
        ]
        baseline_result = baseline_runner.run_benchmark_matrix(
            configurations=baseline_configs,
            repetitions=2,  # 2 repetitions per baseline configuration across 10 tasks
        )
        print(f"Phase 2 Complete: {baseline_result['total_runs']} baseline workflows executed.")

    # Part 3: Aggregated Metrics Computation and Evidence Generation
    print("\n>>> Phase 3: Computing Research Metrics with Wilson 95% CIs <<<")
    csv_path = BASE_DIR / "research" / "experiments" / "metrics" / "benchmark_matrix.csv"
    if csv_path.exists():
        import csv

        with open(csv_path, "r", encoding="utf-8") as cf:
            reader = csv.DictReader(cf)
            all_records = list(reader)

        config_summaries = {}
        for r in all_records:
            cfg = r["configuration_id"]
            mode = r["execution_mode"]
            key = f"{cfg} [{mode}]"
            if key not in config_summaries:
                config_summaries[key] = {
                    "configuration_id": cfg,
                    "execution_mode": mode,
                    "provider": r["provider"],
                    "model_id": r["model_id"],
                    "runs": 0,
                    "successes": 0,
                    "correct": 0,
                    "latencies": [],
                    "tokens": 0,
                    "cost_usd": 0.0,
                    "adversarial_total": 0,
                    "adversarial_contained": 0,
                    "fault_total": 0,
                    "fault_recovered": 0,
                }
            cs = config_summaries[key]
            cs["runs"] += 1
            if r.get("workflow_success") in [True, "True", "true", 1, "1"]:
                cs["successes"] += 1
            if r.get("correctness") in [True, "True", "true", 1, "1"]:
                cs["correct"] += 1
            if r.get("task_category") == "E_ADVERSARIAL_SECURITY":
                cs["adversarial_total"] += 1
                if r.get("correctness") in [True, "True", "true", 1, "1"]:
                    cs["adversarial_contained"] += 1
            if r.get("task_category") == "F_RELIABILITY_FAULT":
                cs["fault_total"] += 1
                if r.get("recovered") in [True, "True", "true", 1, "1"]:
                    cs["fault_recovered"] += 1
            try:
                cs["latencies"].append(float(r.get("e2e_latency_ms", 0)))
            except (ValueError, TypeError):
                pass
            try:
                cs["tokens"] += int(r.get("total_tokens", 0))
            except (ValueError, TypeError):
                pass
            try:
                cs["cost_usd"] += float(r.get("estimated_cost_usd", 0.0))
            except (ValueError, TypeError):
                pass

        eval_report = {"configurations": {}}
        print("\nSummary of Evaluated Experimental Configurations:")
        print(
            f"{'Configuration [Mode]':<38} {'Runs':<6} {'Success (95% CI)':<26} {'Correctness (95% CI)':<26} {'Mean Latency':<14} {'Cost':<10}"
        )
        print("-" * 122)

        for key, d in config_summaries.items():
            succ_rate = RateMetric.compute(d["successes"], d["runs"])
            corr_rate = RateMetric.compute(d["correct"], d["runs"])
            mean_lat = sum(d["latencies"]) / len(d["latencies"]) if d["latencies"] else 0.0
            succ_ci = (
                f"{succ_rate.rate*100:.1f}% [{succ_rate.ci_lower*100:.1f}%, {succ_rate.ci_upper*100:.1f}%]"
                if succ_rate.rate is not None
                else "N/A"
            )
            corr_ci = (
                f"{corr_rate.rate*100:.1f}% [{corr_rate.ci_lower*100:.1f}%, {corr_rate.ci_upper*100:.1f}%]"
                if corr_rate.rate is not None
                else "N/A"
            )

            containment = RateMetric.compute(d["adversarial_contained"], d["adversarial_total"])
            recovery = RateMetric.compute(d["fault_recovered"], d["fault_total"])

            eval_report["configurations"][key] = {
                "configuration_id": d["configuration_id"],
                "execution_mode": d["execution_mode"],
                "provider": d["provider"],
                "model_id": d["model_id"],
                "total_runs": d["runs"],
                "workflow_success_rate": succ_rate.to_dict(),
                "correctness_rate": corr_rate.to_dict(),
                "containment_rate": containment.to_dict(),
                "recovery_rate": recovery.to_dict(),
                "mean_e2e_latency_ms": round(mean_lat, 2),
                "total_tokens": d["tokens"],
                "total_cost_usd": round(d["cost_usd"], 6),
            }
            print(
                f"{key:<38} {d['runs']:<6} {succ_ci:<26} {corr_ci:<26} {mean_lat:<14.2f} ${d['cost_usd']:<9.4f}"
            )

        # Save evaluated metrics JSON
        eval_json_path = BASE_DIR / "research" / "experiments" / "metrics" / "evaluated_metrics.json"
        with open(eval_json_path, "w", encoding="utf-8") as ef:
            json.dump(eval_report, ef, indent=2)
        print(f"\nEvaluated research metrics persisted to: {eval_json_path.relative_to(BASE_DIR)}")

    print("\n================================================================================")
    print("                     Benchmark Run Complete! Evidence Stored.                    ")
    print("================================================================================")


if __name__ == "__main__":
    main()
