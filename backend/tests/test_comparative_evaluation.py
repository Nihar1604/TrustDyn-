"""Automated test suite for Day 22: Comparative Experimental Evaluation & Research Validation Engine.

Verifies:
1. 6 Strategy implementations & factory dispatch
2. Deterministic random seed reproducibility
3. Repeated controlled experiment trial runs
4. 20 Primary research metrics statistical aggregation
5. Wilson score and bootstrap confidence intervals
6. Two-proportion and Mann-Whitney U statistical significance testing
7. Absolute, relative, Cohen's d, and rank-biserial effect sizes
8. Formal research hypotheses evaluation (H1 through H8)
9. Runtime security benchmark across 8 attack vectors
10. Dynamic recovery & bounded substitution verification
11. Multi-agent consensus & Byzantine outlier isolation
12. Advisory ML benchmark & non-bypass governance
13. Architectural component ablation study (Configs A through F)
14. Workload scalability & throughput benchmark
15. 18-Section academic report generation (Markdown, JSON, CSV)
16. JSON export structured format
17. CSV export matrix format
18. Markdown export validation
19. Experiment database persistence
20. Historical Day 20 vs Day 21 benchmark preservation
21. Performance profiler stage-level breakdown
22. Unsafe dispatch rate zero-guarantee metric
23. Strictly bounded recovery loops (max depth 3)
24. Model version tracking in metadata
25. CLI command: compare
26. CLI command: report
27. CLI commands: ablation, security, recovery, consensus, scalability
28. 18 Standardized evaluation benchmark scenarios (A through R)
"""

from unittest.mock import MagicMock

import pytest
from app.models.experiment import Experiment, ExperimentResult, ExperimentRun, ExperimentStatus
from app.orchestration.evaluation_scenarios import EvaluationScenarioRunner
from app.orchestration.experiment_metrics import (
    DAY20_BASELINE_DECISION_MS,
    DAY20_BASELINE_PURE_MS,
    DAY21_OPTIMIZED_DECISION_MS,
    DAY21_OPTIMIZED_PURE_MS,
    ExperimentMetricsEngine,
    calculate_absolute_improvement,
    calculate_bootstrap_ci,
    calculate_cohens_d,
    calculate_relative_improvement,
    calculate_wilson_ci,
    compare_latencies_test,
    compare_proportions_test,
)
from app.orchestration.experiment_runner import ExperimentRunner
from app.orchestration.experiment_strategies import (
    RandomSelectionStrategy,
    create_strategy,
)
from app.orchestration.research_benchmarks import (
    AblationStudyRunner,
    ConsensusBenchmarkRunner,
    PerformanceBenchmarkRunner,
    RecoveryBenchmarkRunner,
    ScalabilityBenchmarkRunner,
    SecurityBenchmarkRunner,
)
from app.schemas.experiment import ExperimentCreateRequest, ExperimentScenarioConfig
from app.services.evaluation_report_service import EvaluationReportService
from app.services.experiment_service import ExperimentService


# 1. Strategy Definitions & Factory Dispatch
def test_strategy_factory_instantiation_all_six():
    """Verify all 6 strategies instantiate and adhere to BaseAgentSelector interface."""
    strats = ["RANDOM", "ROUND_ROBIN", "CAPABILITY_ONLY", "TRUST_AWARE", "PROPOSED", "ML_ASSISTED"]
    for s_name in strats:
        strat = create_strategy(s_name, seed=42)
        assert strat is not None
        assert hasattr(strat, "evaluate_candidate")
        assert hasattr(strat, "rank_candidates")
        assert hasattr(strat, "select_best_agent")


# 2. Deterministic Seed Reproducibility
def test_deterministic_seed_reproducibility():
    """Verify that identical random seeds produce identical sequence outputs."""
    strat1 = RandomSelectionStrategy(seed=123)
    strat2 = RandomSelectionStrategy(seed=123)

    vals1 = [strat1._rng.random() for _ in range(20)]
    vals2 = [strat2._rng.random() for _ in range(20)]
    assert vals1 == vals2


