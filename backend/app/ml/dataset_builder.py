"""Dataset extraction, feature vectorization, and data quality validation pipeline."""

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np
from app.ml.features import (
    FEATURE_NAMES,
    extract_features_from_telemetry,
)
from app.models.adaptive import AgentPerformanceProfile
from app.models.agent import Agent
from app.models.task import Task
from app.models.telemetry import ExecutionTelemetry
from sqlalchemy.orm import Session


@dataclass
class DatasetStatistics:
    """Statistical summary and quality profile of an extracted ML dataset."""

    total_rows: int = 0
    successful_rows: int = 0
    failed_rows: int = 0
    anomaly_rows: int = 0
    unique_agents: int = 0
    unique_task_categories: int = 0
    feature_count: int = len(FEATURE_NAMES)
    missing_value_count: int = 0
    class_distribution: Dict[str, int] = field(default_factory=dict)
    is_sufficient: bool = False
    minimum_recommended_samples: int = 10
    status_message: str = "Insufficient training data"
    is_synthetic: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class MLDataset:
    """Container holding feature matrix X, targets y, feature names, and metadata."""

    X: np.ndarray
    y_failure: np.ndarray  # Binary: 0 = Success, 1 = Failed
    y_anomaly: np.ndarray  # Binary: 0 = Normal, 1 = Anomaly (or -1/1 for Isolation Forest)
    y_performance: np.ndarray  # Continuous: 0.0 - 1.0 performance quality score
    feature_names: List[str]
    statistics: DatasetStatistics

    def __len__(self) -> int:
        return len(self.X)


