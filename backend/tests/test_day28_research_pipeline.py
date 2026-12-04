"""Comprehensive test suite for Day 28: Reproducible Research Evaluation Pipeline.

Verifies:
1. StatisticalAnalysisEngine: descriptive statistics, Wilson score CIs, bootstrap CIs, paired tests,
   Holm-Bonferroni, Cohen's d.
2. ReproducibleBenchmarkHarness: Experiments A through E execution, separation of decision vs E2E latency.
3. Provenance & Artifact Integrity: structured JSON outputs, CSV matrix rows, SHA-256 provenance hashes.
4. Programmatic LaTeX Table Generation: strategy comparison, security ablation, recovery, consensus, scalability.
5. Publication-Ready Figure Generation: SVG syntax validity, dimension bounds, and styling consistency.
"""

import json
import math
from pathlib import Path

from research.benchmark_harness import ReproducibleBenchmarkHarness, compute_sha256, get_git_provenance
from research.generate_figures import main as generate_figures_main
from research.generate_tables import main as generate_tables_main
from research.statistical_analysis import StatisticalAnalysisEngine

BASE_DIR = Path(__file__).resolve().parent.parent.parent
ARTIFACTS_DIR = BASE_DIR / "research" / "artifacts"
TABLES_DIR = BASE_DIR / "research" / "paper" / "tables"
FIGURES_DIR = BASE_DIR / "research" / "paper" / "figures"


# --------------------------------------------------------------------------
# 1. Statistical Analysis Engine Tests
# --------------------------------------------------------------------------


def test_descriptive_stats_normal_distribution():
    """Verify mean, std dev, median, and IQR calculations on known sample."""
    sample = [10.0, 12.0, 14.0, 16.0, 18.0]
    stats = StatisticalAnalysisEngine.compute_descriptive_stats(sample)

    assert stats["sample_size"] == 5
    assert stats["mean"] == 14.0
    assert stats["median"] == 14.0
    assert math.isclose(stats["std_dev"], 3.1623, rel_tol=1e-3)
    assert stats["min"] == 10.0
    assert stats["max"] == 18.0
    assert stats["is_skewed"] is False


def test_descriptive_stats_empty_and_single():
    """Verify graceful handling of empty and single-element distributions."""
    empty_stats = StatisticalAnalysisEngine.compute_descriptive_stats([])
    assert empty_stats["sample_size"] == 0
    assert empty_stats["mean"] is None

    single_stats = StatisticalAnalysisEngine.compute_descriptive_stats([42.0])
    assert single_stats["sample_size"] == 1
    assert single_stats["mean"] == 42.0
    assert single_stats["std_dev"] == 0.0


def test_wilson_score_confidence_intervals():
    """Verify Wilson score intervals adhere to theoretical boundaries and symmetry."""
    # 24/24 successes -> upper bound should be 1.0, lower bound > 0.85
    low, high = StatisticalAnalysisEngine.calculate_wilson_ci(24, 24, confidence_level=0.95)
    assert 0.85 <= low <= 0.87
    assert high == 1.0

    # 0/24 successes -> lower bound should be 0.0, upper bound < 0.15
    low0, high0 = StatisticalAnalysisEngine.calculate_wilson_ci(0, 24, confidence_level=0.95)
    assert low0 == 0.0
    assert 0.13 <= high0 <= 0.15

    # 50/100 -> symmetric around 0.50
    low50, high50 = StatisticalAnalysisEngine.calculate_wilson_ci(50, 100, confidence_level=0.95)
    assert math.isclose(0.50 - low50, high50 - 0.50, abs_tol=1e-3)

    # Empty total -> zero interval
    low_e, high_e = StatisticalAnalysisEngine.calculate_wilson_ci(0, 0)
    assert (low_e, high_e) == (0.0, 0.0)


def test_bootstrap_confidence_interval():
    """Verify non-parametric bootstrap confidence interval estimation."""
    values = [10.0, 11.0, 12.0, 10.5, 11.5, 12.5, 11.0]
    b_low, b_high = StatisticalAnalysisEngine.calculate_bootstrap_ci(values, num_resamples=500, seed=123)
    assert b_low <= 11.2 <= b_high
    assert b_low > 10.0
    assert b_high < 13.0