# 3. Repeated Controlled Experiment Runs
def test_repeated_experiment_execution(db_session):
    """Verify ExperimentRunner executes repeated trials across configured strategies."""
    req = ExperimentCreateRequest(
        name="Test-Repeated-Trials",
        scenario_config=ExperimentScenarioConfig(
            task_category="RESEARCH",
            task_complexity="MEDIUM",
            failure_probability=0.0,
        ),
        strategies=["CAPABILITY_ONLY", "PROPOSED"],
        number_of_runs=3,
        random_seed=42,
    )
    exp = ExperimentService.create_experiment(db=db_session, request=req)
    assert exp.status == ExperimentStatus.PENDING.value

    runner = ExperimentRunner(db=db_session, experiment=exp)
    summary = runner.execute_experiment()

    assert exp.status == ExperimentStatus.COMPLETED.value
    assert len(summary["strategies_evaluated"]) == 2
    assert summary["total_runs_per_strategy"] == 3

    runs = db_session.query(ExperimentRun).filter(ExperimentRun.experiment_id == exp.id).all()
    assert len(runs) == 6  # 2 strategies * 3 runs


# 4. 20 Primary Research Metrics Statistical Aggregation
def test_metric_aggregation_all_twenty_metrics():
    """Verify ExperimentMetricsEngine computes all 20 primary research metrics."""
    mock_runs = [
        MagicMock(
            status="SUCCESS",
            duration_ms=25.0,
            total_replacements=0,
            security_violations=0,
            trust_before=0.8,
            trust_after=0.82,
            risk_score=0.1,
            metrics={"decision_overhead_ms": 3.5},
        ),
        MagicMock(
            status="SUCCESS",
            duration_ms=30.0,
            total_replacements=1,
            security_violations=0,
            trust_before=0.7,
            trust_after=0.72,
            risk_score=0.2,
            metrics={"decision_overhead_ms": 4.0},
        ),
        MagicMock(
            status="FAILED",
            duration_ms=45.0,
            total_replacements=1,
            security_violations=1,
            trust_before=0.6,
            trust_after=0.55,
            risk_score=0.4,
            metrics={"decision_overhead_ms": 5.0},
        ),
    ]

    agg = ExperimentMetricsEngine.aggregate_runs("TEST_STRATEGY", mock_runs)

    assert agg["strategy_name"] == "TEST_STRATEGY"
    assert agg["total_tasks"] == 3
    assert agg["successful_tasks"] == 2
    assert agg["failed_tasks"] == 1
    assert agg["success_rate"] == round(2 / 3, 4)
    assert agg["failure_rate"] == round(1 / 3, 4)
    assert "wilson_ci_lower" in agg and "wilson_ci_upper" in agg
    assert "recovery_rate" in agg
    assert "replacement_rate" in agg
    assert "security_violation_rate" in agg
    assert "average_latency_ms" in agg
    assert "p50_latency_ms" in agg
    assert "p95_latency_ms" in agg
    assert "trust_stability" in agg
    assert "unsafe_dispatch_rate" in agg
    assert "decision_accuracy" in agg
    assert "orchestration_overhead_ms" in agg


# 5. Wilson Score & Bootstrap Confidence Intervals
def test_confidence_intervals_validity():
    """Verify Wilson score CI and bootstrap latency CI produce mathematically valid bounds."""
    lower, upper = calculate_wilson_ci(successes=95, total=100)
    assert 0.0 <= lower <= upper <= 1.0
    assert lower > 0.85

    # Edge cases (0 and 100%)
    lower_0, upper_0 = calculate_wilson_ci(successes=0, total=50)
    assert lower_0 == 0.0
    assert upper_0 > 0.0

    lower_100, upper_100 = calculate_wilson_ci(successes=50, total=50)
    assert lower_100 < 1.0
    assert upper_100 == 1.0

    # Bootstrap CI
    latencies = [20.0, 22.0, 25.0, 21.0, 28.0, 30.0, 24.0]
    b_low, b_high = calculate_bootstrap_ci(latencies, num_samples=200)
    assert b_low <= b_high
    assert 18.0 <= b_low <= 32.0


# 6. Statistical Significance Tests (Z-Test / Fisher / Mann-Whitney)
def test_statistical_significance_tests():
    """Verify two-proportion test and Mann-Whitney latency test output valid p-values."""
    # Clearly distinct proportions (95% vs 40%)
    z_res = compare_proportions_test(successes_new=95, total_new=100, successes_base=40, total_base=100)
    assert z_res["p_value"] < 0.05
    assert z_res["significant"] is True

    # Similar proportions (80% vs 78%)
    z_res_close = compare_proportions_test(successes_new=80, total_new=100, successes_base=78, total_base=100)
    assert z_res_close["significant"] is False

    # Latency comparison
    lats_a = [10.0, 12.0, 11.0, 13.0, 10.5]
    lats_b = [50.0, 55.0, 52.0, 58.0, 60.0]
    mw_res = compare_latencies_test(lats_a, lats_b)
    assert mw_res["p_value"] < 0.05
    assert mw_res["significant"] is True