class DatasetBuilder:
    """Builds clean, leakage-free feature matrices from historical execution telemetry."""

    def __init__(self, min_samples: int = 10):
        self.min_samples = min_samples

    def build_from_db(
        self,
        db: Session,
        limit: int = 1000,
        allow_synthetic_fallback: bool = False,
    ) -> MLDataset:
        """Extract historical telemetry from database and vectorize into MLDataset."""
        query = (
            db.query(ExecutionTelemetry)
            .filter(ExecutionTelemetry.outcome != "PENDING")
            .order_by(ExecutionTelemetry.started_at.desc())
            .limit(limit)
        )
        records = query.all()

        if len(records) < self.min_samples and allow_synthetic_fallback:
            return self.generate_synthetic_dataset(num_samples=max(50, self.min_samples * 2))

        return self.build_from_records(records=records, db=db)

    def build_from_records(
        self,
        records: List[ExecutionTelemetry],
        db: Optional[Session] = None,
    ) -> MLDataset:
        """Process a list of ExecutionTelemetry records into feature matrices and targets."""
        total_rows = len(records)
        unique_agents = set()
        unique_categories = set()
        succ_count = 0
        fail_count = 0
        anomaly_count = 0
        missing_count = 0

        X_rows: List[List[float]] = []
        y_fail_rows: List[int] = []
        y_anom_rows: List[int] = []
        y_perf_rows: List[float] = []

        # Cache profiles if db is available
        agent_cache: Dict[str, Any] = {}
        profile_cache: Dict[str, Any] = {}
        task_cache: Dict[str, Any] = {}

        if db and records:
            agent_ids = {r.agent_id for r in records if r.agent_id}
            if agent_ids:
                agents = db.query(Agent).filter(Agent.id.in_(agent_ids)).all()
                agent_cache = {a.id: a for a in agents}

                profiles = (
                    db.query(AgentPerformanceProfile)
                    .filter(
                        AgentPerformanceProfile.agent_id.in_(agent_ids),
                        AgentPerformanceProfile.capability == "OVERALL",
                    )
                    .all()
                )
                profile_cache = {p.agent_id: p for p in profiles}

            task_ids = {r.task_id for r in records if r.task_id}
            if task_ids:
                tasks = db.query(Task).filter(Task.id.in_(task_ids)).all()
                task_cache = {t.id: t for t in tasks}

        for r in records:
            if r.agent_id:
                unique_agents.add(r.agent_id)

            task_obj = task_cache.get(r.task_id) if r.task_id else None
            agent_obj = agent_cache.get(r.agent_id) if r.agent_id else None
            perf_obj = profile_cache.get(r.agent_id) if r.agent_id else None

            if task_obj and getattr(task_obj, "category", None):
                unique_categories.add(task_obj.category)

            # Feature vector extraction (strictly pre-execution)
            fv = extract_features_from_telemetry(
                telemetry=r,
                performance_profile=perf_obj,
                task=task_obj,
                agent=agent_obj,
            )
            fv_list = fv.to_list()
            # Missing value check
            if any(v is None or np.isnan(v) for v in fv_list):
                missing_count += 1
                fv_list = [0.0 if (v is None or np.isnan(v)) else v for v in fv_list]

            X_rows.append(fv_list)

            # Target 1: Failure Classification (0 = Success, 1 = Failure/Timeout/Violation)
            outcome_str = str(getattr(r, "outcome", "SUCCESS")).upper()
            is_failure = 0
            if outcome_str in ["FAILURE", "FAILED", "TIMEOUT", "SECURITY_VIOLATION"]:
                is_failure = 1
                fail_count += 1
            else:
                succ_count += 1
            y_fail_rows.append(is_failure)

            # Target 2: Anomaly Indicator (1 = Anomaly, 0 = Normal)
            duration = float(getattr(r, "duration_ms", 50.0))
            is_anomaly = 0
            if (
                outcome_str in ["SECURITY_VIOLATION", "TIMEOUT"]
                or duration > 300.0
                or getattr(r, "security_violation_detected", False)
            ):
                is_anomaly = 1
                anomaly_count += 1
            y_anom_rows.append(is_anomaly)

            # Target 3: Performance Score (0.0 to 1.0 continuous score)
            if is_failure:
                perf_score = 0.0
            else:
                # Fast success yields higher score; latency decay penalty
                latency_penalty = min(0.5, duration / 1000.0)
                perf_score = max(0.1, 1.0 - latency_penalty)
            y_perf_rows.append(perf_score)

        if total_rows == 0:
            X_arr = np.empty((0, len(FEATURE_NAMES)), dtype=np.float32)
            y_fail_arr = np.empty((0,), dtype=np.int32)
            y_anom_arr = np.empty((0,), dtype=np.int32)
            y_perf_arr = np.empty((0,), dtype=np.float32)
        else:
            X_arr = np.array(X_rows, dtype=np.float32)
            y_fail_arr = np.array(y_fail_rows, dtype=np.int32)
            y_anom_arr = np.array(y_anom_rows, dtype=np.int32)
            y_perf_arr = np.array(y_perf_rows, dtype=np.float32)

        is_sufficient = total_rows >= self.min_samples and (fail_count > 0 and succ_count > 0)
        status_msg = (
            "Dataset validated successfully for model training"
            if is_sufficient
            else (
                f"Insufficient training data: {total_rows}/{self.min_samples} "
                "required samples with class representation"
            )
        )

        stats = DatasetStatistics(
            total_rows=total_rows,
            successful_rows=succ_count,
            failed_rows=fail_count,
            anomaly_rows=anomaly_count,
            unique_agents=len(unique_agents),
            unique_task_categories=len(unique_categories),
            feature_count=len(FEATURE_NAMES),
            missing_value_count=missing_count,
            class_distribution={"SUCCESS": succ_count, "FAILURE": fail_count},
            is_sufficient=is_sufficient,
            minimum_recommended_samples=self.min_samples,
            status_message=status_msg,
            is_synthetic=False,
        )

        return MLDataset(
            X=X_arr,
            y_failure=y_fail_arr,
            y_anomaly=y_anom_arr,
            y_performance=y_perf_arr,
            feature_names=FEATURE_NAMES,
            statistics=stats,
        )

    def generate_synthetic_dataset(
        self,
        num_samples: int = 100,
        random_seed: int = 42,
    ) -> MLDataset:
        """Generate a statistically controlled, reproducible synthetic dataset for research benchmarking.

        Simulates realistic feature correlations:
        - Low trust + high risk correlates with higher failure probability.
        - High latency variance and security violation rate correlate with anomalies.
        """
        rng = np.random.RandomState(random_seed)

        trust = rng.uniform(0.1, 0.95, size=num_samples)
        confidence = rng.uniform(0.0, 1.0, size=num_samples)
        risk = rng.uniform(0.05, 0.90, size=num_samples)
        hist_succ = np.clip(trust + rng.normal(0, 0.05, size=num_samples), 0.0, 1.0)
        hist_fail = 1.0 - hist_succ
        recent_succ = np.clip(hist_succ + rng.normal(0, 0.1, size=num_samples), 0.0, 1.0)
        avg_lat = rng.exponential(scale=100.0, size=num_samples) + 20.0
        lat_var = rng.uniform(5.0, 50.0, size=num_samples)
        sec_rate = np.where(risk > 0.7, rng.uniform(0.1, 0.4, size=num_samples), 0.0)
        rep_rate = np.where(hist_fail > 0.4, rng.uniform(0.1, 0.3, size=num_samples), 0.0)
        recov_rate = rng.uniform(0.5, 0.95, size=num_samples)
        task_comp = rng.choice([0.25, 0.50, 0.75, 1.00], size=num_samples)
        cap_match = rng.choice([0.8, 0.9, 1.0], size=num_samples)
        res_eff = rng.uniform(0.4, 0.95, size=num_samples)
        tok_eff = rng.uniform(0.4, 0.95, size=num_samples)
        avail = rng.choice([0.5, 1.0], p=[0.1, 0.9], size=num_samples)
        trend = rng.uniform(-0.5, 0.5, size=num_samples)
        attempt = rng.choice([1.0, 2.0], p=[0.85, 0.15], size=num_samples)
        was_retry = np.where(attempt > 1.0, 1.0, 0.0)
        was_repl = rng.choice([0.0, 1.0], p=[0.9, 0.1], size=num_samples)
        utility = np.clip(
            0.4 * trust + 0.3 * (1.0 - risk) + 0.2 * cap_match + 0.1 * res_eff,
            0.0,
            1.0,
        )

        X = np.column_stack(
            [
                trust,
                confidence,
                risk,
                hist_succ,
                hist_fail,
                recent_succ,
                avg_lat,
                lat_var,
                sec_rate,
                rep_rate,
                recov_rate,
                task_comp,
                cap_match,
                res_eff,
                tok_eff,
                avail,
                trend,
                attempt,
                was_retry,
                was_repl,
                utility,
            ]
        ).astype(np.float32)

        # Ground truth failure probability: P(fail) = sigmoid(w^T x + b)
        logit = 2.5 * risk - 2.0 * trust + 1.5 * task_comp - 1.5 * hist_succ + 1.0 * sec_rate - 0.5
        prob_fail = 1.0 / (1.0 + np.exp(-logit))
        y_fail = (rng.uniform(0.0, 1.0, size=num_samples) < prob_fail).astype(np.int32)

        # Ensure at least some balance if all 0s or all 1s
        if np.sum(y_fail) == 0:
            y_fail[rng.choice(num_samples, size=max(2, num_samples // 10), replace=False)] = 1
        elif np.sum(y_fail) == num_samples:
            y_fail[rng.choice(num_samples, size=max(2, num_samples // 10), replace=False)] = 0

        # Anomalies: extreme latency, high risk + security violation
        y_anom = np.where((avg_lat > 250.0) | (sec_rate > 0.1) | (risk > 0.8), 1, 0).astype(np.int32)
        if np.sum(y_anom) == 0:
            y_anom[rng.choice(num_samples, size=max(1, num_samples // 15), replace=False)] = 1

        # Performance score: continuous target
        y_perf = np.where(
            y_fail == 1,
            0.0,
            np.clip(1.0 - (avg_lat / 400.0) - (0.2 * risk), 0.1, 1.0),
        ).astype(np.float32)

        succ_count = int(np.sum(y_fail == 0))
        fail_count = int(np.sum(y_fail == 1))
        anom_count = int(np.sum(y_anom == 1))

        stats = DatasetStatistics(
            total_rows=num_samples,
            successful_rows=succ_count,
            failed_rows=fail_count,
            anomaly_rows=anom_count,
            unique_agents=5,
            unique_task_categories=4,
            feature_count=len(FEATURE_NAMES),
            missing_value_count=0,
            class_distribution={"SUCCESS": succ_count, "FAILURE": fail_count},
            is_sufficient=True,
            minimum_recommended_samples=self.min_samples,
            status_message="Synthetic bootstrap dataset generated for research benchmarking",
            is_synthetic=True,
        )

        return MLDataset(
            X=X,
            y_failure=y_fail,
            y_anomaly=y_anom,
            y_performance=y_perf,
            feature_names=FEATURE_NAMES,
            statistics=stats,
        )