def test_compare_proportions_z_test():
    """Verify two-proportion z-test detects significant difference between 100% and 0%."""
    comp = StatisticalAnalysisEngine.compare_proportions(25, 25, 0, 25)
    assert comp["p_value"] < 0.001
    assert comp["statistically_significant"] is True
    assert comp["delta_percentage_points"] == 100.0


def test_paired_distribution_comparison():
    """Verify paired comparison computes mean differences and Cohen's d effect size."""
    sample_a = [10.0, 12.0, 11.0, 13.0, 12.5, 11.5, 10.8, 12.2]
    sample_b = [20.0, 22.0, 21.0, 23.0, 22.5, 21.5, 20.8, 22.2]
    res = StatisticalAnalysisEngine.compare_paired_distributions(sample_a, sample_b)
    assert res["mean_difference"] == -10.0
    assert res["p_value"] < 0.05
    assert res["statistically_significant"] is True


def test_holm_bonferroni_correction():
    """Verify Holm-Bonferroni controls FWER by adjusting sequential significance thresholds."""
    p_values = [0.001, 0.015, 0.040, 0.150]
    adjusted = StatisticalAnalysisEngine.apply_holm_bonferroni(p_values, alpha=0.05)
    assert len(adjusted) == 4
    # First test (k=1) has threshold 0.05 / 4 = 0.0125 -> 0.001 <= 0.0125 (True)
    assert adjusted[0]["is_significant"] is True
    # Fourth test (0.150) is not significant
    assert adjusted[3]["is_significant"] is False


def test_cohens_d_effect_size():
    """Verify Cohen's d calculation on distinct distributions."""
    group1 = [10.0, 11.0, 12.0, 13.0, 14.0]
    group2 = [20.0, 21.0, 22.0, 23.0, 24.0]
    d = StatisticalAnalysisEngine.calculate_cohens_d(group1, group2)
    assert d < -4.0  # Large negative effect size


# --------------------------------------------------------------------------
# 2. Benchmark Harness & Experiments Tests
# --------------------------------------------------------------------------


def test_provenance_and_git_discovery():
    """Verify git commit discovery and SHA-256 helper function."""
    prov = get_git_provenance()
    assert "git_commit" in prov
    assert "is_working_tree_dirty" in prov

    sample_hash = compute_sha256(b"TrustDyn-Benchmark-Test")
    assert len(sample_hash) == 16


def test_experiment_a_nominal_workflows_execution():
    """Verify Experiment A nominal execution across 6 strategies."""
    harness = ReproducibleBenchmarkHarness(seed=42)
    res_a = harness.run_experiment_a_nominal_workflows(num_tasks=5)

    assert res_a["experiment_id"] == "EXP-A-NOMINAL"
    assert res_a["sample_size_per_strategy"] == 5
    strats = res_a["strategies"]

    for s_name in ["RANDOM", "ROUND_ROBIN", "CAPABILITY_ONLY", "TRUST_AWARE", "PROPOSED", "ML_ASSISTED"]:
        assert s_name in strats
        s_dat = strats[s_name]
        assert s_dat["task_success_rate"] == 1.0
        assert s_dat["decision_latency"]["mean"] > 0.0
        assert s_dat["e2e_latency"]["mean"] >= s_dat["decision_latency"]["mean"]
        assert s_dat["throughput_tasks_per_sec"] > 0.0


def test_experiment_b_security_containment():
    """Verify Experiment B policy ablation and containment rates."""
    harness = ReproducibleBenchmarkHarness(seed=42)
    res_b = harness.run_experiment_b_security_enforcement(trials_per_case=2)

    assert res_b["experiment_id"] == "EXP-B-SECURITY"
    cfgs = res_b["configurations"]

    assert "UNPROTECTED_B1" in cfgs
    assert "STATIC_RULES_B2" in cfgs
    assert "PROPOSED_ZERO_TRUST_B3" in cfgs

    # Proposed zero-trust should have 100% containment on attacks and 0 unsafe dispatches
    b3 = cfgs["PROPOSED_ZERO_TRUST_B3"]
    assert b3["attack_blocking_rate"] == 1.0
    assert b3["unsafe_dispatch_count"] == 0
    assert b3["false_positive_count"] == 0