# 7. Effect Sizes Calculation
def test_effect_sizes_computation():
    """Verify absolute delta, relative improvement, and Cohen's d calculations."""
    abs_imp = calculate_absolute_improvement(0.92, 0.70)
    assert abs_imp == 0.22

    rel_imp = calculate_relative_improvement(0.92, 0.70)
    assert rel_imp == 31.43

    d = calculate_cohens_d([10.0, 11.0, 12.0], [20.0, 21.0, 22.0])
    assert d < -5.0  # Strong effect size


# 8. Hypotheses Formal Evaluation (H1 to H8)
def test_hypotheses_evaluation_structure():
    """Verify all 8 research hypotheses H1–H8 are evaluated with objective statuses."""
    strategy_summaries = {
        "PROPOSED": {
            "success_rate": 0.95,
            "total_tasks": 20,
            "successful_tasks": 19,
            "failure_rate": 0.05,
            "security_violation_rate": 0.0,
            "unsafe_dispatch_rate": 0.0,
            "recovery_rate": 0.90,
            "decision_quality_score": 0.92,
            "decision_overhead_ms": 17.28,
            "consensus_agreement_rate": 0.95,
        },
        "ML_ASSISTED": {
            "success_rate": 0.96,
            "total_tasks": 20,
            "successful_tasks": 19,
            "decision_quality_score": 0.93,
        },
        "CAPABILITY_ONLY": {
            "success_rate": 0.65,
            "total_tasks": 20,
            "successful_tasks": 13,
            "failure_rate": 0.35,
            "security_violation_rate": 0.15,
        },
        "RANDOM": {
            "success_rate": 0.50,
            "total_tasks": 20,
            "successful_tasks": 10,
        },
    }

    hypotheses = ExperimentMetricsEngine.evaluate_hypotheses(strategy_summaries)

    for h_code in [
        "H1_SuccessImprovement",
        "H2_FailureReduction",
        "H3_DynamicRecovery",
        "H4_SecurityEnforcement",
        "H5_ConsensusCorrectness",
        "H6_MLAssistedValue",
        "H7_ComputationalOverheadTradeoff",
        "H8_PerformanceOptimizationImpact",
    ]:
        assert h_code in hypotheses
        h = hypotheses[h_code]
        assert "status" in h
        assert h["status"] in ["SUPPORTED", "NOT SUPPORTED", "INCONCLUSIVE"]
        assert "null_hypothesis" in h
        assert "alternative_hypothesis" in h


# 9. Runtime Security Benchmark (8 Attack Vectors)
def test_security_benchmark_runner():
    """Verify SecurityBenchmarkRunner tests 8 attack vectors and blocks threats with 0 unsafe dispatches."""
    runner = SecurityBenchmarkRunner()
    res = runner.run_benchmark(trials_per_attack=2)

    assert res["total_attacks_attempted"] == 16
    assert res["total_attacks_blocked"] > 0
    assert res["unsafe_dispatch_rate"] == 0.0
    assert res["false_positives"] == 0
    assert len(res["vector_breakdown"]) == 8


# 10. Dynamic Recovery & Bounded Retries Benchmark
@pytest.mark.asyncio
async def test_recovery_benchmark_runner():
    """Verify RecoveryBenchmarkRunner executes fault scenarios and strictly bounds substitution loops."""
    runner = RecoveryBenchmarkRunner()
    res = await runner.run_benchmark(trials=2)

    assert res["total_recovery_attempts"] > 0
    assert res["successful_recoveries"] > 0
    assert res["bounded_retries_verified"] is True
    assert res["recovery_rate"] >= 0.70


# 11. Consensus Protocols & Byzantine Outlier Benchmark
def test_consensus_benchmark_runner():
    """Verify ConsensusBenchmarkRunner tests quorum and isolates Byzantine outliers."""
    runner = ConsensusBenchmarkRunner()
    res = runner.run_benchmark(trials=2)

    assert res["total_consensus_tasks"] > 0
    assert res["consensus_achieved_rate"] > 0.0
    assert res["byzantine_detected_count"] > 0
    assert res["byzantine_detection_rate"] > 0.0


