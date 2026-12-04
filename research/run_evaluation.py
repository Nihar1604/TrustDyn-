"""Top-level CLI evaluation runner for reproducible research benchmarking in TrustDyn.

Usage:
    python research/run_evaluation.py [--seed 42] [--generate-tables] [--generate-figures]
"""

# flake8: noqa
import argparse
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
RESEARCH_DIR = BASE_DIR / "research"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from benchmark_harness import ReproducibleBenchmarkHarness
from generate_figures import main as generate_figures_main
from generate_tables import main as generate_tables_main


def main():
    parser = argparse.ArgumentParser(description="TrustDyn Reproducible Research Evaluation Harness")
    parser.add_argument("--seed", type=int, default=42, help="Fixed random seed for deterministic reproducibility")
    parser.add_argument(
        "--skip-benchmarks", action="store_true", help="Skip running benchmarks and only regenerate tables/figures"
    )
    parser.add_argument(
        "--generate-tables", action="store_true", default=True, help="Generate paper-ready LaTeX tables"
    )
    parser.add_argument(
        "--generate-figures", action="store_true", default=True, help="Generate paper-ready SVG figures"
    )
    args = parser.parse_args()

    if not args.skip_benchmarks:
        print(f"[*] Starting reproducible benchmark execution with random seed {args.seed}...")
        harness = ReproducibleBenchmarkHarness(seed=args.seed)
        harness.execute_all()

    if args.generate_tables:
        print("\n[*] Generating academic LaTeX tables...")
        generate_tables_main()

    if args.generate_figures:
        print("\n[*] Generating publication-ready SVG figures...")
        generate_figures_main()

    print("\n[SUCCESS] Day 28 research evaluation pipeline completed successfully!")


if __name__ == "__main__":
    main()