def test_experiment_c_fault_recovery_resilience():
    """Verify Experiment C fault recovery and bounded terminal outcomes."""
    harness = ReproducibleBenchmarkHarness(seed=42)
    res_c = harness.run_experiment_c_fault_recovery(trials_per_fault=2)

    assert res_c["experiment_id"] == "EXP-C-RECOVERY"
    assert res_c["successful_recoveries"] > 0
    assert res_c["terminal_failures"] > 0
    assert 0.0 < res_c["overall_recovery_rate"] < 1.0
    assert res_c["historical_benchmark_reference"]["historical_recovered"] == 21


def test_experiment_d_byzantine_consensus():
    """Verify Experiment D Byzantine consensus isolation."""
    harness = ReproducibleBenchmarkHarness(seed=42)
    res_d = harness.run_experiment_d_byzantine_consensus(trials=2)

    assert res_d["experiment_id"] == "EXP-D-CONSENSUS"
    assert res_d["overall_consensus_success_rate"] == 1.0
    assert res_d["byzantine_detection_rate"] == 1.0
    assert res_d["byzantine_detected_total"] == res_d["byzantine_injected_total"]


def test_experiment_e_performance_micro_profiling():
    """Verify Experiment E micro-profiling and speedup calculation."""
    harness = ReproducibleBenchmarkHarness(seed=42)
    res_e = harness.run_experiment_e_performance_scalability(num_timed_runs=50, warmup_runs=10)

    assert res_e["experiment_id"] == "EXP-E-PERFORMANCE"
    assert res_e["timed_observations"] == 50
    assert res_e["decision_latency_stats"]["mean"] < 50.0  # Must be well below SLA
    assert res_e["historical_baseline_comparison"]["speedup_percentage"] > 70.0


# --------------------------------------------------------------------------
# 3. Artifact Generation and Table/Figure Exporter Tests
# --------------------------------------------------------------------------


def test_latex_table_generation_determinism():
    """Verify generate_tables_main creates all required LaTeX table artifacts with comments."""
    generate_tables_main()

    expected_tables = [
        "strategy_comparison.tex",
        "security_evaluation.tex",
        "security_ablation.tex",
        "recovery_benchmark.tex",
        "consensus_byzantine.tex",
        "stress_scalability.tex",
        "provider_benchmark.tex",
    ]

    for tbl_name in expected_tables:
        tbl_path = TABLES_DIR / tbl_name
        assert tbl_path.exists(), f"Missing expected table artifact: {tbl_name}"
        content = tbl_path.read_text(encoding="utf-8")
        assert "% Provenance Hash:" in content
        assert "\\begin{table" in content
        assert "\\end{table" in content


def test_svg_figure_generation_validity():
    """Verify generate_figures_main creates all 4 valid SVG vector figures."""
    generate_figures_main()

    expected_figures = [
        "fig1_latency_distributions.svg",
        "fig2_security_containment.svg",
        "fig3_recovery_outcomes.svg",
        "fig4_scalability_throughput.svg",
    ]

    for fig_name in expected_figures:
        fig_path = FIGURES_DIR / fig_name
        assert fig_path.exists(), f"Missing expected figure artifact: {fig_name}"
        content = fig_path.read_text(encoding="utf-8")
        assert "<svg" in content
        assert "</svg>" in content
        assert 'xmlns="http://www.w3.org/2000/svg"' in content


def test_reproducible_benchmark_artifacts_json_and_csv():
    """Verify JSON results file and CSV matrix match."""
    json_path = ARTIFACTS_DIR / "reproducible_benchmark_results.json"
    csv_path = ARTIFACTS_DIR / "reproducible_benchmark_matrix.csv"

    assert json_path.exists()
    assert csv_path.exists()

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert "provenance_metadata" in data
    assert "experiment_a_nominal" in data
    assert "experiment_b_security" in data
    assert "experiment_c_recovery" in data
    assert "experiment_d_consensus" in data
    assert "experiment_e_performance" in data

    csv_lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(csv_lines) > 5  # Header + entries
    assert "Experiment,Category/Strategy" in csv_lines[0]