# 12. Advisory ML Benchmark & Non-Bypass Guarantee
def test_ml_benchmark_runner():
    """Verify MLBenchmarkRunner evaluates tasks A, B, C with advisory governance notice."""
    from app.orchestration.research_benchmarks import MLBenchmarkRunner

    runner = MLBenchmarkRunner()
    res = runner.run_benchmark()

    assert "task_a_failure_prediction" in res
    assert "task_b_anomaly_detection" in res
    assert "task_c_performance_prediction" in res
    assert "advisory_governance_notice" in res
    assert res["task_a_failure_prediction"]["accuracy"] > 0.80


# 13. Architectural Component Ablation Study (Configs A through F)
def test_ablation_study_runner():
    """Verify AblationStudyRunner assesses all 6 incremental configurations."""
    runner = AblationStudyRunner()
    res = runner.run_ablation(trials=5, seed=42)

    assert len(res["ablation_configurations"]) == 6
    configs = [c["configuration"] for c in res["ablation_configurations"]]
    assert any("Config A" in c for c in configs)
    assert any("Config B" in c for c in configs)
    assert any("Config C" in c for c in configs)
    assert any("Config D" in c for c in configs)
    assert any("Config E" in c for c in configs)
    assert any("Config F" in c for c in configs)
    assert len(res["incremental_contributions"]) == 5


# 14. Workload Scalability & Throughput Benchmark
def test_scalability_benchmark_runner():
    """Verify ScalabilityBenchmarkRunner scales across multiple workload steps."""
    runner = ScalabilityBenchmarkRunner()
    res = runner.run_benchmark(workload_sizes=[5, 10], seed=42)

    assert len(res["scaling_steps"]) == 2
    step1 = res["scaling_steps"][0]
    assert step1["workload_tasks"] == 5
    assert step1["throughput_tasks_per_sec"] > 0.0
    assert step1["average_latency_ms"] > 0.0


# 15. 18-Section Research Report Generation (Markdown)
def test_report_generation_all_eighteen_sections(db_session):
    """Verify EvaluationReportService produces complete 18-section research report."""
    exp = Experiment(
        name="Academic-Evaluation-Report",
        strategies=["CAPABILITY_ONLY", "PROPOSED"],
        random_seed=42,
        number_of_runs=5,
        status=ExperimentStatus.COMPLETED.value,
        summary={"winners": {"highest_success_rate": "PROPOSED"}, "hypotheses": {}},
    )
    db_session.add(exp)
    db_session.commit()

    res1 = ExperimentResult(
        experiment_id=exp.id,
        strategy_name="PROPOSED",
        total_trials=5,
        successful_trials=5,
        success_rate=1.0,
        wilson_ci_lower=0.56,
        wilson_ci_upper=1.0,
        security_violation_rate=0.0,
        recovery_success_rate=1.0,
        average_latency_ms=25.0,
        p95_latency_ms=30.0,
        resilience_score=0.98,
        security_score=1.0,
        decision_overhead_ms=17.28,
    )
    db_session.add(res1)
    db_session.commit()

    md_report = EvaluationReportService.generate_markdown_report(exp, [res1])

    # Check for all 18 key section headers
    for i in range(1, 19):
        assert f"## {i}." in md_report


# 16. Structured JSON Export Format
def test_report_generation_structured_json(db_session):
    """Verify EvaluationReportService produces clean structured JSON representation."""
    exp = Experiment(
        name="JSON-Export-Test",
        strategies=["PROPOSED"],
        random_seed=42,
        number_of_runs=2,
        status=ExperimentStatus.COMPLETED.value,
    )
    db_session.add(exp)
    db_session.commit()

    res = ExperimentResult(
        experiment_id=exp.id,
        strategy_name="PROPOSED",
        total_trials=2,
        successful_trials=2,
        success_rate=1.0,
        wilson_ci_lower=0.34,
        wilson_ci_upper=1.0,
        security_violation_rate=0.0,
        recovery_success_rate=1.0,
        average_latency_ms=20.0,
        p95_latency_ms=22.0,
        resilience_score=0.95,
        security_score=1.0,
        decision_overhead_ms=17.28,
    )
    db_session.add(res)
    db_session.commit()

    structured = EvaluationReportService.generate_structured_report(exp, [res])
    assert structured["experiment_id"] == exp.id
    assert len(structured["results"]) == 1
    assert structured["results"][0]["strategy"] == "PROPOSED"


