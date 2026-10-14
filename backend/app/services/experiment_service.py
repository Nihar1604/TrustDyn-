"""Experiment Service managing benchmark experiment lifecycles, trial execution, and reporting."""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.models.experiment import Experiment, ExperimentResult, ExperimentRun, ExperimentStatus
from app.orchestration.experiment_metrics import ExperimentMetricsEngine
from app.orchestration.research_benchmarks import (
    AblationStudyRunner,
    ConsensusBenchmarkRunner,
    RecoveryBenchmarkRunner,
    ScalabilityBenchmarkRunner,
    SecurityBenchmarkRunner,
    StressTestRunner,
)
from app.schemas.experiment import (
    ExperimentComparisonResponse,
    ExperimentCreateRequest,
    ExperimentReportResponse,
)
from app.services.evaluation_report_service import EvaluationReportService
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

logger = logging.getLogger("trust_orchestrator.experiment_service")


class ExperimentService:
    """Service layer managing empirical benchmark experiments, runs, and comparative analytics."""

    @staticmethod
    def create_experiment(db: Session, request: ExperimentCreateRequest) -> Experiment:
        """Create and persist a new benchmark experiment specification."""
        strategies = request.strategies or [
            "RANDOM",
            "ROUND_ROBIN",
            "CAPABILITY_ONLY",
            "TRUST_AWARE",
            "PROPOSED",
            "ML_ASSISTED",
        ]
        exp = Experiment(
            name=request.name,
            description=request.description,
            scenario_config=request.scenario_config.model_dump(),
            strategies=strategies,
            random_seed=request.random_seed,
            number_of_runs=request.number_of_runs,
            status=ExperimentStatus.PENDING.value,
        )
        db.add(exp)
        db.commit()
        db.refresh(exp)
        return exp

    @staticmethod
    def run_experiment(db: Session, experiment_id: str) -> Experiment:
        """Execute all trials across strategies for the specified experiment."""
        exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
        if not exp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Experiment '{experiment_id}' not found",
            )

        from app.orchestration.experiment_runner import ExperimentRunner

        runner = ExperimentRunner(db=db, experiment=exp)
        runner.execute_experiment()
        db.refresh(exp)
        return exp

    @staticmethod
    def get_experiment(db: Session, experiment_id: str) -> Optional[Experiment]:
        """Fetch a specific experiment with its results."""
        return db.query(Experiment).filter(Experiment.id == experiment_id).first()

    @staticmethod
    def list_experiments(db: Session, limit: int = 50, offset: int = 0) -> List[Experiment]:
        """List experiments ordered by creation timestamp descending."""
        return db.query(Experiment).order_by(Experiment.created_at.desc()).offset(offset).limit(limit).all()

    @staticmethod
    def get_experiment_runs(
        db: Session,
        experiment_id: str,
        strategy_name: Optional[str] = None,
    ) -> List[ExperimentRun]:
        """Retrieve individual trial execution runs for an experiment."""
        query = db.query(ExperimentRun).filter(ExperimentRun.experiment_id == experiment_id)
        if strategy_name:
            query = query.filter(ExperimentRun.strategy_name == strategy_name)
        return query.order_by(ExperimentRun.run_index.asc()).all()

    @staticmethod
    def get_experiment_results(db: Session, experiment_id: str) -> List[ExperimentResult]:
        """Retrieve aggregated strategy-level benchmark metrics for an experiment."""
        return (
            db.query(ExperimentResult)
            .filter(ExperimentResult.experiment_id == experiment_id)
            .order_by(ExperimentResult.success_rate.desc())
            .all()
        )

    @staticmethod
    def compare_strategies(
        db: Session,
        experiment_id: Optional[str] = None,
    ) -> ExperimentComparisonResponse:
        """Generate strategy comparison matrix across evaluated benchmarks."""
        query = db.query(ExperimentResult)
        if experiment_id:
            query = query.filter(ExperimentResult.experiment_id == experiment_id)

        results = query.all()
        if not results:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No experiment results found for comparison",
            )

        strategies = list(set(r.strategy_name for r in results))
        metrics_comp: Dict[str, Dict[str, Any]] = {}

        for r in results:
            strat = r.strategy_name
            metrics_comp[strat] = {
                "success_rate": r.success_rate,
                "total_tasks": r.total_trials,
                "successful_tasks": r.successful_trials,
                "failure_rate": round(1.0 - r.success_rate, 4),
                "wilson_ci_lower": r.wilson_ci_lower,
                "wilson_ci_upper": r.wilson_ci_upper,
                "security_violation_rate": r.security_violation_rate,
                "recovery_rate": r.recovery_success_rate,
                "recovery_success_rate": r.recovery_success_rate,
                "average_latency_ms": r.average_latency_ms,
                "p95_latency_ms": r.p95_latency_ms,
                "resilience_score": r.resilience_score,
                "security_score": r.security_score,
                "decision_overhead_ms": r.decision_overhead_ms,
                "replacement_count": int(r.average_replacements * r.total_trials),
            }

        winners: Dict[str, str] = {
            "highest_success_rate": max(strategies, key=lambda s: metrics_comp[s]["success_rate"]),
            "highest_resilience": max(strategies, key=lambda s: metrics_comp[s]["resilience_score"]),
            "lowest_security_violations": min(strategies, key=lambda s: metrics_comp[s]["security_violation_rate"]),
            "lowest_latency": min(strategies, key=lambda s: metrics_comp[s]["average_latency_ms"]),
        }

        # Evaluate Hypotheses across all strategies
        hypotheses = ExperimentMetricsEngine.evaluate_hypotheses(metrics_comp)

        best_strat = winners["highest_success_rate"]
        best_sr = metrics_comp[best_strat]["success_rate"] * 100.0
        summary_text = (
            f"Comparison of {len(strategies)} strategies. Highest success rate achieved by "
            f"'{best_strat}' ({best_sr:.1f}%). Highest resilience achieved by '{winners['highest_resilience']}'."
        )

        return ExperimentComparisonResponse(
            experiment_id=experiment_id,
            strategies=strategies,
            metrics_comparison=metrics_comp,
            winner_by_metric=winners,
            hypotheses_evaluation=hypotheses,
            summary=summary_text,
        )

    @staticmethod
    def generate_report(db: Session, experiment_id: str) -> ExperimentReportResponse:
        """Generate full research evaluation report in Markdown and structured JSON."""
        exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
        if not exp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Experiment '{experiment_id}' not found",
            )

        results = db.query(ExperimentResult).filter(ExperimentResult.experiment_id == experiment_id).all()
        markdown = EvaluationReportService.generate_markdown_report(experiment=exp, results=results)
        structured = EvaluationReportService.generate_structured_report(experiment=exp, results=results)

        return ExperimentReportResponse(
            experiment_id=exp.id,
            title=f"Evaluation Report: {exp.name}",
            generated_at=datetime.now(timezone.utc),
            markdown_content=markdown,
            structured_data=structured,
        )

    # Specialized Research Benchmark Dispatchers
    @staticmethod
    def run_ablation_study(db: Optional[Session] = None, trials: int = 10, seed: int = 42) -> Dict[str, Any]:
        """Execute ablation study across 6 incremental configurations."""
        runner = AblationStudyRunner(db=db)
        return runner.run_ablation(trials=trials, seed=seed)

    @staticmethod
    def run_security_benchmark(db: Optional[Session] = None, trials: int = 5) -> Dict[str, Any]:
        """Execute zero-trust runtime security benchmark across 8 attack vectors."""
        runner = SecurityBenchmarkRunner(db=db)
        return runner.run_benchmark(trials_per_attack=trials)

    @staticmethod
    async def run_recovery_benchmark(db: Optional[Session] = None, trials: int = 5) -> Dict[str, Any]:
        """Execute dynamic recovery and replacement benchmark across 8 fault conditions."""
        runner = RecoveryBenchmarkRunner(db=db)
        return await runner.run_benchmark(trials=trials)

    @staticmethod
    def run_consensus_benchmark(db: Optional[Session] = None, trials: int = 5) -> Dict[str, Any]:
        """Execute consensus protocol and Byzantine outlier benchmark."""
        runner = ConsensusBenchmarkRunner(db=db)
        return runner.run_benchmark(trials=trials)

    @staticmethod
    def run_scalability_benchmark(
        db: Optional[Session] = None,
        workload_sizes: Optional[List[int]] = None,
        seed: int = 42,
    ) -> Dict[str, Any]:
        """Execute scalability benchmark under increasing workload pressures."""
        runner = ScalabilityBenchmarkRunner(db=db)
        return runner.run_benchmark(workload_sizes=workload_sizes, seed=seed)

    @staticmethod
    def run_stress_test(
        db: Optional[Session] = None,
        tasks: int = 100,
        concurrency: int = 10,
        trials: int = 3,
        seed: int = 42,
    ) -> Dict[str, Any]:
        """Execute sustained concurrent stress test across configurable workload and worker sizes."""
        runner = StressTestRunner(db=db)
        return runner.run_stress_test(tasks=tasks, concurrency=concurrency, trials=trials, seed=seed)