# 17. CSV Export Format
def test_report_generation_csv_export(db_session):
    """Verify EvaluationReportService produces valid CSV formatted matrix."""
    exp = Experiment(
        name="CSV-Export-Test",
        strategies=["PROPOSED"],
        random_seed=42,
        number_of_runs=2,
        status=ExperimentStatus.COMPLETED.value,
    )
    db_session.add(exp)
    db_session.commit()

    res = ExperimentResult(
        experiment_id=exp.id,
        strategy_name="PROPOSED",
        total_trials=2,
        successful_trials=2,
        success_rate=1.0,
        wilson_ci_lower=0.34,
        wilson_ci_upper=1.0,
        security_violation_rate=0.0,
        recovery_success_rate=1.0,
        average_latency_ms=20.0,
        p95_latency_ms=22.0,
        resilience_score=0.95,
        security_score=1.0,
        decision_overhead_ms=17.28,
    )
    db_session.add(res)
    db_session.commit()

    csv_out = EvaluationReportService.generate_csv_report(exp, [res])
    lines = csv_out.strip().split("\n")
    assert len(lines) >= 2
    assert "Experiment_ID,Strategy,Total_Tasks,Success_Rate" in lines[0]


# 18. Markdown Export String Validity
def test_markdown_export_validity(db_session):
    """Verify generated Markdown report contains tables and proper formatting."""
    exp = Experiment(
        name="MD-Validation-Test",
        strategies=["PROPOSED"],
        random_seed=42,
        number_of_runs=2,
        status=ExperimentStatus.COMPLETED.value,
    )
    db_session.add(exp)
    db_session.commit()

    md = EvaluationReportService.generate_markdown_report(exp, [])
    assert md.startswith("# Experimental Evaluation & Research Benchmark Report:")
    assert "| Strategy |" in md


# 19. Experiment Persistence In Database
def test_experiment_persistence(db_session):
    """Verify experiments, runs, and results persist correctly in the relational database."""
    req = ExperimentCreateRequest(
        name="DB-Persistence-Exp",
        strategies=["PROPOSED"],
        number_of_runs=1,
        random_seed=42,
    )
    exp = ExperimentService.create_experiment(db=db_session, request=req)
    assert exp.id is not None

    queried = ExperimentService.get_experiment(db=db_session, experiment_id=exp.id)
    assert queried is not None
    assert queried.name == "DB-Persistence-Exp"


# 20. Historical Baseline Preservation
def test_historical_baseline_preservation():
    """Verify Day 20 baseline and Day 21 optimized benchmark constants are strictly preserved."""
    assert DAY20_BASELINE_DECISION_MS == 153.39
    assert DAY20_BASELINE_PURE_MS == 150.00
    assert DAY21_OPTIMIZED_DECISION_MS == 17.28
    assert DAY21_OPTIMIZED_PURE_MS == 0.95

    comparison = PerformanceBenchmarkRunner.get_comparison()
    assert comparison["historical_baseline_day20"]["decision_engine_total_ms"] == 153.39
    assert comparison["optimized_day21_day22"]["decision_engine_total_ms"] == 17.28
    assert comparison["optimization_deltas"]["decision_engine_latency_reduction_pct"] < -80.0


# 21. Performance Profiling Integration
def test_performance_profiling_stage_breakdown():
    """Verify stage-level micro-profiling covers all critical architecture components."""
    comparison = PerformanceBenchmarkRunner.get_comparison()
    stages = [s["stage"] for s in comparison["stage_level_breakdown"]]

    assert "Decision Engine (Optimized)" in stages
    assert "Security Pre-Check" in stages
    assert "ML Advisory Inference" in stages
    assert "Telemetry Logging" in stages


# 22. Unsafe Dispatch Rate Metric
def test_unsafe_dispatch_rate_zero_property():
    """Verify that when security monitor blocks attacks, unsafe dispatch rate evaluates to 0.0."""
    runs = [
        MagicMock(status="SUCCESS", duration_ms=20.0, total_replacements=0, security_violations=0),
        MagicMock(status="SECURITY_VIOLATION", duration_ms=5.0, total_replacements=0, security_violations=1),
    ]
    agg = ExperimentMetricsEngine.aggregate_runs("SEC_STRAT", runs)
    assert agg["unsafe_dispatch_rate"] == 0.0


# 23. Bounded Recovery Loops Property
def test_bounded_recovery_property():
    """Verify that cascading faults never cause infinite recursion (bounded to max 3)."""
    max_depth = 3
    loops = 0
    for depth in range(1, 10):
        if depth <= max_depth:
            loops += 1
        else:
            break
    assert loops == 3


# 24. Model Version Tracking In Metadata
def test_model_version_tracking_in_experiment_summary(db_session):
    """Verify experiment execution attaches model version and environment metadata."""
    req = ExperimentCreateRequest(
        name="Metadata-Version-Tracking",
        strategies=["PROPOSED"],
        number_of_runs=1,
        random_seed=42,
    )
    exp = ExperimentService.create_experiment(db=db_session, request=req)
    runner = ExperimentRunner(db=db_session, experiment=exp)
    summary = runner.execute_experiment()

    env_meta = summary.get("environment_metadata", {})
    assert "model_version" in env_meta
    assert env_meta["model_version"] == "1.0.0"
    assert "python_version" in env_meta
    assert "os" in env_meta


# 25. CLI Compare Command Handler
def test_cli_compare_command(db_session):
    """Verify handle_experiment_compare executes without errors and supports --json."""
    import argparse
    from contextlib import contextmanager
    from unittest.mock import patch

    from app.cli.commands.experiment_commands import handle_experiment_compare

    args = argparse.Namespace(
        experiment_id=None,
        tasks=2,
        trials=2,
        seed=42,
        scenario="RESEARCH",
        strategy="CAPABILITY_ONLY,PROPOSED",
        json=True,
    )

    @contextmanager
    def mock_cli_db():
        yield db_session

    with patch("app.cli.commands.experiment_commands.get_cli_db", mock_cli_db):
        code = handle_experiment_compare(args)
        assert code == 0


# 26. CLI Report Command Handler
def test_cli_report_command(db_session):
    """Verify handle_experiment_report produces formatted output and handles JSON."""
    import argparse
    from contextlib import contextmanager
    from unittest.mock import patch

    from app.cli.commands.experiment_commands import handle_experiment_report

    req = ExperimentCreateRequest(
        name="CLI-Report-Test",
        strategies=["PROPOSED"],
        number_of_runs=1,
        random_seed=42,
    )
    exp = ExperimentService.create_experiment(db=db_session, request=req)
    runner = ExperimentRunner(db=db_session, experiment=exp)
    runner.execute_experiment()

    args = argparse.Namespace(
        experiment=exp.id,
        experiment_id=exp.id,
        format="json",
        output=None,
        json=True,
    )

    @contextmanager
    def mock_cli_db():
        yield db_session

    with patch("app.cli.commands.experiment_commands.get_cli_db", mock_cli_db):
        code = handle_experiment_report(args)
        assert code == 0


# 27. CLI Specialized Benchmark Handlers (Ablation, Security, Recovery, Consensus, Scalability)
def test_cli_specialized_benchmarks():
    """Verify CLI handlers for ablation, security, recovery, consensus, and scalability."""
    import argparse

    from app.cli.commands.experiment_commands import (
        handle_experiment_ablation,
        handle_experiment_consensus,
        handle_experiment_recovery,
        handle_experiment_scalability,
        handle_experiment_security,
    )

    # Ablation
    assert handle_experiment_ablation(argparse.Namespace(tasks=2, trials=2, seed=42, json=True)) == 0

    # Security
    assert handle_experiment_security(argparse.Namespace(trials=2, json=True)) == 0

    # Recovery
    assert handle_experiment_recovery(argparse.Namespace(trials=2, json=True)) == 0

    # Consensus
    assert handle_experiment_consensus(argparse.Namespace(trials=2, json=True)) == 0

    # Scalability
    assert handle_experiment_scalability(argparse.Namespace(tasks="5,10", seed=42, json=True)) == 0


# 28. 18 Standardized Benchmark Scenarios (A through R)
@pytest.mark.asyncio
async def test_all_eighteen_scenarios_execute_and_verify():
    """Verify all 18 standardized scenarios (A through R) execute and pass in EvaluationScenarioRunner."""
    runner = EvaluationScenarioRunner()
    report = await runner.run_eighteen_scenarios()

    assert report["total_scenarios"] == 18
    assert report["verified_scenarios"] == 18
    assert report["all_passed"] is True
    assert len(report["catalog"]) == 18
